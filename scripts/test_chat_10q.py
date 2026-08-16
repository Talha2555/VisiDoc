import sys
import os
import time
import requests

sys.path.insert(0, os.path.abspath("."))
from backend.core.security import create_access_token

USER_ID = "9ded70ba-d90d-4bc9-947b-ea6db2702023"
DOC_ID = "89d05001-dcd4-4acc-b84f-83042d9df0d5"
BASE_URL = "http://localhost:8000"

def test():
    token = create_access_token(data={"sub": USER_ID})
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    query = "What was the total revenue reported by Apple Hospitality REIT for the quarterly period ended March 31, 2026?"
    print(f"=== Testing Query on 63-page 10-Q ({DOC_ID}): '{query}' ===")
    t0 = time.time()
    res = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={"document_id": DOC_ID, "query": query, "bypass_cache": True}
    )
    t1 = time.time()
    data = res.json()
    print(f"Latency: {t1 - t0:.2f}s")
    print(f"Answer:\n{data['answer']}\n")
    print(f"Citations: {data['citations']}")

if __name__ == "__main__":
    test()
