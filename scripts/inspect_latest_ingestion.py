import asyncio
import os
import sys
from sqlalchemy import select
from qdrant_client import QdrantClient
from qdrant_client.http import models

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from backend.db.session import AsyncSessionLocal
from backend.db.models import Document, ProcessingStatus
from backend.core.config import settings
from backend.db.vector_store import get_qdrant_client, COLLECTION_NAME

async def inspect():
    print("=== INSPECTING POSTGRES & QDRANT ===")
    async with AsyncSessionLocal() as db:
        res = await db.execute(select(Document).order_by(Document.created_at.desc()))
        docs = res.scalars().all()
        print(f"Total documents in Postgres: {len(docs)}\n")
        
        qdrant = get_qdrant_client()
        
        for d in docs:
            print(f"--------------------------------------------------")
            print(f"Doc ID:    {d.id}")
            print(f"Filename:  {d.filename}")
            print(f"Modality:  {d.modality}")
            print(f"Status:    {d.status}")
            print(f"Created:   {d.created_at}")
            print(f"Suggested: {d.suggested_queries[:100] if d.suggested_queries else 'None'}")
            
            # Check status logs
            status_res = await db.execute(
                select(ProcessingStatus)
                .where(ProcessingStatus.document_id == d.id)
                .order_by(ProcessingStatus.updated_at.asc())
            )
            logs = status_res.scalars().all()
            print(f"Step Logs ({len(logs)}):")
            for log in logs:
                print(f"  - [{log.step}] status={log.status} details={log.details}")
                
            # Check Qdrant chunk count
            try:
                scroll_res, _ = qdrant.scroll(
                    collection_name=COLLECTION_NAME,
                    scroll_filter=models.Filter(
                        must=[models.FieldCondition(key="metadata.document_id", match=models.MatchValue(value=str(d.id)))]
                    ),
                    limit=500,
                    with_payload=True,
                    with_vectors=False
                )
                pages = set()
                for pt in scroll_res:
                    p = pt.payload.get("metadata", {}).get("page_number")
                    if p:
                        pages.add(p)
                print(f"Qdrant Chunks: {len(scroll_res)} chunk(s) across {len(pages)} distinct page(s): {sorted(list(pages))[:15]}...")
            except Exception as e:
                print(f"Qdrant query error: {e}")

if __name__ == "__main__":
    asyncio.run(inspect())
