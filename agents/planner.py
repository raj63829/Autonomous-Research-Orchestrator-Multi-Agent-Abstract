"""
Planner Agent

Takes the raw user query and decomposes it into a short, ordered list of
concrete research tasks that the Search Agent can act on one by one.
"""

import json
import re

from agents.llm import ask_llm
from graph.state import ResearchState, Task

SYSTEM_PROMPT = """You are the Planner Agent in a research orchestrator.
Given a research query, break it into 3-6 concrete, independently
searchable tasks. Each task should be a short phrase suitable as a search
engine query - not a full sentence.

Respond with ONLY a JSON array of strings, nothing else. Example:
["latest AI coding assistants 2026", "benchmark comparisons of AI coding tools", "open source AI coding assistant repos"]
"""


def _parse_tasks(raw: str) -> list[str]:
    # Be defensive: strip markdown fences if the model adds them anyway.
    cleaned = re.sub(r"^```(json)?|```$", "", raw.strip(), flags=re.MULTILINE).strip()
    try:
        items = json.loads(cleaned)
        if isinstance(items, list):
            return [str(item) for item in items]
    except json.JSONDecodeError:
        pass
    # Fallback: one task per non-empty line.
    return [line.strip("-* \t") for line in cleaned.splitlines() if line.strip()]


def plan(state: ResearchState) -> dict:
    query = state["query"]
    try:
        raw = ask_llm(SYSTEM_PROMPT, f"Research query: {query}")
        task_strings = _parse_tasks(raw)
    except Exception as exc:
        # Graceful degradation: if LLM is unavailable, create one task from the raw query
        print(f"Planner LLM call failed ({exc}). Falling back to single-task plan.")
        task_strings = [query]

    tasks: list[Task] = [
        {"id": i + 1, "description": desc} for i, desc in enumerate(task_strings)
    ]

    return {"tasks": tasks}
