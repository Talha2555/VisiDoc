import time
import threading
import unittest
from unittest.mock import patch, MagicMock
from langchain_core.documents import Document

from backend.db.vector_store import (
    parse_retry_delay,
    TokenBucketRateLimiter,
    EMBEDDING_CONCURRENCY_LOCK,
    store_chunks_in_qdrant,
)


class TestEmbeddingRateLimiter(unittest.TestCase):

    def test_parse_retry_delay_formats(self):
        """Verify retryDelay parsing across various Google/Gemini 429 error formats."""
        # Format 1: JSON payload with retryDelay string
        err1 = Exception('Resource has been exhausted. Violations: {"error": {"details": [{"retryDelay": "19s"}]}}')
        self.assertEqual(parse_retry_delay(err1), 19.0)

        # Format 2: JSON payload with float seconds
        err2 = Exception('{"retryDelay": "24.5s"}')
        self.assertEqual(parse_retry_delay(err2), 24.5)

        # Format 3: Protobuf text format
        err3 = Exception('429 ResourceExhausted: retry_delay { seconds: 35 nanos: 0 }')
        self.assertEqual(parse_retry_delay(err3), 35.0)

        # Format 4: Human-readable retry after message
        err4 = Exception('Please retry after: 12s')
        self.assertEqual(parse_retry_delay(err4), 12.0)

        # Format 5: Generic error without delay info
        err5 = Exception('429 ResourceExhausted: quota exceeded')
        self.assertIsNone(parse_retry_delay(err5))

    def test_token_bucket_proactive_throttling(self):
        """Verify token bucket rate limiter calculates wait times and replenishes."""
        limiter = TokenBucketRateLimiter(capacity=2.0, refill_rate=10.0)  # 10 tokens/sec
        
        # Acquire available tokens
        limiter.acquire(1.0)
        limiter.acquire(1.0)
        self.assertLessEqual(limiter.tokens, 0.1)

        # Acquiring another token should sleep ~0.1s
        t0 = time.time()
        limiter.acquire(1.0)
        elapsed = time.time() - t0
        self.assertGreaterEqual(elapsed, 0.08)

    def test_token_bucket_record_retry_delay(self):
        """Verify recording a 429 retryDelay blocks subsequent requests."""
        limiter = TokenBucketRateLimiter(capacity=5.0, refill_rate=10.0)
        limiter.record_retry_delay(0.2)  # 200ms pause

        t0 = time.time()
        limiter.acquire(1.0)
        elapsed = time.time() - t0
        self.assertGreaterEqual(elapsed, 0.18)

    @patch("backend.db.vector_store.get_qdrant_client")
    @patch("backend.db.vector_store.ensure_collection_exists")
    @patch("backend.db.vector_store.get_embeddings")
    @patch("backend.db.vector_store.QdrantVectorStore")
    def test_concurrency_lock_serializes_calls(
        self, mock_qdrant_vs_class, mock_get_embeddings, mock_ensure, mock_get_client
    ):
        """Verify EMBEDDING_CONCURRENCY_LOCK serializes concurrent store_chunks_in_qdrant calls."""
        mock_vs = MagicMock()
        mock_qdrant_vs_class.return_value = mock_vs
        
        active_calls = 0
        max_concurrent_calls = 0
        call_lock = threading.Lock()

        def slow_add_documents(batch):
            nonlocal active_calls, max_concurrent_calls
            with call_lock:
                active_calls += 1
                if active_calls > max_concurrent_calls:
                    max_concurrent_calls = active_calls
            time.sleep(0.05)
            with call_lock:
                active_calls -= 1

        mock_vs.add_documents.side_effect = slow_add_documents

        chunks1 = [Document(page_content=f"Doc 1 chunk {i}") for i in range(5)]
        chunks2 = [Document(page_content=f"Doc 2 chunk {i}") for i in range(5)]

        t1 = threading.Thread(target=store_chunks_in_qdrant, args=(chunks1,))
        t2 = threading.Thread(target=store_chunks_in_qdrant, args=(chunks2,))

        t1.start()
        t2.start()
        t1.join()
        t2.join()

        # Because of EMBEDDING_CONCURRENCY_LOCK, max_concurrent_calls must NEVER exceed 1
        self.assertEqual(max_concurrent_calls, 1)


if __name__ == "__main__":
    unittest.main()
