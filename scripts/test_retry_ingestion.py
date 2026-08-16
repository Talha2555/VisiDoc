import sys
import os
import time
import requests

sys.path.insert(0, os.path.abspath("."))
from backend.core.security import create_access_token

USER_ID = "9ded70ba-d90d-4bc9-947b-ea6db2702023"
DOC_ID = "89d05001-dcd4-4acc-b84f-83042d9df0d5"
BASE_URL = "http://localhost:8000"

def test_retry():
    token = create_access_token(data={"sub": USER_ID})
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    print(f"=== Triggering Retry for Failed Document: {DOC_ID} ===")
    res = requests.post(f"{BASE_URL}/api/upload/retry/{DOC_ID}", headers=headers)
    print(f"Retry endpoint status code: {res.status_code}")
    assert res.status_code == 200, f"Retry call failed: {res.text}"
    print(f"Response: {res.json()}")

    print("\n--- Polling Document Status ---")
    start_time = time.time()
    max_wait_seconds = 300 # 5 minutes max for full 4MB filing

    while time.time() - start_time < max_wait_seconds:
        status_res = requests.get(f"{BASE_URL}/api/upload/status/{DOC_ID}", headers=headers)
        data = status_res.json()
        status = data.get("status")
        steps = data.get("steps", [])
        
        latest_step = steps[-1] if steps else {}
        print(f"[{time.time() - start_time:.1f}s] Document Status: {status:<12} | Latest Step: {latest_step.get('step', 'N/A')} ({latest_step.get('status', 'N/A')})")

        if status == "ready":
            print("\n>>> SUCCESS: Document successfully processed and is now READY! <<<")
            break
        elif status == "failed":
            print(f"\n>>> FAILED: Processing failed. Details: {latest_step.get('details')} <<<")
            break
        
        time.sleep(5)

if __name__ == "__main__":
    test_retry()
