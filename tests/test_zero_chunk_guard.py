import asyncio
import uuid
import json
import unittest
from unittest.mock import patch, MagicMock

from backend.db.session import AsyncSessionLocal
from backend.db.models import User, Document
from backend.api.chat import run_chat_pipeline


class TestZeroChunkGuard(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        async with AsyncSessionLocal() as db:
            res = await db.execute(User.__table__.select().limit(1))
            row = res.first()
            if row:
                self.user_id = row.id
            else:
                self.user_id = uuid.uuid4()
                db.add(User(id=self.user_id, email="guard_test@example.com", hashed_password="password"))
                await db.commit()

        self.doc_id = str(uuid.uuid4())
        async with AsyncSessionLocal() as db:
            self.test_doc = Document(
                id=uuid.UUID(self.doc_id),
                user_id=self.user_id,
                filename="desynced_document.pdf",
                modality="pdf",
                status="ready"  # Initially claimed ready, but 0 chunks exist
            )
            db.add(self.test_doc)
            await db.commit()

    async def asyncTearDown(self):
        async with AsyncSessionLocal() as db:
            d = await db.get(Document, uuid.UUID(self.doc_id))
            if d:
                await db.delete(d)
                await db.commit()

    async def test_zero_chunk_guard_updates_status_and_prompts_retry(self):
        """Verify querying a ready document with 0 chunks marks it failed and prompts retry."""
        meta_map = {self.doc_id: {"filename": "desynced_document.pdf", "modality": "pdf"}}
        
        answer, citations, contexts = await run_chat_pipeline(
            document_ids=[self.doc_id],
            query="What is in this document?",
            user_id=str(self.user_id),
            doc_metadata_map=meta_map,
            bypass_cache=True
        )

        # 1. Answer should instruct the user to retry ingestion
        self.assertIn("Retry Ingestion", answer)
        self.assertEqual(citations, [])
        self.assertEqual(contexts, [])

        # 2. Document in Postgres must now be marked 'failed' with structured error
        async with AsyncSessionLocal() as db:
            doc = await db.get(Document, uuid.UUID(self.doc_id))
            self.assertEqual(doc.status, "failed")
            self.assertIsNotNone(doc.error_details)
            errs = json.loads(doc.error_details)
            self.assertTrue(any("out of sync" in e.lower() or "retry ingestion" in e.lower() for e in errs))


if __name__ == "__main__":
    unittest.main()
