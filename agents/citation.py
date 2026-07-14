"""
Citation Agent

Generates APA, IEEE, and MLA citations automatically for each of the verified results
in the shared state using the LLM.
"""

import json
import re
from agents.llm import ask_llm
from graph.state import ResearchState

SYSTEM_PROMPT = """You are the Citation Agent in a research orchestrator.
Given a list of research sources (containing title, url, and any metadata like authors, year, and DOI),
generate professional citations in APA (7th edition), IEEE, and MLA (9th edition) formats for each source.

If author, year, or publisher is missing, use standard placeholder practices (e.g., "n.d." for no date, URL domains for publishers).

You MUST respond with ONLY a raw JSON array of objects with this exact structure:
[
  {
    "title": "<source title>",
    "url": "<source url>",
    "apa": "<APA citation string>",
    "ieee": "<IEEE citation string>",
    "mla": "<MLA citation string>"
  }
]
"""

def _parse_citations(raw: str) -> list[dict]:
    cleaned = re.sub(r"^```(json)?|```$", "", raw.strip(), flags=re.MULTILINE).strip()
    try:
        data = json.loads(cleaned)
        if isinstance(data, list):
            return data
    except json.JSONDecodeError:
        pass
    return []

def generate_citations(state: ResearchState) -> dict:
    verified_results = state.get("verified_results", [])
    if not verified_results:
        # Fall back to using raw web results if verified results are empty
        verified_results = state.get("web_results", []) or []
        
    if not verified_results:
        return {"citations": []}
        
    # Format list for LLM input
    sources_input = []
    for r in verified_results:
        sources_input.append({
            "title": r.get("title", "Untitled"),
            "url": r.get("url", ""),
            "authors": r.get("authors", []),
            "year": r.get("year"),
            "doi": r.get("doi", "")
        })
        
    prompt = f"Sources:\n{json.dumps(sources_input, indent=2)}"
    try:
        raw = ask_llm(SYSTEM_PROMPT, prompt, max_tokens=2500)
        citations = _parse_citations(raw)
    except Exception as exc:
        print(f"Citation LLM call failed ({exc}). Returning empty citations.")
        citations = []
    return {"citations": citations}
