# Autonomous Research Orchestrator (Multi-Agent)

MVP of a multi-agent research pipeline: a user query is planned into
sub-tasks, researched via web search, synthesized into a structured
summary, and written out as a Markdown report — orchestrated with
LangGraph, served over FastAPI.

## Current pipeline (MVP)

```
Planner Agent -> Search Agent -> Summarizer Agent -> Report Agent
```

- **Planner Agent** (`agents/planner.py`) — breaks the query into 3-6 searchable tasks.
- **Search Agent** (`agents/search.py`) — runs each task through Tavily (`tools/tavily.py`).
- **Summarizer Agent** (`agents/summarize.py`) — synthesizes results into TLDR / Key Findings / Pros / Cons / Future Trends.
- **Report Agent** (`agents/report.py`) — assembles everything into a Markdown report and saves it to `reports/`.

All four are wired together as a `StateGraph` in `graph/workflow.py`, sharing
a single `ResearchState` (`graph/state.py`). That state schema already
reserves fields for the not-yet-built Academic, GitHub, Verification, and
Citation agents from the full design, so they can be added as new nodes
without touching the existing ones.

## Setup

```bash
cd research-orchestrator
python3 -m venv venv
source venv/bin/activate        # venv\Scripts\activate on Windows
pip install -r requirements.txt

cp .env.example .env
# then edit .env and fill in:
#   ANTHROPIC_API_KEY  - https://console.anthropic.com
#   TAVILY_API_KEY     - https://tavily.com (free tier available)
```

## Run the API

```bash
uvicorn app.main:app --reload --port 8000
```

Then either open the interactive docs at `http://localhost:8000/docs`, or:

```bash
curl -X POST http://localhost:8000/api/research \
  -H "Content-Type: application/json" \
  -d '{"query": "Research latest AI coding assistants"}'
```

Response includes the planned tasks, the synthesized summary, the full
report in Markdown, and the path where the report was saved under
`reports/`.

## Verified working

The full graph (Planner → Search → Summarize → Report) has been run
end-to-end with mocked LLM/search calls to confirm state passes cleanly
through every node and the report file is written correctly. With real
`ANTHROPIC_API_KEY` and `TAVILY_API_KEY` values in `.env`, the same flow
runs against live data — no code changes needed.

## Next steps (from the full design)

1. **Academic Agent** — arXiv / Semantic Scholar search, add as a graph node parallel to Search.
2. **GitHub Agent** — repo/README/stars lookup via GitHub API.
3. **Verification Agent** — cross-check sources, attach a confidence score, gate low-confidence runs back to Search.
4. **Memory Agent** — persist past runs/embeddings in ChromaDB for retrieval across sessions.
5. **Citation Agent** — generate APA/IEEE/MLA citations for the Sources section.
6. **DOCX/PDF export** — reuse `report_markdown` as input; the docx/pdf conversion doesn't touch the graph.
7. **Next.js dashboard** — call `/api/research`, show live agent status by polling or switching to a streaming endpoint.

## Folder structure

```
research-orchestrator/
├── app/
│   ├── main.py        # FastAPI app + CORS + .env loading
│   └── api.py          # POST /api/research
├── agents/
│   ├── llm.py           # shared Anthropic client
│   ├── planner.py
│   ├── search.py
│   ├── summarize.py
│   └── report.py
├── graph/
│   ├── state.py          # shared ResearchState schema
│   └── workflow.py        # LangGraph wiring
├── tools/
│   └── tavily.py           # search provider wrapper
├── reports/                 # generated .md reports land here
├── requirements.txt
└── .env.example
```
