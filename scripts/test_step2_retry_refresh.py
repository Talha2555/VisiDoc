import asyncio
import os
import uuid
import sys
from sqlalchemy import select

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.db.session import AsyncSessionLocal
from backend.db.models import User, Document, ProcessingStatus
from backend.api.upload import retry_document_processing, list_documents, delete_document
from fastapi import BackgroundTasks

async def run_step2_test():
    print("=" * 60)
    print("RUNNING STEP 2 TEST: REFRESH & RETRY BACKEND VERIFICATION")
    print("=" * 60)

    test_doc_id = str(uuid.uuid4())
    test_doc_uuid = uuid.UUID(test_doc_id)
    test_email = f"retry_test_{test_doc_id[:8]}@example.com"

    async with AsyncSessionLocal() as db:
        user = User(email=test_email, hashed_password="dummy_password")
        db.add(user)
        await db.commit()
        await db.refresh(user)
        user_id = user.id

        # Create failed document
        doc = Document(id=test_doc_uuid, user_id=user_id, filename="failed_test_paper.pdf", status="failed")
        db.add(doc)
        await db.commit()
        print(f"[+] Created test document with status 'failed': {test_doc_id}")

    # Create dummy upload file so retry endpoint finds the file
    upload_file_path = os.path.join("data/uploads", f"{test_doc_id}.pdf")
    os.makedirs("data/uploads", exist_ok=True)
    with open(upload_file_path, "w") as f:
        f.write("Dummy test content for failed document retry verification.")

    # 1. Test Refresh / List Documents
    print("\n--- 1. Testing Document Catalog Refresh Endpoint ---")
    async with AsyncSessionLocal() as db:
        user_record = await db.get(User, user_id)
        docs_list = await list_documents(current_user=user_record, db=db)
        print(f"[+] list_documents returned {len(docs_list)} documents.")
        assert len(docs_list) == 1, "Expected 1 document in catalog"
        assert docs_list[0]["status"] == "failed", "Expected status 'failed'"
        print("  [PASS] Catalog list returned expected failed document.")

    # 2. Test Retry Processing
    print("\n--- 2. Testing Retry Ingestion Endpoint ---")
    bg_tasks = BackgroundTasks()
    async with AsyncSessionLocal() as db:
        user_record = await db.get(User, user_id)
        retry_res = await retry_document_processing(
            document_id=test_doc_id,
            background_tasks=bg_tasks,
            current_user=user_record,
            db=db
        )
        print(f"[+] retry_document_processing response: {retry_res}")
        assert retry_res["status"] == "processing", "Expected status to transition to 'processing'"
        print("  [PASS] Retry endpoint successfully accepted and changed status to processing.")

    # 3. Clean up using Step 1 deletion flow
    print("\n--- 3. Clean up test record using Step 1 deletion flow ---")
    async with AsyncSessionLocal() as db:
        user_record = await db.get(User, user_id)
        await delete_document(document_id=test_doc_id, current_user=user_record, db=db)
        user_to_delete = await db.get(User, user_id)
        if user_to_delete:
            await db.delete(user_to_delete)
            await db.commit()
        print("  [PASS] Cleaned up test records.")

    print("\n" + "=" * 60)
    print(">>> STEP 2 REFRESH & RETRY VERIFICATION PASSED! <<<")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(run_step2_test())
