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

# Payload fields that require explicit indexes for filtering (critical for Qdrant Cloud)
REQUIRED_PAYLOAD_INDEXES = {
    "metadata.document_id": "keyword",
    "metadata.type": "keyword",
    "metadata.source_doc_id": "keyword",
    "metadata.image_id": "keyword",
    "metadata.page_number": "integer",
    "metadata.timestamp": "float",
}

def ensure_collection_exists(client: QdrantClient):
    """Ensure the Qdrant collection and required payload indexes exist before writing or querying."""
    if not client.collection_exists(COLLECTION_NAME):
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=3072, distance=Distance.COSINE)  # Gemini embedding-2-preview size is 3072
        )
        logger.info(f"Created Qdrant collection '{COLLECTION_NAME}'.")

    # Ensure payload indexes exist for filtered fields (required by Qdrant Cloud)
    try:
        collection_info = client.get_collection(COLLECTION_NAME)
        existing_indexes = getattr(collection_info, "payload_schema", {}) or {}
        for field_name, field_schema in REQUIRED_PAYLOAD_INDEXES.items():
            if field_name not in existing_indexes:
                try:
                    logger.info(f"Creating payload index for '{field_name}' ({field_schema}) on collection '{COLLECTION_NAME}'...")
                    client.create_payload_index(
                        collection_name=COLLECTION_NAME,
                        field_name=field_name,
                        field_schema=field_schema,
                    )
                    logger.info(f"Payload index '{field_name}' created successfully.")
                except Exception as idx_err:
                    err_str = str(idx_err).lower()
                    if "already exists" in err_str or "already indexed" in err_str or "conflict" in err_str:
                        logger.debug(f"Payload index for '{field_name}' already exists: {idx_err}")
                    else:
                        logger.warning(f"Failed to create payload index for '{field_name}': {idx_err}")
    except Exception as e:
        logger.warning(f"Error while inspecting collection '{COLLECTION_NAME}' for payload indexes: {e}")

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

def get_document_image_ids(document_id: str) -> List[dict]:
    """Find all image/frame docstore references for a given document in Qdrant."""
    from qdrant_client.http import models as qmodels
    client = get_qdrant_client()
    if not client.collection_exists(COLLECTION_NAME):
        return []
    
    image_files = []
    try:
        offset = None
        while True:
            records, next_offset = client.scroll(
                collection_name=COLLECTION_NAME,
                scroll_filter=qmodels.Filter(
                    must=[
                        qmodels.FieldCondition(
                            key="metadata.document_id",
                            match=qmodels.MatchValue(value=document_id)
                        )
                    ]
                ),
                limit=100,
                with_payload=True,
                offset=offset,
            )
            for rec in records:
                payload = rec.payload or {}
                meta = payload.get("metadata", {})
                image_id = meta.get("image_id")
                ext = meta.get("ext", "png")
                if image_id:
                    image_files.append({"image_id": image_id, "ext": ext})
            if next_offset is None:
                break
            offset = next_offset
    except Exception as e:
        logger.warning(f"Error querying image_ids from Qdrant for document {document_id}: {e}")
    return image_files

def delete_document_chunks(document_id: str):
    """Deletes all vector chunks belonging to a document_id from Qdrant."""
    from qdrant_client.http import models as qmodels
    client = get_qdrant_client()
    if not client.collection_exists(COLLECTION_NAME):
        return
    try:
        client.delete(
            collection_name=COLLECTION_NAME,
            points_selector=qmodels.FilterSelector(
                filter=qmodels.Filter(
                    must=[
                        qmodels.FieldCondition(
                            key="metadata.document_id",
                            match=qmodels.MatchValue(value=document_id)
                        )
                    ]
                )
            )
        )
        logger.info(f"Deleted vector chunks for document {document_id} from Qdrant.")
    except Exception as e:
        logger.warning(f"Error deleting chunks from Qdrant for document {document_id}: {e}")

