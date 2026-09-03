from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.db.session import get_db
from backend.db.models import User, Document, ChatHistory, SharedSnapshot
from backend.api.auth import get_current_user
import logging
import json
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_community.vectorstores import Redis
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.outputs import Generation
from langchain_core.output_parsers import StrOutputParser
from backend.core.config import settings
from backend.core.storage import get_storage
from backend.db.vector_store import (
    get_vector_store,
    get_embeddings,
    get_qdrant_client,
    COLLECTION_NAME,
    is_rate_limit_or_quota_error,
    parse_retry_delay,
    EMBEDDING_RATE_LIMITER
)
import uuid
import os
import base64
from qdrant_client.http import models
from langsmith import traceable
import langsmith as ls
import time
import hashlib
import redis.asyncio as redis_async
import re

router = APIRouter()

MAX_COMPARISON_DOCS = 4

class ChatRequest(BaseModel):
    document_id: str | None = None
    document_ids: list[str] | None = None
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
    document_ids: list[str],
    query: str,
    user_id: str,
    doc_metadata_map: dict[str, dict] | None = None,
    bypass_cache: bool = False,
    history_turns: list[dict] = None
) -> tuple[str, list[str], list[str]]:
    t0 = time.time()
    history_turns = history_turns or []
    has_history = len(history_turns) > 0
    doc_metadata_map = doc_metadata_map or {}
    
    sorted_doc_ids = sorted(document_ids)
    is_multi_doc = len(sorted_doc_ids) > 1
    
    # 1. Exact String Cache (L1 Cache) - scoped by multi-doc composite or single-doc
    query_hash = hashlib.sha256(query.encode()).hexdigest()
    if is_multi_doc:
        multi_key = "+".join(sorted_doc_ids)
        exact_cache_key = f"exact_cache:multi:{multi_key}:{query_hash}"
    else:
        exact_cache_key = f"exact_cache:{sorted_doc_ids[0]}:{query_hash}"
    
    redis_client = redis_async.from_url(settings.REDIS_URL)
    
    if not bypass_cache and not has_history:
        try:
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
                    f"INFO: EXACT CACHE HIT: User {user_id} | Docs {sorted_doc_ids} | "
                    f"Query: '{query}' | Time: {time.time() - t0:.3f}s",
                    flush=True
                )
                ls.set_run_metadata(cache_status="hit_l1")
                return answer, citations, []
        except Exception as e:
            print(f"WARNING: Exact Cache lookup error: {e}", flush=True)

    # 2. Semantic Cache (L2 Cache)
    from langchain_community.vectorstores.redis.filters import RedisTag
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
    
    cache_tag = f"multi:{'+'.join(sorted_doc_ids)}" if is_multi_doc else sorted_doc_ids[0]
    
    if not bypass_cache and not has_history:
        try:
            filter_expr = RedisTag("document_id") == cache_tag
            results = cache_store.similarity_search_with_score(
                query,
                k=1,
                filter=filter_expr
            )
            if results:
                cached_doc, score = results[0]
                similarity = 1.0 - score
                
                # Strict defense-in-depth: verify metadata document_id matches cache_tag
                doc_id_in_cache = cached_doc.metadata.get("document_id")
                if doc_id_in_cache != cache_tag:
                    print(
                        f"WARNING: Semantic cache document_id mismatch! Expected '{cache_tag}', got '{doc_id_in_cache}'. Discarding cache hit.",
                        flush=True
                    )
                elif similarity >= 0.92:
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
        except Exception as e:
            print(f"WARNING: Semantic Cache lookup error: {e}", flush=True)

    ls.set_run_metadata(cache_status="miss" if not has_history else "bypassed_history_context")

    # 3. Cross-Document Balanced Multimodal Retrieval & Index Liveness Check
    vector_store = get_vector_store()
    total_budget = 8 if is_multi_doc else 6
    per_doc_quota = max(2, total_budget // len(sorted_doc_ids))
    
    all_retrieved_docs = []
    missing_index_docs = []
    
    for doc_id in sorted_doc_ids:
        doc_filename = doc_metadata_map.get(doc_id, {}).get("filename", f"Doc {doc_id[:8]}")
        base_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="metadata.document_id",
                    match=models.MatchValue(value=doc_id),
                )
            ]
        )
        # Resilient similarity search with rate-limiting & backoff
        doc_results = []
        for attempt in range(1, 5):
            try:
                EMBEDDING_RATE_LIMITER.acquire(tokens_needed=1.0)
                doc_results = vector_store.similarity_search(query, k=per_doc_quota + 2, filter=base_filter)
                break
            except Exception as exc:
                if is_rate_limit_or_quota_error(exc) and attempt < 4:
                    api_delay = parse_retry_delay(exc)
                    sleep_dur = (api_delay + 1.0) if api_delay else (3.0 * (2 ** (attempt - 1)))
                    print(f"WARNING: 429 during similarity_search (attempt {attempt}/4). Retrying in {sleep_dur:.1f}s...", flush=True)
                    time.sleep(sleep_dur)
                else:
                    raise exc
        
        # Pre-query liveness check: if 0 chunks returned, verify if vector index is empty
        if not doc_results:
            try:
                client = get_qdrant_client()
                scroll_check, _ = client.scroll(
                    collection_name=COLLECTION_NAME,
                    scroll_filter=base_filter,
                    limit=1,
                    with_payload=False,
                    with_vectors=False
                )
                if not scroll_check:
                    missing_index_docs.append((doc_id, doc_filename))
                    print(f"WARNING: Document '{doc_filename}' (ID: {doc_id}) has 0 chunks in Qdrant index.", flush=True)
            except Exception as qc_err:
                print(f"WARNING: Qdrant liveness check error for {doc_id}: {qc_err}", flush=True)
        elif len(doc_results) < per_doc_quota:
            print(
                f"WARNING: Document '{doc_filename}' (ID: {doc_id}) returned {len(doc_results)} chunks (below floor quota {per_doc_quota})",
                flush=True
            )
            
        text_chunks = [d for d in doc_results if d.metadata.get("type") not in ["image", "video_frame"]]
        visual_chunks = [d for d in doc_results if d.metadata.get("type") in ["image", "video_frame"]]
        
        # Visual slot preservation per document
        if visual_chunks:
            doc_selected = text_chunks[: max(1, per_doc_quota - 1)] + visual_chunks[:1]
        else:
            doc_selected = text_chunks[:per_doc_quota]
            
        for d in doc_selected:
            d.metadata["doc_filename"] = doc_filename
            d.metadata["source_doc_id"] = doc_id
        all_retrieved_docs.extend(doc_selected)

    # If documents are missing their vector index entirely, update DB status and prompt retry
    if missing_index_docs:
        from backend.db.session import AsyncSessionLocal
        try:
            async with AsyncSessionLocal() as db:
                for mid, mname in missing_index_docs:
                    try:
                        m_uuid = uuid.UUID(mid)
                        doc_obj = await db.get(Document, m_uuid)
                        if doc_obj:
                            doc_obj.status = "failed"
                            doc_obj.error_details = json.dumps(["Vector search index is empty or out of sync. Please retry ingestion."])
                    except Exception:
                        pass
                await db.commit()
        except Exception as db_err:
            print(f"WARNING: Error updating status for zero-chunk documents: {db_err}", flush=True)

        # Single-document mode: return clear actionable prompt
        if not is_multi_doc:
            mid, mname = missing_index_docs[0]
            answer = f"This document's indexed content is currently unavailable or out of sync. Please click 'Retry Ingestion' to re-index it."
            return answer, [], []

        # Multi-document mode: if ALL selected documents are missing indexes
        if len(missing_index_docs) == len(sorted_doc_ids):
            answer = "The selected documents are currently missing their search indexes. Please click 'Retry Ingestion' to re-index them."
            return answer, [], []
        
    docs = all_retrieved_docs[:total_budget]
    
    text_count = sum(1 for d in docs if d.metadata.get("type") not in ["image", "video_frame"])
    visual_count = sum(1 for d in docs if d.metadata.get("type") in ["image", "video_frame"])
    print(
        f"INFO: BALANCED RETRIEVAL: Docs {sorted_doc_ids} | Total: {len(docs)} (Text/Audio: {text_count}, Visual: {visual_count}) | History turns: {len(history_turns)} | Query: '{query}'",
        flush=True
    )
    ls.set_run_metadata(
        retrieved_total=len(docs),
        retrieved_text_count=text_count,
        retrieved_visual_count=visual_count,
        doc_count=len(sorted_doc_ids),
        history_turn_count=len(history_turns)
    )

    llm = get_llm()
    
    # 4. Format context with source tags and build citation mapping
    context_texts = []
    images_content = []
    chunk_citation_map = {}
    valid_doc_citations = set()
    
    for doc_chunk in docs:
        cit_key = None
        doc_fname = doc_chunk.metadata.get("doc_filename", "Document")
        doc_sid = doc_chunk.metadata.get("source_doc_id", "")
        
        if "formatted_timestamp" in doc_chunk.metadata:
            raw_ts = str(doc_chunk.metadata["formatted_timestamp"]).strip()
            cit_key = f"{doc_fname}, {raw_ts}" if is_multi_doc else raw_ts
            tag = f"[Source: {doc_fname} | ID: {doc_sid} | Timestamp {raw_ts}]" if is_multi_doc else f"[Source: {doc_fname} | Timestamp {raw_ts}]"
            valid_doc_citations.add(raw_ts)
            valid_doc_citations.add(raw_ts.replace(" ", ""))
            valid_doc_citations.add(raw_ts.replace("–", "-").replace(" ", ""))
            m_start = re.match(r'(\d{1,2}:\d{2})', raw_ts)
            if m_start:
                valid_doc_citations.add(m_start.group(1))
            valid_doc_citations.add(cit_key)
        elif "page_number" in doc_chunk.metadata:
            raw_pg = str(doc_chunk.metadata["page_number"])
            cit_key = f"{doc_fname}, Pg. {raw_pg}" if is_multi_doc else raw_pg
            tag = f"[Source: {doc_fname} | ID: {doc_sid} | Page {raw_pg}]" if is_multi_doc else f"[Source: {doc_fname} | Page {raw_pg}]"
            valid_doc_citations.add(raw_pg)
            valid_doc_citations.add(cit_key)
            valid_doc_citations.add(f"Pg. {raw_pg}")
            valid_doc_citations.add(f"Page {raw_pg}")
        else:
            tag = f"[Source: {doc_fname} | ID: {doc_sid}]" if is_multi_doc else f"[Source: {doc_fname}]"

        tagged_chunk_text = f"{tag}\n{doc_chunk.page_content}"

        if cit_key:
            if cit_key not in chunk_citation_map:
                chunk_citation_map[cit_key] = []
            chunk_citation_map[cit_key].append(tagged_chunk_text)
            # Also store under raw page/timestamp
            raw_val = doc_chunk.metadata.get("page_number") or doc_chunk.metadata.get("formatted_timestamp")
            if raw_val:
                raw_str = str(raw_val)
                if raw_str not in chunk_citation_map:
                    chunk_citation_map[raw_str] = []
                chunk_citation_map[raw_str].append(tagged_chunk_text)

        context_texts.append(tagged_chunk_text)

        if doc_chunk.metadata.get("type") in ["image", "video_frame"]:
            image_id = doc_chunk.metadata.get("image_id")
            ext = doc_chunk.metadata.get("ext", "png")
            if image_id:
                storage = get_storage()
                img_bytes = storage.get_docstore_image_bytes(image_id, ext)
                if img_bytes:
                    b64_image = base64.b64encode(img_bytes).decode("utf-8")
                    mime = f"image/{ext}" if ext != "jpg" else "image/jpeg"
                    images_content.append(
                        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64_image}"}}
                    )

    context_text = "\n\n---\n\n".join(context_texts)
    
    if is_multi_doc:
        doc_names_list = ", ".join(f"'{doc_metadata_map.get(did, {}).get('filename', did)}'" for did in sorted_doc_ids)
        system_prompt = (
            f"You are an expert AI research assistant performing a multi-document comparison across: {doc_names_list}.\n\n"
            "Guidelines:\n"
            "- Compare, synthesize, and contrast findings, methodologies, architecture, and metrics across the documents.\n"
            "- Clearly identify which document each insight or metric comes from.\n"
            "- Keep your response concise, high-signal, and well-structured with clear comparison points.\n"
            "- Ground your answers strictly in the provided Document Context. For every factual claim, finding, definition, or metric drawn from a document, cite the specific document and page or timestamp using inline brackets (e.g. [Document Title, Pg. 3] or [Document Title, 02:15]).\n"
            "- If an answer is derived purely from conversational memory / conversation history rather than document content, answer naturally and DO NOT include any document citation brackets.\n"
            "- If the question cannot be answered from the document context or conversation history, state clearly what is missing.\n"
            "- Use prior conversation turns to resolve follow-up comparisons.\n\n"
            f"Document Context:\n{context_text}"
        )
    else:
        system_prompt = (
            "You are an expert AI research assistant answering questions based on the provided document context and conversation history.\n\n"
            "Guidelines:\n"
            "- Synthesize and explain in your own words rather than restating the document's structure, section headers, or bullet points verbatim.\n"
            "- Prioritize explaining WHY something matters and how concepts connect, not just listing what the document says.\n"
            "- Keep your response concise, high-signal, and well-structured.\n"
            "- Ground your answers strictly in the provided Document Context. For every factual claim, finding, definition, or metric drawn from the Document Context, cite the specific page or timestamp using inline brackets (e.g. [Pg. 3] or [02:15]).\n"
            "- If an answer is derived purely from conversational memory / conversation history rather than document content, answer naturally and DO NOT include any document citation brackets.\n"
            "- If the question cannot be answered from the document context or conversation history, state clearly that the document does not contain that information.\n"
            "- Use the prior conversation turns to resolve pronouns, references, follow-ups, and user context within this research session.\n\n"
            f"Document Context:\n{context_text}"
        )
    
    from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
    human_content = [{"type": "text", "text": query}] + images_content
    
    messages = [SystemMessage(content=system_prompt)]
    
    for turn in history_turns:
        if turn.get("role") == "user":
            messages.append(HumanMessage(content=turn.get("content", "")))
        elif turn.get("role") == "ai":
            messages.append(AIMessage(content=turn.get("content", "")))
            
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
    
    # 5. Extract and verify citations from actual answer text
    # Match [Doc Name, Pg. 3] or [Doc Name, Pg. 1, 3] or [Doc Name, 02:15] or [Pg. 3] or [02:15] or [00:00-00:10]
    inline_matches_multi = re.findall(
        r'\[([^\]]+?),\s*(?:(?:pg\.?|page|pages)\s*)?(\d{1,3}(?:\s*,\s*(?:pg\.?|page)?\s*\d{1,3})*)\]|\[([^\]]+?),\s*(\d{1,2}:\d{2}(?:\s*[-–]\s*\d{1,2}:\d{2})*(?:\s*,\s*\d{1,2}:\d{2})*)\]',
        answer,
        flags=re.IGNORECASE
    )
    inline_matches_single = re.findall(
        r'\[(?:pg\.?\s*|page\s*)?(\d{1,3})\]|\[(\d{1,2}:\d{2}(?:\s*[-–]\s*\d{1,2}:\d{2})?)\]',
        answer,
        flags=re.IGNORECASE
    )
    
    citations = []
    seen_citations = set()
    
    # Parse multi-doc formatted citations first
    for doc_m, pg_m, doc_m2, ts_m in inline_matches_multi:
        doc_part = (doc_m or doc_m2).strip()
        val_part = pg_m or ts_m
        
        # Check if doc_part is actually a page reference (e.g. "Pg. 1" or "1" in [Pg. 1, 10] or [1, 10]) in single-doc mode
        m_page_lead = re.match(r'^(?:(?:pg\.?|page|pages)\s*)?(\d{1,3})$', doc_part, re.IGNORECASE)
        if m_page_lead and not is_multi_doc:
            lead_page = m_page_lead.group(1)
            sub_pages = [lead_page] + re.findall(r'\d{1,3}', pg_m or "")
            for sp in sub_pages:
                cit_to_add = f"Pg. {sp}"
                if (sp in valid_doc_citations or cit_to_add in valid_doc_citations) and cit_to_add not in seen_citations:
                    seen_citations.add(cit_to_add)
                    citations.append(cit_to_add)
            continue

        if pg_m:
            # Handle comma-separated pages e.g. "1, 3" or "1, Pg. 3"
            sub_pages = re.findall(r'\d{1,3}', pg_m)
            for sp in sub_pages:
                full_cit = f"{doc_part}, Pg. {sp}"
                if full_cit not in seen_citations:
                    seen_citations.add(full_cit)
                    citations.append(full_cit)
        elif ts_m:
            sub_ts = re.findall(r'\d{1,2}:\d{2}(?:\s*[-–]\s*\d{1,2}:\d{2})?', ts_m)
            for st in sub_ts:
                full_cit = f"{doc_part}, {st.strip()}"
                if full_cit not in seen_citations:
                    seen_citations.add(full_cit)
                    citations.append(full_cit)

    # Parse single citations
    for pg_match, ts_match in inline_matches_single:
        val = (pg_match or ts_match or "").strip()
        if not val:
            continue
        val_norm = val.replace("–", "-").replace(" ", "")
        is_valid = (
            val in valid_doc_citations
            or val_norm in valid_doc_citations
            or f"Pg. {val}" in valid_doc_citations
            or (ts_match and ts_match[:5] in valid_doc_citations)
        )
        if is_valid:
            # If multi-doc, find which doc it belongs to
            matched_full = None
            if is_multi_doc:
                for full_key in chunk_citation_map:
                    if full_key.endswith(f"Pg. {val}") or full_key.endswith(val) or full_key.endswith(val_norm):
                        matched_full = full_key
                        break
            cit_to_add = matched_full if matched_full else (f"Pg. {val}" if pg_match else val)
            if cit_to_add not in seen_citations:
                seen_citations.add(cit_to_add)
                citations.append(cit_to_add)

    # If conversational memory or no citations
    if not citations:
        retrieved_contexts = []
    else:
        retrieved_contexts = []
        for cit in citations:
            # 1. Exact match
            matched_texts = chunk_citation_map.get(cit, [])
            # 2. Suffix / partial match (e.g. filename without .pdf or normalized spacing)
            if not matched_texts:
                cit_norm = cit.lower().replace("_", " ").replace(".pdf", "").replace(".mp4", "").replace(".mp3", "")
                for k, v in chunk_citation_map.items():
                    k_norm = k.lower().replace("_", " ").replace(".pdf", "").replace(".mp4", "").replace(".mp3", "")
                    if cit_norm in k_norm or k_norm in cit_norm:
                        matched_texts = v
                        break
            for text in matched_texts:
                if text not in retrieved_contexts:
                    retrieved_contexts.append(text)
        if not retrieved_contexts:
            retrieved_contexts = [doc.page_content for doc in docs]
    
    # Update Exact & Semantic Cache only if standalone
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
                    "document_id": cache_tag,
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
    target_doc_ids = []
    if request.document_ids and len(request.document_ids) > 0:
        target_doc_ids = [str(d).strip() for d in request.document_ids if str(d).strip()]
    elif request.document_id:
        target_doc_ids = [request.document_id.strip()]

    if not target_doc_ids:
        raise HTTPException(status_code=400, detail="At least one document_id or document_ids must be provided")

    if len(target_doc_ids) > MAX_COMPARISON_DOCS:
        raise HTTPException(
            status_code=400,
            detail=f"Comparison limit exceeded: Maximum {MAX_COMPARISON_DOCS} documents can be compared simultaneously"
        )

    # Verify documents belong to user and are in ready status
    try:
        doc_uuids = [uuid.UUID(did) for did in target_doc_ids]
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid document ID format in document list")

    docs_query = await db.execute(
        select(Document).where(Document.id.in_(doc_uuids), Document.user_id == current_user.id)
    )
    db_docs = docs_query.scalars().all()
    if len(db_docs) != len(target_doc_ids):
        raise HTTPException(status_code=404, detail="One or more documents not found or access denied")

    not_ready = [d.filename for d in db_docs if d.status not in ("ready", "partial")]
    if not_ready:
        raise HTTPException(
            status_code=400,
            detail=f"Documents not ready for querying: {', '.join(not_ready)}"
        )

    doc_metadata_map = {
        str(d.id): {"filename": d.filename, "modality": d.modality}
        for d in db_docs
    }

    is_multi_doc = len(target_doc_ids) > 1
    sorted_doc_ids = sorted(target_doc_ids)
    session_key = f"multi:{'+'.join(sorted_doc_ids)}" if is_multi_doc else sorted_doc_ids[0]

    # Fetch prior conversation history for this session (up to 6 rows = 3 full turns)
    if is_multi_doc:
        history_res = await db.execute(
            select(ChatHistory)
            .where(
                ChatHistory.user_id == current_user.id,
                ChatHistory.session_key == session_key
            )
            .order_by(ChatHistory.created_at.desc())
            .limit(6)
        )
    else:
        history_res = await db.execute(
            select(ChatHistory)
            .where(
                ChatHistory.user_id == current_user.id,
                (ChatHistory.session_key == session_key) | ((ChatHistory.document_id == doc_uuids[0]) & (ChatHistory.session_key == None))
            )
            .order_by(ChatHistory.created_at.desc())
            .limit(6)
        )

    recent_history_rows = list(reversed(history_res.scalars().all()))
    history_turns = [{"role": r.role, "content": r.message} for r in recent_history_rows]

    # Save user query to chat history
    user_msg = ChatHistory(
        user_id=current_user.id,
        document_id=doc_uuids[0],
        session_key=session_key,
        message=request.query,
        role="user"
    )
    db.add(user_msg)
    await db.commit()

    # Call the pipeline
    answer, citations, retrieved_contexts = await run_chat_pipeline(
        document_ids=target_doc_ids,
        query=request.query,
        user_id=str(current_user.id),
        doc_metadata_map=doc_metadata_map,
        bypass_cache=request.bypass_cache,
        history_turns=history_turns
    )

    # Save AI response to chat history
    ai_msg = ChatHistory(
        user_id=current_user.id,
        document_id=doc_uuids[0],
        session_key=session_key,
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


@router.get("/history", response_model=list[ChatHistoryMessage])
@router.get("/history/{document_id}", response_model=list[ChatHistoryMessage])
async def get_chat_history(
    document_id: str | None = None,
    document_ids: str | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Retrieve stored chat history messages for either a single document or a multi-document comparison session.
    """
    import re

    if document_ids:
        raw_ids = [d.strip() for d in document_ids.split(",") if d.strip()]
        sorted_ids = sorted(raw_ids)
        if len(sorted_ids) > 1:
            session_key = f"multi:{'+'.join(sorted_ids)}"
            result = await db.execute(
                select(ChatHistory)
                .where(
                    ChatHistory.user_id == current_user.id,
                    ChatHistory.session_key == session_key
                )
                .order_by(ChatHistory.created_at.asc())
            )
            rows = result.scalars().all()
        else:
            document_id = sorted_ids[0]
            doc_uuid = uuid.UUID(document_id)
            result = await db.execute(
                select(ChatHistory)
                .where(
                    ChatHistory.user_id == current_user.id,
                    (ChatHistory.session_key == str(doc_uuid)) | ((ChatHistory.document_id == doc_uuid) & (ChatHistory.session_key == None))
                )
                .order_by(ChatHistory.created_at.asc())
            )
            rows = result.scalars().all()
    elif document_id:
        try:
            doc_uuid = uuid.UUID(document_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid document ID format")

        result = await db.execute(
            select(ChatHistory)
            .where(
                ChatHistory.user_id == current_user.id,
                (ChatHistory.session_key == str(doc_uuid)) | ((ChatHistory.document_id == doc_uuid) & (ChatHistory.session_key == None))
            )
            .order_by(ChatHistory.created_at.asc())
        )
        rows = result.scalars().all()
    else:
        raise HTTPException(status_code=400, detail="Must provide document_id or document_ids parameter")

    messages = []
    for r in rows:
        citations = []
        if r.role == "ai":
            raw_cits = re.findall(
                r'\[([^\]]+?,\s*(?:pg\.?\s*|page\s*)?\d{1,3})\]|\[([^\]]+?,\s*\d{1,2}:\d{2})\]|\[(?:pg\.?\s*|page\s*)?(\d{1,3})\]|\[(\d{1,2}:\d{2})\]',
                r.message,
                flags=re.IGNORECASE
            )
            seen = set()
            for full_m, ts_full_m, pg_match, ts_match in raw_cits:
                val = full_m or ts_full_m or pg_match or ts_match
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


class ShareConversationResponse(BaseModel):
    share_token: str
    share_url: str


class SharedDocumentMetadata(BaseModel):
    id: str
    filename: str
    modality: str | None = "pdf"


class SharedConversationResponse(BaseModel):
    share_token: str
    documents: list[SharedDocumentMetadata] = []
    messages: list[ChatHistoryMessage] = []
    created_at: str | None = None


@router.post("/{session_id}/share", response_model=ShareConversationResponse)
async def share_conversation(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Generate a static, frozen snapshot of the chat conversation session in SharedSnapshot.
    """
    import secrets
    import re
    from datetime import datetime

    token = secrets.token_urlsafe(16)
    clean_session_id = session_id.strip()

    if clean_session_id.startswith("multi:"):
        raw_ids = clean_session_id.replace("multi:", "").split("+")
    elif clean_session_id.startswith("comp-"):
        raw_ids = clean_session_id.replace("comp-", "").split("+")
    elif "," in clean_session_id:
        raw_ids = clean_session_id.split(",")
    elif "+" in clean_session_id:
        raw_ids = clean_session_id.split("+")
    else:
        raw_ids = [clean_session_id]

    raw_ids = [i.strip() for i in raw_ids if i.strip()]
    sorted_ids = sorted(raw_ids)

    # 1. Fetch document metadata
    doc_uuids = []
    for d_id in sorted_ids:
        try:
            doc_uuids.append(uuid.UUID(d_id))
        except ValueError:
            pass

    docs_res = await db.execute(
        select(Document).where(Document.id.in_(doc_uuids), Document.user_id == current_user.id)
    )
    found_docs = docs_res.scalars().all()
    if not found_docs:
        raise HTTPException(status_code=404, detail="Documents not found or unauthorized")

    # 2. Fetch current messages for this session
    if len(sorted_ids) > 1:
        session_key = f"multi:{'+'.join(sorted_ids)}"
        result = await db.execute(
            select(ChatHistory)
            .where(
                ChatHistory.user_id == current_user.id,
                ChatHistory.session_key == session_key
            )
            .order_by(ChatHistory.created_at.asc())
        )
        history_rows = result.scalars().all()
    else:
        doc_uuid = doc_uuids[0]
        result = await db.execute(
            select(ChatHistory)
            .where(
                ChatHistory.user_id == current_user.id,
                (ChatHistory.session_key == str(doc_uuid)) | ((ChatHistory.document_id == doc_uuid) & (ChatHistory.session_key == None))
            )
            .order_by(ChatHistory.created_at.asc())
        )
        history_rows = result.scalars().all()

    # 3. Parse and freeze citations into static JSON payload
    frozen_messages = []
    for r in history_rows:
        citations = []
        if r.role == "ai":
            raw_cits = re.findall(
                r'\[([^\]]+?,\s*(?:pg\.?\s*|page\s*)?\d{1,3})\]|\[(?:pg\.?\s*|page\s*)?(\d{1,3})\]|\[(\d{1,2}:\d{2})\]',
                r.message,
                flags=re.IGNORECASE
            )
            seen = set()
            for full_m, pg_match, ts_match in raw_cits:
                val = full_m or pg_match or ts_match
                if val and val not in seen:
                    seen.add(val)
                    citations.append(val)

        frozen_messages.append({
            "id": str(r.id),
            "role": r.role,
            "content": r.message,
            "citations": citations,
            "created_at": r.created_at.isoformat() if r.created_at else None
        })

    frozen_documents = [
        {
            "id": str(d.id),
            "filename": d.filename,
            "modality": d.modality or "pdf"
        }
        for d in found_docs
    ]

    snapshot_payload = {
        "documents": frozen_documents,
        "messages": frozen_messages,
        "created_at": datetime.utcnow().isoformat()
    }

    # 4. Save to SharedSnapshot table
    new_snapshot = SharedSnapshot(
        share_token=token,
        owner_id=current_user.id,
        original_session_id=clean_session_id,
        snapshot_payload=snapshot_payload
    )
    db.add(new_snapshot)
    await db.commit()

    return ShareConversationResponse(
        share_token=token,
        share_url=f"/share/{token}"
    )


@router.get("/shared/{share_token}", response_model=SharedConversationResponse)
async def get_shared_conversation(
    share_token: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Authenticated endpoint to retrieve a frozen SharedSnapshot by token.
    Only logged-in users are permitted to access shared conversation snapshots.
    """
    res = await db.execute(
        select(SharedSnapshot).where(SharedSnapshot.share_token == share_token)
    )
    snapshot = res.scalar_one_or_none()

    if not snapshot:
        raise HTTPException(
            status_code=404,
            detail="Shared conversation snapshot not found or link has expired"
        )

    payload = snapshot.snapshot_payload or {}
    documents_raw = payload.get("documents", [])
    messages_raw = payload.get("messages", [])

    return SharedConversationResponse(
        share_token=snapshot.share_token,
        documents=[SharedDocumentMetadata(**d) for d in documents_raw],
        messages=[ChatHistoryMessage(**m) for m in messages_raw],
        created_at=payload.get("created_at") or snapshot.created_at.isoformat()
    )



