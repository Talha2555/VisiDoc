import logging
import os
import re
import time
import threading
from typing import List, Optional, Callable
from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, VectorParams
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_qdrant import QdrantVectorStore
from langchain_core.documents import Document
from backend.core.config import settings

logger = logging.getLogger(__name__)

COLLECTION_NAME = "visidoc_chunks"
BATCH_SIZE = 25  # Safe batch size to prevent overwhelming embedding endpoints

# Global serialization lock to prevent concurrent uploads from colliding on free-tier quota
EMBEDDING_CONCURRENCY_LOCK = threading.Lock()


class TokenBucketRateLimiter:
    """
    Thread-safe token bucket rate limiter for Gemini embedding calls.
    Free tier limit is 100 requests/minute.
    Target rate: 75 requests/minute (~1.25 req/sec) with burst capacity of 10 tokens.
    """
    def __init__(self, capacity: float = 10.0, refill_rate: float = 1.25):
        self.capacity = capacity
        self.refill_rate = refill_rate  # tokens per second (1.25 * 60 = 75 req/min)
        self.tokens = capacity
        self.last_update = time.time()
        self.blocked_until = 0.0
        self.lock = threading.Lock()

    def acquire(self, tokens_needed: float = 1.0, on_throttle: Optional[Callable[[float], None]] = None):
        """Proactively wait if bucket is empty or in retry cool-off."""
        with self.lock:
            now = time.time()
            
            # If explicit cool-off from 429 retryDelay is active
            if now < self.blocked_until:
                sleep_dur = self.blocked_until - now
                if on_throttle:
                    try:
                        on_throttle(sleep_dur)
                    except Exception:
                        pass
                logger.info(f"Rate limiter in cool-off; proactively sleeping {sleep_dur:.1f}s...")
                time.sleep(sleep_dur)
                now = time.time()
                self.tokens = self.capacity
                self.last_update = now

            # Replenish tokens based on elapsed time
            elapsed = now - self.last_update
            self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_rate)
            self.last_update = now

            # If not enough tokens, calculate required wait time
            if self.tokens < tokens_needed:
                wait_time = (tokens_needed - self.tokens) / self.refill_rate
                if on_throttle:
                    try:
                        on_throttle(wait_time)
                    except Exception:
                        pass
                logger.info(f"Rate limiter bucket empty; proactively spacing request by {wait_time:.2f}s...")
                time.sleep(wait_time)
                self.tokens = 0.0
                self.last_update = time.time()
            else:
                self.tokens -= tokens_needed

    def record_retry_delay(self, delay_seconds: float):
        """Immediately block the token bucket for the API-specified retryDelay duration."""
        with self.lock:
            now = time.time()
            self.blocked_until = max(self.blocked_until, now + delay_seconds)
            self.tokens = 0.0
            self.last_update = now
            logger.warning(f"Recorded API retryDelay: rate limiter paused for {delay_seconds:.1f}s until {self.blocked_until:.1f}")


# Singleton instance shared across all embedding calls
EMBEDDING_RATE_LIMITER = TokenBucketRateLimiter(capacity=10.0, refill_rate=1.25)


def parse_retry_delay(exception: BaseException) -> Optional[float]:
    """
    Extracts exact retryDelay seconds from Gemini/Google API 429 error response or message.
    Handles JSON details, protobuf error representations, and text patterns.
    """
    if not exception:
        return None
    err_str = str(exception)
    
    # 1. Match "retryDelay": "19s" or "retryDelay": "19.5s" or "retryDelay": 19
    m = re.search(r'["\']?retryDelay["\']?\s*[:=]\s*["\']?(\d+(?:\.\d+)?)s?["\']?', err_str, re.IGNORECASE)
    if m:
        try:
            val = float(m.group(1))
            if val > 0:
                return val
        except (ValueError, TypeError):
            pass

    # 2. Match protobuf retry_delay { seconds: 19 ... }
    m_sec = re.search(r'seconds:\s*(\d+)', err_str)
    if m_sec:
        try:
            val = float(m_sec.group(1))
            if val > 0:
                return val
        except (ValueError, TypeError):
            pass

    # 3. Match "Please retry after: 19s" / "retry after 19s"
    m_after = re.search(r'retry\s+after[:\s]+(\d+(?:\.\d+)?)s?', err_str, re.IGNORECASE)
    if m_after:
        try:
            val = float(m_after.group(1))
            if val > 0:
                return val
        except (ValueError, TypeError):
            pass

    return None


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


def _embed_and_store_batch_with_retry(
    vector_store: QdrantVectorStore, 
    batch: List[Document],
    on_delay: Optional[Callable[[str], None]] = None
):
    """
    Embeds and stores a batch with proactive rate limiting, token spacing,
    and adaptive retry that extracts and obeys the API's exact retryDelay on 429.
    """
    max_attempts = 6
    for attempt in range(1, max_attempts + 1):
        # 1. Proactive Rate Limiting (spaces calls before hitting 429)
        EMBEDDING_RATE_LIMITER.acquire(
            tokens_needed=1.0,
            on_throttle=lambda wait_s: on_delay("Processing is taking a bit longer than usual — finalizing content indexing...") if on_delay and wait_s > 2.0 else None
        )
        
        try:
            vector_store.add_documents(batch)
            return
        except Exception as exc:
            if not is_rate_limit_or_quota_error(exc) or attempt == max_attempts:
                logger.error(f"Embedding batch failed (attempt {attempt}/{max_attempts}): {exc}")
                raise exc
            
            # Extract exact retryDelay if provided by Gemini API
            api_delay = parse_retry_delay(exc)
            if api_delay:
                sleep_dur = api_delay + 1.0  # Add 1.0s safety margin
                logger.warning(f"429 Quota Exceeded on embedding batch (attempt {attempt}/{max_attempts}). API requested retryDelay: {api_delay}s. Sleeping {sleep_dur:.1f}s...")
            else:
                sleep_dur = min(4.0 * (2 ** (attempt - 1)), 60.0)
                logger.warning(f"429 Quota Exceeded on embedding batch (attempt {attempt}/{max_attempts}). No retryDelay found; falling back to backoff {sleep_dur:.1f}s...")

            # Update rate limiter so all subsequent requests pause for the cool-off duration
            EMBEDDING_RATE_LIMITER.record_retry_delay(sleep_dur)
            
            if on_delay:
                try:
                    on_delay("Processing is taking a bit longer than usual — finalizing content indexing...")
                except Exception:
                    pass
                
            time.sleep(sleep_dur)


def store_chunks_in_qdrant(chunks: List[Document], on_delay: Optional[Callable[[str], None]] = None):
    """
    Embeds and stores chunks in Qdrant with:
    1. Global concurrency lock (serializes multiple simultaneous document uploads).
    2. Proactive token-bucket rate limiting (spaces requests to stay within 100 req/min free tier).
    3. Adaptive retry that extracts and obeys the API's exact retryDelay on 429 errors.
    4. Optional non-technical status notification on extended delay.
    """
    if not chunks:
        return

    # Acquire global lock so concurrent uploads queue cleanly without quota collision
    with EMBEDDING_CONCURRENCY_LOCK:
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
            
            _embed_and_store_batch_with_retry(vector_store, batch, on_delay=on_delay)
            
            # Smooth inter-batch spacing
            if i + BATCH_SIZE < total_chunks:
                time.sleep(0.5)
                
        logger.info(f"Successfully stored all {total_chunks} chunks in Qdrant collection '{COLLECTION_NAME}'.")


_GLOBAL_VECTOR_STORE: Optional[QdrantVectorStore] = None

def get_vector_store() -> QdrantVectorStore:
    """Returns the cached LangChain QdrantVectorStore instance for querying."""
    global _GLOBAL_VECTOR_STORE
    if _GLOBAL_VECTOR_STORE is not None:
        return _GLOBAL_VECTOR_STORE

    client = get_qdrant_client()
    ensure_collection_exists(client)
    embeddings = get_embeddings()
    
    _GLOBAL_VECTOR_STORE = QdrantVectorStore(
        client=client,
        collection_name=COLLECTION_NAME,
        embedding=embeddings,
        validate_collection_config=False
    )
    return _GLOBAL_VECTOR_STORE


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
