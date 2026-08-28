import asyncio
import uuid
import json
import os
import sys
import unittest
from unittest.mock import patch, MagicMock

# Set up path to include root
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from langchain_core.documents import Document as LangchainDocument
from backend.db.session import AsyncSessionLocal, engine
from backend.db.models import User, Document, ProcessingStatus
from backend.api.upload import process_document_background


class TestPartialIngestion(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.db = AsyncSessionLocal()
        # Find or create a test user
        result = await self.db.execute(User.__table__.select().limit(1))
        row = result.first()
        if row:
            self.user_id = row.id
        else:
            self.user_id = uuid.uuid4()
            test_user = User(
                id=self.user_id,
                email=f"test_{uuid.uuid4().hex[:8]}@example.com",
                hashed_password="mockpassword"
            )
            self.db.add(test_user)
            await self.db.commit()

    async def asyncTearDown(self):
        await self.db.close()
        await engine.dispose()

    @patch("backend.api.upload.get_storage")
    @patch("backend.pipelines.video_pipeline.process_video")
    @patch("backend.api.upload.store_chunks_in_qdrant")
    @patch("backend.api.upload.generate_suggested_queries")
    async def test_video_partial_ingestion_on_audio_failure(
        self, mock_suggest, mock_store, mock_process_video, mock_get_storage
    ):
        """
        Test that a video with failed audio transcription but successful keyframes
        results in status='partial' with structured error_details in PostgreSQL.
        """
        # 1. Create a mock document in DB
        doc_id = str(uuid.uuid4())
        doc = Document(
            id=uuid.UUID(doc_id),
            user_id=self.user_id,
            filename="demo_presentation.mp4",
            modality="video",
            status="processing"
        )
        self.db.add(doc)
        await self.db.commit()

        # 2. Mock storage local filepath
        mock_storage_instance = MagicMock()
        mock_get_storage.return_value = mock_storage_instance
        
        class MockFileContext:
            def __enter__(self):
                return "dummy_path/demo_presentation.mp4"
            def __exit__(self, exc_type, exc_val, exc_tb):
                pass
                
        mock_storage_instance.get_local_filepath.return_value = MockFileContext()

        # 3. Mock video processing returning keyframe chunks AND an audio error
        sample_keyframe_chunk = LangchainDocument(
            page_content="Slide 1: Transformers Architecture Overview",
            metadata={"document_id": doc_id, "type": "video_frame", "timestamp_sec": 15.0}
        )
        simulated_errors = ["Audio transcription failed: (401) Invalid API Key"]
        mock_process_video.return_value = ([sample_keyframe_chunk], simulated_errors)
        mock_suggest.return_value = ["What architecture is shown on Slide 1?"]

        # 4. Run background processing
        await process_document_background(doc_id, ".mp4")

        # 5. Fetch updated document from DB
        await self.db.refresh(doc)
        updated_doc = doc
        self.assertIsNotNone(updated_doc)
        
        # Assertions
        print(f"\n[TEST RESULT] Document Status: {updated_doc.status}")
        print(f"[TEST RESULT] Error Details: {updated_doc.error_details}")
        
        self.assertEqual(updated_doc.status, "partial")
        self.assertIsNotNone(updated_doc.error_details)
        
        parsed_errors = json.loads(updated_doc.error_details)
        self.assertIsInstance(parsed_errors, list)
        self.assertIn("Audio transcription failed: (401) Invalid API Key", parsed_errors[0])
        
        # Clean up
        await self.db.delete(updated_doc)
        await self.db.commit()

    @patch("backend.api.upload.get_storage")
    @patch("backend.api.upload.extract_text_from_pdf")
    @patch("backend.api.upload.classify_image")
    @patch("backend.api.upload.process_image_with_vision")
    @patch("backend.api.upload.chunk_text_blocks")
    @patch("backend.api.upload.store_chunks_in_qdrant")
    @patch("backend.api.upload.generate_suggested_queries")
    async def test_pdf_partial_ingestion_on_vision_failure(
        self, mock_suggest, mock_store, mock_chunk, mock_vision, mock_classify, mock_extract_pdf, mock_get_storage
    ):
        """
        Test that a PDF with successful text extraction but 1 failed figure vision call
        results in status='partial' with the exact error details stored.
        """
        doc_id = str(uuid.uuid4())
        doc = Document(
            id=uuid.UUID(doc_id),
            user_id=self.user_id,
            filename="research_paper.pdf",
            modality="pdf",
            status="processing"
        )
        self.db.add(doc)
        await self.db.commit()

        mock_storage_instance = MagicMock()
        mock_get_storage.return_value = mock_storage_instance
        
        class MockFileContext:
            def __enter__(self):
                return "dummy_path/research_paper.pdf"
            def __exit__(self, exc_type, exc_val, exc_tb):
                pass
                
        mock_storage_instance.get_local_filepath.return_value = MockFileContext()

        # Extracted blocks: 1 text block and 1 image block
        mock_extract_pdf.return_value = [
            {"type": "text", "text": "This paper presents multi-head attention mechanism.", "page_number": 1},
            {"type": "image", "image_bytes": b"fake_bytes", "ext": "png", "page_number": 2}
        ]
        mock_classify.return_value = "figure"
        mock_vision.side_effect = Exception("429 Resource Exhausted / Quota Limit")
        
        text_chunk = LangchainDocument(
            page_content="This paper presents multi-head attention mechanism.",
            metadata={"document_id": doc_id, "page_number": 1, "type": "text"}
        )
        mock_chunk.return_value = [text_chunk]
        mock_suggest.return_value = ["What mechanism is presented?"]

        # Run background processing
        await process_document_background(doc_id, ".pdf")

        # Fetch and verify
        await self.db.refresh(doc)
        updated_doc = doc
        self.assertIsNotNone(updated_doc)
        
        print(f"\n[TEST RESULT] PDF Document Status: {updated_doc.status}")
        print(f"[TEST RESULT] PDF Error Details: {updated_doc.error_details}")
        
        self.assertEqual(updated_doc.status, "partial")
        parsed_errors = json.loads(updated_doc.error_details)
        self.assertTrue(any("Page 2 figure vision analysis failed" in err for err in parsed_errors))

        # Clean up
        await self.db.delete(updated_doc)
        await self.db.commit()

    @patch("backend.api.upload.get_storage")
    @patch("backend.pipelines.audio_pipeline.process_audio")
    async def test_standalone_audio_failure_stores_error_details(
        self, mock_process_audio, mock_get_storage
    ):
        """
        Test that a standalone audio file failing transcription results in status='failed'
        and structured error details recorded in PostgreSQL.
        """
        doc_id = str(uuid.uuid4())
        doc = Document(
            id=uuid.UUID(doc_id),
            user_id=self.user_id,
            filename="podcast_interview.mp3",
            modality="audio",
            status="processing"
        )
        self.db.add(doc)
        await self.db.commit()

        mock_storage_instance = MagicMock()
        mock_get_storage.return_value = mock_storage_instance
        
        class MockFileContext:
            def __enter__(self):
                return "dummy_path/podcast_interview.mp3"
            def __exit__(self, exc_type, exc_val, exc_tb):
                pass
                
        mock_storage_instance.get_local_filepath.return_value = MockFileContext()
        mock_process_audio.side_effect = Exception("Whisper API error: (401) Invalid API Key")

        # Run background processing
        await process_document_background(doc_id, ".mp3")

        # Fetch and verify
        await self.db.refresh(doc)
        updated_doc = doc
        self.assertIsNotNone(updated_doc)

        print(f"\n[TEST RESULT] Standalone Audio Status: {updated_doc.status}")
        print(f"[TEST RESULT] Standalone Audio Error Details: {updated_doc.error_details}")

        self.assertEqual(updated_doc.status, "failed")
        self.assertIsNotNone(updated_doc.error_details)
        parsed_errors = json.loads(updated_doc.error_details)
        self.assertIsInstance(parsed_errors, list)
        self.assertTrue(any("Audio transcription failed" in err for err in parsed_errors))

        # Clean up
        await self.db.delete(updated_doc)
        await self.db.commit()

    @patch("backend.api.upload.get_storage")
    @patch("backend.api.upload.classify_image")
    @patch("backend.api.upload.process_image_with_vision")
    @patch("builtins.open", create=True)
    async def test_standalone_image_failure_stores_error_details(
        self, mock_open_file, mock_vision, mock_classify, mock_get_storage
    ):
        """
        Test that a direct image upload failing vision summary results in status='failed'
        and structured error details recorded in PostgreSQL.
        """
        doc_id = str(uuid.uuid4())
        doc = Document(
            id=uuid.UUID(doc_id),
            user_id=self.user_id,
            filename="system_architecture.png",
            modality="image",
            status="processing"
        )
        self.db.add(doc)
        await self.db.commit()

        mock_storage_instance = MagicMock()
        mock_get_storage.return_value = mock_storage_instance
        
        class MockFileContext:
            def __enter__(self):
                return "dummy_path/system_architecture.png"
            def __exit__(self, exc_type, exc_val, exc_tb):
                pass
                
        mock_storage_instance.get_local_filepath.return_value = MockFileContext()
        mock_classify.return_value = "figure"
        mock_vision.side_effect = Exception("Gemini Vision 429 Resource Exhausted")
        
        mock_file = MagicMock()
        mock_file.read.return_value = b"fake_png_bytes"
        mock_open_file.return_value.__enter__.return_value = mock_file

        # Run background processing
        await process_document_background(doc_id, ".png")

        # Fetch and verify
        await self.db.refresh(doc)
        updated_doc = doc
        self.assertIsNotNone(updated_doc)

        print(f"\n[TEST RESULT] Standalone Image Status: {updated_doc.status}")
        print(f"[TEST RESULT] Standalone Image Error Details: {updated_doc.error_details}")

        self.assertEqual(updated_doc.status, "failed")
        self.assertIsNotNone(updated_doc.error_details)
        parsed_errors = json.loads(updated_doc.error_details)
        self.assertIsInstance(parsed_errors, list)
        self.assertTrue(any("Image vision analysis failed" in err for err in parsed_errors))

        # Clean up
        await self.db.delete(updated_doc)
        await self.db.commit()


if __name__ == "__main__":
    unittest.main()
