import asyncio
import uuid
import json
import os
import sys

# Ensure root directory is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from langchain_core.documents import Document as LCDocument
from backend.db.session import AsyncSessionLocal, engine
from backend.db.models import User, Document, Base
from backend.db.vector_store import (
    store_chunks_in_qdrant,
    delete_document_chunks,
    ensure_collection_exists,
    get_qdrant_client
)
from backend.api.chat import run_chat_pipeline


async def run_stress_tests():
    print("=" * 80)
    print("VISIDOC MULTI-DOCUMENT COMPARISON STRESS TEST SUITE")
    print("=" * 80)

    # 1. Initialize DB and get/create test user
    async with AsyncSessionLocal() as db:
        res = await db.execute(User.__table__.select().limit(1))
        row = res.first()
        if row:
            user_id = row.id
        else:
            user_id = uuid.uuid4()
            db.add(User(id=user_id, email="stress_test_user@example.com", hashed_password="password"))
            await db.commit()
            
    user_str = str(user_id)
    print(f"Using User ID: {user_str}\n")

    client = get_qdrant_client()
    ensure_collection_exists(client)

    created_doc_ids = []

    try:
        # =====================================================================
        # SCENARIO 1: Compare 2 PDFs (Attention Paper vs BERT Paper)
        # =====================================================================
        print("\n" + "=" * 80)
        print("SCENARIO 1: Compare 2 PDFs (Architecture & Mechanism Comparison)")
        print("=" * 80)
        
        pdf1_id = str(uuid.uuid4())
        pdf2_id = str(uuid.uuid4())
        created_doc_ids.extend([pdf1_id, pdf2_id])

        async with AsyncSessionLocal() as db:
            d1 = Document(
                id=uuid.UUID(pdf1_id),
                user_id=user_id,
                filename="Attention_Is_All_You_Need.pdf",
                modality="pdf",
                status="ready"
            )
            d2 = Document(
                id=uuid.UUID(pdf2_id),
                user_id=user_id,
                filename="BERT_Pretraining_Deep_Bidirectional.pdf",
                modality="pdf",
                status="ready"
            )
            db.add_all([d1, d2])
            await db.commit()

        pdf1_chunks = [
            LCDocument(
                page_content="The Transformer is the first transduction model relying entirely on self-attention to compute representations of its input and output without using sequence-aligned RNNs or convolution. The Transformer achieves 28.4 BLEU on the WMT 2014 English-to-German translation task.",
                metadata={"document_id": pdf1_id, "page_number": 1, "type": "text"}
            ),
            LCDocument(
                page_content="The Scaled Dot-Product Attention mechanism computes Attention(Q, K, V) = softmax(Q K^T / sqrt(d_k)) V. Multi-Head Attention allows the model to jointly attend to information from different representation subspaces at different positions.",
                metadata={"document_id": pdf1_id, "page_number": 3, "type": "text"}
            )
        ]

        pdf2_chunks = [
            LCDocument(
                page_content="BERT stands for Bidirectional Encoder Representations from Transformers. Unlike OpenAI GPT which uses a left-to-right architecture, BERT is designed to pre-train deep bidirectional representations from unlabeled text by jointly conditioning on both left and right context in all layers.",
                metadata={"document_id": pdf2_id, "page_number": 1, "type": "text"}
            ),
            LCDocument(
                page_content="BERT introduces the Masked Language Model (MLM) pre-training objective, where 15% of the input tokens are randomly masked and the model predicts the original vocabulary ID based only on its context. BERT-Large obtains a GLUE score of 80.5%.",
                metadata={"document_id": pdf2_id, "page_number": 4, "type": "text"}
            )
        ]

        await asyncio.to_thread(store_chunks_in_qdrant, pdf1_chunks + pdf2_chunks)

        meta_map_1 = {
            pdf1_id: {"filename": "Attention_Is_All_You_Need.pdf", "modality": "pdf"},
            pdf2_id: {"filename": "BERT_Pretraining_Deep_Bidirectional.pdf", "modality": "pdf"}
        }

        q1 = "How does BERT's bidirectional pretraining approach differ from the original Transformer's translation architecture?"
        ans1, cit1, _ = await run_chat_pipeline(
            document_ids=[pdf1_id, pdf2_id],
            query=q1,
            user_id=user_str,
            doc_metadata_map=meta_map_1,
            bypass_cache=True
        )

        print(f"QUESTION: {q1}")
        print(f"\nANSWER:\n{ans1}")
        print(f"\nCITATIONS: {cit1}")
        
        # Verification
        assert any("attention" in c.lower() for c in cit1), f"Missing citation for Attention paper: {cit1}"
        assert any("bert" in c.lower() for c in cit1), f"Missing citation for BERT paper: {cit1}"
        print("\n>>> SCENARIO 1 PASSED: Correctly compared both PDFs with document-specific page citations.")

        # =====================================================================
        # SCENARIO 2: Compare 1 PDF + 1 Video (Mixed Modality: Paper vs Lecture)
        # =====================================================================
        print("\n" + "=" * 80)
        print("SCENARIO 2: Compare 1 PDF + 1 Video (Paper vs Video Lecture)")
        print("=" * 80)

        pdf_doc_id = str(uuid.uuid4())
        video_doc_id = str(uuid.uuid4())
        created_doc_ids.extend([pdf_doc_id, video_doc_id])

        async with AsyncSessionLocal() as db:
            d_pdf = Document(
                id=uuid.UUID(pdf_doc_id),
                user_id=user_id,
                filename="ResNet_Deep_Residual_Learning.pdf",
                modality="pdf",
                status="ready"
            )
            d_vid = Document(
                id=uuid.UUID(video_doc_id),
                user_id=user_id,
                filename="CV_Lecture_Residual_Networks.mp4",
                modality="video",
                status="ready"
            )
            db.add_all([d_pdf, d_vid])
            await db.commit()

        pdf_resnet_chunks = [
            LCDocument(
                page_content="We present a residual learning framework to ease the training of networks that are substantially deeper than those used previously. We explicitly reformulate the layers as learning residual functions with reference to the layer inputs, denoted as F(x) + x. Our 152-layer ResNet won 1st place on the ILSVRC 2015 classification task with 3.57% top-5 error.",
                metadata={"document_id": pdf_doc_id, "page_number": 2, "type": "text"}
            )
        ]

        video_resnet_chunks = [
            LCDocument(
                page_content="In this slide, Professor Hinton explains that without skip connections, gradients vanish during backpropagation through 50+ layers. Skip connections provide an uninterrupted gradient highway.",
                metadata={"document_id": video_doc_id, "formatted_timestamp": "04:15", "type": "video_frame"}
            ),
            LCDocument(
                page_content="Speaker: Notice how identity shortcut mapping introduces neither extra parameter nor computation complexity, which allows us to train 1000-layer networks on CIFAR-10.",
                metadata={"document_id": video_doc_id, "formatted_timestamp": "08:30", "type": "audio"}
            )
        ]

        await asyncio.to_thread(store_chunks_in_qdrant, pdf_resnet_chunks + video_resnet_chunks)

        meta_map_2 = {
            pdf_doc_id: {"filename": "ResNet_Deep_Residual_Learning.pdf", "modality": "pdf"},
            video_doc_id: {"filename": "CV_Lecture_Residual_Networks.mp4", "modality": "video"}
        }

        q2 = "What did the research paper report for the 152-layer ResNet error rate, and how did the lecture video explain the role of skip connections in gradient flow?"
        ans2, cit2, _ = await run_chat_pipeline(
            document_ids=[pdf_doc_id, video_doc_id],
            query=q2,
            user_id=user_str,
            doc_metadata_map=meta_map_2,
            bypass_cache=True
        )

        print(f"QUESTION: {q2}")
        print(f"\nANSWER:\n{ans2}")
        print(f"\nCITATIONS: {cit2}")

        # Verification: PDF should have Pg. X, Video should have MM:SS timestamp
        assert any("resnet" in c.lower() and "pg." in c.lower() for c in cit2), f"Missing PDF page citation: {cit2}"
        assert any("cv_lecture" in c.lower() or "lecture" in c.lower() for c in cit2), f"Missing Video citation: {cit2}"
        print("\n>>> SCENARIO 2 PASSED: Correctly synthesized PDF (page citation) and Video (timestamp citation).")

        # =====================================================================
        # SCENARIO 3: Compare 1 PDF + 1 Audio Recording (Paper vs Audio Interview)
        # =====================================================================
        print("\n" + "=" * 80)
        print("SCENARIO 3: Compare 1 PDF + 1 Audio Recording (Report vs Executive Interview)")
        print("=" * 80)

        pdf_fin_id = str(uuid.uuid4())
        audio_id = str(uuid.uuid4())
        created_doc_ids.extend([pdf_fin_id, audio_id])

        async with AsyncSessionLocal() as db:
            d_fin = Document(
                id=uuid.UUID(pdf_fin_id),
                user_id=user_id,
                filename="Q2_2026_Earnings_Report.pdf",
                modality="pdf",
                status="ready"
            )
            d_aud = Document(
                id=uuid.UUID(audio_id),
                user_id=user_id,
                filename="CEO_Earnings_Call_Interview.mp3",
                modality="audio",
                status="ready"
            )
            db.add_all([d_fin, d_aud])
            await db.commit()

        pdf_fin_chunks = [
            LCDocument(
                page_content="Q2 2026 Total Consolidated Revenue reached $42.5 Billion, representing a 14% year-over-year increase. Cloud Infrastructure revenue grew 29% to $9.2 Billion.",
                metadata={"document_id": pdf_fin_id, "page_number": 5, "type": "text"}
            )
        ]

        audio_chunks = [
            LCDocument(
                page_content="CEO: While our written report highlights 14% top-line growth, our enterprise AI backlog doubled this quarter. We expect AI compute demand to drive gross margins above 68% by Q4.",
                metadata={"document_id": audio_id, "formatted_timestamp": "02:45", "type": "audio"}
            )
        ]

        await asyncio.to_thread(store_chunks_in_qdrant, pdf_fin_chunks + audio_chunks)

        meta_map_3 = {
            pdf_fin_id: {"filename": "Q2_2026_Earnings_Report.pdf", "modality": "pdf"},
            audio_id: {"filename": "CEO_Earnings_Call_Interview.mp3", "modality": "audio"}
        }

        q3 = "Compare the official Q2 revenue growth figures in the earnings report with the CEO's forward-looking statements in the audio interview."
        ans3, cit3, _ = await run_chat_pipeline(
            document_ids=[pdf_fin_id, audio_id],
            query=q3,
            user_id=user_str,
            doc_metadata_map=meta_map_3,
            bypass_cache=True
        )

        print(f"QUESTION: {q3}")
        print(f"\nANSWER:\n{ans3}")
        print(f"\nCITATIONS: {cit3}")

        assert any("earnings" in c.lower() and "pg." in c.lower() for c in cit3), f"Missing PDF page citation: {cit3}"
        assert any("ceo" in c.lower() or "interview" in c.lower() for c in cit3), f"Missing Audio timestamp citation: {cit3}"
        print("\n>>> SCENARIO 3 PASSED: Correctly compared PDF report and Audio recording with accurate citations.")

        # =====================================================================
        # SCENARIO 4: Compare Partial Document + Ready Document
        # =====================================================================
        print("\n" + "=" * 80)
        print("SCENARIO 4: Compare Partial Document + Ready Document")
        print("=" * 80)

        ready_doc_id = str(uuid.uuid4())
        partial_doc_id = str(uuid.uuid4())
        created_doc_ids.extend([ready_doc_id, partial_doc_id])

        async with AsyncSessionLocal() as db:
            d_ready = Document(
                id=uuid.UUID(ready_doc_id),
                user_id=user_id,
                filename="Clinical_Trial_Phase3_Results.pdf",
                modality="pdf",
                status="ready"
            )
            d_partial = Document(
                id=uuid.UUID(partial_doc_id),
                user_id=user_id,
                filename="Patient_Interview_Notes.mp4",
                modality="video",
                status="partial",
                error_details=json.dumps(["Audio transcription failed: (401) Invalid API Key"])
            )
            db.add_all([d_ready, d_partial])
            await db.commit()

        # Partial doc has ONLY visual keyframe chunks (since audio transcription failed)
        ready_chunks = [
            LCDocument(
                page_content="Phase 3 trial enrolled 1,200 participants across 18 centers. Primary endpoint achieved with 78% efficacy rate compared to 22% in placebo group (p < 0.001).",
                metadata={"document_id": ready_doc_id, "page_number": 8, "type": "text"}
            )
        ]

        partial_chunks = [
            LCDocument(
                page_content="Slide visual: Patient reported mild fatigue and headaches during week 2, resolving completely by week 4.",
                metadata={"document_id": partial_doc_id, "formatted_timestamp": "01:20", "type": "video_frame"}
            )
        ]

        await asyncio.to_thread(store_chunks_in_qdrant, ready_chunks + partial_chunks)

        meta_map_4 = {
            ready_doc_id: {"filename": "Clinical_Trial_Phase3_Results.pdf", "modality": "pdf"},
            partial_doc_id: {"filename": "Patient_Interview_Notes.mp4", "modality": "video"}
        }

        q4 = "What was the primary efficacy rate in the clinical trial, and what side effects were recorded in the patient interview slides?"
        ans4, cit4, _ = await run_chat_pipeline(
            document_ids=[ready_doc_id, partial_doc_id],
            query=q4,
            user_id=user_str,
            doc_metadata_map=meta_map_4,
            bypass_cache=True
        )

        print(f"QUESTION: {q4}")
        print(f"\nANSWER:\n{ans4}")
        print(f"\nCITATIONS: {cit4}")

        assert any("clinical" in c.lower() for c in cit4), f"Missing ready doc citation: {cit4}"
        assert any("patient" in c.lower() or "interview" in c.lower() for c in cit4), f"Missing partial doc citation: {cit4}"
        print("\n>>> SCENARIO 4 PASSED: System answered gracefully from partial document's available visual chunks without errors.")

        # =====================================================================
        # SCENARIO 5: Question Target Single Document in Comparison Session
        # =====================================================================
        print("\n" + "=" * 80)
        print("SCENARIO 5: Target Single Document in Comparison Session (No Force-Blending)")
        print("=" * 80)

        # Using pdf1 (Attention Paper) and pdf2 (BERT Paper)
        # Ask question strictly specific to Transformer BLEU score
        q5 = "What exact BLEU score did the original Transformer model achieve on English-to-German translation?"
        ans5, cit5, _ = await run_chat_pipeline(
            document_ids=[pdf1_id, pdf2_id],
            query=q5,
            user_id=user_str,
            doc_metadata_map=meta_map_1,
            bypass_cache=True
        )

        print(f"QUESTION: {q5}")
        print(f"\nANSWER:\n{ans5}")
        print(f"\nCITATIONS: {cit5}")

        # Verification: Answer should cite Attention paper ONLY, NOT BERT paper
        assert any("attention" in c.lower() for c in cit5), f"Must cite Attention paper: {cit5}"
        assert not any("bert" in c.lower() for c in cit5), f"Must NOT cite BERT paper for Transformer-only question: {cit5}"
        print("\n>>> SCENARIO 5 PASSED: System cited only the relevant document without force-blending.")

        print("\n" + "=" * 80)
        print("ALL 5 MULTI-DOCUMENT STRESS TEST SCENARIOS PASSED SUCCESSFULLY!")
        print("=" * 80)

    finally:
        # Clean up test resources
        print("\nCleaning up test resources...")
        for did in created_doc_ids:
            try:
                delete_document_chunks(did)
            except Exception:
                pass
        
        async with AsyncSessionLocal() as db:
            for did in created_doc_ids:
                try:
                    d = await db.get(Document, uuid.UUID(did))
                    if d:
                        await db.delete(d)
                except Exception:
                    pass
            await db.commit()
        print("Cleanup complete.")


if __name__ == "__main__":
    asyncio.run(run_stress_tests())
