import os
import uuid
import logging
import shutil
import asyncio
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, BackgroundTasks
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from backend.db.session import get_db, AsyncSessionLocal
from backend.db.models import User, Document, ProcessingStatus, ChatHistory
from backend.api.auth import get_current_user
from backend.pipelines.pdf_extractor import extract_text_from_pdf
from backend.pipelines.chunking import chunk_text_blocks
from backend.db.vector_store import store_chunks_in_qdrant, get_document_image_ids, delete_document_chunks
from backend.pipelines.suggested_queries import generate_suggested_queries
from backend.core.config import settings
import redis.asyncio as redis_async
import json



from langchain_core.documents import Document as LangchainDocument
from backend.pipelines.image_classifier import classify_image
from backend.pipelines.ocr_branch import process_image_with_ocr
from backend.pipelines.vision_branch import process_image_with_vision

logger = logging.getLogger(__name__)

router = APIRouter()

UPLOAD_DIR = "data/uploads"
DOCSTORE_DIR = "data/docstore"
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(DOCSTORE_DIR, exist_ok=True)

async def update_status(db: AsyncSession, doc_id: str, step: str, status: str, details: str = None):
    new_status = ProcessingStatus(
        document_id=uuid.UUID(doc_id),
        step=step,
        status=status,
        details=details
    )
    db.add(new_status)
    await db.commit()

async def process_document_background(file_path: str, document_id: str):
    async with AsyncSessionLocal() as db:
        try:
            chunks = []
            
            if file_path.lower().endswith(".pdf"):
                # Step 1: Extraction
                await update_status(db, document_id, "pdf_extraction", "in_progress")
                extracted_blocks = await asyncio.to_thread(extract_text_from_pdf, file_path)
                await update_status(db, document_id, "pdf_extraction", "complete")
                
                processed_blocks = []
                
                # Step 1.5: Image Processing
                for block in extracted_blocks:
                    if block.get("type") == "image":
                        image_bytes = block["image_bytes"]
                        ext = block.get("ext", "png")
                        classification = classify_image(image_bytes)
                        if classification == "text":
                            text = process_image_with_ocr(image_bytes)
                            if text:
                                processed_blocks.append({"type": "text", "text": text, "page_number": block["page_number"]})
                        else:
                            summary = process_image_with_vision(image_bytes)
                            if summary:
                                image_id = str(uuid.uuid4())
                                # Save to docstore
                                image_path = os.path.join(DOCSTORE_DIR, f"{image_id}.{ext}")
                                with open(image_path, "wb") as f:
                                    f.write(image_bytes)
                                # Create a chunk directly for this image summary
                                chunks.append(LangchainDocument(
                                    page_content=summary,
                                    metadata={
                                        "document_id": document_id, 
                                        "page_number": block["page_number"], 
                                        "type": "image", 
                                        "image_id": image_id,
                                        "ext": ext
                                    }
                                ))
                    else:
                        processed_blocks.append(block)
                
                # Step 2: Chunking
                await update_status(db, document_id, "chunking", "in_progress")
                text_chunks = await asyncio.to_thread(chunk_text_blocks, processed_blocks, document_id)
                chunks.extend(text_chunks)
                await update_status(db, document_id, "chunking", "complete")
                
            elif file_path.lower().endswith((".mp3", ".wav")):
                from backend.pipelines.audio_pipeline import process_audio
                await update_status(db, document_id, "audio_extraction", "in_progress")
                audio_chunks = await asyncio.to_thread(process_audio, file_path, document_id)
                chunks.extend(audio_chunks)
                await update_status(db, document_id, "audio_extraction", "complete")
                
            elif file_path.lower().endswith(".mp4"):
                from backend.pipelines.video_pipeline import process_video
                await update_status(db, document_id, "video_processing", "in_progress")
                video_chunks, errors = await asyncio.to_thread(process_video, file_path, document_id)
                chunks.extend(video_chunks)
                status_msg = "complete_with_errors" if errors else "complete"
                details = "; ".join(errors) if errors else None
                await update_status(db, document_id, "video_processing", status_msg, details=details)
            
            # Step 3: Embed & Store
            await update_status(db, document_id, "vector_storage", "in_progress")
            await asyncio.to_thread(store_chunks_in_qdrant, chunks)
            await update_status(db, document_id, "vector_storage", "complete")
            
            # Step 4: Generate 3 Document-Specific Suggested Questions (1 cheap LLM call, cached in DB)
            doc = await db.get(Document, uuid.UUID(document_id))
            if doc:
                sample_text = "\n\n".join([c.page_content for c in chunks[:4]])
                suggested_questions = await asyncio.to_thread(
                    generate_suggested_queries, sample_text, doc.filename
                )
                doc.suggested_queries = json.dumps(suggested_questions)
                doc.status = "ready"
                await db.commit()

            
        except Exception as e:
            logger.error(f"Background processing failed for document {document_id}: {e}", exc_info=True)
            await update_status(db, document_id, "processing", "failed", details=str(e))
            doc = await db.get(Document, uuid.UUID(document_id))
            if doc:
                doc.status = "failed"
                await db.commit()


@router.post("/")
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    if not file.filename.lower().endswith((".pdf", ".mp3", ".wav", ".mp4")):
        raise HTTPException(status_code=400, detail="Only PDF, MP3, WAV, and MP4 files are supported.")
        
    ext = os.path.splitext(file.filename)[1].lower()
    if ext in [".mp4", ".mov", ".avi", ".mkv"]:
        modality = "video"
    elif ext in [".mp3", ".wav", ".m4a", ".ogg"]:
        modality = "audio"
    else:
        modality = "pdf"

    # Create DB record
    new_doc = Document(user_id=current_user.id, filename=file.filename, modality=modality, status="processing")
    db.add(new_doc)
    await db.commit()
    await db.refresh(new_doc)
    
    doc_id_str = str(new_doc.id)
    
    # Save file
    file_path = os.path.join(UPLOAD_DIR, f"{doc_id_str}{ext}")
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    # Kick off processing
    background_tasks.add_task(process_document_background, file_path, doc_id_str)
    
    return {"message": "Upload successful. Processing started.", "document_id": doc_id_str, "modality": modality}


@router.get("/documents")
async def list_documents(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """List all documents for the authenticated user, newest first."""
    result = await db.execute(
        select(Document)
        .where(Document.user_id == current_user.id)
        .order_by(Document.created_at.desc())
    )
    docs = result.scalars().all()
    return [
        {
            "id": str(d.id),
            "filename": d.filename,
            "modality": d.modality or ("video" if d.filename.lower().endswith(".mp4") else "audio" if d.filename.lower().endswith((".mp3", ".wav")) else "pdf"),
            "status": d.status,
            "created_at": d.created_at.isoformat() if d.created_at else None,
        }
        for d in docs
    ]


@router.get("/status/{document_id}")
async def get_document_status(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get the current processing status and step logs for a document."""
    try:
        doc_uuid = uuid.UUID(document_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid document ID format")

    doc = await db.get(Document, doc_uuid)
    if not doc or doc.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found")

    result = await db.execute(
        select(ProcessingStatus)
        .where(ProcessingStatus.document_id == doc_uuid)
        .order_by(ProcessingStatus.updated_at.asc())
    )
    logs = result.scalars().all()

    suggested_list = None
    if doc.suggested_queries:
        try:
            suggested_list = json.loads(doc.suggested_queries)
        except Exception:
            suggested_list = None
    elif doc.status == "ready":
        try:
            from backend.db.vector_store import get_qdrant_client, COLLECTION_NAME
            from backend.pipelines.suggested_queries import generate_suggested_queries
            from qdrant_client.http import models

            qdrant = get_qdrant_client()
            search_res = qdrant.scroll(
                collection_name=COLLECTION_NAME,
                scroll_filter=models.Filter(
                    must=[models.FieldCondition(key="metadata.document_id", match=models.MatchValue(value=str(doc.id)))]
                ),
                limit=4,
                with_payload=True
            )
            points = search_res[0] if search_res else []
            sample_text = "\n\n".join([p.payload.get("page_content", "") for p in points if p.payload]) if points else doc.filename
            suggested_list = await asyncio.to_thread(generate_suggested_queries, sample_text, doc.filename)
            doc.suggested_queries = json.dumps(suggested_list)
            await db.commit()
        except Exception as e:
            logger.warning(f"On-demand suggested queries generation failed for {doc.id}: {e}")
            suggested_list = None

    return {
        "document_id": str(doc.id),
        "filename": doc.filename,
        "modality": doc.modality or ("video" if doc.filename.lower().endswith(".mp4") else "audio" if doc.filename.lower().endswith((".mp3", ".wav")) else "pdf"),
        "status": doc.status,
        "suggested_queries": suggested_list,
        "created_at": doc.created_at.isoformat() if doc.created_at else None,
        "steps": [
            {
                "step": log.step,
                "status": log.status,
                "details": log.details,
                "updated_at": log.updated_at.isoformat() if log.updated_at else None,
            }
            for log in logs
        ],
    }


@router.get("/documents/{document_id}/pages/{page_number}")
async def get_document_page_image(
    document_id: str,
    page_number: int,
    highlight: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Render a specific PDF page as a high-resolution PNG image with optional text highlight.
    - Security: Authenticates user, verifies document ownership.
    - Path safety: Enforces UUID validation.
    - Fallback: Gracefully renders the page even if text search finds no matches.
    """
    try:
        doc_uuid = uuid.UUID(document_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid document ID format")

    doc = await db.get(Document, doc_uuid)
    if not doc or doc.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found")

    pdf_path = os.path.join(UPLOAD_DIR, f"{document_id}.pdf")
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=404, detail="PDF file not found on disk")

    import fitz  # PyMuPDF

    try:
        pdf_doc = fitz.open(pdf_path)
        if page_number < 1 or page_number > len(pdf_doc):
            raise HTTPException(status_code=400, detail=f"Page number {page_number} out of range (1-{len(pdf_doc)})")

        page = pdf_doc.load_page(page_number - 1)

        # Optional text highlight with graceful multi-tiered search
        if highlight and highlight.strip():
            clean_hl = " ".join(highlight.strip().split())
            rects = page.search_for(clean_hl)
            
            # Tier 2: Search first 6-8 words if full excerpt string has slight line-break/hyphen differences
            if not rects and len(clean_hl.split()) > 4:
                sub_snippet = " ".join(clean_hl.split()[:7])
                rects = page.search_for(sub_snippet)
            
            # Tier 3: Search middle window
            if not rects and len(clean_hl.split()) > 8:
                words = clean_hl.split()
                sub_snippet = " ".join(words[2:7])
                rects = page.search_for(sub_snippet)

            if rects:
                for r in rects:
                    annot = page.add_rect_annot(r)
                    annot.set_colors(stroke=(0.85, 0.65, 0.15), fill=(1.0, 0.88, 0.55))
                    annot.set_opacity(0.35)
                    annot.set_border(width=1.0)
                    annot.update()

        # Render high-resolution pixmap (150 DPI for crisp reading)
        pix = page.get_pixmap(dpi=150)
        img_bytes = pix.tobytes("png")
        pdf_doc.close()

        return Response(
            content=img_bytes,
            media_type="image/png",
            headers={"Cache-Control": "private, max-age=3600"}
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to render PDF page {page_number} for {document_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to render PDF page")



@router.post("/retry/{document_id}")
async def retry_document_processing(
    document_id: str,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Retry ingestion and processing for a failed document."""
    try:
        doc_uuid = uuid.UUID(document_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid document ID format")

    doc = await db.get(Document, doc_uuid)
    if not doc or doc.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found")

    ext = os.path.splitext(doc.filename)[1].lower()
    file_path = os.path.join(UPLOAD_DIR, f"{document_id}{ext}")
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Original uploaded file not found on disk. Please re-upload.")

    doc.status = "processing"
    await db.commit()

    background_tasks.add_task(process_document_background, file_path, document_id)

    return {"message": "Retry processing initiated.", "document_id": document_id, "status": "processing"}


class RenameDocumentRequest(BaseModel):
    filename: str


@router.patch("/documents/{document_id}")
@router.patch("/{document_id}")
async def rename_document(
    document_id: str,
    payload: RenameDocumentRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Rename a document:
    1. Validate document ID format.
    2. Check document existence and user ownership.
    3. Update Document.filename column in Postgres.
    """
    try:
        doc_uuid = uuid.UUID(document_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid document ID format")

    doc = await db.get(Document, doc_uuid)
    if not doc or doc.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found")

    new_filename = payload.filename.strip()
    if not new_filename:
        raise HTTPException(status_code=400, detail="Filename cannot be empty")

    # Protect and enforce original extension
    orig_ext = os.path.splitext(doc.filename)[1].lower()
    if not orig_ext:
        orig_ext = ".mp4" if doc.modality == "video" else ".mp3" if doc.modality == "audio" else ".pdf"

    new_ext = os.path.splitext(new_filename)[1].lower()
    if not new_ext and orig_ext:
        new_filename = f"{new_filename}{orig_ext}"
    elif new_ext != orig_ext and orig_ext:
        base_name = os.path.splitext(new_filename)[0]
        new_filename = f"{base_name}{orig_ext}"

    doc.filename = new_filename
    await db.commit()
    await db.refresh(doc)

    return {
        "message": "Document renamed successfully",
        "document_id": str(doc.id),
        "filename": doc.filename,
        "modality": doc.modality,
        "status": doc.status
    }


@router.delete("/documents/{document_id}")
@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Idempotent deletion of a document and all related resources:
    1. Verify user ownership of the document.
    2. Collect linked docstore image IDs from Qdrant metadata.
    3. Primary: Delete PostgreSQL rows (processing_status, chat_history, document) & commit.
    4. Post-commit cleanup: Qdrant chunks, docstore images, upload file, Redis L1/L2 caches.
    """
    try:
        doc_uuid = uuid.UUID(document_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid document ID format")

    doc = await db.get(Document, doc_uuid)
    if not doc or doc.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found")

    filename = doc.filename

    # Step 1: Read associated image IDs from Qdrant before DB deletion
    image_refs = await asyncio.to_thread(get_document_image_ids, document_id)

    # Step 2: Delete from Database (Explicit dual-layer transaction + commit)
    await db.execute(delete(ProcessingStatus).where(ProcessingStatus.document_id == doc_uuid))
    await db.execute(
        delete(ChatHistory).where(
            (ChatHistory.document_id == doc_uuid) | (ChatHistory.session_key.like(f"%{document_id}%"))
        )
    )
    await db.execute(delete(Document).where(Document.id == doc_uuid))
    await db.commit()

    # Step 3: Delete Qdrant vectors
    await asyncio.to_thread(delete_document_chunks, document_id)

    # Step 4: Remove local files
    # 4a. Raw upload file
    for ext in [".pdf", ".mp3", ".wav", ".mp4", os.path.splitext(filename)[1].lower()]:
        upload_path = os.path.join(UPLOAD_DIR, f"{document_id}{ext}")
        if os.path.exists(upload_path):
            try:
                os.remove(upload_path)
            except Exception as e:
                logger.warning(f"Failed to remove upload file {upload_path}: {e}")

    # 4b. Extracted docstore images
    for img in image_refs:
        img_id = img.get("image_id")
        img_ext = img.get("ext", "png")
        if img_id:
            img_path = os.path.join(DOCSTORE_DIR, f"{img_id}.{img_ext}")
            if os.path.exists(img_path):
                try:
                    os.remove(img_path)
                except Exception as e:
                    logger.warning(f"Failed to remove docstore image {img_path}: {e}")

    # Step 5: Evict Redis Caches (L1 Exact + L2 Semantic)
    try:
        redis_client = redis_async.from_url(settings.REDIS_URL)
        
        # 5a. L1 Exact Cache keys
        cursor = 0
        while True:
            cursor, keys = await redis_client.scan(cursor=cursor, match=f"exact_cache:{document_id}:*", count=100)
            if keys:
                await redis_client.delete(*keys)
            if cursor == 0:
                break
                
        # 5b. L2 Semantic Cache index docs
        try:
            search_res = await redis_client.execute_command("FT.SEARCH", "semantic_cache", f'@document_id:{{"{document_id}"}}', "NOCONTENT")
            if search_res and len(search_res) > 1:
                semantic_keys = [k.decode('utf-8') if isinstance(k, bytes) else k for k in search_res[1:]]
                if semantic_keys:
                    await redis_client.delete(*semantic_keys)
        except Exception as e:
            logger.debug(f"Redis RediSearch cleanup note: {e}")

        await redis_client.aclose()
    except Exception as e:
        logger.warning(f"Redis cache cleanup error for document {document_id}: {e}")

    return {
        "message": "Document and all associated indices successfully deleted.",
        "document_id": document_id
    }


