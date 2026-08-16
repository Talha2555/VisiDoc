import os
import sys
import fitz
from qdrant_client import QdrantClient
from qdrant_client.http import models

DOC_ID = "89d05001-dcd4-4acc-b84f-83042d9df0d5"
PDF_PATH = f"data/uploads/{DOC_ID}.pdf"
COLLECTION_NAME = "visidoc_chunks"

def inspect():
    print(f"=== INSPECTION FOR REAL APPLE 10-Q FILING: {DOC_ID} ===")
    doc = fitz.open(PDF_PATH)
    print(f"File Size: {os.path.getsize(PDF_PATH) / 1024:.2f} KB")
    print(f"Total Pages in PDF: {len(doc)}")
    
    qdrant_url = os.getenv("QDRANT_URL", "http://localhost:6333")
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
    print(f"Total Chunks Stored in Qdrant: {count_res.count}")

if __name__ == "__main__":
    inspect()
