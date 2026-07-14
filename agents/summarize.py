"""
Summarizer Agent

Takes all gathered sources — web results, academic papers, and GitHub repos —
and synthesizes them into a structured executive summary.
"""

from agents.llm import ask_llm
from graph.state import ResearchState

SYSTEM_PROMPT = """You are the Summarizer Agent in a research orchestrator.
You will be given a research query and a combined list of search results from
multiple sources (web, academic papers, and GitHub repositories).
Synthesize them into a structured Markdown summary with these exact sections:

## TLDR
## Key Findings
## Pros
## Cons
## Future Trends

Only use information that is actually supported by the provided results.
If the results don't cover a section, write "Not enough information found."
under that heading instead of inventing content. Do not fabricate sources.
"""


def _format_sources(
    web_results: list[dict],
    papers: list[dict],
    repos: list[dict],
) -> str:
    lines = []
    for r in web_results:
        lines.append(f"[Web] {r.get('title', '')} ({r.get('url', '')}): {r.get('snippet', '')}")
    for p in papers:
        authors = ", ".join(p.get("authors", [])) or "Unknown"
        lines.append(f"[Academic] {p.get('title', '')} (Authors: {authors}, {p.get('year', 'n.d.')}): {p.get('snippet', '')}")
    for repo in repos:
        lines.append(f"[GitHub] {repo.get('title', '')} ({repo.get('url', '')}): {repo.get('snippet', '')}")
    return "\n".join(lines) if lines else "No results were found."


def summarize(state: ResearchState) -> dict:
    query = state["query"]
    # Prefer verified results for web; fall back to raw web_results
    web_results = state.get("verified_results") or state.get("web_results", []) or []
    papers = state.get("papers", []) or []
    repos = state.get("github_repos", []) or []

    sources_text = _format_sources(web_results, papers, repos)

    prompt = (
        f"Research query: {query}\n\n"
        f"Gathered sources:\n{sources_text}"
    )

    try:
        summary = ask_llm(SYSTEM_PROMPT, prompt, max_tokens=2500)
    except Exception as exc:
        print(f"Summarizer LLM call failed ({exc}). Using fallback summary.")
        summary = "Summary generation failed due to an LLM provider error. Raw results are available in the report sections below."
    return {"summary": summary}
