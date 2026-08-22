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

def test_chat_history():
    print("=================================================================")
    print("=== TESTING CHAT HISTORY RESUMPTION ENDPOINTS & SECURITY ===")
    print("=================================================================\n")

    # Document: Apple Hospitality REIT 10-Q
    doc_id = "89d05001-dcd4-4acc-b84f-83042d9df0d5"
    user_id = "9ded70ba-d90d-4bc9-947b-ea6db2702023"
    token = get_token_from_container(user_id)
    headers = {"Authorization": f"Bearer {token}"}

    print(f"[1] Testing GET /api/chat/history/{doc_id} as document owner...")
    res = requests.get(f"{BASE_URL}/api/chat/history/{doc_id}", headers=headers)
    assert res.status_code == 200, f"Failed to get history: {res.status_code} {res.text}"
    history = res.json()
    print(f"    [+] Successfully retrieved {len(history)} historical messages for document.")
    for idx, msg in enumerate(history[-4:]): # print last 4 messages
        role_label = "RESEARCHER" if msg["role"] == "user" else "VISIDOC AI"
        print(f"    - [{role_label}] {msg['content'][:80]}... (Citations: {msg['citations']})")

    # Verify message structures
    for msg in history:
        assert "id" in msg
        assert "role" in msg and msg["role"] in ["user", "ai"]
        assert "content" in msg
        assert "citations" in msg
        assert isinstance(msg["citations"], list)

    print("\n[2] Testing sending a new chat turn and verifying history persistence...")
    test_query = "Summarize the primary revenue drivers mentioned in the document in one concise bullet."
    chat_res = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={"document_id": doc_id, "query": test_query, "bypass_cache": True}
    )
    assert chat_res.status_code == 200, f"Chat call failed: {chat_res.text}"
    print("    [+] New message sent successfully.")

    # Re-fetch history and verify new turn is at the end
    res_updated = requests.get(f"{BASE_URL}/api/chat/history/{doc_id}", headers=headers)
    assert res_updated.status_code == 200
    updated_history = res_updated.json()
    assert len(updated_history) == len(history) + 2, f"Expected {len(history) + 2} messages, got {len(updated_history)}"
    assert updated_history[-2]["role"] == "user"
    assert updated_history[-2]["content"] == test_query
    assert updated_history[-1]["role"] == "ai"
    print(f"    [PASS] History updated correctly with user turn and AI response (Total messages: {len(updated_history)})")

    print("\n[3] Testing Security & Multi-tenant Authorization on GET /history...")
    # 3a. Unauthenticated request
    unauth_res = requests.get(f"{BASE_URL}/api/chat/history/{doc_id}")
    print(f"    - Unauthenticated request: {unauth_res.status_code} (Expected 401)")
    assert unauth_res.status_code == 401

    # 3b. Cross-user IDOR access attempt
    attacker_user_id = "00000000-0000-0000-0000-000000000002"
    attacker_token = get_token_from_container(attacker_user_id)
    idor_res = requests.get(
        f"{BASE_URL}/api/chat/history/{doc_id}",
        headers={"Authorization": f"Bearer {attacker_token}"}
    )
    print(f"    - IDOR cross-tenant request: {idor_res.status_code} (Expected 404)")
    assert idor_res.status_code == 404

    # 3c. Invalid UUID format
    bad_uuid_res = requests.get(
        f"{BASE_URL}/api/chat/history/invalid-uuid",
        headers=headers
    )
    print(f"    - Bad UUID request: {bad_uuid_res.status_code} (Expected 400)")
    assert bad_uuid_res.status_code == 400

    print("\n=================================================================")
    print("=== ALL CHAT HISTORY TESTS PASSED SUCCESSFULLY! ===")
    print("=================================================================")

if __name__ == "__main__":
    test_chat_history()
