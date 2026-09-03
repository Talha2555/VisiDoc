import sys
import time
import json
import uuid
import httpx
from backend.core.security import create_access_token
from backend.db.vector_store import get_qdrant_client, COLLECTION_NAME
from backend.db.session import AsyncSessionLocal
from backend.db.models import Document
from qdrant_client.http import models as qmodels
import asyncio

USER_ID = "7ec21036-c21a-4662-8681-04ce9096e195"
BASE_URL = "http://127.0.0.1:8000"

token = create_access_token(data={"sub": USER_ID})
headers = {"Authorization": f"Bearer {token}"}
qclient = get_qdrant_client()

print("==================================================")
print("[*] SECTION 2.1: Query a currently 'ready' document")
print("==================================================")

READY_DOC_ID = "2a6d9800-b7ac-4a7b-ae79-e9f8c22c15e0" # test_attention.pdf
with httpx.Client(base_url=BASE_URL, timeout=60.0) as client:
    r_stat = client.get(f"/api/upload/status/{READY_DOC_ID}", headers=headers)
    print(f"Document Status Verification: {r_stat.status_code} -> {r_stat.json()}")
    assert r_stat.json().get("status") == "ready"
    
    r_chat = client.post(
        "/api/chat/",
        json={"document_id": READY_DOC_ID, "query": "What is self-attention?", "bypass_cache": True},
        headers=headers
    )
    print(f"Chat Response Status: {r_chat.status_code}")
    chat_data = r_chat.json()
    print(f"Citations: {chat_data.get('citations')}")
    print(f"Answer Excerpt: {chat_data.get('answer')[:200]}...")
    assert len(chat_data.get("citations", [])) > 0, "Expected citation-grounded response"


print("\n==================================================")
print("[*] SECTION 2.2: Simulate Ingestion Failure Condition")
print("==================================================")
corrupted_bytes = b"%PDF-1.4\n%Corrupted non-PDF binary payload \x00\xff\xfe\xfd\xfc\xfb\n%%EOF"
with httpx.Client(base_url=BASE_URL, timeout=60.0) as client:
    r_up = client.post(
        "/api/upload/",
        files={"file": ("corrupted_test_file.pdf", corrupted_bytes, "application/pdf")},
        headers=headers
    )
    assert r_up.status_code == 200, f"Upload failed: {r_up.status_code}"
    failed_doc_id = r_up.json()["document_id"]
    print(f"Uploaded corrupted document: ID={failed_doc_id}")
    
    # Wait for background ingestion to encounter failure
    max_wait = 30
    start_t = time.time()
    final_status = "unknown"
    error_details = None
    
    while time.time() - start_t < max_wait:
        r_stat = client.get(f"/api/upload/status/{failed_doc_id}", headers=headers)
        if r_stat.status_code == 200:
            s_data = r_stat.json()
            final_status = s_data.get("status")
            error_details = s_data.get("error_details")
            print(f"    Status polling ({int(time.time() - start_t)}s): {final_status}")
            if final_status in ["failed", "partial"]:
                break
        time.sleep(2)
        
    print(f"Actual Resulting Document Status: {final_status}")
    print(f"Actual error_details Content: {error_details}")
    
    # Plain language representation rendered to user in UI (DocumentSidebar & StudioEmptyState)
    user_tooltip = f"Ingestion Failed:\n" + "\n".join(error_details) if error_details else "Ingestion Failed"
    print(f"Actual Plain-Language UI Message / Tooltip: \"{user_tooltip}\"")
    assert final_status == "failed"


print("\n==================================================")
print("[*] SECTION 2.3: Pre-Query Liveness Guard (0 Chunks in Qdrant)")
print("==================================================")

async def test_liveness_guard():
    # 1. Create a dummy document in DB with status 'ready' but 0 chunks in Qdrant
    liveness_doc_id = str(uuid.uuid4())
    async with AsyncSessionLocal() as db:
        dummy_doc = Document(
            id=uuid.UUID(liveness_doc_id),
            user_id=uuid.UUID(USER_ID),
            filename="zero_chunks_test_doc.pdf",
            status="ready",
            modality="pdf"
        )
        db.add(dummy_doc)
        await db.commit()
    print(f"Created dummy document in DB: {liveness_doc_id} (status: ready, 0 chunks in Qdrant)")

    # 2. Confirm 0 chunks in Qdrant
    cnt = qclient.count(
        collection_name=COLLECTION_NAME,
        count_filter=qmodels.Filter(
            must=[qmodels.FieldCondition(key="metadata.document_id", match=qmodels.MatchValue(value=liveness_doc_id))]
        )
    ).count
    print(f"Confirmed Qdrant chunk count: {cnt}")
    assert cnt == 0

    # 3. Query the document
    with httpx.Client(base_url=BASE_URL, timeout=60.0) as client:
        r_guard = client.post(
            "/api/chat/",
            json={"document_id": liveness_doc_id, "query": "What are the key conclusions?", "bypass_cache": True},
            headers=headers
        )
        print(f"Liveness Guard Response Status: {r_guard.status_code}")
        guard_data = r_guard.json()
        print(f"Liveness Guard Answer: \"{guard_data.get('answer')}\"")
        print(f"Liveness Guard Citations: {guard_data.get('citations')}")
        
        # Verify no hallucinations and prompts for retry
        assert "Retry Ingestion" in guard_data.get("answer"), "Expected prompt to retry ingestion"
        assert guard_data.get("citations") == [], "Expected empty citations"
        
        # 4. Check DB status was safely transitioned to 'failed'
        r_check = client.get(f"/api/upload/status/{liveness_doc_id}", headers=headers)
        check_data = r_check.json()
        print(f"Updated DB Status: {check_data.get('status')}")
        print(f"Updated DB Error Details: {check_data.get('error_details')}")
        assert check_data.get("status") == "failed"

asyncio.run(test_liveness_guard())
print("\n[+] SECTION 2 ALL TESTS COMPLETED SUCCESSFULLY!")
