import os
import sys
import time
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_exception

sys.path.insert(0, os.path.abspath("."))
from backend.core.config import settings
from langchain_google_genai import GoogleGenerativeAIEmbeddings

def is_rate_limit_error(exception: BaseException) -> bool:
    err_str = str(exception).lower()
    return "429" in err_str or "resource_exhausted" in err_str or "quota" in err_str

@retry(
    retry=retry_if_exception(is_rate_limit_error),
    wait=wait_exponential(multiplier=2, min=3, max=45),
    stop=stop_after_attempt(6),
    reraise=True
)
def embed_batch_with_retry(embeddings: GoogleGenerativeAIEmbeddings, texts: list[str]) -> list[list[float]]:
    print(f"Embedding batch of {len(texts)} texts...")
    return embeddings.embed_documents(texts)

def test():
    embeddings = GoogleGenerativeAIEmbeddings(
        model="gemini-embedding-2-preview",
        google_api_key=settings.GEMINI_API_KEY
    )
    res = embed_batch_with_retry(embeddings, ["Test sentence 1", "Test sentence 2"])
    print(f"Successfully embedded {len(res)} texts, vector dim: {len(res[0])}")

if __name__ == "__main__":
    test()
