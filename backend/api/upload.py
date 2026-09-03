import os
import uuid
import logging
import asyncio
import hashlib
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
from backend.core.storage import get_storage, StorageError, StorageConnectionError, StorageFileNotFoundError
import redis.asyncio as redis_async
import json
import re

from langchain_core.documents import Document as LangchainDocument
from backend.pipelines.image_classifier import classify_image
from backend.pipelines.ocr_branch import process_image_with_ocr
from backend.pipelines.vision_branch import process_image_with_vision

logger = logging.getLogger(__name__)

router = APIRouter()


async def update_status(db: AsyncSession, doc_id: str, step: str, status: str, details: str = None):
    new_status = ProcessingStatus(
        document_id=uuid.UUID(doc_id),
        step=step,
        status=status,
        details=details
    )
    db.add(new_status)
    await db.commit()


def sanitize_error_detail(err_str: str, modality: str = "document") -> str:
    """
    Translates raw backend/library exception strings into clear, user-friendly
    plain-language error messages for client-facing tooltips and banners.
    Preserves raw technical details in server logs and ProcessingStatus steps.
    """
    if not err_str:
        return "An unknown error occurred during ingestion."

    lower = err_str.lower()
    mod_name = {
        "pdf": "PDF",
        "audio": "audio",
        "video": "video",
        "image": "image"
    }.get(modality.lower(), "document")

    # 1. Corrupted, invalid, or unreadable file (e.g. PyMuPDF FileDataError, bad zip, cv2 fail, etc.)
    if any(k in lower for k in [
        "failed to open", "filedataerror", "cannot open", "could not open",
        "invalid file", "bad zip", "syntax error", "eoferror", "emptyfile",
        "corrupt", "damaged", "unsupported format"
    ]):
        return f"This {mod_name} file could not be read. Please check that it's a valid, non-corrupted {mod_name} file and try uploading again."

    # 2. Encrypted / password protected
    if any(k in lower for k in ["password", "encrypted", "decrypt"]):
        return f"This {mod_name} is password-protected or encrypted. Please remove password protection and try uploading again."

    # 3. Empty / zero usable content
    if any(k in lower for k in ["extraction failed to produce", "no chunks", "empty summary", "extracted no text", "no usable"]):
        return f"This {mod_name} did not yield any readable text or visual content. Please verify that the file contains extractable content and try again."

    # 4. Audio transcription / Whisper failure
    if any(k in lower for k in ["audio transcription failed", "ffmpeg audio extraction failed", "audio processing failed", "whisper", "transcription"]):
        return "Audio transcription was unable to process the spoken track. Please check that the audio is audible, clear, and in a supported format (MP3, WAV, M4A, OGG)."

    # 5. Video keyframe / decoding failure
    if any(k in lower for k in ["video keyframe extraction failed", "opencv", "video_processing", "decode"]):
        return "Video processing was unable to decode the video stream or keyframes. Please verify that the video is encoded in a standard format (MP4, MOV, AVI, MKV)."

    # 6. OCR / text recognition failure
    if any(k in lower for k in ["ocr", "tesseract", "pytesseract"]):
        return "Text recognition (OCR) encountered an issue processing embedded images in this document."

    # 7. Vision model / diagram analysis failure
    if any(k in lower for k in ["figure vision", "vision model", "vision analysis", "vision failed"]):
        return "Visual AI analysis was unable to process one or more figures or diagrams in this document."

    # 8. Rate limit / Gemini quota
    if any(k in lower for k in ["429", "resource_exhausted", "quota", "rate limit"]):
        return "AI service rate limit reached during ingestion. Please click 'Retry Ingestion' to resume processing."

    # 9. Vector index sync
    if any(k in lower for k in ["vector search index is empty", "out of sync", "qdrant"]):
        return "The indexed content for this document is currently out of sync. Please click 'Retry Ingestion' to re-index it."

    # 10. Strip any internal filesystem paths or raw python tracebacks
    clean_msg = re.sub(r"['\"][^'\"]*(?:uploads|app|data|\/|\\)[^'\"]*['\"]", "", err_str).strip()
    clean_msg = re.sub(r"(?:at\s+line\s+\d+|Traceback.*|File\s+['\"][^'\"]+['\"])", "", clean_msg, flags=re.DOTALL).strip()
    if clean_msg and len(clean_msg) < 120 and not any(k in clean_msg.lower() for k in ["traceback", "exception", "errno"]):
        return clean_msg
    return f"An unexpected error occurred while processing this {mod_name}. Please check the file and try uploading again."


async def process_document_background(document_id: str, ext: str):
    async with AsyncSessionLocal() as db:
        chunks = []
        errors = []
        try:
            storage = get_storage()
            
            with storage.get_local_filepath(document_id, ext) as file_path:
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
                            image_ext = block.get("ext", "png")
                            page_num = block.get("page_number", 1)
                            
                            try:
                                classification = classify_image(image_bytes)
                                if classification == "text":
                                    try:
                                        text = process_image_with_ocr(image_bytes)
                                        if text:
                                            processed_blocks.append({"type": "text", "text": text, "page_number": page_num})
                                    except Exception as ocr_err:
                                        err_msg = f"Page {page_num} OCR processing failed: {ocr_err}"
                                        logger.warning(err_msg)
                                        errors.append(err_msg)
                                else:
                                    try:
                                        summary = process_image_with_vision(image_bytes)
                                        if summary:
                                            image_id = str(uuid.uuid4())
                                            # Save to docstore via storage abstraction
                                            storage.save_docstore_image(image_id, image_ext, image_bytes)
                                            # Create a chunk directly for this image summary
                                            chunks.append(LangchainDocument(
                                                page_content=summary,
                                                metadata={
                                                    "document_id": document_id, 
                                                    "page_number": page_num, 
                                                    "type": "image", 
                                                    "image_id": image_id,
                                                    "ext": image_ext
                                                }
                                            ))
                                    except Exception as vis_err:
                                        err_msg = f"Page {page_num} figure vision analysis failed: {vis_err}"
                                        logger.warning(err_msg)
                                        errors.append(err_msg)
                            except Exception as cls_err:
                                err_msg = f"Page {page_num} image classification failed: {cls_err}"
                                logger.warning(err_msg)
                                errors.append(err_msg)
                        else:
                            processed_blocks.append(block)
                    
                    # Step 2: Chunking
                    await update_status(db, document_id, "chunking", "in_progress")
                    text_chunks = await asyncio.to_thread(chunk_text_blocks, processed_blocks, document_id)
                    chunks.extend(text_chunks)
                    status_msg = "complete_with_errors" if errors else "complete"
                    await update_status(db, document_id, "chunking", status_msg, details="; ".join(errors) if errors else None)
                    
                elif file_path.lower().endswith((".mp3", ".wav", ".m4a", ".ogg")):
                    from backend.pipelines.audio_pipeline import process_audio
                    await update_status(db, document_id, "audio_extraction", "in_progress")
                    try:
                        audio_chunks = await asyncio.to_thread(process_audio, file_path, document_id)
                        chunks.extend(audio_chunks)
                        await update_status(db, document_id, "audio_extraction", "complete")
                    except Exception as aud_err:
                        err_msg = f"Audio transcription failed: {aud_err}"
                        logger.error(err_msg)
                        errors.append(err_msg)
                        await update_status(db, document_id, "audio_extraction", "failed", details=err_msg)
                    
                elif file_path.lower().endswith((".mp4", ".mov", ".avi", ".mkv")):
                    from backend.pipelines.video_pipeline import process_video
                    await update_status(db, document_id, "video_processing", "in_progress")
                    video_chunks, vid_errors = await asyncio.to_thread(process_video, file_path, document_id)
                    chunks.extend(video_chunks)
                    if vid_errors:
                        errors.extend(vid_errors)
                    status_msg = "complete_with_errors" if vid_errors else "complete"
                    details = "; ".join(vid_errors) if vid_errors else None
                    await update_status(db, document_id, "video_processing", status_msg, details=details)

                elif file_path.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                    await update_status(db, document_id, "image_processing", "in_progress")
                    try:
                        with open(file_path, "rb") as img_f:
                            image_bytes = img_f.read()
                        image_ext = os.path.splitext(file_path)[1].lstrip(".").lower() or "png"
                        classification = classify_image(image_bytes)
                        if classification == "text":
                            try:
                                text = process_image_with_ocr(image_bytes)
                                if text:
                                    chunks.append(LangchainDocument(
                                        page_content=text,
                                        metadata={"document_id": document_id, "type": "image_ocr", "page_number": 1}
                                    ))
                                else:
                                    errors.append("OCR extracted no text from image")
                            except Exception as ocr_err:
                                errors.append(f"Image OCR failed: {ocr_err}")
                        else:
                            try:
                                summary = process_image_with_vision(image_bytes)
                                if summary:
                                    image_id = str(uuid.uuid4())
                                    storage.save_docstore_image(image_id, image_ext, image_bytes)
                                    chunks.append(LangchainDocument(
                                        page_content=summary,
                                        metadata={"document_id": document_id, "type": "image", "image_id": image_id, "ext": image_ext, "page_number": 1}
                                    ))
                                else:
                                    errors.append("Vision model returned empty summary for image")
                            except Exception as vis_err:
                                errors.append(f"Image vision analysis failed: {vis_err}")
                        status_msg = "complete_with_errors" if errors else "complete"
                        await update_status(db, document_id, "image_processing", status_msg, details="; ".join(errors) if errors else None)
                    except Exception as img_err:
                        err_msg = f"Image processing failed: {img_err}"
                        logger.error(err_msg)
                        errors.append(err_msg)
                        await update_status(db, document_id, "image_processing", "failed", details=err_msg)
            
            # Step 3: Embed & Store if any chunks exist
            doc = await db.get(Document, uuid.UUID(document_id))
            if not doc:
                logger.error(f"Document {document_id} not found in DB during background processing")
                return

            if chunks:
                await update_status(db, document_id, "vector_storage", "in_progress")
                await asyncio.to_thread(store_chunks_in_qdrant, chunks)
                await update_status(db, document_id, "vector_storage", "complete")
                
                # Step 4: Generate 3 Document-Specific Suggested Questions
                try:
                    sample_text = "\n\n".join([c.page_content for c in chunks[:4]])
                    suggested_questions = await asyncio.to_thread(
                        generate_suggested_queries, sample_text, doc.filename
                    )
                    doc.suggested_queries = json.dumps(suggested_questions)
                except Exception as sq_err:
                    logger.warning(f"Suggested questions generation failed for {document_id}: {sq_err}")

                if errors:
                    doc.status = "partial"
                    doc.error_details = json.dumps([sanitize_error_detail(e, doc.modality or ext) for e in errors])
                else:
                    doc.status = "ready"
                    doc.error_details = None
            else:
                # No chunks produced from any modality
                doc.status = "failed"
                user_errs = [sanitize_error_detail(e, doc.modality or ext) for e in errors] if errors else [sanitize_error_detail("Extraction failed to produce any usable text or visual content", doc.modality or ext)]
                doc.error_details = json.dumps(user_errs)
                await update_status(db, document_id, "processing", "failed", details="; ".join(errors) if errors else "No chunks extracted")

            await db.commit()

        except Exception as e:
            logger.error(f"Background processing failed for document {document_id}: {e}", exc_info=True)
            # Preserve raw technical string in ProcessingStatus table for admin debugging
            await update_status(db, document_id, "processing", "failed", details=str(e))
            doc = await db.get(Document, uuid.UUID(document_id))
            if doc:
                doc.status = "failed"
                doc.error_details = json.dumps([sanitize_error_detail(str(e), doc.modality or ext)])
                await db.commit()


@router.post("/")
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    allowed_extensions = (
        ".pdf", ".mp3", ".wav", ".m4a", ".ogg",
        ".mp4", ".mov", ".avi", ".mkv",
        ".png", ".jpg", ".jpeg", ".webp"
    )
    if not file.filename.lower().endswith(allowed_extensions):
        raise HTTPException(
            status_code=400,
            detail="Supported formats: PDF, Audio (MP3, WAV, M4A, OGG), Video (MP4, MOV, AVI, MKV), Image (PNG, JPG, JPEG, WEBP)."
        )
        
    ext = os.path.splitext(file.filename)[1].lower()
    if ext in [".mp4", ".mov", ".avi", ".mkv"]:
        modality = "video"
    elif ext in [".mp3", ".wav", ".m4a", ".ogg"]:
        modality = "audio"
    elif ext in [".png", ".jpg", ".jpeg", ".webp"]:
        modality = "image"
    else:
        modality = "pdf"

    # Create DB record
    new_doc = Document(user_id=current_user.id, filename=file.filename, modality=modality, status="processing")
    db.add(new_doc)
    await db.commit()
    await db.refresh(new_doc)
    
    doc_id_str = str(new_doc.id)
    
    # Save file via storage abstraction
    content = await file.read()
    storage = get_storage()
    try:
        storage.save_upload(doc_id_str, ext, content)
    except StorageConnectionError as sce:
        logger.error(f"Storage upload error for {doc_id_str}: {sce}")
        new_doc.status = "failed"
        new_doc.error_details = json.dumps(["Storage connection error"])
        await db.commit()
        raise HTTPException(status_code=502, detail="Object storage service unreachable or misconfigured")
    except Exception as se:
        logger.error(f"Storage error for {doc_id_str}: {se}")
        new_doc.status = "failed"
        new_doc.error_details = json.dumps([str(se)])
        await db.commit()
        raise HTTPException(status_code=500, detail="Failed to save document to storage")
        
    # Kick off processing
    background_tasks.add_task(process_document_background, doc_id_str, ext)
    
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
            "modality": d.modality or ("video" if d.filename.lower().endswith((".mp4", ".mov", ".avi", ".mkv")) else "audio" if d.filename.lower().endswith((".mp3", ".wav", ".m4a", ".ogg")) else "image" if d.filename.lower().endswith((".png", ".jpg", ".jpeg", ".webp")) else "pdf"),
            "status": d.status,
            "error_details": json.loads(d.error_details) if d.error_details else None,
            "suggested_queries": json.loads(d.suggested_queries) if d.suggested_queries else None,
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
    elif doc.status in ("ready", "partial"):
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
        "modality": doc.modality or ("video" if doc.filename.lower().endswith((".mp4", ".mov", ".avi", ".mkv")) else "audio" if doc.filename.lower().endswith((".mp3", ".wav", ".m4a", ".ogg")) else "image" if doc.filename.lower().endswith((".png", ".jpg", ".jpeg", ".webp")) else "pdf"),
        "status": doc.status,
        "error_details": json.loads(doc.error_details) if doc.error_details else None,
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
    - Performance: Cached in Redis (24h TTL) to avoid redundant R2 reads & CPU rasterization.
    - Security: Authenticates user, verifies document ownership.
    - Memory: PyMuPDF opens from in-memory stream without disk I/O.
    - Fallback: Gracefully renders the page even if text search finds no matches.
    """
    try:
        doc_uuid = uuid.UUID(document_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid document ID format")

    doc = await db.get(Document, doc_uuid)
    if not doc or doc.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found")

    # 1. Check Redis Cache for pre-rendered page image
    clean_hl = " ".join(highlight.strip().split()) if highlight and highlight.strip() else ""
    hl_hash = hashlib.md5(clean_hl.encode("utf-8")).hexdigest()[:8] if clean_hl else "nohighlight"
    redis_cache_key = f"pdf_page_cache:{document_id}:{page_number}:{hl_hash}"

    try:
        redis_client = redis_async.from_url(settings.REDIS_URL)
        cached_img = await redis_client.get(redis_cache_key)
        await redis_client.aclose()
        if cached_img:
            return Response(
                content=cached_img,
                media_type="image/png",
                headers={"Cache-Control": "private, max-age=3600", "X-Cache": "HIT"}
            )
    except Exception as cache_err:
        logger.debug(f"Redis page cache lookup error for {document_id} p.{page_number}: {cache_err}")

    # 2. Fetch PDF bytes from storage abstraction
    storage = get_storage()
    try:
        pdf_bytes = storage.get_upload_bytes(document_id, ".pdf")
    except StorageConnectionError as conn_err:
        logger.error(f"Storage connection failure for {document_id}: {conn_err}")
        raise HTTPException(status_code=502, detail="Object storage service unreachable or misconfigured")
    except Exception as storage_err:
        logger.error(f"Storage retrieval error for {document_id}: {storage_err}")
        raise HTTPException(status_code=500, detail="Failed to retrieve document from storage")

    if not pdf_bytes:
        raise HTTPException(status_code=404, detail="PDF file not found in storage. Please re-upload.")

    import fitz  # PyMuPDF

    try:
        pdf_doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        if page_number < 1 or page_number > len(pdf_doc):
            raise HTTPException(status_code=400, detail=f"Page number {page_number} out of range (1-{len(pdf_doc)})")

        page = pdf_doc.load_page(page_number - 1)

        # Optional text highlight with graceful multi-tiered search
        if clean_hl:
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

        # 3. Save to Redis Cache (24h TTL = 86400s)
        try:
            redis_client = redis_async.from_url(settings.REDIS_URL)
            await redis_client.set(redis_cache_key, img_bytes, ex=86400)
            await redis_client.aclose()
        except Exception as cache_save_err:
            logger.debug(f"Redis page cache save error for {document_id} p.{page_number}: {cache_save_err}")

        return Response(
            content=img_bytes,
            media_type="image/png",
            headers={"Cache-Control": "private, max-age=3600", "X-Cache": "MISS"}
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
    """Retry ingestion and processing for a failed or partial document."""
    try:
        doc_uuid = uuid.UUID(document_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid document ID format")

    doc = await db.get(Document, doc_uuid)
    if not doc or doc.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found")

    ext = os.path.splitext(doc.filename)[1].lower()
    storage = get_storage()
    if not storage.upload_exists(document_id, ext):
        raise HTTPException(status_code=404, detail="Original uploaded file not found in storage. Please re-upload.")

    # 1. Clean up existing Qdrant chunks & docstore images
    try:
        image_refs = await asyncio.to_thread(get_document_image_ids, document_id)
        await asyncio.to_thread(delete_document_chunks, document_id)
        for img in image_refs:
            img_id = img.get("image_id")
            img_ext = img.get("ext", "png")
            if img_id:
                storage.delete_docstore_image(img_id, img_ext)
    except Exception as cleanup_err:
        logger.warning(f"Vector/image cleanup warning during retry for {document_id}: {cleanup_err}")

    # 2. Evict cache entries
    try:
        redis_client = redis_async.from_url(settings.REDIS_URL)
        cursor = 0
        while True:
            cursor, keys = await redis_client.scan(cursor=cursor, match=f"*{document_id}*", count=100)
            if keys:
                await redis_client.delete(*keys)
            if cursor == 0:
                break
        await redis_client.aclose()
    except Exception as cache_err:
        logger.warning(f"Redis cache eviction warning during retry for {document_id}: {cache_err}")

    # 3. Clean previous step logs
    await db.execute(delete(ProcessingStatus).where(ProcessingStatus.document_id == doc_uuid))

    # 4. Reset document status & errors
    doc.status = "processing"
    doc.error_details = None
    doc.suggested_queries = None
    await db.commit()

    background_tasks.add_task(process_document_background, document_id, ext)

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
    4. Post-commit cleanup: Qdrant chunks, docstore images, upload file from storage, Redis L1/L2/page caches.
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

    # Step 4: Remove files from storage abstraction
    storage = get_storage()
    
    # 4a. Raw upload file
    storage.delete_upload(document_id, [".pdf", ".mp3", ".wav", ".mp4", os.path.splitext(filename)[1].lower()])

    # 4b. Extracted docstore images
    for img in image_refs:
        img_id = img.get("image_id")
        img_ext = img.get("ext", "png")
        if img_id:
            storage.delete_docstore_image(img_id, img_ext)

    # Step 5: Evict Redis Caches (L1 Exact + L2 Semantic + PDF Page Cache)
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
            escaped_doc_id = str(document_id).replace("-", r"\-")
            search_res = await redis_client.execute_command("FT.SEARCH", "semantic_cache", f"@document_id:{{{escaped_doc_id}}}", "NOCONTENT")
            if search_res and len(search_res) > 1:
                semantic_keys = [k.decode('utf-8') if isinstance(k, bytes) else k for k in search_res[1:]]
                if semantic_keys:
                    await redis_client.delete(*semantic_keys)
        except Exception as e:
            logger.debug(f"Redis RediSearch cleanup note: {e}")

        # 5c. PDF Page Cache keys
        cursor = 0
        while True:
            cursor, keys = await redis_client.scan(cursor=cursor, match=f"pdf_page_cache:{document_id}:*", count=100)
            if keys:
                await redis_client.delete(*keys)
            if cursor == 0:
                break

        await redis_client.aclose()
    except Exception as e:
        logger.warning(f"Redis cache cleanup error for document {document_id}: {e}")

    return {
        "message": "Document and all associated indices successfully deleted.",
        "document_id": document_id
    }
