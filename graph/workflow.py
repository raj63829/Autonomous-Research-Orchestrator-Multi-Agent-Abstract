"""
LangGraph workflow orchestrating:
Planner -> Parallel [Search, Academic, GitHub] -> Verify -> (low confidence retry loop) -> Memory -> Summarize -> Citation -> Report -> END.
"""

from langgraph.graph import StateGraph, END

# Import agent nodes
from agents.planner import plan
from agents.search import search
from agents.academic import search_academic
from agents.github import search_github_repos
from agents.verify import verify_results
from agents.memory import retrieve_memory, save_memory
from agents.summarize import summarize
from agents.citation import generate_citations
from agents.report import write_report

from graph.state import ResearchState

def handle_retry(state: ResearchState) -> dict:
    """Increment retry count and record retry log before looping back to searches."""
    retries = state.get("retry_count", 0) + 1
    msg = f"System: Confidence score ({state.get('confidence', 0):.1f}%) below 60.0%. Triggering retry #{retries}."
    return {
        "retry_count": retries,
        "errors": [msg]
    }

def verify_decision(state: ResearchState) -> str:
    """Route to retry node if confidence is low and retries are under limit; else proceed to memory."""
    confidence = state.get("confidence", 100.0)
    retry_count = state.get("retry_count", 0)
    if confidence < 60.0 and retry_count < 2:
        return "retry"
    return "continue"

def post_report_save_memory(state: ResearchState) -> dict:
    """Final step to persist the successful research summary into semantic memory."""
    query = state.get("query", "")
    summary = state.get("summary", "")
    if query and summary:
        try:
            save_memory(query, summary)
        except Exception as e:
            # Non-blocking log
            print(f"Memory Agent save failed: {e}")
    return {}

def build_graph():
    graph = StateGraph(ResearchState)

    # 1. Add all nodes
    graph.add_node("planner", plan)
    graph.add_node("search", search)
    graph.add_node("academic", search_academic)
    graph.add_node("github", search_github_repos)
    graph.add_node("verify", verify_results)
    graph.add_node("retry_node", handle_retry)
    graph.add_node("memory", retrieve_memory)
    graph.add_node("summarize", summarize)
    graph.add_node("citation", generate_citations)
    graph.add_node("report", write_report)
    graph.add_node("save_memory", post_report_save_memory)

    # 2. Wire entry point and first step
    graph.set_entry_point("planner")

    # 3. Fan-out: Parallel execution of Search, Academic, and GitHub agents
    graph.add_edge("planner", "search")
    graph.add_edge("planner", "academic")
    graph.add_edge("planner", "github")

    # 4. Fan-in: Wait for parallel branches to complete before running verification
    graph.add_edge("search", "verify")
    graph.add_edge("academic", "verify")
    graph.add_edge("github", "verify")

    # 5. Conditional loop-back for low confidence
    graph.add_conditional_edges(
        "verify",
        verify_decision,
        {
            "retry": "retry_node",
            "continue": "memory"
        }
    )

    # Retry node branches back out to search agents in parallel
    graph.add_edge("retry_node", "search")
    graph.add_edge("retry_node", "academic")
    graph.add_edge("retry_node", "github")

    # 6. Linear flow for synthesis and reporting
    graph.add_edge("memory", "summarize")
    graph.add_edge("summarize", "citation")
    graph.add_edge("citation", "report")
    graph.add_edge("report", "save_memory")
    graph.add_edge("save_memory", END)

    return graph.compile()

def run_research(query: str) -> ResearchState:
    app = build_graph()
    initial_state: ResearchState = {
        "query": query,
        "errors": [],
        "retry_count": 0,
        "web_results": [],
        "papers": [],
        "github_repos": []
    }
    final_state = app.invoke(initial_state)
    return final_state
