# VisiDoc

**Multimodal Retrieval-Augmented Generation platform** — upload PDFs, images, audio, or video, and ask natural-language questions. Every answer is grounded in the source material and returned with a verifiable citation: a page number, a timestamp, or a rendered excerpt of the exact page it came from.

Built as the technical foundation for a FinTech / M&A due-diligence assistant — analyzing financial filings, earnings calls, and investor materials with the same rigor a human analyst would apply, then explaining findings to both technical and non-technical stakeholders.

> **Status: MVP.** Core pipeline, multi-document comparison, and grounding integrity have been built and stress-tested against real documents. Known limitations and roadmap are documented below — see [`docs/TDD.md`](docs/TDD.md) for details.

---

## What it does

- **Understands four content types** — PDF text and figures, standalone images, audio, and video — through one unified upload and chat flow.
- **Grounds every factual claim** with an inline citation, verified against the retrieved source before being returned.
- **Renders the real source page** for PDF citations, with the cited passage highlighted directly on a high-resolution page image — not just a text snippet.
- **Remembers the conversation** — resolves follow-up questions and pronouns using recent chat history, while keeping conversational memory strictly separate from document-grounded facts.
- **Compares across documents** — select two or more documents and ask questions that span both, with citations disambiguated by source document even when filenames are similar.
- **Discloses partial failures transparently** — if part of a document fails to process, it's marked and explained in plain language rather than silently appearing fully processed.
- **Shares conversations as frozen, read-only snapshots** — authenticated, static at the time of sharing, so a shared link never changes even if the original conversation continues.
- **Classifies content locally before spending API calls** — simple text goes through free local OCR; only genuinely complex figures and diagrams are sent to a vision model.
- **Caches intelligently** — an exact-match cache for repeated questions and a semantic-similarity cache for rephrased ones, both scoped per document and per user.

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI, SQLAlchemy (async), Pydantic |
| AI orchestration | LangChain |
| Language model | Google Gemini (`gemini-3.1-flash-lite`) |
| Embeddings | Gemini Embeddings (`gemini-embedding-2-preview`) |
| Speech-to-text | Groq-hosted Whisper (`whisper-large-v3-turbo`) |
| Vector database | Qdrant |
| Relational database | PostgreSQL |
| Cache | Redis (Search-capable, two-tier design) |
| Object storage | Cloudflare R2 (S3-compatible), pluggable with local disk for development |
| Frontend | Next.js (App Router), TypeScript, Tailwind CSS |
| Observability | LangSmith tracing, Ragas evaluation |
| Containers | Docker Compose |

## Getting started

### Prerequisites

- Docker Desktop
- Node.js 18+
- API keys: [Google AI Studio](https://aistudio.google.com) (Gemini), [Groq](https://console.groq.com) (Whisper)
- (Optional, production only) Cloudflare R2 account for object storage — local development defaults to disk storage with no extra setup

### 1. Clone and configure

```bash
git clone https://github.com/<your-username>/visidoc.git
cd visidoc
cp .env.example .env
```

Fill in `.env` with your real values — `GEMINI_API_KEY`, `GROQ_API_KEY`, `DATABASE_URL`, `QDRANT_URL`, `QDRANT_API_KEY`, `JWT_SECRET`, `REDIS_URL`, `LANGCHAIN_API_KEY`.

For local development, leave `STORAGE_BACKEND=local` (the default) — no object storage setup is required. For production deployment, set `STORAGE_BACKEND=r2` and fill in `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, and `R2_BUCKET_NAME`.

### 2. Start the backend

```bash
docker compose up -d
```

This brings up the API, PostgreSQL, Qdrant, and Redis. The API is available at `http://localhost:8000` (interactive docs at `/docs`).

### 3. Start the frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`, register an account, and upload a document to get started.

## Project structure

```
visidoc/
├── frontend/           # Next.js application
├── backend/
│   ├── api/             # FastAPI routers (auth, upload, chat)
│   ├── pipelines/        # PDF / image / audio / video processing
│   ├── retrievers/       # Multi-vector retrieval logic
│   └── main.py
├── data/
│   ├── uploads/          # Raw uploaded files
│   └── docstore/         # Extracted images and keyframes
├── docker/
├── docs/                 # Design docs (TDD.md, AGENTS.md)
├── tests/
├── scripts/               # Diagnostic and verification scripts
├── requirements.txt
└── docker-compose.yml
```

## Documentation

- [`docs/TDD.md`](docs/TDD.md) — full technical design document, architecture decisions, and implementation notes
- [`AGENTS.md`](AGENTS.md) — project conventions and current build status, written for both humans and AI coding agents working on this repo

## Known Limitations (MVP Stage)

- Vision-based descriptions of dense visual scenes can be imprecise on exact counts.
- Free-tier API quotas impose real throughput ceilings at high volume.
- No production-grade auth hardening yet (password strength rules, rate limiting, self-service password reset) — not required for controlled/demo access, but a prerequisite before open public registration.

## Roadmap

- Exportable, citation-backed comparison reports
- Team workspaces and shared conversation history
- Confidence / verification flagging on generated claims
- Chart and visual generation for numeric comparisons
- Production auth hardening (password policy, rate limiting, password reset flow)

## License

Proprietary — all rights reserved.
