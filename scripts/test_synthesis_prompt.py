import sys
import os
import time
import requests

sys.path.insert(0, os.path.abspath("."))
from backend.core.security import create_access_token

USER_ID = "9ded70ba-d90d-4bc9-947b-ea6db2702023"
DOC_ID = "a1e6ef18-b730-45d0-b2ac-297650d2d97d"
BASE_URL = "http://localhost:8000"

def test_synthesis():
    token = create_access_token(data={"sub": USER_ID})
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    query = "Why does economic security now take precedence in this framework?"
    print(f"=== Testing synthesis for: '{query}' ===")
    t0 = time.time()
    res = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={"document_id": DOC_ID, "query": query, "bypass_cache": True}
    )
    t1 = time.time()
    data = res.json()
    print(f"Latency: {t1 - t0:.2f}s")
    print(f"\nAnswer:\n{data['answer']}\n")
    print(f"Citations: {data['citations']}")

if __name__ == "__main__":
    test_synthesis()
