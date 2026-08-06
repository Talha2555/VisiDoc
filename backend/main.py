from fastapi import FastAPI
from .core.config import settings

app = FastAPI(title="VisiDoc Phase 1 API")

@app.get("/health")
def health_check():
    return {"status": "ok"}
