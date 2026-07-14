"""
Verification Agent

Cross-references all raw search results (web, papers, GitHub), identifies
conflicts, filters duplicates, and scores overall information confidence.
"""

import json
import re
from agents.llm import ask_llm
from graph.state import ResearchState, SearchResult

SYSTEM_PROMPT = """You are the Verification Agent in a multi-agent research orchestrator.
Your job is to review the raw search results (web, academic papers, and GitHub repositories) for a given query and:
1. Identify any contradictions, duplicates, or fake news.
2. Formulate a list of verified, high-quality reference snippets.
3. Determine a confidence score (from 0 to 100) based on:
   - Source credibility (academic journals and active code repositories are high credibility).
   - Consensus (whether multiple independent sources agree on the details).
   - Recency (checking if details are outdated).

You MUST respond with ONLY a raw JSON object with these exact keys:
{
  "confidence": <integer between 0 and 100>,
  "reasoning": "<explanation for the confidence score and any source contradictions found>",
  "verified_results": [
     {
        "title": "<title>",
        "url": "<url>",
        "snippet": "<verified consolidated summary of findings from this source>",
        "source": "<web|academic|github>"
     }
  ]
}
"""

def _parse_verification(raw: str) -> dict:
    cleaned = re.sub(r"^```(json)?|```$", "", raw.strip(), flags=re.MULTILINE).strip()
    try:
        data = json.loads(cleaned)
        if isinstance(data, dict) and "confidence" in data and "verified_results" in data:
            return data
    except json.JSONDecodeError:
        pass
    
    # Fallback structure if LLM parsing fails
    return {
        "confidence": 75,
        "reasoning": "Failed to parse verification agent's raw JSON response. Defaulting to 75% confidence.",
        "verified_results": []
    }

def verify_results(state: ResearchState) -> dict:
    query = state.get("query", "")
    web_results = state.get("web_results", []) or []
    papers = state.get("papers", []) or []
    github_repos = state.get("github_repos", []) or []
    
    # Format inputs for LLM review
    source_lines = []
    for item in web_results:
        source_lines.append(f"[Web] {item.get('title')} ({item.get('url')}): {item.get('snippet')}")
    for item in papers:
        source_lines.append(f"[Academic] {item.get('title')} ({item.get('url')}): {item.get('snippet')}")
    for item in github_repos:
        source_lines.append(f"[GitHub] {item.get('title')} ({item.get('url')}): {item.get('snippet')}")
        
    prompt = (
        f"Research Query: {query}\n\n"
        f"Collected Sources:\n" + "\n".join(source_lines)
    )
    
    try:
        raw = ask_llm(SYSTEM_PROMPT, prompt, max_tokens=2500)
        verification_data = _parse_verification(raw)
    except Exception as exc:
        print(f"Verification LLM call failed ({exc}). Using fallback verification data.")
        verification_data = {
            "confidence": 75,
            "reasoning": f"Verification agent LLM call failed: {exc}. Defaulting to 75% confidence.",
            "verified_results": []
        }
    
    return {
        "verified_results": verification_data.get("verified_results", []),
        "confidence": float(verification_data.get("confidence", 75)),
        # Store reasoning as a log entry in errors/notes (merged via reducer)
        "errors": [f"Verification Agent: {verification_data.get('reasoning')}"]
    }
