"""
Academic Search Tool

Queries arXiv API (XML-based) and Semantic Scholar Search API (JSON-based)
to find relevant research papers, preprints, DOIs, publication years, and authors.
"""

import xml.etree.ElementTree as ET
import httpx
import logging

logger = logging.getLogger(__name__)

def search_arxiv(query: str, max_results: int = 3) -> list[dict]:
    """Search arXiv for papers and return a list of normalized paper dicts."""
    papers = []
    url = "http://export.arxiv.org/api/query"
    params = {
        "search_query": f"all:{query}",
        "max_results": max_results
    }
    try:
        response = httpx.get(url, params=params, timeout=10.0, follow_redirects=True)
        if response.status_code != 200:
            logger.warning(f"arXiv search returned status {response.status_code}")
            return []
        
        # Parse XML
        root = ET.fromstring(response.content)
        # XML namespaces in arXiv feed
        ns = {
            "atom": "http://www.w3.org/2005/Atom",
            "opensearch": "http://a9.com/-/spec/opensearch/1.1/",
            "arxiv": "http://arxiv.org/schemas/atom"
        }
        
        for entry in root.findall("atom:entry", ns):
            title_node = entry.find("atom:title", ns)
            id_node = entry.find("atom:id", ns)
            summary_node = entry.find("atom:summary", ns)
            published_node = entry.find("atom:published", ns)
            
            title = title_node.text.strip().replace("\n", " ") if title_node is not None else "Untitled"
            pdf_url = id_node.text.strip() if id_node is not None else ""
            summary = summary_node.text.strip().replace("\n", " ") if summary_node is not None else ""
            
            year = None
            if published_node is not None and published_node.text:
                # Format: 2021-03-01T15:23:45Z
                year = published_node.text.split("-")[0]
                
            authors = []
            for author in entry.findall("atom:author", ns):
                name_node = author.find("atom:name", ns)
                if name_node is not None and name_node.text:
                    authors.append(name_node.text.strip())
            
            doi_node = entry.find("arxiv:doi", ns)
            doi = doi_node.text.strip() if doi_node is not None and doi_node.text else ""
            
            # If pdf_url is like http://arxiv.org/abs/... modify it to http://arxiv.org/pdf/... to make it a direct PDF link
            if "abs" in pdf_url:
                pdf_url = pdf_url.replace("/abs/", "/pdf/") + ".pdf"
                
            papers.append({
                "title": title,
                "url": pdf_url,
                "snippet": summary[:400] + "..." if len(summary) > 400 else summary,
                "source": "academic",
                "authors": authors,
                "year": year,
                "doi": doi
            })
    except Exception as e:
        logger.error(f"Error searching arXiv for '{query}': {e}", exc_info=True)
        
    return papers

def search_semantic_scholar(query: str, limit: int = 3) -> list[dict]:
    """Search Semantic Scholar for papers and return a list of normalized paper dicts."""
    papers = []
    url = "https://api.semanticscholar.org/graph/v1/paper/search"
    params = {
        "query": query,
        "limit": limit,
        "fields": "title,url,authors,year,externalIds,abstract"
    }
    headers = {
        "User-Agent": "AutonomousResearchOrchestrator/1.0"
    }
    try:
        response = httpx.get(url, params=params, headers=headers, timeout=10.0)
        if response.status_code != 200:
            logger.warning(f"Semantic Scholar search returned status {response.status_code}")
            return []
            
        data = response.json()
        for item in data.get("data", []):
            title = item.get("title", "Untitled")
            paper_url = item.get("url") or ""
            abstract = item.get("abstract") or ""
            year = item.get("year")
            
            authors = [a.get("name") for a in item.get("authors", []) if a.get("name")]
            
            external_ids = item.get("externalIds", {})
            doi = external_ids.get("DOI") or ""
            
            papers.append({
                "title": title,
                "url": paper_url,
                "snippet": abstract[:400] + "..." if len(abstract) > 400 else abstract,
                "source": "academic",
                "authors": authors,
                "year": str(year) if year else None,
                "doi": doi
            })
    except Exception as e:
        logger.error(f"Error searching Semantic Scholar for '{query}': {e}", exc_info=True)
        
    return papers

def academic_search(query: str, limit: int = 4) -> list[dict]:
    """Combine searches from arXiv and Semantic Scholar, deduplicating by title similarity."""
    arxiv_papers = search_arxiv(query, max_results=limit)
    sem_scholar_papers = search_semantic_scholar(query, limit=limit)
    
    combined = []
    seen_titles = set()
    
    for paper in arxiv_papers + sem_scholar_papers:
        title_lower = paper["title"].lower().strip()
        # Simple normalization to avoid duplicates
        normalized_title = "".join(c for c in title_lower if c.isalnum())
        if normalized_title not in seen_titles:
            seen_titles.add(normalized_title)
            combined.append(paper)
            
    return combined[:limit]
