import os
import sys
import asyncio
import uuid
import fitz # PyMuPDF
from qdrant_client import QdrantClient
from qdrant_client.http import models

sys.path.insert(0, os.path.abspath("."))
from backend.db.session import AsyncSessionLocal
from backend.db.models import Document, ProcessingStatus
from sqlalchemy import select

DOC_ID = "116fe2dc-7c4e-4256-9a34-059c2e7473a0"
PDF_PATH = f"data/uploads/{DOC_ID}.pdf"
COLLECTION_NAME = "visidoc_chunks"

async def inspect():
    print(f"=== 1. FILE & PDF EXTRACTION INSPECTION: {DOC_ID} ===")
    if not os.path.exists(PDF_PATH):
        print(f"File not found at {PDF_PATH}")
        return

    file_size_kb = os.path.getsize(PDF_PATH) / 1024
    print(f"File path: {PDF_PATH}")
    print(f"File size: {file_size_kb:.2f} KB")

    # Inspect with PyMuPDF
    doc = fitz.open(PDF_PATH)
    page_count = len(doc)
    print(f"Total Pages in PDF: {page_count}")
    print(f"PDF Metadata: {doc.metadata}")

    print("\n--- Page 1 Full Extracted Text ---")
    for i, page in enumerate(doc):
        text = page.get_text()
        print(f"Page {i+1} character count: {len(text)}, word count: {len(text.split())}")
        print("-" * 60)
        print(text)
        print("-" * 60)

    # 2. Inspect Qdrant Chunks
    print(f"\n=== 2. QDRANT STORED CHUNKS (Collection: {COLLECTION_NAME}) ===")
    try:
        qdrant_url = os.getenv("QDRANT_URL", "http://qdrant:6333")
        client = QdrantClient(url=qdrant_url)
        
        count_res = client.count(
            collection_name=COLLECTION_NAME,
            count_filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="metadata.document_id",
                        match=models.MatchValue(value=DOC_ID)
                    )
                ]
            ),
            exact=True
        )
        print(f"Total Chunks for doc in Qdrant: {count_res.count}")

        scroll_res, _ = client.scroll(
            collection_name=COLLECTION_NAME,
            scroll_filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="metadata.document_id",
                        match=models.MatchValue(value=DOC_ID)
                    )
                ]
            ),
            limit=20,
            with_payload=True,
            with_vectors=False
        )
        for idx, point in enumerate(scroll_res):
            meta = point.payload.get("metadata", {})
            content = point.payload.get("page_content", "")
            print(f"\n--- Chunk {idx+1} [ID: {point.id}] ---")
            print(f"Metadata: {meta}")
            print(f"Content Length: {len(content)} chars")
            print(f"Content:\n{content}")
    except Exception as e:
        print(f"Qdrant query error: {e}")

    # 3. Database Processing Steps
    print("\n=== 3. POSTGRES PROCESSING STATUS LOGS ===")
    try:
        async with AsyncSessionLocal() as db:
            doc_rec = await db.get(Document, uuid.UUID(DOC_ID))
            if doc_rec:
                print(f"Document record: ID={doc_rec.id}, Filename={doc_rec.filename}, Status={doc_rec.status}, CreatedAt={doc_rec.created_at}")
            
            stmt = select(ProcessingStatus).where(ProcessingStatus.document_id == uuid.UUID(DOC_ID)).order_by(ProcessingStatus.updated_at.asc())
            res = await db.execute(stmt)
            steps = res.scalars().all()
            print(f"Processing steps recorded ({len(steps)}):")
            for s in steps:
                print(f"  - Step: {s.step:<20} | Status: {s.status:<15} | Details: {s.details or 'None'} | Updated: {s.updated_at}")
    except Exception as e:
        print(f"Database error: {e}")

if __name__ == "__main__":
    asyncio.run(inspect())
