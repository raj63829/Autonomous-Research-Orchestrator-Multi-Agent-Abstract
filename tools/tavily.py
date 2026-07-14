"""
Thin wrapper around the Tavily search API. Kept separate from the Search
Agent so the agent logic isn't coupled to one specific search provider -
swapping to SerpAPI/Bing later only means editing this file.
"""

import os
from tavily import TavilyClient

_client: TavilyClient | None = None


def get_client() -> TavilyClient:
    global _client
    if _client is None:
        api_key = os.environ.get("TAVILY_API_KEY")
        if not api_key:
            raise RuntimeError(
                "TAVILY_API_KEY is not set. Copy .env.example to .env "
                "and add your key."
            )
        _client = TavilyClient(api_key=api_key)
    return _client


def tavily_search(query: str, max_results: int = 5) -> list[dict]:
    """Run a single search and return normalized result dicts.
    
    Returns an empty list (instead of raising) if the API key is not configured,
    allowing the pipeline to continue with academic and GitHub results.
    """
    try:
        client = get_client()
    except RuntimeError:
        import logging
        logging.getLogger(__name__).warning(
            "TAVILY_API_KEY not set — skipping web search for this query."
        )
        return []
    response = client.search(query=query, max_results=max_results)

    results = []
    for item in response.get("results", []):
        results.append(
            {
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "snippet": item.get("content", ""),
                "source": "web",
            }
        )
    return results
