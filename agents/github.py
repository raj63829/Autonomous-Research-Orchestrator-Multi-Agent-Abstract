"""
GitHub Agent

Runs each task produced by the Planner through the GitHub search tool
and collects repo details into state["github_repos"].
"""

from graph.state import ResearchState
from tools.github import search_github

def search_github_repos(state: ResearchState) -> dict:
    tasks = state.get("tasks", [])
    all_repos = []
    errors = []

    for task in tasks:
        query = task["description"]
        try:
            results = search_github(query, limit=3)
            all_repos.extend(results)
        except Exception as exc:  # noqa: BLE001 - keep graph alive
            errors.append(f"GitHub search failed for '{query}': {exc}")

    return {"github_repos": all_repos, "errors": errors}
