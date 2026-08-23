from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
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
from langsmith import traceable
import langsmith as ls
import time
import hashlib
import redis.asyncio as redis_async

router = APIRouter()

class ChatRequest(BaseModel):
    document_id: str
    query: str
    bypass_cache: bool = False

class ChatResponse(BaseModel):
    answer: str
    citations: list[str]
    retrieved_contexts: list[str] = []

def get_llm():
    return ChatGoogleGenerativeAI(
        model="gemini-3.1-flash-lite",
        google_api_key=settings.GEMINI_API_KEY,
        temperature=0.0
    )

@traceable(run_type="chain", name="VisiDoc Chat Pipeline")
async def run_chat_pipeline(
    document_id: str,
    query: str,
    user_id: str,
    bypass_cache: bool = False,
    history_turns: list[dict] = None
) -> tuple[str, list[str], list[str]]:
    t0 = time.time()
    history_turns = history_turns or []
    has_history = len(history_turns) > 0
    
    # 1. Exact String Cache (L1 Cache) - only applicable for cold queries without active history context
    query_hash = hashlib.sha256(query.encode()).hexdigest()
    exact_cache_key = f"exact_cache:{document_id}:{query_hash}"
    
    redis_client = redis_async.from_url(settings.REDIS_URL)
    
    if not bypass_cache and not has_history:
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
                    f"INFO: EXACT CACHE HIT: User {user_id} | Doc {document_id} | "
                    f"Query: '{query}' | Time: {time.time() - t0:.3f}s",
                    flush=True
                )
                ls.set_run_metadata(cache_status="hit_l1")
                return answer, citations, []
        except Exception as e:
            print(f"WARNING: Exact Cache lookup error: {e}", flush=True)

    # 2. Semantic Cache (L2 Cache) - only applicable for cold queries without active history context
    embeddings = get_embeddings()
    
    cache_store = Redis(
        redis_url=settings.REDIS_URL,
        index_name="semantic_cache",
        embedding=embeddings,
        index_schema={
            "tag": [{"name": "document_id"}],
            "text": [{"name": "answer"}, {"name": "citations"}],
        },
    )
    
    if not bypass_cache and not has_history:
        try:
            from redis.exceptions import ResponseError
            try:
                filter_str = f'@document_id:{{"{document_id}"}}'
                
                t_emb_start = time.time()
                results = cache_store.similarity_search_with_score(
                    query, 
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
                print(f"WARNING: Semantic Cache filter fallback: {e}", flush=True)
                results = []

            if results:
                cached_doc, score = results[0]
                similarity = 1.0 - score
                
                if similarity >= 0.92:
                    print(
                        f"INFO: CACHE HIT: User {user_id} | Doc {document_id} | "
                        f"Query: '{query}' | Matched: '{cached_doc.page_content}' | Score: {similarity:.4f}",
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
                    
                    ls.set_run_metadata(cache_status="hit_l2", semantic_score=similarity)
                    return answer, citations, [cached_doc.page_content]
                else:
                    print(
                        f"INFO: CACHE MISS (low score): User {user_id} | Doc {document_id} | "
                        f"Query: '{query}' | Best Match: '{cached_doc.page_content}' | Score: {similarity:.4f}",
                        flush=True
                    )
            else:
                print(
                    f"INFO: CACHE MISS (no matches): User {user_id} | Doc {document_id} | "
                    f"Query: '{query}'",
                    flush=True
                )
                
        except Exception as e:
            print(f"WARNING: Semantic Cache lookup error (proceeding with generation): {e}", flush=True)

    ls.set_run_metadata(cache_status="miss" if not has_history else "bypassed_history_context")

    # RAG setup: Balanced Multimodal Retrieval
    vector_store = get_vector_store()
    
    # Step 1: Base search across all chunks for this document
    base_filter = models.Filter(
        must=[
            models.FieldCondition(
                key="metadata.document_id",
                match=models.MatchValue(value=document_id),
            )
        ]
    )
    all_results = vector_store.similarity_search(query, k=6, filter=base_filter)
    
    text_chunks = [d for d in all_results if d.metadata.get("type") not in ["image", "video_frame"]]
    visual_chunks = [d for d in all_results if d.metadata.get("type") in ["image", "video_frame"]]
    
    # Step 2: If visual chunks are available in the document but were crowded out, retrieve top visual chunks
    if len(visual_chunks) < 2:
        visual_filter = models.Filter(
            must=[
                models.FieldCondition(key="metadata.document_id", match=models.MatchValue(value=document_id)),
                models.Filter(
                    should=[
                        models.FieldCondition(key="metadata.type", match=models.MatchValue(value="image")),
                        models.FieldCondition(key="metadata.type", match=models.MatchValue(value="video_frame")),
                    ]
                )
            ]
        )
        try:
            extra_visual = vector_store.similarity_search(query, k=2, filter=visual_filter)
            for vd in extra_visual:
                if not any(vd.page_content == existing.page_content for existing in visual_chunks):
                    visual_chunks.append(vd)
        except Exception as e:
            print(f"WARNING: Visual filter search error: {e}", flush=True)
            
    # Combine: allocate up to 4 text/audio slots + up to 2 visual slots
    if visual_chunks:
        docs = text_chunks[:4] + visual_chunks[:2]
    else:
        # Graceful fallback for text-only or audio-only documents
        docs = all_results[:6]
        
    text_count = sum(1 for d in docs if d.metadata.get("type") not in ["image", "video_frame"])
    visual_count = sum(1 for d in docs if d.metadata.get("type") in ["image", "video_frame"])
    print(
        f"INFO: BALANCED RETRIEVAL: Doc {document_id} | Total: {len(docs)} (Text/Audio: {text_count}, Visual: {visual_count}) | History turns: {len(history_turns)} | Query: '{query}'",
        flush=True
    )
    ls.set_run_metadata(retrieved_text_count=text_count, retrieved_visual_count=visual_count, history_turn_count=len(history_turns))
    
    llm = get_llm()
    
    # 2. Format context with source tags and build citation mapping
    context_texts = []
    images_content = []
    chunk_citation_map = {}
    valid_doc_citations = set()
    
    for doc_chunk in docs:
        cit_key = None
        if "formatted_timestamp" in doc_chunk.metadata:
            cit_key = str(doc_chunk.metadata["formatted_timestamp"])
            tag = f"[Timestamp {cit_key}]"
        elif "page_number" in doc_chunk.metadata:
            cit_key = str(doc_chunk.metadata["page_number"])
            tag = f"[Page {cit_key}]"
        else:
            tag = "[Context]"

        if cit_key:
            valid_doc_citations.add(cit_key)
            if cit_key not in chunk_citation_map:
                chunk_citation_map[cit_key] = []
            chunk_citation_map[cit_key].append(doc_chunk.page_content)

        context_texts.append(f"{tag}\n{doc_chunk.page_content}")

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

    context_text = "\n\n---\n\n".join(context_texts)
    
    system_prompt = (
        "You are an expert AI research assistant answering questions based on the provided document context and conversation history.\n\n"
        "Guidelines:\n"
        "- Synthesize and explain in your own words rather than restating the document's structure, section headers, or bullet points verbatim.\n"
        "- Prioritize explaining WHY something matters and how concepts connect, not just listing what the document says.\n"
        "- Keep your response concise, high-signal, and well-structured.\n"
        "- Ground your answers strictly in the provided Document Context. For every factual claim, finding, definition, or metric drawn from the Document Context, cite the specific page or timestamp using inline brackets (e.g. [Pg. 3] or [02:15]).\n"
        "- If an answer is derived purely from conversational memory / conversation history (such as recalling the user's name, user preferences, clarifications, or previous chat exchanges) rather than document content, answer naturally and DO NOT include any document citation brackets.\n"
        "- If the question cannot be answered from the document context or conversation history, state clearly that the document does not contain that information.\n"
        "- Use the prior conversation turns to resolve pronouns, references, follow-ups, and user context within this research session.\n\n"
        f"Document Context:\n{context_text}"
    )
    
    from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
    human_content = [{"type": "text", "text": query}] + images_content
    
    messages = [SystemMessage(content=system_prompt)]
    
    # Inject prior conversation turns chronologically (oldest to newest)
    for turn in history_turns:
        if turn.get("role") == "user":
            messages.append(HumanMessage(content=turn.get("content", "")))
        elif turn.get("role") == "ai":
            messages.append(AIMessage(content=turn.get("content", "")))
            
    # Append current turn
    messages.append(HumanMessage(content=human_content))
    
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
    
    # 3. Extract and verify citations from the actual answer text
    import re
    inline_matches = re.findall(
        r'\[(?:pg\.?\s*|page\s*)?(\d{1,3})\]|\[(\d{1,2}:\d{2})\]',
        answer,
        flags=re.IGNORECASE
    )
    
    citations = []
    seen_citations = set()
    for pg_match, ts_match in inline_matches:
        val = pg_match or ts_match
        if val and val in valid_doc_citations and val not in seen_citations:
            seen_citations.add(val)
            citations.append(val)

    # If the answer was conversational memory / greeting / unsupported by document context:
    # suppress citations and retrieved_contexts completely
    if not citations:
        retrieved_contexts = []
    else:
        retrieved_contexts = []
        for cit in citations:
            for text in chunk_citation_map.get(cit, []):
                if text not in retrieved_contexts:
                    retrieved_contexts.append(text)
        # Fallback to all retrieved chunks if none matched directly
        if not retrieved_contexts:
            retrieved_contexts = [doc.page_content for doc in docs]
    
    # Update Exact & Semantic Cache only if standalone (no prior conversation history)
    if not has_history:
        try:
            cache_payload = json.dumps({"answer": answer, "citations": citations})
            await redis_client.set(exact_cache_key, cache_payload)
        except Exception as e:
            print(f"WARNING: Failed to update Exact Cache: {e}", flush=True)

        try:
            cache_store.add_texts(
                texts=[query],
                metadatas=[{
                    "document_id": document_id,
                    "answer": answer,
                    "citations": json.dumps(citations)
                }]
            )
        except Exception as e:
            print(f"WARNING: Failed to update Semantic Cache: {e}", flush=True)

    return answer, citations, retrieved_contexts


@router.post("/", response_model=ChatResponse)
async def chat_with_document(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    # Verify document belongs to user and is ready
    try:
        doc_uuid = uuid.UUID(request.document_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid document ID format")

    doc = await db.get(Document, doc_uuid)
    if not doc or doc.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found.")
    if doc.status != "ready":
        raise HTTPException(status_code=400, detail="Document is not ready for querying.")
    
    # Fetch prior conversation history for this document (up to 6 rows = 3 full turns)
    history_res = await db.execute(
        select(ChatHistory)
        .where(ChatHistory.document_id == doc.id)
        .order_by(ChatHistory.created_at.desc())
        .limit(6)
    )
    # Order chronologically: oldest to newest
    recent_history_rows = list(reversed(history_res.scalars().all()))
    history_turns = [{"role": r.role, "content": r.message} for r in recent_history_rows]

    # Save user query to chat history
    user_msg = ChatHistory(
        user_id=current_user.id,
        document_id=doc.id,
        message=request.query,
        role="user"
    )
    db.add(user_msg)
    await db.commit()

    # Call the traceable pipeline with chronological conversation history
    answer, citations, retrieved_contexts = await run_chat_pipeline(
        document_id=request.document_id,
        query=request.query,
        user_id=str(current_user.id),
        bypass_cache=request.bypass_cache,
        history_turns=history_turns
    )

    # Save AI response to chat history
    ai_msg = ChatHistory(
        user_id=current_user.id,
        document_id=doc.id,
        message=answer,
        role="ai"
    )
    db.add(ai_msg)
    await db.commit()
    
    return ChatResponse(
        answer=answer,
        citations=citations,
        retrieved_contexts=retrieved_contexts
    )


class ChatHistoryMessage(BaseModel):
    id: str
    role: str
    content: str
    citations: list[str] = []
    created_at: str | None = None


@router.get("/history/{document_id}", response_model=list[ChatHistoryMessage])
async def get_chat_history(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Retrieve stored chat history messages for a specific document.
    - Security: Authenticates user, verifies document ownership.
    - Preserves message ordering (chronological).
    - Extracts inline citation metadata so citations remain interactive on reload.
    """
    import re

    try:
        doc_uuid = uuid.UUID(document_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid document ID format")

    doc = await db.get(Document, doc_uuid)
    if not doc or doc.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Document not found")

    result = await db.execute(
        select(ChatHistory)
        .where(ChatHistory.document_id == doc_uuid)
        .order_by(ChatHistory.created_at.asc())
    )
    rows = result.scalars().all()

    messages = []
    for r in rows:
        citations = []
        if r.role == "ai":
            raw_cits = re.findall(
                r'\[(?:pg\.?\s*|page\s*)?(\d{1,3})\]|\[(\d{1,2}:\d{2})\]',
                r.message,
                flags=re.IGNORECASE
            )
            seen = set()
            for pg_match, ts_match in raw_cits:
                val = pg_match or ts_match
                if val and val not in seen:
                    seen.add(val)
                    citations.append(val)

        messages.append(
            ChatHistoryMessage(
                id=str(r.id),
                role=r.role,
                content=r.message,
                citations=citations,
                created_at=r.created_at.isoformat() if r.created_at else None
            )
        )

    return messages

