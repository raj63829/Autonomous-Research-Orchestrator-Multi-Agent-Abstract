import os
import sys

# Add current dir to python path
sys.path.insert(0, os.path.abspath("."))

from dotenv import load_dotenv
load_dotenv(override=True)

from graph.workflow import run_research

query = "research latest coding assessment 2024"
print(f"Running research for: '{query}'...")
try:
    state = run_research(query)
    print("\nResearch Completed successfully!")
    print(f"Tasks planned: {len(state.get('tasks', []))}")
    print(f"Web results found: {len(state.get('web_results', []))}")
    print(f"Academic papers found: {len(state.get('papers', []))}")
    print(f"GitHub repos found: {len(state.get('github_repos', []))}")
    print(f"Confidence score: {state.get('confidence')}%")
    print(f"Report path: {state.get('report_path')}")
    print(f"Errors encountered: {state.get('errors', [])}")
except Exception as e:
    print(f"\nResearch failed: {e}")
    sys.exit(1)
