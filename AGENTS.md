# AGENTS.md - VisiDoc

Persistent context for any agent working in this repo. Read this before making changes.
Full design reference: docs/TDD.md

## What this project is

VisiDoc is a multimodal RAG chatbot (PDF, image, chart, diagram, table, audio, video) built
on the Google Gemini API. Primary demo document: "Attention Is All You Need" (Vaswani et al., 2017).

## Current build phase

We are building in phases (see docs/TDD.md Section 12). Only work within the current phase
unless explicitly told otherwise. Do not implement functionality from a later phase even if it
seems convenient to add while you are in a related file.

Current phase: Phase 6 (Frontend) in progress. Completed: Dashboard screen fully built and wired to real backend (JWT auth, multipart upload, live status polling via GET /api/upload/documents and GET /api/upload/status/{id}) — verified via both curl scripts and manual browser testing. Next up: Chat Interface screen (Stitch screen ID f6e02d9e67ae435c8b7e690b5a8ad6a9, "Source Viewer Active State"), followed by the Upload processing/error state screens already designed in Stitch (screen IDs a1fe438c, 78eaebba, a7fd9877).

## Tech stack - do not substitute without asking

- Backend: Python, FastAPI, Pydantic, SQLAlchemy
- AI framework: LangChain
- Models: gemini-3.1-flash-lite (pinned unified LLM across chat, vision summaries, and Ragas evaluation; free tier limit confirmed at 500 requests/day and 15 RPM, providing 25x headroom over standard Flash tier's 20 RPD cap; note: Lite tier has slightly reduced fine-grained visual reasoning compared to full Flash/Pro), gemini-embedding-2-preview (Embeddings).
- Document processing: PyMuPDF, pdfplumber, Pytesseract
- Media processing: Whisper, OpenCV, FFmpeg
- Vector DB: Qdrant
- Relational DB: PostgreSQL
- Cache: Redis (semantic cache)
- Frontend: React, Next.js, TypeScript, Tailwind CSS, shadcn/ui (UI screens designed in Google Stitch)
- Deployment: Docker, Docker Compose
- Observability/eval: LangSmith, Ragas

## Locked Design Tokens & Stitch Screen Translation Policy

When implementing or fetching ANY screen from Google Stitch, DO NOT use Stitch's generic Material-3 / Playfair / Inter values literally. ALWAYS map and cross-check against our locked project design system:
- **Typography**: `Newsreader` (Headlines / Editorial Serif `font-serif`), `IBM Plex Sans` (Body / UI `font-sans`), `IBM Plex Mono` (Labels / Citations `font-mono`).
- **Color Palette**:
  - `Cotton` (`#F5F6F8` background, `#FFFFFF` surfaces, `#F1F4F8` subtle)
  - `Ink` (`#1F2A44` primary text, `#57657E` muted, `#8E9BAE` faint)
  - `Lens Teal` (`#0F766E` primary active, `#09534E` dark, `#E6F5F4` light)
  - `Citation Gold` (`#B8862E` secondary accent/citations, `#FAF4EB` light)
  - `Fog` (`#D9DEE7` structural borders, `#EBF0F6` light, `#BCC5D4` dark)
  - Semantics: `Status Ready` (`#16A34A` / `#DCFCE7`), `Status Failed` (`#DC2626` / `#FEE2E2`).

## Folder structure - keep new files in the right place

visidoc/
- frontend/             (Next.js app - Stitch-generated screens land here)
- backend/
  - api/                (FastAPI routers)
  - pipelines/          (PDF / image / audio / video processing)
  - retrievers/         (Multi-Vector Retriever logic)
  - main.py
- data/
  - uploads/            (raw uploaded files)
  - docstore/           (raw images for Multi-Vector Retrieval)
- docker/
- docs/                 (TDD.md and other design docs)
- tests/                (Ragas evaluation scripts)
- requirements.txt
- docker-compose.yml
- .env                  (never commit this - see .env.example)

## Environment variables

Defined in .env (gitignored), template in .env.example:
GEMINI_API_KEY, DATABASE_URL, QDRANT_URL, QDRANT_API_KEY, JWT_SECRET, REDIS_URL, LANGCHAIN_API_KEY

## Git / commit conventions

- Commit after each logical change, with a descriptive message. Do not batch an entire
  multi-file task into one commit.
- Never commit .env, data/uploads/* or data/docstore/* (real files) - placeholders only.
- Before running terminal commands that install packages, modify the database schema, or touch
  Docker, stop and summarize what you are about to do.

## Open design decisions - ask before assuming

These are unresolved per TDD Section 13. If a task touches one of these, ask which direction
to take rather than picking one silently:

1. Image classifier method (must NOT call Gemini - defeats the cost-saving purpose of Section 4.4)
2. Gemini model split between classification/simple tasks (Flash) vs. final generation (Pro)
3. Text chunking strategy (size/overlap/splitting method) for parent-child chunking
4. Equation handling in PDF extraction (LaTeX vs. image vs. OCR passthrough)
5. Qdrant to Document Store linking schema (metadata field vs. Postgres mapping table)
6. Whether/when to add a re-ranking step to retrieval
7. Video pipeline failure handling (e.g. fallback if key-frame extraction fails)
8. Upload security hardening (magic-byte validation, size limits, sandboxing)
9. Observability SLO thresholds (Ragas score minimum, latency percentile, alerting)
10. Retrieval ambiguity: generic queries (e.g., "the diagram") may retrieve an unintended image summary when multiple figures exist (re-ranking deferred per item 6).
11. Vision summary granularity: Vision-generated image/frame summaries can be imprecise on fine visual detail (e.g. exact counts), which propagates to retrieval and generation even when the final LLM call itself works correctly.
12. Embedding rate limits on large document ingestion: Real-world large financial filings (e.g. 40-80+ page 10-Q/10-K reports producing 100+ chunks) hit Gemini free-tier embedding rate limits (100 req/min). Handled via chunk batching (size 25), inter-batch throttling, and tenacity exponential backoff on 429 / RESOURCE_EXHAUSTED errors.


## Things not to do

- Do not implement Phase 3+ (image classification, Multi-Vector Retrieval, audio/video) while
  Phase 1 or Phase 2 is in progress.
- Do not wire the frontend to real API calls until Phase 2's /chat endpoint is validated -
  Stitch-exported screens should stay as static/mock UI until then.
- Do not add new top-level dependencies without noting them in requirements.txt /
  package.json in the same commit.

## Known Issues / Next Session TODO

Phase 6 persistent 3-panel application shell (NotebookLM pattern) implemented and verified:
- Persistent top header, collapsible left sidebar library, direct modality picker dropdown (`New Document ▼`), and responsive mobile drawer transitions verified and working (`d909ef8`, `713ea3c`).
- Document-specific suggested questions with on-demand DB backfill and loading skeleton verified (`4c88f77`).
- Balanced Multimodal Retrieval with visual slot guarantees implemented and verified across both video and speech media (`f281fe2`).
- Real `.mp4` video upload, live status polling, document switching, timestamp citations, and Source Viewer inspection verified end-to-end.
- Source Viewer high-DPI PDF page rendering with multi-tier fuzzy highlight fallback (Tier 1 exact -> Tier 2 anchor n-gram -> Tier 3 sub-window -> clean zero-match) and IDOR multi-tenant security verified end-to-end (`c7c5841`).
- Chat history resumption on mount: `GET /api/chat/history/{document_id}` restores existing messages, timestamps, and interactive citations upon selecting/reopening documents (`a6be7dd`).
- Multi-turn conversation memory: `run_chat_pipeline` injects sliding-window chronological history (up to 3 full turns = 6 messages) into generation context, enabling user context retention, pronoun resolution, and follow-up disambiguation with active-session cache bypass (`99497ba`).

- Conversational Memory vs. Grounded Document Citation Suppression: Verified and fixed (`2c5819f`). Memory-only turns return empty citations and do not trigger phantom Source Viewer popups.
- Proactive Embedding Rate Limiter & Concurrency Locking: Implemented in `backend/db/vector_store.py` (`TokenBucketRateLimiter`, `EMBEDDING_CONCURRENCY_LOCK`, dynamic `retryDelay` parsing from Gemini 429 exceptions) with plain-language frontend status surfacing (`DocumentSidebar.tsx`, `StudioEmptyState.tsx`) and verified via `tests/test_embedding_rate_limiter.py`.
- Multi-Document Mixed-Modality Stress Testing: Verified live across 5 realistic mixed scenarios (`scripts/test_multi_doc_stress.py`):
  1. PDF + PDF (Transduction vs. Bidirectional Pretraining with `[Doc, Pg. X]` page citations)
  2. PDF + Video (Paper error rate vs. Lecture skip-connection gradient highway with `[PDF, Pg. X]` and `[Video, MM:SS]` timestamp citations)
  3. PDF + Audio (Audited 10-Q filing vs. CEO spoken interview backlog statements with `[PDF, Pg. X]` and `[Audio, MM:SS]` citations)
  4. Partial + Ready (Clinical trial PDF vs. Video where audio transcription failed but visual slides were indexed; answered gracefully from available modalities without hallucinations)
  5. Targeted Single-Document in Comparison Session (Transformer BLEU score question; cited strictly `Attention_Is_All_You_Need.pdf` with zero force-blending from `BERT`).

REMAINING TODO / NEXT UP:
1. Center panel Studio Empty State redesign — visual enhancement for first-time / unselected state.
2. Full click-through polish of any remaining secondary interactive elements in the shell.



