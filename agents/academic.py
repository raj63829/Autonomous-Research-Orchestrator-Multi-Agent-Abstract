"""
Academic Agent

Runs each task produced by the Planner through the academic search tool
and collects paper details into state["papers"].
"""

from graph.state import ResearchState
from tools.arxiv import academic_search

def search_academic(state: ResearchState) -> dict:
    tasks = state.get("tasks", [])
    all_papers = []
    errors = []

    for task in tasks:
        query = task["description"]
        try:
            results = academic_search(query, limit=3)
            all_papers.extend(results)
        except Exception as exc:  # noqa: BLE001 - keep graph alive
            errors.append(f"Academic search failed for '{query}': {exc}")

    return {"papers": all_papers, "errors": errors}
