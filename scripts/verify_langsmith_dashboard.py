import os
import sys

# Add backend directory to sys.path
sys.path.append(r"e:\AiSeason\AI-Season-Course-Material-main\VisiDoc")

from dotenv import load_dotenv
from langsmith import Client

# Load environment variables
load_dotenv()

def main():
    api_key = os.getenv("LANGCHAIN_API_KEY")
    project_name = os.getenv("LANGCHAIN_PROJECT", "visidoc")
    print(f"Connecting to LangSmith project '{project_name}' using API key ending in ...{api_key[-6:]}...")
    
    client = Client()
    runs = list(client.list_runs(project_name=project_name, limit=10))
    
    print(f"\nRetrieved {len(runs)} recent runs:")
    errors_found = 0
    for r in runs:
        status_str = f" | ERROR: {r.error}" if r.error else " | Status: OK"
        print(f"- Run: {r.name} ({r.run_type}) | ID: {r.id} | Start: {r.start_time}{status_str}")
        if r.error:
            errors_found += 1
            
    print(f"\nVerification: Found {errors_found} runs with errors out of the {len(runs)} most recent runs.")

if __name__ == "__main__":
    main()
