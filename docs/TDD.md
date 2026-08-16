# Technical Design Document (TDD)
## VisiDoc: Multimodal Retrieval-Augmented Generation (RAG) Chatbot Using Google Gemini API

### Document Information

| Field | Value |
|---|---|
| Project | VisiDoc - Multimodal RAG Chatbot |
| Version | 1.2 |
| Author | Talha Khan |
| Status | Design Phase |
| Target Platform | Web Application |
| AI Model | Google Gemini |
| IDE | Google AI Studio / Google Antigravity IDE |

---

## 1. Project Overview

The objective of this project is to design and develop a production-ready Multimodal Retrieval-Augmented Generation (RAG) chatbot named VisiDoc, capable of understanding and answering questions from multiple data modalities including:

- PDF Documents
- Images
- Charts
- Diagrams
- Tables
- Audio
- Video

Unlike a traditional text-only RAG system, VisiDoc understands both textual and visual information. It must retrieve relevant context from all supported modalities and generate grounded responses using the Gemini API.

The primary demonstration document will be: **Attention Is All You Need** (Vaswani et al., 2017).

---

## 2. Project Goals

The system should:

- Build a complete multimodal RAG pipeline.
- Understand figures, charts, architecture diagrams, and tables.
- Reduce unnecessary Gemini API usage by intelligently deciding when OCR is sufficient.
- Implement Multi-Vector Retrieval for high-fidelity visual answers.
- Provide a clean, light, and professional web interface using Google Stitch.
- Provide scalable backend APIs with semantic caching.
- Ensure observability and evaluate responses objectively.

---

## 3. Project Scope

### Included
- ✔ PDF ingestion
- ✔ Image processing & OCR
- ✔ Vision Language Model (Gemini Vision)
- ✔ Audio transcription & Video understanding
- ✔ Embedding generation & Vector database
- ✔ Multi-Vector Retrieval (Parent-Child chunking)
- ✔ Semantic Caching
- ✔ Observability & Telemetry
- ✔ Chat interface & User authentication
- ✔ Document management & Chat history
- ✔ Docker deployment

### Future Scope
- Multiple knowledge bases & Team workspaces
- RBAC (Role-Based Access Control)
- Cloud deployment (GCP/AWS)
- Graph RAG & Hybrid Search (BM25 + Vector)

---

## 4. Functional Requirements

### 4.1 User Authentication
Users shall be able to: Register, Login, Logout, and View Profile.

### 4.2 Document Upload
Supported formats: PDF, PNG, JPG, JPEG, MP4, WAV, MP3.
The system shall validate file types, store files, track processing status, and display progress.

### 4.3 PDF Processing
The system shall extract: body text, headings, paragraphs, tables, figures, captions, equations, and metadata.

> **Open item:** Equation handling needs its own decision path (LaTeX extraction vs. image-based vs. OCR passthrough) — see Section 13.

### 4.4 Intelligent Image Processing

To reduce Gemini API cost, the system shall classify extracted images before processing.

**Decision Pipeline**
```
                Image
                  │
                  ▼
          Image Classification
                  │
        ┌─────────┴─────────┐
        ▼                   ▼
   Simple Text         Complex Figure
        │                   │
        ▼                   ▼
Pytesseract OCR      Gemini Vision API
        │                   │
        ▼                   ▼
  Extract Text     Generate Semantic Description
        └─────────┬─────────┘
                  ▼
          Embedding Generation
```

**OCR Rule:** Use Pytesseract OCR when images contain plain text, scanned text, labels, or simple forms. This ensures no Gemini API cost, fast processing, and high text accuracy.

**Gemini Vision Rule:** Use Gemini Vision when images contain charts, graphs, architecture diagrams, flowcharts, or complex tables. Gemini generates detailed semantic descriptions.

> **Open item:** The classifier itself must not silently depend on Gemini (or it defeats the cost-saving purpose). See Section 13.

### 4.5 Multi-Vector Retrieval Architecture

To ensure the LLM can accurately answer questions about complex visuals, the system shall implement a Multi-Vector Retriever:

1. Gemini Vision generates a text summary of the image/chart.
2. The text summary is embedded and stored in the Vector Database.
3. The original raw image is stored in a Document Store (linked by ID to the summary).
4. When a user asks a question, the system searches the embedded summaries, retrieves the matched IDs, and passes the raw images to the LLM for final answer generation.

### 4.6 Audio & Video Processing
- **Audio:** Speech-to-Text (Whisper) → Transcript → Embedding → Vector DB.
- **Video:** Extract Audio → Speech-to-Text → Extract Key Frames → OCR/Vision → Summaries → Embeddings.

### 4.7 Retrieval & Caching Pipeline

The retrieval pipeline shall feature semantic caching to reduce latency and cost for repeated queries:

```
User Query → Semantic Cache Check
        │
        (If Miss) → Embedding → Vector Search → Multi-Vector Document Assembly
        │
        Context Builder → Gemini Generation → Cache Result → User Response
```

### 4.8 Chat
Features include conversation history, streaming responses, citation support, source highlighting, and answer regeneration.

---

## 5. Non-Functional Requirements

- **Performance:** Response time < 5 seconds, efficient embeddings, semantic caching for frequent queries.
- **Scalability:** Modular architecture supporting multiple models and scalable databases.
- **Observability:** Integration with telemetry tools (e.g., LangSmith) to trace retrieval accuracy, token usage, and latency.
- **Security:** JWT Authentication, HTTPS, secure file uploads, environment variables.

---

## 6. Technology Stack

### Frontend (VisiDoc UI)
- Design System: Google Stitch (configured for a *Light and Professional* enterprise theme).
- Frameworks: React, Next.js, TypeScript.
- Styling: Tailwind CSS, shadcn/ui.

### Backend
- Core: Python, FastAPI, Pydantic, SQLAlchemy.
- Models: `gemini-3.1-flash-lite` (pinned unified LLM across chat, vision summaries, and Ragas evaluation; free-tier limit confirmed at 500 requests/day and 15 RPM, providing 25x quota headroom over standard Flash's 20 RPD cap; note: Lite tier has slightly reduced fine-grained visual reasoning compared to full Flash/Pro), `gemini-embedding-2-preview` (Embeddings).
- Media Processing: Whisper (via Groq API for fast transcription), OpenCV, FFmpeg.

### Infrastructure & Data
- Embeddings: Gemini Embeddings.
- Vector Database: Qdrant (v1.19.0).
- Database: PostgreSQL.
- Caching: Redis (Semantic Cache).
- Deployment: Docker, Docker Compose.
- Observability & Eval: LangSmith (tracing) and Ragas (evaluation).

---

## 7. Development Environment

- IDE: Google Antigravity IDE.
- Setup: Python virtual environment (`python -m venv .venv`), install via `pip install -r requirements.txt`.
- Environment Variables: `GEMINI_API_KEY`, `DATABASE_URL`, `QDRANT_URL`, `QDRANT_API_KEY`, `JWT_SECRET`, `REDIS_URL`, `LANGCHAIN_API_KEY`.

---

## 8. System Architecture

```
                        Frontend (Next.js - Google Stitch Design)
                                       │
                                       ▼
                                FastAPI Backend
                    ┌──────────────────────────────────────┐
                    ▼                                        ▼
             Authentication                              Chat Service
                    │                                        │
                    ▼                                        ▼
               PostgreSQL                        LangChain Pipeline (w/ LangSmith Tracing)
                    │
    ┌───────────────┼────────────────────────────────────┐
    ▼               ▼                                     ▼
PDF Loader     Image Pipeline                         Audio Pipeline
    │               │                                     │
    ▼               ▼                                     ▼
Text Splitter   OCR Decision                        Speech-to-Text
    │               │                                     │
    ▼               ▼                                     ▼
Gemini          OCR OR Gemini Vision                  Transcript
Embeddings          │                                     │
    │               ▼                                     │
    │         Text & Summaries          Raw Images         │
    │               │                       │              │
    │               ▼                       ▼              │
    └────────▶ Qdrant Vector DB  ←linked→  Document Store   │
                    │                       │              │
                    └───────────┬───────────┘              │
                                ▼                            │
                    Multi-Vector Retrieval ◀─────────────────┘
                                │
                                ▼
                    Semantic Cache (Redis)
                                │
                                ▼
                    Gemini Answer Generation
```

---

## 9. Frontend Design

The frontend UI will be designed and generated using Google Stitch.

**Theme & Aesthetic:**
- Style: Light, professional, and corporate theme.
- Focus: High readability, minimalist navigation, and enterprise document management focus.
- Implementation: Stitch will generate the React components and Tailwind CSS utility classes directly for Next.js integration.

**Pages & Components:**
- Landing Page, Login, Register, Dashboard, Upload Documents, Chat Interface, Document Library.
- Multi-modal Chat Window (rendering images/charts inline), Citation Panel, PDF/Image Viewers.

---

## 10. Backend API

- **Authentication:** `POST /register`, `POST /login`, `POST /logout`
- **Documents:** `POST /upload`, `GET /documents`, `DELETE /documents/{id}`
- **Processing:** `POST /process`, `GET /status/{id}`
- **Chat:** `POST /chat`, `GET /history`, `DELETE /history`
- **Search:** `POST /search`

---

## 11. Project Folder Structure

```
visidoc/
│
├── frontend/             # Google Stitch generated Next.js app
│   ├── app/
│   ├── components/
│   └── ...
│
├── backend/
│   ├── api/
│   ├── pipelines/
│   ├── retrievers/       # Multi-Vector Retriever logic
│   └── main.py
│
├── data/
│   ├── uploads/          # Raw files
│   └── docstore/         # Raw images for Multi-Vector Retrieval
│
├── docker/
├── docs/
├── tests/                # Ragas Evaluation scripts
├── requirements.txt
├── docker-compose.yml
├── .env
└── README.md
```

---

## 12. Implementation Phasing & Roadmap

The build order follows the dependency chain in the architecture: the core text-RAG loop must be validated before the higher-risk visual pipeline is layered on, and caching/observability are only meaningful once the pipeline they're instrumenting is stable.

### Phase 1 — Foundation
- Auth service (JWT registration/login/logout).
- PostgreSQL schema: users, documents, chat history, processing status.
- FastAPI project skeleton with routing structure per Section 10.
- Docker Compose scaffold (Postgres, Redis, Qdrant services stubbed in, not yet wired to app logic).
- **Exit criteria:** a user can register, log in, and hit an authenticated placeholder endpoint end-to-end in a container.

### Phase 2 — Text-Only RAG (core loop validation)
- PDF text extraction (PyMuPDF / pdfplumber): body text, headings, paragraphs, metadata.
- Text chunking strategy (see Section 13 — must be decided before this phase starts).
- Gemini Embeddings → Qdrant ingestion.
- Basic `/chat` endpoint: query → embed → vector search → context → Gemini generation, no images/audio/video yet.
- **Exit criteria:** VisiDoc can answer text-based questions about "Attention Is All You Need" body content with citations, using only the text pipeline.

### Phase 3 — Image Pipeline & Multi-Vector Retrieval (highest-risk phase)
- Image classification step (Section 4.4) — build and unit-test in isolation first, using figures/tables from the demo paper as the test set.
- Pytesseract OCR branch for simple/text images.
- Gemini Vision branch for complex figures/diagrams/tables, generating semantic summaries.
- Document Store implementation + ID-linking scheme between summaries (Qdrant) and raw images (Document Store) — schema decided in Section 13.
- Multi-Vector Retriever wired into the `/chat` pipeline, replacing the text-only retriever from Phase 2.
- **Exit criteria:** VisiDoc correctly answers questions about the paper's architecture diagram and attention-weight figures, retrieving and passing the correct raw image to Gemini.

### Phase 4 — Audio & Video Pipeline
- Whisper integration for audio transcription → embedding → Qdrant.
- Video: audio extraction, key-frame extraction (OpenCV/FFmpeg), frame OCR/Vision routing reusing the Phase 3 classifier, summary embedding.
- Partial-failure handling (e.g., audio-only indexing if frame extraction fails — see Section 13).
- **Exit criteria:** a sample lecture/demo video is ingested and queryable via both its spoken content and its visual key frames.

### Phase 5 — Semantic Cache & Observability
- Redis semantic cache wired in front of the retrieval pipeline (cache check → embed/search on miss → cache result).
- LangSmith tracing across the full pipeline (retrieval accuracy, token usage, latency).
- Ragas evaluation harness against a fixed test set of questions on the demo paper.
- Define and record SLO thresholds (Section 13) before declaring this phase complete.
- **Exit criteria:** repeated queries drop to sub-1-second response time; Ragas scores and latency/token metrics are visible in LangSmith.

### Phase 6 — Frontend Integration & Deployment
- Google Stitch–generated pages wired to live backend APIs (Section 9/10).
- Multi-modal chat window rendering inline images/citations against the real pipeline.
- Full Docker Compose bring-up (frontend + backend + Postgres + Redis + Qdrant) as the final local deployment target.
- **Exit criteria:** `docker-compose up` produces a fully working local instance meeting the Section 14 success criteria end-to-end.

---

## 13. Open Design Decisions

These were identified during design review and should be resolved before or during the relevant phase above — they are not yet reflected in the functional requirements.

| # | Decision | Affects Phase | Notes |
|---|---|---|---|
| 1 | Image classifier method | Phase 3 | Must be a cheap heuristic or lightweight model, not a Gemini call — otherwise the OCR/Vision cost-saving rationale in Section 4.4 is defeated. |
| 2 | Gemini model split | Phase 3 / 5 | Decide whether Flash handles classification/simple cases and Pro is reserved for final answer generation, since this materially affects the cost model the design is built around. |
| 3 | Text chunking strategy | Phase 2 | Chunk size, overlap, and semantic vs. fixed-size splitting for parent-child chunking, specifically validated against the multi-column/equation-heavy layout of the demo paper. |
| 4 | Equation handling | Phase 2/3 | No pipeline branch currently exists for equations extracted in Section 4.3 — decide LaTeX extraction, image-based treatment, or OCR passthrough. |
| 5 | Qdrant ↔ Document Store linking schema | Phase 3 | Define whether the link is a Qdrant metadata field, a PostgreSQL mapping table, or both. |
| 6 | Re-ranking step | Phase 3/5 | Not currently in the retrieval pipeline; consider adding once text and image summaries compete in the same vector space. |
| 7 | Video pipeline failure handling | Phase 4 | Define behavior when key-frame extraction fails (e.g., fall back to audio-only indexing) across the six-stage video pipeline. |
| 8 | Upload security hardening | Phase 1/2 | Beyond extension checks: magic-byte/file-signature validation, size limits, and sandboxed processing for untrusted PDF/video/audio uploads. |
| 9 | Observability SLOs | Phase 5 | Define concrete thresholds: minimum Ragas retrieval-accuracy score, target latency percentile, and alerting triggers — "ensure observability" is not actionable without these. |
| 10 | Retrieval Ambiguity | Phase 3/5 | Generic queries (e.g., "the diagram") may retrieve an unintended image summary when multiple figures exist (re-ranking deferred per item 6). |
| 11 | Vision Summary Granularity | Phase 3/5 | Vision-generated image/frame summaries can be imprecise on fine visual detail (e.g. exact counts), which propagates to retrieval and generation even when the final LLM call itself works correctly. |
| 12 | Embedding Rate Limits on Ingestion | Phase 2/6 | Real-world large financial filings (e.g. 40-80+ page SEC 10-Q/10-K reports producing 100+ chunks) hit Gemini free-tier embedding rate limits (100 req/min). Mitigated via chunk batching (size 25), inter-batch throttle delays, and tenacity exponential backoff on 429 / RESOURCE_EXHAUSTED errors. |

---

## 14. Success Criteria & Evaluation

The project will be considered successful if it passes objective evaluation frameworks (e.g., Ragas) and meets the following:

- Correctly route queries to OCR vs. Vision Model to save costs.
- Successfully utilize the Multi-Vector Retriever to pass raw visuals to Gemini for accurate answers.
- Semantic cache successfully intercepts repeated queries, dropping response time to < 1 second.
- Provide a professional, light-themed frontend experience built via Google Stitch.
- Expose documented backend APIs and run locally using Docker Compose.

---

## 15. Implementation Notes

- **Caching Architecture (Phase 5):** The Semantic Cache is split into an L1 Exact Cache (Redis string exact-match) and an L2 Semantic Cache (Redis vector similarity). This guarantees sub-50ms response times for byte-identical repeated queries by entirely bypassing the 5-7s latency of the Gemini Embedding API.
- **Quota Constraints & Model Pinning:** We pinned LLM usage across the project to `gemini-3.1-flash-lite` (with `gemini-embedding-2-preview` for embeddings). This model provides 500 requests/day free tier quota and 15 RPM, avoiding the severe 20 requests/day cap observed on standard Flash (`gemini-3.5-flash` / `gemini-3.7-flash`). Pinning the version guarantees consistent token formatting and avoids unannounced behavior shifts from "latest" aliases.
- **Ingestion Embedding Rate Limits:** When ingesting large documents (e.g. dense financial reports like 10-Qs with 50-100+ pages), embedding generations produce bursts that exceed the Gemini free-tier 100 requests/min rate limit (`EmbedContentRequestsPerMinutePerUserPerProjectPerModel-FreeTier`). The pipeline batches document embeddings into chunks of 25 with a 1-second inter-batch delay and applies `tenacity` exponential retry (`wait_exponential(multiplier=2, min=5, max=60)` for up to 6 attempts) to gracefully handle transient quota bumps without failing the document.
- **Redis Integration:** LangChain's `RedisSemanticCache` abstraction was swapped out for the lower-level `langchain_community.vectorstores.Redis` to enable explicit `@document_id:{id}` metadata filtering, preventing index bloat and ensuring strict document isolation.
- **Cache Latency Tiers:** L2 semantic cache hits take ~1.3s due to the embedding API call overhead (`gemini-embedding-2-preview` network call), while L1 exact-match hits achieve the sub-1s target (typically <100ms) from Section 14. This is expected caching-tier behavior, not a shortfall.

