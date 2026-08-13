import os
import sys
import time
import requests
from dotenv import load_dotenv
from langsmith import Client

sys.path.append(r"e:\AiSeason\AI-Season-Course-Material-main\VisiDoc")

load_dotenv()

def main():
    client = Client()
    
    # 1. List all projects
    print("--- 1. LISTING ALL PROJECTS IN LANGSMITH ---")
    try:
        projects = list(client.list_projects())
        for p in projects:
            print(f"- Project Name: {p.name} | ID: {p.id}")
    except Exception as e:
        print(f"Error listing projects: {e}")
        
    # 2. Get fresh traces before the new request
    print("\n--- 2. FRESHEST RUNS BEFORE NEW REQUEST ---")
    try:
        runs = list(client.list_runs(project_name="visidoc", limit=5))
        for r in runs:
            status_str = f" | ERROR: {r.error}" if r.error else " | Status: OK"
            print(f"- Run: {r.name} ({r.run_type}) | ID: {r.id} | Start: {r.start_time}{status_str}")
    except Exception as e:
        print(f"Error listing runs: {e}")

    # 3. Perform a single live /api/chat query using requests
    # Login first
    print("\n--- 3. SENDING NEW LIVE CHAT REQUEST ---")
    try:
        login_url = "http://localhost:8000/api/auth/login"
        payload = {"username": "test_upload@example.com", "password": "testpassword123"}
        r_login = requests.post(login_url, data=payload)
        r_login.raise_for_status()
        token = r_login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        chat_url = "http://localhost:8000/api/chat/"
        chat_payload = {
            "document_id": "82932ed5-4fbc-4bfe-9059-6a0926a34494",
            "query": "Is attention all you need in this paper?"
        }
        
        t_start = time.time()
        print(f"Sending query: '{chat_payload['query']}' at epoch {t_start:.3f}...")
        r_chat = requests.post(chat_url, json=chat_payload, headers=headers)
        r_chat.raise_for_status()
        t_duration = time.time() - t_start
        print(f"Response received (status {r_chat.status_code}) in {t_duration:.3f}s.")
        print(f"Answer: {r_chat.json().get('answer')[:120]}...")
    except Exception as e:
        print(f"Error performing chat request: {e}")
        return

    # Wait 3 seconds for LangSmith background thread in API to flush/upload the run
    print("\nWaiting 3 seconds for LangSmith tracing upload...")
    time.sleep(3)

    # 4. Get fresh traces after the new request
    print("\n--- 4. FRESHEST RUNS AFTER NEW REQUEST ---")
    try:
        runs = list(client.list_runs(project_name="visidoc", limit=5))
        for r in runs:
            status_str = f" | ERROR: {r.error}" if r.error else " | Status: OK"
            print(f"- Run: {r.name} ({r.run_type}) | ID: {r.id} | Start: {r.start_time}{status_str}")
    except Exception as e:
        print(f"Error listing runs: {e}")

if __name__ == "__main__":
    main()
