from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, VectorParams
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_qdrant import QdrantVectorStore
from langchain_core.documents import Document
from backend.core.config import settings

def get_qdrant_client():
    if settings.QDRANT_API_KEY == "dummy" or not settings.QDRANT_API_KEY:
        return QdrantClient(url=settings.QDRANT_URL, timeout=10.0)
    return QdrantClient(url=settings.QDRANT_URL, api_key=settings.QDRANT_API_KEY, timeout=10.0)

def get_embeddings():
    return GoogleGenerativeAIEmbeddings(
        model="gemini-embedding-2-preview",
        google_api_key=settings.GEMINI_API_KEY
    )

COLLECTION_NAME = "visidoc_chunks"

def ensure_collection_exists(client: QdrantClient):
    """Ensure the Qdrant collection exists before writing or querying."""
    if not client.collection_exists(COLLECTION_NAME):
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=3072, distance=Distance.COSINE) # Gemini embedding-2-preview size is 3072
        )

def store_chunks_in_qdrant(chunks: list[Document]):
    """Embeds and stores chunks in Qdrant."""
    client = get_qdrant_client()
    ensure_collection_exists(client)
    embeddings = get_embeddings()
    
    vector_store = QdrantVectorStore(
        client=client,
        collection_name=COLLECTION_NAME,
        embedding=embeddings
    )
    
    vector_store.add_documents(chunks)
    
def get_vector_store() -> QdrantVectorStore:
    """Returns the LangChain QdrantVectorStore instance for querying."""
    client = get_qdrant_client()
    ensure_collection_exists(client)
    embeddings = get_embeddings()
    
    return QdrantVectorStore(
        client=client,
        collection_name=COLLECTION_NAME,
        embedding=embeddings
    )
