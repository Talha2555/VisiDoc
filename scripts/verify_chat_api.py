import sys
import os
import time
import requests

sys.path.insert(0, os.path.abspath("."))
from backend.core.security import create_access_token

USER_ID = "9ded70ba-d90d-4bc9-947b-ea6db2702023"
DOC_ID = "a1e6ef18-b730-45d0-b2ac-297650d2d97d"
BASE_URL = "http://localhost:8000"

def verify():
    # Generate token using our backend security module
    token = create_access_token(data={"sub": USER_ID})
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    # 1. Document Status check
    print(f"=== 1. Checking Status for Document {DOC_ID} ===")
    status_res = requests.get(f"{BASE_URL}/api/upload/status/{DOC_ID}", headers=headers)
    print(f"Status Code: {status_res.status_code}")
    assert status_res.status_code == 200, f"Status failed: {status_res.text}"
    status_data = status_res.json()
    print(f"Filename: {status_data['filename']}")
    print(f"Status: {status_data['status']}")
    print(f"Steps count: {len(status_data['steps'])}")

    # 2. Chat Query 1 (Retrieval + Gemini inference)
    query = "What are the key elements of the national security policy discussed in this document?"
    print(f"\n=== 2. Chat Query 1: '{query}' ===")
    t0 = time.time()
    chat_res1 = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={"document_id": DOC_ID, "query": query, "bypass_cache": False}
    )
    t1 = time.time()
    latency1 = t1 - t0
    print(f"Status Code: {chat_res1.status_code}")
    assert chat_res1.status_code == 200, f"Chat failed: {chat_res1.text}"
    data1 = chat_res1.json()
    print(f"Query 1 Latency: {latency1:.3f}s")
    print(f"Answer:\n{data1['answer']}\n")
    print(f"Citations: {data1['citations']}")
    print(f"Retrieved Contexts Count: {len(data1['retrieved_contexts'])}")

    # 3. Chat Query 2 (Repeated Query -> L1 Exact Cache Hit)
    print(f"\n=== 3. Chat Query 2 (Exact Cache Test on Repeat Query): '{query}' ===")
    t0 = time.time()
    chat_res2 = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={"document_id": DOC_ID, "query": query, "bypass_cache": False}
    )
    t2 = time.time()
    latency2 = t2 - t0
    print(f"Status Code: {chat_res2.status_code}")
    assert chat_res2.status_code == 200, f"Chat cache hit failed: {chat_res2.text}"
    data2 = chat_res2.json()
    print(f"Query 2 Latency (Cache Hit): {latency2:.3f}s")
    print(f"Speedup: {latency1/max(latency2, 0.001):.1f}x faster!")
    print(f"Answer matches exactly: {data1['answer'] == data2['answer']}")
    print(f"Citations match exactly: {data1['citations'] == data2['citations']}")
    assert latency2 < latency1, "Cache hit must be faster than original generation"

    # 4. Error Handling Verification (Invalid Document ID)
    print(f"\n=== 4. Verifying Error Handling (Invalid / Non-existent Document) ===")
    fake_doc_id = "00000000-0000-0000-0000-000000000000"
    err_res = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={"document_id": fake_doc_id, "query": query}
    )
    print(f"Status Code for invalid doc: {err_res.status_code}")
    print(f"Error detail: {err_res.json()}")
    assert err_res.status_code == 404, "Non-existent doc should return 404"

    # 5. Error Handling Verification (Expired / Invalid Auth)
    print(f"\n=== 5. Verifying Error Handling (Invalid Token) ===")
    bad_headers = {"Authorization": "Bearer invalid_token", "Content-Type": "application/json"}
    auth_err_res = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=bad_headers,
        json={"document_id": DOC_ID, "query": query}
    )
    print(f"Status Code for invalid auth: {auth_err_res.status_code}")
    print(f"Auth error detail: {auth_err_res.json()}")
    assert auth_err_res.status_code == 401, "Invalid auth should return 401"

    print("\n=======================================================")
    print(">>> ALL 5 END-TO-END CHAT & CACHE VERIFICATION TESTS PASSED <<<")
    print("=======================================================")

if __name__ == "__main__":
    verify()
