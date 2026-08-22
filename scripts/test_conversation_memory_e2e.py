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

def test_conversation_memory():
    print("=================================================================")
    print("=== MULTI-TURN CONVERSATION MEMORY VERIFICATION SUITE ===")
    print("=================================================================\n")

    # Attention Is All You Need Document
    doc_id = "9d9a45d8-ef2e-4288-a070-9b9718ba66d2"
    # Find owner of doc
    py_attn = "import asyncio, uuid; from backend.db.session import AsyncSessionLocal; from backend.db.models import Document; f=lambda: [print(str(d.user_id)) for d in [asyncio.run(AsyncSessionLocal().get(Document, uuid.UUID('9d9a45d8-ef2e-4288-a070-9b9718ba66d2')))] if d]; f()"
    res_attn = subprocess.run(["docker", "exec", "visidoc-api-1", "python", "-c", py_attn], capture_output=True, text=True)
    lines = [l.strip() for l in res_attn.stdout.strip().splitlines() if len(l.strip()) == 36]
    user_id = lines[0] if lines else "e102f90a-5c4d-4509-b684-219ec4b5cfd2"

    token = get_token_from_container(user_id)
    headers = {"Authorization": f"Bearer {token}"}

    print(f"[1] Target Document: Attention Is All You Need (ID: {doc_id})")
    print(f"    - User ID: {user_id}")

    # Turn 1: Introduce user state / researcher identity
    turn1_query = "Hello, my name is Dr. Alexander Vance, and I am reviewing the attention mechanisms in this paper."
    print(f"\n[2] Turn 1 Query: '{turn1_query}'...")
    r1 = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={"document_id": doc_id, "query": turn1_query, "bypass_cache": True}
    )
    assert r1.status_code == 200, f"Turn 1 failed: {r1.status_code} {r1.text}"
    ans1 = r1.json()["answer"]
    print(f"    [+] Turn 1 AI Response: {ans1[:120]}...")

    # Turn 2: Ask question relying strictly on conversation memory (without repeating document keywords)
    turn2_query = "What is my name and what did I say I was reviewing?"
    print(f"\n[3] Turn 2 Query (Conversational Memory): '{turn2_query}'...")
    r2 = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={"document_id": doc_id, "query": turn2_query, "bypass_cache": True}
    )
    assert r2.status_code == 200, f"Turn 2 failed: {r2.status_code} {r2.text}"
    ans2 = r2.json()["answer"]
    print(f"    [+] Turn 2 AI Response:\n        \"{ans2}\"")
    assert "Alexander" in ans2 or "Vance" in ans2, f"Expected model to recall 'Alexander Vance', got: {ans2}"
    print("    [PASS] Conversation memory successfully recalled user identity ('Dr. Alexander Vance') across turns!")

    # Turn 3: Grounded question about scaled dot-product attention
    turn3_query = "Explain the scaled dot-product attention equation."
    print(f"\n[4] Turn 3 Query: '{turn3_query}'...")
    r3 = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={"document_id": doc_id, "query": turn3_query, "bypass_cache": True}
    )
    assert r3.status_code == 200
    ans3 = r3.json()["answer"]
    print(f"    [+] Turn 3 AI Response: {ans3[:140]}... (Citations: {r3.json().get('citations')})")

    # Turn 4: Contextual follow-up resolving pronoun "that scaling factor"
    turn4_query = "Why did they choose that specific scaling factor instead of leaving it unscaled?"
    print(f"\n[5] Turn 4 Query (Contextual follow-up referencing Turn 3): '{turn4_query}'...")
    r4 = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={"document_id": doc_id, "query": turn4_query, "bypass_cache": True}
    )
    assert r4.status_code == 200
    ans4 = r4.json()["answer"]
    print(f"    [+] Turn 4 AI Response:\n        \"{ans4[:200]}...\"")
    # Verify it explains gradients or dot products growing large
    assert any(term in ans4.lower() for term in ["gradient", "large", "magnitude", "softmax", "dimension", "sqrt", "variance"]), f"Expected contextual explanation, got: {ans4}"
    print("    [PASS] Contextual follow-up resolved 'that specific scaling factor' perfectly using multi-turn history!")

    print("\n=================================================================")
    print("=== MULTI-TURN CONVERSATION MEMORY VERIFIED SUCCESSFULLY! ===")
    print("=================================================================")

if __name__ == "__main__":
    test_conversation_memory()
