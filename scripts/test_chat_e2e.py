import requests
import time

BASE_URL = "http://localhost:8000"

def test_chat_flow():
    # 1. Login to get token
    print("--- 1. Authenticating ---")
    login_res = requests.post(
        f"{BASE_URL}/api/auth/login",
        data={"username": "testuser@example.com", "password": "Password123!"}
    )
    assert login_res.status_code == 200, f"Login failed: {login_res.text}"
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print("Auth successful.")

    # 2. Get documents
    print("\n--- 2. Fetching Documents ---")
    docs_res = requests.get(f"{BASE_URL}/api/upload/documents", headers=headers)
    assert docs_res.status_code == 200, f"List docs failed: {docs_res.text}"
    docs = docs_res.json()
    print(f"Found {len(docs)} documents.")
    
    ready_docs = [d for d in docs if d["status"] == "ready"]
    assert len(ready_docs) > 0, "No ready documents found!"
    doc = ready_docs[0]
    doc_id = doc["id"]
    print(f"Testing on ready document: {doc['filename']} ({doc_id})")

    # 3. Test First Chat Query (Cache Miss -> LLM Generation)
    query = "How many attention heads were used in the base model architecture?"
    print(f"\n--- 3. Query 1 (Cache Miss): '{query}' ---")
    t0 = time.time()
    chat_res1 = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={"document_id": doc_id, "query": query}
    )
    t1 = time.time()
    assert chat_res1.status_code == 200, f"Chat failed: {chat_res1.text}"
    data1 = chat_res1.json()
    latency1 = t1 - t0
    print(f"Latency: {latency1:.3f}s")
    print(f"Answer: {data1['answer'][:150]}...")
    print(f"Citations: {data1['citations']}")
    print(f"Retrieved Contexts Count: {len(data1['retrieved_contexts'])}")

    # 4. Test Second Chat Query with exact same question (L1 Cache Hit)
    print(f"\n--- 4. Query 2 (L1 Exact Cache Hit): '{query}' ---")
    t0 = time.time()
    chat_res2 = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={"document_id": doc_id, "query": query}
    )
    t2 = time.time()
    assert chat_res2.status_code == 200, f"Chat cache hit failed: {chat_res2.text}"
    data2 = chat_res2.json()
    latency2 = t2 - t0
    print(f"Latency: {latency2:.3f}s (Speedup: {latency1/max(latency2, 0.001):.1f}x)")
    print(f"Answer match: {data1['answer'] == data2['answer']}")
    print(f"Citations match: {data1['citations'] == data2['citations']}")
    assert latency2 < latency1, "Cache hit should be significantly faster than cache miss"
    print("\n--- ALL BACKEND CHAT & CACHE TESTS PASSED ---")

if __name__ == "__main__":
    test_chat_flow()
