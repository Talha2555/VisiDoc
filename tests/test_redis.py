import asyncio
from langchain_community.vectorstores import Redis
from langchain_core.documents import Document
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from backend.core.config import settings
import uuid

async def main():
    embeddings = GoogleGenerativeAIEmbeddings(
        model="models/embedding-001",
        google_api_key=settings.GEMINI_API_KEY
    )
    redis_url = settings.REDIS_URL
    print(f"Redis URL: {redis_url}")
    
    # Init Redis store
    store = Redis(
        redis_url=redis_url,
        index_name="semantic_cache",
        embedding=embeddings,
    )
    
    doc_id = str(uuid.uuid4())
    doc = Document(page_content="What is the attention mechanism?", metadata={"document_id": doc_id, "answer": "It is a mechanism..."})
    
    # We must provide schema? No, by default Redis creates a schema from the first doc's metadata
    # But wait, we can just create index from texts.
    texts = ["What is the attention mechanism?"]
    metadatas = [{"document_id": doc_id, "answer": "It is a mechanism..."}]
    store.add_texts(texts=texts, metadatas=metadatas)
    
    # Search
    from langchain_community.vectorstores.redis import RedisTextSearchFilter
    filter_query = f"@document_id:{{{doc_id}}}"
    print("Filter query:", filter_query)
    try:
        res = store.similarity_search_with_score("What is attention?", k=1, filter=filter_query)
        print("String filter:", res)
    except Exception as e:
        print("Filter error:", e)

asyncio.run(main())
