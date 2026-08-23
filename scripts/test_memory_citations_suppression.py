import subprocess
import requests
import json
import uuid

BASE_URL = "http://localhost:8000"

def get_token_from_container(user_id):
    py_code = f"from backend.core.security import create_access_token; print(create_access_token({{'sub': '{user_id}'}}))"
    res = subprocess.run(["docker", "exec", "visidoc-api-1", "python", "-c", py_code], capture_output=True, text=True)
    for line in res.stdout.strip().splitlines():
        if line.startswith("eyJ"):
            return line.strip()
    return res.stdout.strip().splitlines()[-1]

def test_memory_vs_document_citations():
    print("=================================================================")
    print("=== TEST: CONVERSATIONAL MEMORY CITATION SUPPRESSION & GROUNDING ===")
    print("=================================================================\n")

    # Attention Is All You Need Document
    doc_id = "9d9a45d8-ef2e-4288-a070-9b9718ba66d2"
    
    # Discover owner
    py_attn = "import asyncio, uuid; from backend.db.session import AsyncSessionLocal; from backend.db.models import Document; f=lambda: [print(str(d.user_id)) for d in [asyncio.run(AsyncSessionLocal().get(Document, uuid.UUID('9d9a45d8-ef2e-4288-a070-9b9718ba66d2')))] if d]; f()"
    res_attn = subprocess.run(["docker", "exec", "visidoc-api-1", "python", "-c", py_attn], capture_output=True, text=True)
    lines = [l.strip() for l in res_attn.stdout.strip().splitlines() if len(l.strip()) == 36]
    user_id = lines[0] if lines else "34c863cb-f89e-4b16-8d9b-a204ad78a954"

    token = get_token_from_container(user_id)
    headers = {"Authorization": f"Bearer {token}"}

    print(f"[1] Target Document: Attention Is All You Need (ID: {doc_id})")
    print(f"    - User ID: {user_id}")

    # Turn 1: Introduce user state
    turn1_query = "Hello, my name is Dr. Alexander Vance, and I am an NLP researcher."
    print(f"\n[2] Turn 1 Query: '{turn1_query}'...")
    r1 = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={"document_id": doc_id, "query": turn1_query, "bypass_cache": True}
    )
    assert r1.status_code == 200, f"Turn 1 failed: {r1.status_code} {r1.text}"
    data1 = r1.json()
    print(f"    [+] Turn 1 AI Answer:\n        \"{data1['answer']}\"")
    print(f"    [+] Turn 1 Citations: {data1.get('citations')}")

    # Turn 2: Pure Conversational Memory Question
    turn2_query = "What is my name?"
    print(f"\n[3] Turn 2 Query (Conversational Memory): '{turn2_query}'...")
    r2 = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={"document_id": doc_id, "query": turn2_query, "bypass_cache": True}
    )
    assert r2.status_code == 200, f"Turn 2 failed: {r2.status_code} {r2.text}"
    data2 = r2.json()
    ans2 = data2["answer"]
    cits2 = data2.get("citations", [])
    ctxs2 = data2.get("retrieved_contexts", [])
    print(f"    [+] Turn 2 AI Answer:\n        \"{ans2}\"")
    print(f"    [+] Turn 2 Citations: {cits2}")
    print(f"    [+] Turn 2 Retrieved Contexts Count: {len(ctxs2)}")

    assert "Alexander" in ans2 or "Vance" in ans2, f"Expected answer to recall Alexander Vance, got: {ans2}"
    assert cits2 == [], f"CRITICAL: Expected citations == [] for memory question, got: {cits2}"
    assert ctxs2 == [], f"CRITICAL: Expected retrieved_contexts == [] for memory question, got: {ctxs2}"
    print("    [PASS] Turn 2: User identity recalled correctly AND citations/contexts are strictly EMPTY!")

    # Turn 3: Grounded Document Question (Regression Check)
    turn3_query = "Explain the scaled dot-product attention equation and formula."
    print(f"\n[4] Turn 3 Query (Document Grounding): '{turn3_query}'...")
    r3 = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={"document_id": doc_id, "query": turn3_query, "bypass_cache": True}
    )
    assert r3.status_code == 200, f"Turn 3 failed: {r3.status_code} {r3.text}"
    data3 = r3.json()
    ans3 = data3["answer"]
    cits3 = data3.get("citations", [])
    ctxs3 = data3.get("retrieved_contexts", [])
    print(f"    [+] Turn 3 AI Answer:\n        \"{ans3[:200]}...\"")
    print(f"    [+] Turn 3 Citations: {cits3}")
    print(f"    [+] Turn 3 Retrieved Contexts Count: {len(ctxs3)}")

    assert len(cits3) > 0, f"Expected non-empty citations for grounded document question, got: {cits3}"
    assert any("3" in c or "4" in c for c in cits3), f"Expected citation on page 3 or 4 for attention formula, got: {cits3}"
    assert len(ctxs3) > 0, f"Expected non-empty retrieved_contexts for grounded document question"
    print("    [PASS] Turn 3: Document question correctly answered with verifiable citations attached!")

    # Turn 4: Check Chat History API endpoint
    print(f"\n[5] Checking Chat History API endpoint GET /api/chat/history/{doc_id}...")
    rh = requests.get(f"{BASE_URL}/api/chat/history/{doc_id}", headers=headers)
    assert rh.status_code == 200
    hist = rh.json()
    print(f"    [+] Retrieved {len(hist)} history messages.")
    
    # Find the AI message answering "What is my name?"
    name_ai_msg = None
    for i, m in enumerate(hist):
        if m["role"] == "user" and "what is my name" in m["content"].lower():
            if i + 1 < len(hist) and hist[i+1]["role"] == "ai":
                name_ai_msg = hist[i+1]
                break

    if name_ai_msg:
        print(f"    [+] AI response to 'What is my name?': \"{name_ai_msg['content']}\"")
        print(f"    [+] Citations in history: {name_ai_msg.get('citations')}")
        assert name_ai_msg.get("citations") == [], f"Expected history citations to be empty, got: {name_ai_msg.get('citations')}"
        print("    [PASS] Chat History API also returns empty citations for conversational memory turns!")

    print("\n=================================================================")
    print("=== ALL VERIFICATION CHECKS PASSED SUCCESSFULLY! ===")
    print("=================================================================")

if __name__ == "__main__":
    test_memory_vs_document_citations()
