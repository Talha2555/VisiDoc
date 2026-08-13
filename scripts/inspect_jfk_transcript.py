import os
import sys
import asyncio

sys.path.append(r"e:\AiSeason\AI-Season-Course-Material-main\VisiDoc")

from dotenv import load_dotenv
load_dotenv()

from sqlalchemy import select
from backend.db.session import AsyncSessionLocal
from backend.db.models import Document
from qdrant_client import QdrantClient
from backend.core.config import settings

async def main():
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Document).filter(Document.filename.like("%jfk%")))
        doc = result.scalars().first()
        if not doc:
            print("JFK document not found in database.")
            return
            
        print(f"JFK Document: {doc.filename} | ID: {doc.id} | Status: {doc.status}")
        doc_id = str(doc.id)
    
    # Query Qdrant (which is synchronous)
    client = QdrantClient(url=settings.QDRANT_URL)
    from backend.db.vector_store import COLLECTION_NAME
    from qdrant_client.http import models
    
    res, _ = client.scroll(
        collection_name=COLLECTION_NAME,
        scroll_filter=models.Filter(
            must=[
                models.FieldCondition(
                    key="metadata.document_id",
                    match=models.MatchValue(value=doc_id)
                )
            ]
        ),
        limit=100
    )
    
    print(f"\nFound {len(res)} chunks in Qdrant:")
    for i, point in enumerate(res):
        print(f"\n--- Chunk {i+1} ---")
        print(f"Type: {point.payload.get('metadata', {}).get('type')}")
        print(f"Content: {point.payload.get('page_content')}")
        print(f"Metadata: {point.payload.get('metadata')}")

if __name__ == "__main__":
    asyncio.run(main())
