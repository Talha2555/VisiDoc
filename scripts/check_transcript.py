import asyncio
from qdrant_client import QdrantClient
from qdrant_client.http import models

client = QdrantClient(url="http://qdrant:6333")
doc_id = "581aa4d1-8ceb-44ab-8d53-459c1b86823f"

# Get all chunks for this document
scroll_result = client.scroll(
    collection_name="visidoc_chunks",
    scroll_filter=models.Filter(
        must=[
            models.FieldCondition(
                key="metadata.document_id",
                match=models.MatchValue(value=doc_id),
            )
        ]
    ),
    limit=100,
    with_payload=True
)

records = scroll_result[0]
for r in records:
    metadata = r.payload.get("metadata", {})
    chunk_type = metadata.get("type")
    if chunk_type == "video_frame":
        ts = metadata.get("formatted_timestamp")
        if ts in ["00:44", "01:44"]:
            print(f"[{ts}] Image ID: {metadata.get('image_id')}")
