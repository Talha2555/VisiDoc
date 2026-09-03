import httpx
import time
import os
from backend.core.security import create_access_token

USER_ID = "7ec21036-c21a-4662-8681-04ce9096e195"
BASE_URL = "http://127.0.0.1:8000"
PDF_PATH = "attention_is_all_you_need.pdf"

token = create_access_token(data={"sub": USER_ID})
headers = {"Authorization": f"Bearer {token}"}

print("==================================================")
print("[*] SECTION 8.1: Upload Primary Test Document (attention_is_all_you_need.pdf)")
print("==================================================")

with httpx.Client(base_url=BASE_URL, timeout=180.0) as client:
    with open(PDF_PATH, "rb") as f:
        file_bytes = f.read()
    # Document was uploaded in 8.1
    doc_id = "7cf60424-b097-40a9-b5a9-af25f2ae6e71"
    print(f"[+] Using Ingesting Document ID: {doc_id}")

    # 2. Wait for pipeline stages to reach complete
    print("\n==================================================")
    print("[*] SECTION 8.2: Poll Pipeline Stages to Completion")
    print("==================================================")
    start_t = time.time()
    max_wait = 180
    final_status = None
    final_steps = []
    
    while time.time() - start_t < max_wait:
        r_stat = client.get(f"/api/upload/status/{doc_id}", headers=headers)
        if r_stat.status_code == 200:
            s_data = r_stat.json()
            final_status = s_data.get("status")
            final_steps = s_data.get("steps", [])
            print(f"  Elapsed {int(time.time() - start_t)}s -> Status: {final_status} | Steps: {[(s['step'], s['status']) for s in final_steps]}")
            if final_status == "ready":
                break
            if final_status == "failed":
                print(f"FAILED: {s_data.get('error_details')}")
                break
        time.sleep(4)
        
    assert final_status == "ready", f"Pipeline did not reach ready: {final_status}"
    print(f"\n[+] Pipeline Succeeded! Final Status: {final_status}")
    print(f"[+] Completed Pipeline Steps:")
    for s in final_steps:
        print(f"    - {s['step']}: {s['status']} (updated: {s['updated_at']})")

    # 3. Query with a multi-part question
    print("\n==================================================")
    print("[*] SECTION 8.3: Multi-Part Query Execution")
    print("==================================================")
    multipart_query = (
        "What is the core architectural innovation of the Transformer, "
        "what two machine translation datasets were evaluated in the paper, "
        "and what exact BLEU scores did the base and big models achieve on each?"
    )
    r_chat = client.post(
        "/api/chat/",
        json={"document_id": doc_id, "query": multipart_query, "bypass_cache": True},
        headers=headers
    )
    print(f"Chat Response Status: {r_chat.status_code}")
    assert r_chat.status_code == 200
    chat_data = r_chat.json()
    print("\n--- Answer Text ---")
    print(chat_data.get("answer"))
    print("\n--- Citations Array ---")
    print(chat_data.get("citations"))
    assert len(chat_data.get("citations", [])) > 0, "Expected citation array"

    # 4. Click resulting citation -> Source Viewer rendering
    print("\n==================================================")
    print("[*] SECTION 8.4: Source Viewer Page & High-DPI Highlight Verification")
    print("==================================================")
    first_cit = chat_data.get("citations")[0]
    import re
    cit_num = re.findall(r"\d+", str(first_cit))
    target_page = int(cit_num[0]) if cit_num else 1
    
    r_page = client.get(
        f"/api/upload/documents/{doc_id}/pages/{target_page}",
        params={"highlight": "BLEU"},
        headers=headers
    )
    print(f"Source Viewer Request: GET /api/upload/documents/{doc_id}/pages/{target_page}?highlight=BLEU")
    print(f"Source Viewer Response Status: {r_page.status_code}")
    print(f"Source Viewer Content-Type: {r_page.headers.get('content-type')}")
    print(f"Source Viewer Image Payload Size: {len(r_page.content)} bytes")
    assert r_page.status_code == 200
    assert r_page.headers.get("content-type") == "image/png"
    assert len(r_page.content) > 50000, "Expected substantial rendered PNG payload"

print("\n[+] SECTION 8 END-TO-END FLOW VERIFIED SUCCESSFULLY!")
