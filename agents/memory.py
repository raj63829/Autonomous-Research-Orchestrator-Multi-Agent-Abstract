"""
Memory Agent

Uses a local scikit-learn TF-IDF Vectorizer to compute cosine similarity
between the current research query and previous queries stored in a local JSON database,
retrieving historical context without requiring a cloud-hosted vector store.
"""

import os
import json
import logging
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from graph.state import ResearchState

logger = logging.getLogger(__name__)

MEMORY_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "vectorstore",
    "memory.json"
)

def load_memory() -> list[dict]:
    """Load research history from the local JSON file."""
    if not os.path.exists(MEMORY_FILE):
        os.makedirs(os.path.dirname(MEMORY_FILE), exist_ok=True)
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump([], f)
        return []
    
    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Failed to read memory file: {e}")
        return []

def save_memory(query: str, summary: str):
    """Save a new query and summary to the memory database."""
    history = load_memory()
    # Check if query already exists to avoid exact duplicates
    if not any(item["query"].lower().strip() == query.lower().strip() for item in history):
        history.append({
            "query": query,
            "summary": summary
        })
        try:
            with open(MEMORY_FILE, "w", encoding="utf-8") as f:
                json.dump(history, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to save to memory file: {e}")

def retrieve_memory(state: ResearchState) -> dict:
    """Find the most similar past research summary and add it to the state as context."""
    query = state.get("query", "")
    history = load_memory()
    
    if not history:
        return {"errors": ["Memory Agent: No historical runs found."]}
        
    try:
        queries = [item["query"] for item in history]
        # Fit TF-IDF on past queries + the new query
        vectorizer = TfidfVectorizer().fit(queries + [query])
        
        past_vectors = vectorizer.transform(queries)
        current_vector = vectorizer.transform([query])
        
        # Calculate cosine similarities
        similarities = cosine_similarity(current_vector, past_vectors).flatten()
        
        # Get index of the best match
        best_idx = similarities.argsort()[-1]
        best_score = similarities[best_idx]
        
        # If similarity score is high enough (e.g. > 0.25), use it
        if best_score > 0.25:
            match = history[best_idx]
            logger.info(f"Memory Agent matched past query '{match['query']}' with score {best_score:.2f}")
            context_msg = (
                f"Memory Agent: Found similar past research on '{match['query']}' (Similarity: {best_score:.2f}).\n"
                f"Historical Context:\n{match['summary']}"
            )
            # Append historical context to errors/run notes for the report
            return {
                "errors": [context_msg]
            }
    except Exception as e:
        logger.error(f"Memory retrieval failed: {e}", exc_info=True)
        
    return {}
