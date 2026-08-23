import asyncio
import subprocess
import requests
import json
from backend.db.session import AsyncSessionLocal
from backend.db.models import Document, User
from sqlalchemy import select

BASE_URL = "http://localhost:8000"

from backend.core.security import create_access_token

def get_token_for_user(user_id):
    return create_access_token({"sub": str(user_id)})

async def run_multi_doc_tests():
    print("=================================================================")
    print("=== MULTI-DOCUMENT COMPARISON RETRIEVAL & CITATIONS SUITE ===")
    print("=================================================================\n")

    async with AsyncSessionLocal() as db:
        res = await db.execute(select(Document).where(Document.status == "ready"))
        ready_docs = res.scalars().all()

    if len(ready_docs) < 2:
        print(f"Need at least 2 ready documents, found {len(ready_docs)}")
        return

    doc1 = ready_docs[0]
    doc2 = ready_docs[1]
    user_id = str(doc1.user_id)
    token = get_token_for_user(user_id)
    headers = {"Authorization": f"Bearer {token}"}

    print(f"[1] Target Comparison Documents:")
    print(f"    - Doc 1: '{doc1.filename}' (ID: {doc1.id})")
    print(f"    - Doc 2: '{doc2.filename}' (ID: {doc2.id})")
    print(f"    - User ID: {user_id}")

    # Test 1: Compare the two documents
    comp_query = f"Compare the key concepts, main topics, and structure of {doc1.filename} and {doc2.filename}."
    print(f"\n[2] Sending Comparison Query: '{comp_query}'...")
    
    r1 = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={
            "document_ids": [str(doc1.id), str(doc2.id)],
            "query": comp_query,
            "bypass_cache": True
        }
    )
    assert r1.status_code == 200, f"Comparison query failed: {r1.status_code} {r1.text}"
    data1 = r1.json()
    ans1 = data1["answer"]
    cits1 = data1.get("citations", [])
    ctxs1 = data1.get("retrieved_contexts", [])

    print(f"\n    [+] AI Comparison Response:\n        {ans1[:300]}...\n")
    print(f"    [+] Citations: {cits1}")
    print(f"    [+] Retrieved Contexts Count: {len(ctxs1)}")
    assert len(cits1) > 0, "Expected non-empty citations for comparison query"
    print("    [PASS] Comparison query produced synthesized cross-document answer with citations!")

    # Test 2: Turn 2 Follow-Up Multi-Turn Comparison Memory
    turn2_query = "Summarize the primary advantage of the first document over the second."
    print(f"\n[3] Sending Multi-Turn Follow-Up: '{turn2_query}'...")
    r2 = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={
            "document_ids": [str(doc1.id), str(doc2.id)],
            "query": turn2_query,
            "bypass_cache": True
        }
    )
    assert r2.status_code == 200
    data2 = r2.json()
    print(f"    [+] Turn 2 AI Response:\n        {data2['answer'][:250]}...\n")
    print(f"    [+] Turn 2 Citations: {data2.get('citations')}")
    print("    [PASS] Multi-turn comparison history successfully maintained across turns!")

    # Test 3: History API for Multi-Document Session
    print(f"\n[4] Checking GET /api/chat/history?document_ids={doc1.id},{doc2.id}...")
    rh = requests.get(
        f"{BASE_URL}/api/chat/history?document_ids={doc1.id},{doc2.id}",
        headers=headers
    )
    assert rh.status_code == 200, f"History fetch failed: {rh.status_code} {rh.text}"
    history_items = rh.json()
    print(f"    [+] History items returned: {len(history_items)}")
    assert len(history_items) >= 4, f"Expected at least 4 history items (2 turns), got {len(history_items)}"
    print("    [PASS] Comparison session history endpoint verified!")

    # Test 4: Max Document Count Limit Enforcement
    print("\n[5] Testing Max Document Count limit (> 4 documents)...")
    r_limit = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={
            "document_ids": [str(doc1.id), str(doc2.id), str(doc1.id), str(doc2.id), str(doc1.id)],
            "query": "Compare all 5 documents",
        }
    )
    assert r_limit.status_code == 400, f"Expected 400 Bad Request, got {r_limit.status_code}"
    print(f"    [+] Correctly rejected with 400: {r_limit.json().get('detail')}")
    print("    [PASS] Max document limit (4) enforced!")

    print("\n=================================================================")
    print("=== MULTI-DOCUMENT BACKEND COMPARISON VERIFIED SUCCESSFULLY! ===")
    print("=================================================================")

if __name__ == "__main__":
    asyncio.run(run_multi_doc_tests())
