"""
Search Agent

Runs every task produced by the Planner through the Tavily search tool and
collects the results into state["web_results"]. If a search fails (bad
key, network issue, etc.) the error is recorded in state["errors"] instead
of crashing the whole graph.
"""

from graph.state import ResearchState
from tools.tavily import tavily_search


def search(state: ResearchState) -> dict:
    tasks = state.get("tasks", [])
    all_results = []
    errors = []

    for task in tasks:
        query = task["description"]
        try:
            results = tavily_search(query, max_results=5)
            all_results.extend(results)
        except Exception as exc:  # noqa: BLE001 - surface all failures, keep graph alive
            errors.append(f"Search failed for '{query}': {exc}")

    return {"web_results": all_results, "errors": errors}
