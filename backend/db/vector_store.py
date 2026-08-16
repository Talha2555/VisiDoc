import logging
import time
from typing import List
from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, VectorParams
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_qdrant import QdrantVectorStore
from langchain_core.documents import Document
from backend.core.config import settings
from tenacity import (
    retry,
    wait_exponential,
    stop_after_attempt,
    retry_if_exception,
    before_sleep_log,
)

logger = logging.getLogger(__name__)

COLLECTION_NAME = "visidoc_chunks"
BATCH_SIZE = 25  # Safe batch size to prevent overwhelming embedding endpoints

def get_qdrant_client() -> QdrantClient:
    if settings.QDRANT_API_KEY == "dummy" or not settings.QDRANT_API_KEY:
        return QdrantClient(url=settings.QDRANT_URL, timeout=30.0)
    return QdrantClient(url=settings.QDRANT_URL, api_key=settings.QDRANT_API_KEY, timeout=30.0)

def get_embeddings() -> GoogleGenerativeAIEmbeddings:
    return GoogleGenerativeAIEmbeddings(
        model="gemini-embedding-2-preview",
        google_api_key=settings.GEMINI_API_KEY
    )

def ensure_collection_exists(client: QdrantClient):
    """Ensure the Qdrant collection exists before writing or querying."""
    if not client.collection_exists(COLLECTION_NAME):
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=3072, distance=Distance.COSINE)  # Gemini embedding-2-preview size is 3072
        )

def is_rate_limit_or_quota_error(exception: BaseException) -> bool:
    """Detects 429, RESOURCE_EXHAUSTED, or quota exceeded errors from Gemini API."""
    err_str = str(exception).lower()
    return (
        "429" in err_str
        or "resource_exhausted" in err_str
        or "quota" in err_str
        or "rate limit" in err_str
        or "too many requests" in err_str
    )

@retry(
    retry=retry_if_exception(is_rate_limit_or_quota_error),
    wait=wait_exponential(multiplier=2, min=5, max=60),
    stop=stop_after_attempt(6),
    before_sleep=before_sleep_log(logger, logging.WARNING),
    reraise=True,
)
def _embed_and_store_batch(vector_store: QdrantVectorStore, batch: List[Document]):
    """Embeds and upserts a single batch of documents with tenacity exponential retry on rate limits."""
    vector_store.add_documents(batch)

def store_chunks_in_qdrant(chunks: List[Document]):
    """
    Embeds and stores chunks in Qdrant with batching, rate-limiting throttle,
    and automatic retry with exponential backoff on 429 quota exhaustion.
    """
    if not chunks:
        return

    client = get_qdrant_client()
    ensure_collection_exists(client)
    embeddings = get_embeddings()
    
    vector_store = QdrantVectorStore(
        client=client,
        collection_name=COLLECTION_NAME,
        embedding=embeddings
    )
    
    total_chunks = len(chunks)
    total_batches = (total_chunks + BATCH_SIZE - 1) // BATCH_SIZE
    logger.info(f"Storing {total_chunks} chunks in Qdrant in {total_batches} batches (batch size: {BATCH_SIZE})...")
    
    for i in range(0, total_chunks, BATCH_SIZE):
        batch = chunks[i:i + BATCH_SIZE]
        batch_num = (i // BATCH_SIZE) + 1
        logger.info(f"Embedding & indexing batch {batch_num}/{total_batches} ({len(batch)} chunks)...")
        
        _embed_and_store_batch(vector_store, batch)
        
        # Inter-batch rate limit throttle to respect 100 req/min free-tier quota
        if i + BATCH_SIZE < total_chunks:
            time.sleep(1.0)
            
    logger.info(f"Successfully stored all {total_chunks} chunks in Qdrant collection '{COLLECTION_NAME}'.")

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
