from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from backend.db.session import get_db
from backend.db.models import User, Document, ChatHistory
from backend.api.auth import get_current_user
from backend.db.vector_store import get_vector_store
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from backend.core.config import settings
import uuid
import os
import base64
from qdrant_client.http import models

router = APIRouter()

class ChatRequest(BaseModel):
    document_id: str
    query: str

class ChatResponse(BaseModel):
    answer: str
    citations: list[str]

def get_llm():
    return ChatGoogleGenerativeAI(
        model="gemini-3.5-flash",
        google_api_key=settings.GEMINI_API_KEY,
        temperature=0.2
    )

@router.post("/", response_model=ChatResponse)
async def chat_with_document(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    # Verify document belongs to user and is ready
    doc = await db.get(Document, uuid.UUID(request.document_id))
    if not doc or doc.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found.")
    if doc.status != "ready":
        raise HTTPException(status_code=400, detail="Document is not ready for querying.")
    
    # Save user query to chat history
    user_msg = ChatHistory(
        user_id=current_user.id,
        document_id=doc.id,
        message=request.query,
        role="user"
    )
    db.add(user_msg)
    await db.commit()

    # RAG setup
    vector_store = get_vector_store()
    
    # We want to retrieve chunks specifically for this document
    retriever = vector_store.as_retriever(
        search_kwargs={
            "k": 5,
            "filter": models.Filter(
                must=[
                    models.FieldCondition(
                        key="metadata.document_id",
                        match=models.MatchValue(value=request.document_id),
                    )
                ]
            )
        }
    )
    
    llm = get_llm()
    
    # 1. Retrieve raw documents
    docs = retriever.invoke(request.query)
    
    # 2. Extract citations
    citations_list = []
    for doc_chunk in docs:
        if "formatted_timestamp" in doc_chunk.metadata:
            citations_list.append(doc_chunk.metadata["formatted_timestamp"])
        elif "page_number" in doc_chunk.metadata:
            citations_list.append(str(doc_chunk.metadata["page_number"]))
    citations = list(set(citations_list))
    
    # 3. Format context and images
    context_texts = []
    images_content = []
    
    for doc_chunk in docs:
        context_texts.append(doc_chunk.page_content)
        if doc_chunk.metadata.get("type") in ["image", "video_frame"]:
            image_id = doc_chunk.metadata.get("image_id")
            ext = doc_chunk.metadata.get("ext", "png")
            if image_id:
                image_path = os.path.join("data/docstore", f"{image_id}.{ext}")
                if os.path.exists(image_path):
                    with open(image_path, "rb") as f:
                        b64_image = base64.b64encode(f.read()).decode("utf-8")
                    mime = f"image/{ext}" if ext != "jpg" else "image/jpeg"
                    images_content.append(
                        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64_image}"}}
                    )

    context_text = "\n\n".join(context_texts)
    
    system_prompt = (
        "You are a helpful AI assistant answering questions based on the provided document context. "
        "Use the following pieces of retrieved context to answer the question. "
        "If you don't know the answer, say that you don't know. "
        f"Context:\n{context_text}"
    )
    
    from langchain_core.messages import SystemMessage, HumanMessage
    human_content = [{"type": "text", "text": request.query}] + images_content
    
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=human_content)
    ]
    
    response_content = llm.invoke(messages).content
    
    if isinstance(response_content, list):
        text_parts = []
        for part in response_content:
            if isinstance(part, str):
                text_parts.append(part)
            elif isinstance(part, dict) and "text" in part:
                text_parts.append(part["text"])
        answer = " ".join(text_parts)
    else:
        answer = str(response_content)
    
    # Save AI response to chat history
    ai_msg = ChatHistory(
        user_id=current_user.id,
        document_id=doc.id,
        message=answer,
        role="ai"
    )
    db.add(ai_msg)
    await db.commit()
    
    return ChatResponse(answer=answer, citations=citations)
