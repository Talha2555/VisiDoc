from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from backend.db.session import get_db
from backend.db.models import User, Document, ChatHistory
from backend.api.auth import get_current_user
from backend.db.vector_store import get_vector_store
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.chains import create_retrieval_chain
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain_core.prompts import ChatPromptTemplate
from backend.core.config import settings
import uuid

router = APIRouter()

class ChatRequest(BaseModel):
    document_id: str
    query: str

class ChatResponse(BaseModel):
    answer: str
    citations: list[int]

def get_llm():
    return ChatGoogleGenerativeAI(
        model="gemini-2.5-flash",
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
            "filter": {"document_id": request.document_id}
        }
    )
    
    llm = get_llm()
    
    system_prompt = (
        "You are a helpful AI assistant answering questions based on the provided document context. "
        "Use the following pieces of retrieved context to answer the question. "
        "If you don't know the answer, say that you don't know. "
        "Context: {context}"
    )
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("human", "{input}"),
    ])
    
    question_answer_chain = create_stuff_documents_chain(llm, prompt)
    rag_chain = create_retrieval_chain(retriever, question_answer_chain)
    
    response = rag_chain.invoke({"input": request.query})
    answer = response["answer"]
    
    # Extract citations (page numbers)
    citations = list(set([doc.metadata.get("page_number") for doc in response["context"] if "page_number" in doc.metadata]))
    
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
