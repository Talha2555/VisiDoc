import os
import uuid
import logging
import shutil
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from backend.db.session import get_db, AsyncSessionLocal
from backend.db.models import User, Document, ProcessingStatus
from backend.api.auth import get_current_user
from backend.pipelines.pdf_extractor import extract_text_from_pdf
from backend.pipelines.chunking import chunk_text_blocks
from backend.db.vector_store import store_chunks_in_qdrant

logger = logging.getLogger(__name__)

router = APIRouter()

UPLOAD_DIR = "data/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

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
            # Step 1: Extraction
            await update_status(db, document_id, "pdf_extraction", "in_progress")
            extracted_blocks = extract_text_from_pdf(file_path)
            await update_status(db, document_id, "pdf_extraction", "complete")
            
            # Step 2: Chunking
            await update_status(db, document_id, "chunking", "in_progress")
            chunks = chunk_text_blocks(extracted_blocks, document_id)
            await update_status(db, document_id, "chunking", "complete")
            
            # Step 3: Embed & Store
            await update_status(db, document_id, "vector_storage", "in_progress")
            store_chunks_in_qdrant(chunks)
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
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported in Phase 2.")
        
    # Create DB record
    new_doc = Document(user_id=current_user.id, filename=file.filename, status="processing")
    db.add(new_doc)
    await db.commit()
    await db.refresh(new_doc)
    
    doc_id_str = str(new_doc.id)
    
    # Save file
    file_path = os.path.join(UPLOAD_DIR, f"{doc_id_str}.pdf")
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    # Kick off processing
    background_tasks.add_task(process_document_background, file_path, doc_id_str)
    
    return {"message": "Upload successful. Processing started.", "document_id": doc_id_str}
