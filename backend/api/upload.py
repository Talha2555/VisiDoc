import os
import uuid
import logging
import shutil
import asyncio
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, BackgroundTasks
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.db.session import get_db, AsyncSessionLocal
from backend.db.models import User, Document, ProcessingStatus
from backend.api.auth import get_current_user
from backend.pipelines.pdf_extractor import extract_text_from_pdf
from backend.pipelines.chunking import chunk_text_blocks
from backend.db.vector_store import store_chunks_in_qdrant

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
            
            doc = await db.get(Document, uuid.UUID(document_id))
            if doc:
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
        
    # Create DB record
    new_doc = Document(user_id=current_user.id, filename=file.filename, status="processing")
    db.add(new_doc)
    await db.commit()
    await db.refresh(new_doc)
    
    doc_id_str = str(new_doc.id)
    
    # Save file
    ext = os.path.splitext(file.filename)[1].lower()
    file_path = os.path.join(UPLOAD_DIR, f"{doc_id_str}{ext}")
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    # Kick off processing
    background_tasks.add_task(process_document_background, file_path, doc_id_str)
    
    return {"message": "Upload successful. Processing started.", "document_id": doc_id_str}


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

    return {
        "document_id": str(doc.id),
        "filename": doc.filename,
        "status": doc.status,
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

