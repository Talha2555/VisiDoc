import sys
import os
import fitz
from qdrant_client import QdrantClient
from qdrant_client.http import models

sys.path.insert(0, os.path.abspath("."))
from backend.db.vector_store import get_vector_store

DOC_ID = "89d05001-dcd4-4acc-b84f-83042d9df0d5"
PDF_PATH = f"data/uploads/{DOC_ID}.pdf"
COLLECTION_NAME = "visidoc_chunks"

def diagnose():
    print("=================================================================")
    print("=== INVESTIGATION: CASH FLOWS RETRIEVAL & REASONING ===")
    print("=================================================================\n")

    query = "How much cash was used in investing activities in Q1 2026, and how does that compare to Q1 2025?"
    print(f"Query: '{query}'\n")

    # 1. Retrieve the exact top-5 chunks that get passed to Gemini
    vector_store = get_vector_store()
    retriever = vector_store.as_retriever(
        search_kwargs={
            "k": 5,
            "filter": models.Filter(
                must=[
                    models.FieldCondition(
                        key="metadata.document_id",
                        match=models.MatchValue(value=DOC_ID),
                    )
                ]
            )
        }
    )

    retrieved_docs = retriever.invoke(query)
    print(f">>> 1. TOP-K RETRIEVED CHUNKS ({len(retrieved_docs)} chunks passed to LLM):")
    for i, doc in enumerate(retrieved_docs):
        print(f"\n--- [Retrieved Doc {i+1} | Page {doc.metadata.get('page_number')}] ---")
        print(doc.page_content)
        print("-" * 60)

    # 2. Check all chunks in Qdrant for Page 8 and Page 26
    client = QdrantClient(url=os.getenv("QDRANT_URL", "http://localhost:6333"))
    print("\n>>> 2. ALL CHUNKS IN QDRANT FOR PAGE 8 (Cash Flows Statement):")
    p8_chunks, _ = client.scroll(
        collection_name=COLLECTION_NAME,
        scroll_filter=models.Filter(
            must=[
                models.FieldCondition(key="metadata.document_id", match=models.MatchValue(value=DOC_ID)),
                models.FieldCondition(key="metadata.page_number", match=models.MatchValue(value=8))
            ]
        ),
        limit=10,
        with_payload=True,
        with_vectors=False
    )
    for idx, pt in enumerate(p8_chunks):
        print(f"\n--- Page 8 Chunk {idx+1} [ID: {pt.id}] ---")
        print(pt.payload.get("page_content", ""))

    print("\n>>> 3. ALL CHUNKS IN QDRANT FOR PAGE 26 (MD&A Liquidity & Capital Resources):")
    p26_chunks, _ = client.scroll(
        collection_name=COLLECTION_NAME,
        scroll_filter=models.Filter(
            must=[
                models.FieldCondition(key="metadata.document_id", match=models.MatchValue(value=DOC_ID)),
                models.FieldCondition(key="metadata.page_number", match=models.MatchValue(value=26))
            ]
        ),
        limit=10,
        with_payload=True,
        with_vectors=False
    )
    for idx, pt in enumerate(p26_chunks):
        print(f"\n--- Page 26 Chunk {idx+1} [ID: {pt.id}] ---")
        print(pt.payload.get("page_content", ""))

    # 4. Inspect Raw PDF text on Page 7 and Page 8
    print("\n>>> 4. RAW PDF PAGE 7 & 8 TEXT:")
    pdf = fitz.open(PDF_PATH)
    if len(pdf) >= 8:
        print("\n--- RAW PAGE 7 ---")
        print(pdf[6].get_text())
        print("\n--- RAW PAGE 8 ---")
        print(pdf[7].get_text())

if __name__ == "__main__":
    diagnose()
