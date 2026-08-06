from fastapi import FastAPI
from contextlib import asynccontextmanager
from backend.core.config import settings
from backend.api.auth import router as auth_router
from backend.api.upload import router as upload_router
from backend.api.chat import router as chat_router
from backend.db.session import engine
from backend.db.models import Base

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield

app = FastAPI(title="VisiDoc Phase 2 API", lifespan=lifespan)

app.include_router(auth_router, prefix="/api/auth", tags=["auth"])
app.include_router(upload_router, prefix="/api/upload", tags=["upload"])
app.include_router(chat_router, prefix="/api/chat", tags=["chat"])

@app.get("/health")
def health_check():
    return {"status": "ok"}
