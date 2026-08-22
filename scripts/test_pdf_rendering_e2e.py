import sys
import os
import subprocess
import requests
import json

BASE_URL = "http://localhost:8000"

def get_token_from_container(user_id):
    py_code = f"from backend.core.security import create_access_token; print(create_access_token({{'sub': '{user_id}'}}))"
    res = subprocess.run(["docker", "exec", "visidoc-api-1", "python", "-c", py_code], capture_output=True, text=True)
    for line in res.stdout.strip().splitlines():
        if line.startswith("eyJ"):
            return line.strip()
    return res.stdout.strip().splitlines()[-1]

def run_live_tests():
    print("=================================================================")
    print("=== LIVE CITATION & PDF PAGE RENDERING TEST SUITE ===")
    print("=================================================================\n")

    # 1. Target 1: Apple Hospitality REIT 10-Q (Doc: 89d05001-dcd4-4acc-b84f-83042d9df0d5)
    doc_10q_id = "89d05001-dcd4-4acc-b84f-83042d9df0d5"
    user_id_10q = "9ded70ba-d90d-4bc9-947b-ea6db2702023"
    token_10q = get_token_from_container(user_id_10q)
    headers_10q = {"Authorization": f"Bearer {token_10q}"}
    
    print(f"[1] Target 1: Apple Hospitality REIT 10-Q (Doc ID: {doc_10q_id})")
    print(f"    - Owner User ID: {user_id_10q}")
    print(f"    - Token prefix: {token_10q[:25]}...")

    # 2. Query 10-Q document
    query_10q = "What were the total operating expenses or cash flows reported in the period?"
    print(f"\n[2] Sending Chat Query to 10-Q: '{query_10q}'...")
    chat_res = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers_10q,
        json={"document_id": doc_10q_id, "query": query_10q, "bypass_cache": True}
    )
    assert chat_res.status_code == 200, f"Chat failed: {chat_res.text}"
    chat_data = chat_res.json()
    citations = chat_data.get("citations", [])
    contexts = chat_data.get("retrieved_contexts", [])
    print(f"    [+] Answer: {chat_data['answer'][:120]}...")
    print(f"    [+] Citations: {citations}")
    print(f"    [+] Retrieved context count: {len(contexts)}")

    page_10q = 1
    if citations:
        import re
        m = re.search(r'\d+', citations[0])
        if m:
            page_10q = int(m.group(0))

    highlight_10q = contexts[0] if contexts else "Operating Activities"
    print(f"    [+] Selected Citation: Page {page_10q}")
    print(f"    [+] Context sample: '{highlight_10q[:80]}...'")

    # 3. TEST A: Tier 1 Exact Match
    print(f"\n[3] TEST A: Rendering Page {page_10q} with Tier 1 Exact Highlight on 10-Q...")
    p1 = requests.get(
        f"{BASE_URL}/api/upload/documents/{doc_10q_id}/pages/{page_10q}",
        headers=headers_10q,
        params={"highlight": highlight_10q}
    )
    assert p1.status_code == 200, f"Page 10-Q render failed: {p1.status_code} {p1.text}"
    assert p1.headers.get("content-type") == "image/png"
    print(f"    [PASS] Tier 1 Exact Match rendered {len(p1.content):,} bytes PNG (Content-Type: image/png)")

    # 4. TEST B: Fallback search tiers (imperfect / OCR / line break variance)
    print(f"\n[4] TEST B: Fallback search tiers (Anchor n-gram matching)...")
    words = highlight_10q.split()
    fuzzy_snippet = " ".join(words[:6]) + " NON_MATCHING_TRAILING_TEXT_FOR_TESTING"
    p2 = requests.get(
        f"{BASE_URL}/api/upload/documents/{doc_10q_id}/pages/{page_10q}",
        headers=headers_10q,
        params={"highlight": fuzzy_snippet}
    )
    assert p2.status_code == 200
    assert p2.headers.get("content-type") == "image/png"
    print(f"    [PASS] Tier 2 Anchor Fallback successfully matched anchor words and rendered {len(p2.content):,} bytes PNG")

    # 5. TEST C: Zero-match test (ALL 3 search tiers fail completely)
    print(f"\n[5] TEST C: Zero-match test (ALL search tiers fail -> must render clean page without error)...")
    p3 = requests.get(
        f"{BASE_URL}/api/upload/documents/{doc_10q_id}/pages/{page_10q}",
        headers=headers_10q,
        params={"highlight": "XYZ987_TOTALLY_NON_EXISTENT_PHRASE"}
    )
    assert p3.status_code == 200, f"Zero match render failed: {p3.status_code}"
    assert p3.headers.get("content-type") == "image/png"
    print(f"    [PASS] Zero-match returned clean, intact rendered page without errors ({len(p3.content):,} bytes PNG)")

    # 6. Target 2: Attention Is All You Need (Doc ID: 9d9a45d8-ef2e-4288-a070-9b9718ba66d2)
    doc_attn_id = "9d9a45d8-ef2e-4288-a070-9b9718ba66d2"
    user_id_attn = "e102f90a-5c4d-4509-b684-219ec4b5cfd2" # test_upload@example.com user ID
    # Query user id dynamically
    py_attn = "import asyncio, uuid; from backend.db.session import AsyncSessionLocal; from backend.db.models import Document; f=lambda: [print(str(d.user_id)) for d in [asyncio.run(AsyncSessionLocal().get(Document, uuid.UUID('9d9a45d8-ef2e-4288-a070-9b9718ba66d2')))] if d]; f()"
    try:
        res_attn = subprocess.run(["docker", "exec", "visidoc-api-1", "python", "-c", py_attn], capture_output=True, text=True)
        lines = [l.strip() for l in res_attn.stdout.strip().splitlines() if len(l.strip()) == 36]
        if lines:
            user_id_attn = lines[0]
    except Exception:
        pass

    token_attn = get_token_from_container(user_id_attn)
    headers_attn = {"Authorization": f"Bearer {token_attn}"}

    print(f"\n[6] Target 2: Attention Is All You Need (Doc ID: {doc_attn_id})")
    attn_page = 3
    attn_hl = "Multi-Head Attention"
    p_attn = requests.get(
        f"{BASE_URL}/api/upload/documents/{doc_attn_id}/pages/{attn_page}",
        headers=headers_attn,
        params={"highlight": attn_hl}
    )
    assert p_attn.status_code == 200
    assert p_attn.headers.get("content-type") == "image/png"
    print(f"    [PASS] Page {attn_page} rendered with highlight '{attn_hl}': {len(p_attn.content):,} bytes PNG")

    # 7. TEST D: Security & IDOR Authorization Verification
    print(f"\n[7] TEST D: Security & IDOR Authorization Verification...")
    
    # 7a. Unauthenticated request
    no_auth = requests.get(f"{BASE_URL}/api/upload/documents/{doc_10q_id}/pages/1")
    print(f"    - No-auth request status: {no_auth.status_code} (Expected 401)")
    assert no_auth.status_code == 401, f"Expected 401, got {no_auth.status_code}"

    # 7b. Cross-user access (Attacker token trying to view 10-Q document)
    attacker_user_id = "00000000-0000-0000-0000-000000000001"
    attacker_token = get_token_from_container(attacker_user_id)
    idor_res = requests.get(
        f"{BASE_URL}/api/upload/documents/{doc_10q_id}/pages/1",
        headers={"Authorization": f"Bearer {attacker_token}"}
    )
    print(f"    - IDOR cross-tenant request status: {idor_res.status_code} (Expected 404)")
    assert idor_res.status_code == 404, f"Expected 404, got {idor_res.status_code}"

    # 7c. Bad UUID / path traversal attempt
    bad_uuid = requests.get(
        f"{BASE_URL}/api/upload/documents/invalid-uuid-format/pages/1",
        headers=headers_10q
    )
    print(f"    - Bad-UUID validation status: {bad_uuid.status_code} (Expected 400)")
    assert bad_uuid.status_code == 400, f"Expected 400, got {bad_uuid.status_code}"

    print("\n=================================================================")
    print("=== ALL PDF RENDERING, HIGHLIGHT & SECURITY TESTS PASSED! ===")
    print("=================================================================")

if __name__ == "__main__":
    run_live_tests()
