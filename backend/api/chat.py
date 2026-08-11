from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from backend.db.session import get_db
from backend.db.models import User, Document, ChatHistory
from backend.api.auth import get_current_user
import logging
import json
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_community.vectorstores import Redis
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.outputs import Generation
from langchain_core.output_parsers import StrOutputParser
from backend.core.config import settings
from backend.db.vector_store import get_vector_store, get_embeddings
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

    import time
    import hashlib
    import redis.asyncio as redis_async
    t0 = time.time()
    
    logger = logging.getLogger("api.chat")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        import sys
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter('%(levelname)s: %(message)s'))
        logger.addHandler(handler)
        
    # 1. Exact String Cache (L1 Cache)
    # This completely skips the Gemini Embedding API latency
    query_hash = hashlib.sha256(request.query.encode()).hexdigest()
    exact_cache_key = f"exact_cache:{request.document_id}:{query_hash}"
    
    redis_client = redis_async.from_url(settings.REDIS_URL)
    
    try:
        print(f"DEBUG: exact_cache_key = {exact_cache_key}", flush=True)
        exact_match = await redis_client.get(exact_cache_key)
        if exact_match:
            raw_data = exact_match.decode("utf-8")
            try:
                cached_payload = json.loads(raw_data)
                answer = cached_payload.get("answer", "")
                citations = cached_payload.get("citations", [])
            except Exception:
                answer = raw_data
                citations = []

            print(
                f"INFO: EXACT CACHE HIT: User {current_user.id} | Doc {request.document_id} | "
                f"Query: '{request.query}' | Time: {time.time() - t0:.3f}s",
                flush=True
            )
            
            # Save cache hit to chat history
            ai_msg = ChatHistory(
                user_id=current_user.id,
                document_id=doc.id,
                message=answer,
                role="ai"
            )
            db.add(ai_msg)
            await db.commit()
            return ChatResponse(answer=answer, citations=citations)
    except Exception as e:
        print(f"WARNING: Exact Cache lookup error: {e}", flush=True)

    # 2. Semantic Cache (L2 Cache)
    embeddings = get_embeddings()
    
    cache_store = Redis(
        redis_url=settings.REDIS_URL,
        index_name="semantic_cache",
        embedding=embeddings,
    )
    
    try:
        from redis.exceptions import ResponseError
        try:
            filter_str = f"@document_id:{{{request.document_id}}}"
            
            t_emb_start = time.time()
            results = cache_store.similarity_search_with_score(
                request.query, 
                k=1, 
                filter=filter_str
            )
            t_search_end = time.time()
            
            print(f"INSTRUMENTATION: cache_store.similarity_search_with_score took {t_search_end - t_emb_start:.3f}s", flush=True)
            
        except ResponseError as e:
            if "Unknown Index name" in str(e):
                results = []
            else:
                raise e
        except Exception as e:
            # Fallback if string filter throws something else in newer langchain versions
            print(f"WARNING: Semantic Cache filter fallback: {e}", flush=True)
            results = []

        if results:
            cached_doc, score = results[0]
            # Langchain Redis returns distance for score. Lower is better.
            similarity = 1.0 - score
            
            if similarity >= 0.92:
                print(
                    f"INFO: CACHE HIT: User {current_user.id} | Doc {request.document_id} | "
                    f"Query: '{request.query}' | Matched: '{cached_doc.page_content}' | Score: {similarity:.4f}",
                    flush=True
                )
                answer = cached_doc.metadata.get("answer", "")
                raw_citations = cached_doc.metadata.get("citations", [])
                if isinstance(raw_citations, str):
                    try:
                        citations = json.loads(raw_citations)
                    except Exception:
                        citations = [raw_citations] if raw_citations else []
                elif isinstance(raw_citations, list):
                    citations = raw_citations
                else:
                    citations = []
                
                # Save cache hit to chat history
                ai_msg = ChatHistory(
                    user_id=current_user.id,
                    document_id=doc.id,
                    message=answer,
                    role="ai"
                )
                db.add(ai_msg)
                await db.commit()
                return ChatResponse(answer=answer, citations=citations)
            else:
                print(
                    f"INFO: CACHE MISS (low score): User {current_user.id} | Doc {request.document_id} | "
                    f"Query: '{request.query}' | Best Match: '{cached_doc.page_content}' | Score: {similarity:.4f}",
                    flush=True
                )
        else:
            print(
                f"INFO: CACHE MISS (no matches): User {current_user.id} | Doc {request.document_id} | "
                f"Query: '{request.query}'",
                flush=True
            )
            
    except Exception as e:
        print(f"WARNING: Semantic Cache lookup error (proceeding with generation): {e}", flush=True)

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
    
    # Update Exact Cache
    try:
        cache_payload = json.dumps({"answer": answer, "citations": citations})
        await redis_client.set(exact_cache_key, cache_payload)
    except Exception as e:
        print(f"WARNING: Failed to update Exact Cache: {e}", flush=True)

    # Update Semantic Cache
    try:
        # We store the user's query as the page_content and the answer/document_id/citations in metadata
        cache_store.add_texts(
            texts=[request.query],
            metadatas=[{
                "document_id": request.document_id,
                "answer": answer,
                "citations": json.dumps(citations)
            }]
        )
    except Exception as e:
        print(f"WARNING: Failed to update Semantic Cache: {e}", flush=True)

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
