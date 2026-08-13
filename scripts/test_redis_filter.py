import asyncio
from langchain_community.vectorstores import Redis
from backend.db.vector_store import get_embeddings
from backend.core.config import settings

async def main():
    emb = get_embeddings()
    store = Redis(redis_url=settings.REDIS_URL, index_name="semantic_cache", embedding=emb)
    
    query = "What is the core idea of the attention mechanism in this paper?"
    doc_id = "82932ed5-4fbc-4bfe-9059-6a0926a34494"
    
    escaped_once = doc_id.replace('-', '\\-')
    escaped_twice = doc_id.replace('-', '\\\\-')
    
    variants = [
        ("No filter", None),
        ("Unescaped", f"@document_id:{{{doc_id}}}"),
        ("Escaped once", f"@document_id:{{{escaped_once}}}"),
        ("Escaped twice", f"@document_id:{{{escaped_twice}}}"),
        ("Quotes", f'@document_id:{{"{doc_id}"}}'),
        ("Quotes and escaped once", f'@document_id:{{"{escaped_once}"}}'),
        ("Quotes and escaped twice", f'@document_id:{{"{escaped_twice}"}}'),
    ]
    
    for name, filt in variants:
        try:
            res = store.similarity_search_with_score(query, k=1, filter=filt)
            print(f"{name} (filter={filt}): matched {len(res)} docs")
            if res:
                doc, score = res[0]
                print(f"  -> Score: {1.0 - score:.4f}, Content: {doc.page_content[:50]}...")
        except Exception as e:
            print(f"{name} failed: {e}")

if __name__ == "__main__":
    asyncio.run(main())
