import asyncio
import os
import uuid
import sys
import json
from sqlalchemy import select

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.db.session import AsyncSessionLocal, engine
from backend.db.models import User, Document
from backend.pipelines.suggested_queries import generate_suggested_queries
from backend.api.upload import get_document_status, delete_document
from sqlalchemy import text

async def run_step3_test():
    print("=" * 60)
    print("RUNNING STEP 3 TEST: DOCUMENT-SPECIFIC SUGGESTED QUERIES")
    print("=" * 60)

    # Ensure column exists in PostgreSQL
    async with engine.begin() as conn:
        await conn.execute(text("ALTER TABLE documents ADD COLUMN IF NOT EXISTS suggested_queries TEXT;"))


    # 1. Test LLM generation function directly
    sample_text = (
        "UNITED STATES SECURITIES AND EXCHANGE COMMISSION. FORM 10-Q. "
        "Alphabet Inc. reports revenue for the quarter ended June 30, 2024. "
        "Google Services revenues were $73.9 billion, up 12% year-over-year, driven by strength in Search, "
        "YouTube advertising, and subscriptions. Google Cloud revenues grew 29% to $10.3 billion, "
        "reflecting significant growth in GCP across AI infrastructure and Generative AI solutions. "
        "Operating income was $27.4 billion, and operating margin was 32%."
    )
    print("[*] Generating suggested questions from sample 10-Q filing excerpt...")
    questions = await asyncio.to_thread(generate_suggested_queries, sample_text, "alphabet_10q.pdf")
    
    print(f"[+] Generated Questions ({len(questions)}):")
    for i, q in enumerate(questions, 1):
        print(f"    {i}. {q}")

    assert isinstance(questions, list), "Expected list output"
    assert len(questions) == 3, f"Expected 3 questions, got {len(questions)}"
    assert any("cloud" in q.lower() or "revenue" in q.lower() or "growth" in q.lower() or "gcp" in q.lower() or "financial" in q.lower() or "operating" in q.lower() for q in questions), "Questions should be specific to 10-Q context"
    print("  [PASS] Successfully generated 3 document-specific questions using gemini-3.1-flash-lite.")

    # 2. Test DB persistence and status endpoint
    test_doc_id = str(uuid.uuid4())
    test_doc_uuid = uuid.UUID(test_doc_id)
    test_email = f"suggested_test_{test_doc_id[:8]}@example.com"

    async with AsyncSessionLocal() as db:
        user = User(email=test_email, hashed_password="dummy_password")
        db.add(user)
        await db.commit()
        await db.refresh(user)
        user_id = user.id

        doc = Document(
            id=test_doc_uuid, 
            user_id=user_id, 
            filename="alphabet_10q.pdf", 
            status="ready",
            suggested_queries=json.dumps(questions)
        )
        db.add(doc)
        await db.commit()
        print(f"\n[+] Created and stored suggested queries in database for doc {test_doc_id}.")

    # 3. Test get_document_status endpoint response
    async with AsyncSessionLocal() as db:
        user_record = await db.get(User, user_id)
        status_res = await get_document_status(document_id=test_doc_id, current_user=user_record, db=db)
        print(f"[+] get_document_status response keys: {list(status_res.keys())}")
        print(f"[+] returned suggested_queries: {status_res.get('suggested_queries')}")
        
        assert "suggested_queries" in status_res, "suggested_queries field missing from status response"
        assert status_res["suggested_queries"] == questions, "Stored questions must match returned questions"
        print("  [PASS] Status endpoint correctly serializes and returns suggested questions.")

    # 4. Clean up test record
    async with AsyncSessionLocal() as db:
        user_record = await db.get(User, user_id)
        await delete_document(document_id=test_doc_id, current_user=user_record, db=db)
        user_to_delete = await db.get(User, user_id)
        if user_to_delete:
            await db.delete(user_to_delete)
            await db.commit()
        print("  [PASS] Cleaned up test database records.")

    print("\n" + "=" * 60)
    print(">>> STEP 3 SUGGESTED QUERIES VERIFICATION PASSED! <<<")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(run_step3_test())
