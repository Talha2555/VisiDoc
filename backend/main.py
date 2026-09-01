import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from backend.core.config import settings

# Inject LangSmith environment variables programmatically on startup
os.environ["LANGCHAIN_TRACING_V2"] = settings.LANGCHAIN_TRACING_V2
os.environ["LANGCHAIN_API_KEY"] = settings.LANGCHAIN_API_KEY
os.environ["LANGCHAIN_PROJECT"] = settings.LANGCHAIN_PROJECT
from backend.api.auth import router as auth_router
from backend.api.upload import router as upload_router
from backend.api.chat import router as chat_router
from sqlalchemy import text
from backend.db.session import engine
from backend.db.models import Base

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure Qdrant collection and required payload indexes exist on startup
    try:
        from backend.db.vector_store import get_qdrant_client, ensure_collection_exists
        client = get_qdrant_client()
        ensure_collection_exists(client)
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"Qdrant startup collection/index verification warning: {e}")

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Explicitly align existing PostgreSQL foreign key constraints to ON DELETE CASCADE
        migration_sql = """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM information_schema.table_constraints 
                WHERE constraint_name = 'chat_history_document_id_fkey' AND table_name = 'chat_history'
            ) THEN
                ALTER TABLE chat_history DROP CONSTRAINT chat_history_document_id_fkey;
                ALTER TABLE chat_history ADD CONSTRAINT chat_history_document_id_fkey 
                    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE;
            END IF;

            IF EXISTS (
                SELECT 1 FROM information_schema.table_constraints 
                WHERE constraint_name = 'processing_status_document_id_fkey' AND table_name = 'processing_status'
            ) THEN
                ALTER TABLE processing_status DROP CONSTRAINT processing_status_document_id_fkey;
                ALTER TABLE processing_status ADD CONSTRAINT processing_status_document_id_fkey 
                    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE;
            END IF;

            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_name = 'documents' AND column_name = 'suggested_queries'
            ) THEN
                ALTER TABLE documents ADD COLUMN suggested_queries TEXT;
            END IF;

            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_name = 'documents' AND column_name = 'error_details'
            ) THEN
                ALTER TABLE documents ADD COLUMN error_details TEXT;
            END IF;

            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_name = 'documents' AND column_name = 'share_token'
            ) THEN
                ALTER TABLE documents ADD COLUMN share_token VARCHAR;
                CREATE UNIQUE INDEX IF NOT EXISTS ix_documents_share_token ON documents(share_token);
            END IF;

            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_name = 'chat_history' AND column_name = 'share_token'
            ) THEN
                ALTER TABLE chat_history ADD COLUMN share_token VARCHAR;
                CREATE INDEX IF NOT EXISTS ix_chat_history_share_token ON chat_history(share_token);
            END IF;
        END $$;
        """
        await conn.execute(text(migration_sql))

    yield


app = FastAPI(title="VisiDoc API", lifespan=lifespan)

# Allow Next.js frontend running on localhost and all Vercel deployment domains
origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api/auth", tags=["auth"])
app.include_router(upload_router, prefix="/api/upload", tags=["upload"])
app.include_router(chat_router, prefix="/api/chat", tags=["chat"])

@app.get("/health")
def health_check():
    return {"status": "ok"}
