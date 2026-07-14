"""
GitHub Search Tool

Queries the GitHub REST API to find relevant repositories,
trending projects, and details like star count, licenses, languages, and descriptions.
"""

import os
import httpx
import logging

logger = logging.getLogger(__name__)

def search_github(query: str, limit: int = 5) -> list[dict]:
    """Search GitHub for repositories matching the query and return normalized results."""
    github_token = os.environ.get("GITHUB_TOKEN")
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "AutonomousResearchOrchestrator/1.0"
    }
    if github_token:
        headers["Authorization"] = f"token {github_token}"
        
    url = "https://api.github.com/search/repositories"
    params = {
        "q": query,
        "sort": "stars",
        "order": "desc",
        "per_page": limit
    }
    
    repos = []
    try:
        response = httpx.get(url, headers=headers, params=params, timeout=10.0)
        if response.status_code == 403:
            # Often secondary rate limit or API limit without a token. Return clean list.
            logger.warning("GitHub API rate limit exceeded or access forbidden (403).")
            return []
        if response.status_code != 200:
            logger.warning(f"GitHub search returned status {response.status_code}")
            return []
            
        data = response.json()
        for item in data.get("items", []):
            name = item.get("full_name", "")
            repo_url = item.get("html_url", "")
            description = item.get("description") or ""
            stars = item.get("stargazers_count", 0)
            primary_language = item.get("language") or "N/A"
            
            license_info = item.get("license") or {}
            license_name = license_info.get("name") or "None"
            
            snippet = f"Stars: {stars} | Lang: {primary_language} | License: {license_name} | Description: {description}"
            
            repos.append({
                "title": name,
                "url": repo_url,
                "snippet": snippet,
                "source": "github",
                "stars": stars,
                "language": primary_language,
                "license": license_name
            })
    except Exception as e:
        logger.error(f"Error searching GitHub for '{query}': {e}", exc_info=True)
        
    return repos
