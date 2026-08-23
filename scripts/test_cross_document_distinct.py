import asyncio
import requests
import json
from backend.core.security import create_access_token
from backend.db.session import AsyncSessionLocal
from backend.db.models import Document
from sqlalchemy import select

BASE_URL = "http://localhost:8000"

async def test_distinct_docs():
    user_id = "9ded70ba-d90d-4bc9-947b-ea6db2702023"
    token = create_access_token({"sub": user_id})
    headers = {"Authorization": f"Bearer {token}"}

    async with AsyncSessionLocal() as db:
        res = await db.execute(select(Document).where(Document.user_id == user_id, Document.status == "ready"))
        user_docs = res.scalars().all()

    print("=================================================================")
    print("=== CROSS-DOCUMENT BALANCED CITATIONS VERIFICATION ===")
    print("=================================================================\n")
    print(f"User ID: {user_id}")
    for d in user_docs:
        print(f"  - Document: '{d.filename}' (ID: {d.id}) | Modality: {d.modality}")

    # Pick 10-Q.pdf and Pakistan-s National Security Framework.pdf
    doc_10q = next((d for d in user_docs if "10-Q" in d.filename), None)
    doc_sec = next((d for d in user_docs if "Security" in d.filename), None)

    assert doc_10q is not None and doc_sec is not None, "Both documents must exist"
    print(f"\n[1] Comparing Distinct Documents:")
    print(f"    - Doc A: {doc_10q.filename} (ID: {doc_10q.id})")
    print(f"    - Doc B: {doc_sec.filename} (ID: {doc_sec.id})")

    # Specific fact-based comparative prompt requiring information from BOTH documents:
    query = (
        f"Compare the specific financial metrics and revenue figures reported in {doc_10q.filename} "
        f"with the core national security priorities and strategic pillars detailed in {doc_sec.filename}. "
        "Explicitly contrast the domains of both documents and cite each one."
    )

    print(f"\n[2] Executing Factual Cross-Document Query:\n    '{query}'\n")

    res = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={
            "document_ids": [str(doc_10q.id), str(doc_sec.id)],
            "query": query,
            "bypass_cache": True
        }
    )
    assert res.status_code == 200, f"Chat failed: {res.status_code} {res.text}"
    data = res.json()

    ans = data["answer"]
    citations = data.get("citations", [])
    retrieved_contexts = data.get("retrieved_contexts", [])

    print("[3] AI Response Preview:\n" + "-"*60)
    print(ans)
    print("-"*60 + "\n")

    print(f"[4] Disambiguated Citations Returned: {citations}")
    print(f"[5] Retrieved Chunks Count: {len(retrieved_contexts)}")

    # Check citations from BOTH documents
    cits_from_a = [c for c in citations if "10-Q" in c or "10-q" in c.lower()]
    cits_from_b = [c for c in citations if "Security" in c or "security" in c.lower() or "Pakistan" in c or "pakistan" in c.lower()]

    print(f"\n[6] Citation Attribution Breakdown:")
    print(f"    - Citations referencing {doc_10q.filename}: {cits_from_a}")
    print(f"    - Citations referencing {doc_sec.filename}: {cits_from_b}")

    assert len(cits_from_a) > 0, f"Expected citations from {doc_10q.filename}"
    assert len(cits_from_b) > 0, f"Expected citations from {doc_sec.filename}"
    assert len(retrieved_contexts) > 0, "Expected non-empty retrieved contexts"

    print("\n=================================================================")
    print("=== [PASS] VERIFIED BALANCED RETRIEVAL AND DUAL-DOC CITATIONS ===")
    print("=================================================================")

if __name__ == "__main__":
    asyncio.run(test_distinct_docs())
