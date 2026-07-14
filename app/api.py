from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse, FileResponse
from pydantic import BaseModel
import os
import json
import asyncio

from graph.workflow import build_graph, run_research
from graph.state import ResearchState

router = APIRouter()

class ResearchRequest(BaseModel):
    query: str

class ResearchResponse(BaseModel):
    query: str
    tasks: list
    summary: str
    report_markdown: str
    report_path: str
    report_pdf_path: str = ""
    report_docx_path: str = ""
    errors: list

@router.post("/research", response_model=ResearchResponse)
def create_research(request: ResearchRequest):
    if not request.query.strip():
        raise HTTPException(status_code=400, detail="query must not be empty")

    try:
        state = run_research(request.query)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return ResearchResponse(
        query=state.get("query", request.query),
        tasks=state.get("tasks", []),
        summary=state.get("summary", ""),
        report_markdown=state.get("report_markdown", ""),
        report_path=state.get("report_path", ""),
        report_pdf_path=state.get("report_pdf_path", ""),
        report_docx_path=state.get("report_docx_path", ""),
        errors=state.get("errors", []),
    )

async def event_generator(query: str):
    """Async generator streaming research events as they execute through the LangGraph."""
    app = build_graph()
    initial_state: ResearchState = {
        "query": query,
        "errors": [],
        "retry_count": 0,
        "web_results": [],
        "papers": [],
        "github_repos": []
    }
    
    yield f"data: {json.dumps({'event': 'start', 'message': f'Starting research for: {query}'})}\n\n"
    await asyncio.sleep(0.1)

    # Accumulate full state across all streaming node outputs
    accumulated_state: dict = dict(initial_state)

    try:
        async for event in app.astream(initial_state):
            for node_name, state_update in event.items():
                # Guard: LangGraph can yield None for a node that raised internally
                if not isinstance(state_update, dict):
                    continue
                # Merge node output into accumulated state
                accumulated_state.update(state_update)

                if node_name == "retry_node":
                    # Skip internal retry helper node update details, just show message
                    msg = f"Verification confidence too low. Retrying search agents..."
                elif node_name == "planner":
                    tasks = state_update.get("tasks", [])
                    msg = f"Planner decomposed objective into {len(tasks)} search tasks."
                elif node_name == "search":
                    web_results = state_update.get("web_results", [])
                    msg = f"Search Agent retrieved {len(web_results)} web sources."
                elif node_name == "academic":
                    papers = state_update.get("papers", [])
                    msg = f"Academic Agent gathered {len(papers)} papers."
                elif node_name == "github":
                    repos = state_update.get("github_repos", [])
                    msg = f"GitHub Agent found {len(repos)} code repositories."
                elif node_name == "verify":
                    confidence = state_update.get("confidence", 0.0)
                    msg = f"Verification Agent processed results (Confidence: {confidence:.1f}%)."
                elif node_name == "memory":
                    msg = "Memory Agent retrieved historical research context."
                elif node_name == "summarize":
                    msg = "Summarizer Agent compiled executive summary."
                elif node_name == "citation":
                    citations = state_update.get("citations", [])
                    msg = f"Citation Agent auto-generated citations (APA/IEEE/MLA) for {len(citations)} sources."
                elif node_name == "report":
                    msg = "Report Agent exported Markdown, PDF, and DOCX files."
                elif node_name == "save_memory":
                    msg = "Memory Agent persisted research summary for future sessions."
                else:
                    msg = f"Completed agent step: {node_name}."

                # Fields to always strip from intermediate payloads to keep size down
                _strip_fields = {"report_markdown", "summary", "errors"}
                # For non-report nodes, also strip heavy list fields
                if node_name not in ("report",):
                    _strip_fields |= {"web_results", "papers", "github_repos", "verified_results", "citations"}

                data = {
                    "event": "node_complete",
                    "node": node_name,
                    "message": msg,
                    "update": {k: v for k, v in state_update.items() if k not in _strip_fields}
                }

                # Attach full details on report completion, pulling from accumulated state
                if node_name == "report":
                    data["update"]["report_markdown"] = accumulated_state.get("report_markdown", "")
                    data["update"]["summary"] = accumulated_state.get("summary", "")
                    data["update"]["report_path"] = accumulated_state.get("report_path", "")
                    data["update"]["report_pdf_path"] = accumulated_state.get("report_pdf_path", "")
                    data["update"]["report_docx_path"] = accumulated_state.get("report_docx_path", "")
                    # Pull gathered sources from accumulated state (set by earlier nodes)
                    data["update"]["web_results"] = accumulated_state.get("web_results", [])
                    data["update"]["papers"] = accumulated_state.get("papers", [])
                    data["update"]["github_repos"] = accumulated_state.get("github_repos", [])
                    data["update"]["citations"] = accumulated_state.get("citations", [])
                    data["update"]["confidence"] = accumulated_state.get("confidence", None)
                
                yield f"data: {json.dumps(data)}\n\n"
                await asyncio.sleep(0.1)

        yield f"data: {json.dumps({'event': 'complete', 'message': 'Research report compiled successfully.'})}\n\n"
    except Exception as e:
        yield f"data: {json.dumps({'event': 'error', 'message': f'Research execution failed: {str(e)}'})}\n\n"

@router.get("/research/stream")
def stream_research(query: str = Query(..., min_length=1)):
    """SSE endpoint to stream execution progress in real-time."""
    return StreamingResponse(
        event_generator(query),
        media_type="text/event-stream"
    )

@router.get("/reports/download")
def download_report(path: str = Query(..., min_length=1)):
    """Secure endpoint to download compiled DOCX or PDF reports from the reports directory."""
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="File not found")
        
    reports_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reports")
    abs_file_path = os.path.abspath(path)
    abs_reports_dir = os.path.abspath(reports_dir)
    
    # Simple path traversal security check
    if not abs_file_path.startswith(abs_reports_dir):
        raise HTTPException(status_code=403, detail="Access denied")
        
    filename = os.path.basename(abs_file_path)
    return FileResponse(abs_file_path, filename=filename)

@router.get("/research/history")
def get_research_history():
    """Retrieve all past research queries and summaries from memory."""
    from agents.memory import load_memory
    try:
        history = load_memory()
        return {"history": history}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
