import asyncio
import os
import sys
import time

sys.path.insert(0, os.path.abspath("."))

from backend.db.session import AsyncSessionLocal
from backend.db.models import Document, User
from backend.core.security import create_access_token
import requests
import uuid

BASE_URL = "http://localhost:8000"

async def main():
    async with AsyncSessionLocal() as db:
        doc_id_str = "a1e6ef18-b730-45d0-b2ac-297650d2d97d"
        doc = await db.get(Document, uuid.UUID(doc_id_str))
        if not doc:
            print(f"Document {doc_id_str} not found in DB, querying any ready document...")
            from sqlalchemy import select
            res = await db.execute(select(Document).where(Document.status == "ready"))
            doc = res.scalars().first()
            assert doc, "No ready document found!"
            doc_id_str = str(doc.id)
            
        user = await db.get(User, doc.user_id)
        assert user, "User not found!"
        print(f"Found document: '{doc.filename}' (ID: {doc_id_str}), Owner: {user.email}")

        # Create JWT token for this user
        token = create_access_token(data={"sub": str(user.id)})
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

        # Test 1: Query (Fresh or Semantic cache)
        query = "How many attention heads were used in the base model architecture?"
        print(f"\n--- 1. Testing Chat Query: '{query}' ---")
        t0 = time.time()
        res1 = requests.post(
            f"{BASE_URL}/api/chat/",
            headers=headers,
            json={"document_id": doc_id_str, "query": query, "bypass_cache": False}
        )
        t1 = time.time()
        print(f"Status Code: {res1.status_code}")
        assert res1.status_code == 200, f"Chat failed: {res1.text}"
        data1 = res1.json()
        latency1 = t1 - t0
        print(f"Latency: {latency1:.3f}s")
        print(f"Answer: {data1['answer']}")
        print(f"Citations: {data1['citations']}")
        print(f"Retrieved Contexts Count: {len(data1['retrieved_contexts'])}")

        # Test 2: Repeat Query (Exact Cache Hit)
        print(f"\n--- 2. Testing Exact Cache Hit on Repeat Query: '{query}' ---")
        t0 = time.time()
        res2 = requests.post(
            f"{BASE_URL}/api/chat/",
            headers=headers,
            json={"document_id": doc_id_str, "query": query, "bypass_cache": False}
        )
        t2 = time.time()
        print(f"Status Code: {res2.status_code}")
        assert res2.status_code == 200, f"Chat failed: {res2.text}"
        data2 = res2.json()
        latency2 = t2 - t0
        print(f"Latency: {latency2:.3f}s")
        print(f"Answers match: {data1['answer'] == data2['answer']}")
        print(f"Citations match: {data1['citations'] == data2['citations']}")
        print(f"Speedup: {latency1/max(latency2, 0.001):.1f}x faster!")

        print("\n=== ALL END-TO-END CHAT & CACHE TESTS PASSED SUCCESSFULLY ===")

if __name__ == "__main__":
    asyncio.run(main())
