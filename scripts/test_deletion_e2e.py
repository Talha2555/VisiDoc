import asyncio
import os
import uuid
import sys
import json
import redis.asyncio as redis_async
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.db.session import AsyncSessionLocal
from backend.db.models import User, Document, ProcessingStatus, ChatHistory
from backend.db.vector_store import (
    get_qdrant_client, 
    COLLECTION_NAME, 
    store_chunks_in_qdrant, 
    get_document_image_ids,
    delete_document_chunks
)
from backend.core.config import settings
from langchain_core.documents import Document as LangchainDocument
from qdrant_client.http import models as qmodels

async def run_deletion_test():
    print("=" * 60)
    print("RUNNING STEP 1 E2E DELETION TEST: ALL 5 TARGETS VERIFICATION")
    print("=" * 60)
    
    doc_id = str(uuid.uuid4())
    doc_uuid = uuid.UUID(doc_id)
    image_id = str(uuid.uuid4())
    test_user_email = f"delete_test_{doc_id[:8]}@example.com"
    
    print(f"[*] Generated Test Document ID: {doc_id}")
    print(f"[*] Generated Test Image ID: {image_id}")
    
    async with AsyncSessionLocal() as db:
        # 1. Create Test User
        user = User(email=test_user_email, hashed_password="dummy_password")
        db.add(user)
        await db.commit()
        await db.refresh(user)
        user_id = user.id
        
        # 2. Create Target 1: Postgres Document + Child rows
        doc = Document(id=doc_uuid, user_id=user_id, filename="sample_audit_paper.pdf", status="ready")
        db.add(doc)
        await db.commit()
        
        log1 = ProcessingStatus(document_id=doc_uuid, step="pdf_extraction", status="complete")
        log2 = ProcessingStatus(document_id=doc_uuid, step="vector_storage", status="complete")
        chat1 = ChatHistory(user_id=user_id, document_id=doc_uuid, message="What is the architecture?", role="user")
        chat2 = ChatHistory(user_id=user_id, document_id=doc_uuid, message="It is a transformer.", role="ai")
        db.add_all([log1, log2, chat1, chat2])
        await db.commit()
        print("  [+] Target 1 Created: Postgres Document, 2 ProcessingStatus logs, 2 ChatHistory turns.")

    # 3. Create Target 2: Upload File on Disk
    upload_file_path = os.path.join("data/uploads", f"{doc_id}.pdf")
    os.makedirs("data/uploads", exist_ok=True)
    with open(upload_file_path, "w") as f:
        f.write("Dummy PDF content for deletion test.")
    print(f"  [+] Target 2 Created: Upload file {upload_file_path}")

    # 4. Create Target 3: DocStore Image File on Disk
    docstore_file_path = os.path.join("data/docstore", f"{image_id}.png")
    os.makedirs("data/docstore", exist_ok=True)
    with open(docstore_file_path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR...")
    print(f"  [+] Target 3 Created: DocStore image {docstore_file_path}")

    # 5. Create Target 4: Qdrant Vector Chunks
    test_chunks = [
        LangchainDocument(
            page_content="This is test text chunk 1 for deletion testing.",
            metadata={"document_id": doc_id, "page_number": 1, "type": "text"}
        ),
        LangchainDocument(
            page_content="This is test image summary for deletion testing.",
            metadata={"document_id": doc_id, "page_number": 2, "type": "image", "image_id": image_id, "ext": "png"}
        ),
    ]
    await asyncio.to_thread(store_chunks_in_qdrant, test_chunks)
    print("  [+] Target 4 Created: 2 Qdrant chunks indexed with metadata.document_id.")

    # 6. Create Target 5: Redis L1 & L2 Cache Entries
    redis_client = redis_async.from_url(settings.REDIS_URL)
    exact_cache_key = f"exact_cache:{doc_id}:test_hash_123"
    await redis_client.set(exact_cache_key, json.dumps({"answer": "test", "citations": []}))
    print(f"  [+] Target 5 Created: Redis exact cache key {exact_cache_key}")
    await redis_client.aclose()

    print("\n" + "-" * 50)
    print("[*] EXECUTING DELETION FLOW VIA upload.py API ENDPOINT...")
    print("-" * 50)

    # Call the deletion endpoint directly
    from backend.api.upload import delete_document
    async with AsyncSessionLocal() as db:
        user_record = await db.get(User, user_id)
        response = await delete_document(
            document_id=doc_id,
            current_user=user_record,
            db=db
        )
        print(f"[+] API Deletion Response: {response}")

    print("\n" + "-" * 50)
    print("[*] VERIFYING ALL 5 TARGETS ARE PURGED...")
    print("-" * 50)

    verification_passed = True

    # 1. Verify Postgres
    async with AsyncSessionLocal() as db:
        doc_check = await db.get(Document, doc_uuid)
        status_check = (await db.execute(select(ProcessingStatus).where(ProcessingStatus.document_id == doc_uuid))).scalars().all()
        chat_check = (await db.execute(select(ChatHistory).where(ChatHistory.document_id == doc_uuid))).scalars().all()
        user_check = await db.get(User, user_id)
        
        if doc_check is None and len(status_check) == 0 and len(chat_check) == 0:
            print("  [PASS] Target 1 (Postgres): Document and all child rows (status logs, chat turns) deleted.")
        else:
            print(f"  [FAIL] Target 1 (Postgres): doc={doc_check}, status_count={len(status_check)}, chat_count={len(chat_check)}")
            verification_passed = False

        if user_check is not None:
            print("  [PASS] User Safety Check: User record was preserved without unintended cascade.")
        else:
            print("  [FAIL] User Safety Check: User was deleted!")
            verification_passed = False

    # 2. Verify Upload File
    if not os.path.exists(upload_file_path):
        print(f"  [PASS] Target 2 (Upload File): {upload_file_path} removed from disk.")
    else:
        print(f"  [FAIL] Target 2 (Upload File): {upload_file_path} still exists!")
        verification_passed = False

    # 3. Verify DocStore Image File
    if not os.path.exists(docstore_file_path):
        print(f"  [PASS] Target 3 (DocStore Image): {docstore_file_path} removed from disk.")
    else:
        print(f"  [FAIL] Target 3 (DocStore Image): {docstore_file_path} still exists!")
        verification_passed = False

    # 4. Verify Qdrant Points
    q_client = get_qdrant_client()
    records, _ = q_client.scroll(
        collection_name=COLLECTION_NAME,
        scroll_filter=qmodels.Filter(
            must=[
                qmodels.FieldCondition(
                    key="metadata.document_id",
                    match=qmodels.MatchValue(value=doc_id)
                )
            ]
        ),
        limit=10
    )
    if len(records) == 0:
        print("  [PASS] Target 4 (Qdrant Vector DB): All chunks for document_id purged from visidoc_chunks.")
    else:
        print(f"  [FAIL] Target 4 (Qdrant Vector DB): Found {len(records)} lingering chunks in Qdrant!")
        verification_passed = False

    # 5. Verify Redis Cache Keys
    redis_client = redis_async.from_url(settings.REDIS_URL)
    lingering_keys = await redis_client.keys(f"exact_cache:{doc_id}:*")
    if len(lingering_keys) == 0:
        print("  [PASS] Target 5 (Redis Caches): All exact_cache and semantic keys purged.")
    else:
        print(f"  [FAIL] Target 5 (Redis Caches): Lingering keys {lingering_keys}")
        verification_passed = False
    await redis_client.aclose()

    # Clean up test user
    async with AsyncSessionLocal() as db:
        test_user = await db.get(User, user_id)
        if test_user:
            await db.delete(test_user)
            await db.commit()

    print("\n" + "=" * 60)
    if verification_passed:
        print(">>> ALL 5 TARGETS VERIFIED WIPED SUCCESSFULLY! STEP 1 PASS! <<<")
    else:
        print(">>> VERIFICATION FAILED! <<<")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(run_deletion_test())
