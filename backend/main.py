from fastapi import FastAPI
from backend.core.config import settings
from backend.api.auth import router as auth_router

app = FastAPI(title="VisiDoc Phase 1 API")

app.include_router(auth_router, prefix="/api/auth", tags=["auth"])

@app.get("/health")
def health_check():
    return {"status": "ok"}
