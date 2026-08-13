import requests
import json
import time

BASE_URL = "http://localhost:8000/api"
EMAIL = "test_upload@example.com"
PASSWORD = "testpassword123"
DOC_ID = "82932ed5-4fbc-4bfe-9059-6a0926a34494"

def run_query(headers, query, request_num):
    print(f"\n--- Request {request_num} ---")
    print(f"Query: {query}")
    t0 = time.time()
    resp = requests.post(f"{BASE_URL}/chat/", headers=headers, json={
        "document_id": DOC_ID,
        "query": query
    })
    t_diff = time.time() - t0
    print(f"Response status: {resp.status_code}")
    print(f"Time taken: {t_diff:.3f}s")
    if resp.status_code == 200:
        print(json.dumps(resp.json(), indent=2))
    else:
        print(resp.text)

def main():
    print("Logging in...")
    resp = requests.post(f"{BASE_URL}/auth/login", data={"username": EMAIL, "password": PASSWORD})
    if resp.status_code != 200:
        print(f"Login failed: {resp.status_code} {resp.text}")
        return
    token = resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    # 1. First request (expected: L1 & L2 cache miss -> full retrieval/generation)
    run_query(headers, "What is the core idea of the attention mechanism in this paper?", 1)
    
    # Wait a moment for any async database writes to settle
    time.sleep(2)
    
    # 2. Second request (expected: L1 exact cache hit)
    run_query(headers, "What is the core idea of the attention mechanism in this paper?", 2)
    
    # Wait a moment
    time.sleep(2)
    
    # 3. Third request (expected: L1 miss, L2 semantic cache hit)
    run_query(headers, "What's the fundamental concept behind attention in this paper?", 3)

if __name__ == "__main__":
    main()
