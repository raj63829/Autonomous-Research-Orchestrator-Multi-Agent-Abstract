"""
Shared state object passed between every agent node in the LangGraph workflow.

Each agent reads what it needs from this dict-like state and writes its own
output back into it. LangGraph merges partial updates returned by each node
into the running state automatically.
"""

from typing import TypedDict, List, Optional, Annotated
import operator


class Task(TypedDict):
    id: int
    description: str


class SearchResult(TypedDict):
    title: str
    url: str
    snippet: str
    source: str  # "web" | "academic" (extend later with "github", "news", etc.)


class ResearchState(TypedDict, total=False):
    # Input
    query: str

    # Planner output
    tasks: List[Task]

    # Search Agent output
    web_results: List[SearchResult]

    # Reserved for future agents (Academic, GitHub) - present in schema now
    # so the graph doesn't break when those nodes are added later.
    papers: List[SearchResult]
    github_repos: List[SearchResult]

    # Verification Agent output (added when that node is wired in)
    verified_results: List[SearchResult]
    confidence: float

    # Summarizer output
    summary: str

    # Citation Agent output
    citations: List[dict]

    # Report Agent output
    report_markdown: str
    report_path: str
    report_pdf_path: str
    report_docx_path: str

    # Bookkeeping
    errors: Annotated[List[str], operator.add]
    retry_count: int

