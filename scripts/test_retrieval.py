import asyncio
from backend.db.vector_store import get_vector_store
from qdrant_client.http import models

async def main():
    doc_id = "9d9a45d8-ef2e-4288-a070-9b9718ba66d2"
    query = "How many attention heads (h) were used in the base Transformer model?"
    
    print("Initializing vector store...")
    vector_store = get_vector_store()
    
    print("Creating retriever...")
    retriever = vector_store.as_retriever(
        search_kwargs={
            "k": 5,
            "filter": models.Filter(
                must=[
                    models.FieldCondition(
                        key="metadata.document_id",
                        match=models.MatchValue(value=doc_id),
                    )
                ]
            )
        }
    )
    
    print(f"Invoking retriever for doc_id {doc_id} with query '{query}'...")
    try:
        docs = retriever.invoke(query)
        print(f"Retrieved {len(docs)} documents:")
        for idx, doc in enumerate(docs):
            print(f"\n--- Doc {idx+1} ---")
            print("Content:", doc.page_content[:200])
            print("Metadata:", doc.metadata)
    except Exception as e:
        print("Error invoking retriever:", e)
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
