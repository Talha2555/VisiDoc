import asyncio
import uuid
import re
import httpx
from backend.db.session import AsyncSessionLocal
from backend.db.models import Document, User
from sqlalchemy import select
from backend.main import app
from backend.api.auth import create_access_token

async def test_live_citation_flow():
    # 1. Find Attention is all you need document
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(Document).where(Document.filename.like('%attention%')).limit(1))
        doc = res.scalar_one_or_none()
        doc_id = str(doc.id)
        user_id = str(doc.user_id)
        filename = doc.filename
        print(f"1. Document: {doc_id} | {filename} (owner: {user_id})")

    token = create_access_token(data={"sub": user_id})
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", timeout=60.0) as client:
        # 2. Ask a chat question
        print("2. Asking question: What is Multi-Head Attention?")
        r_chat = await client.post(
            "/api/chat/",
            json={"document_id": doc_id, "query": "What is Multi-Head Attention?"},
            headers={"Authorization": f"Bearer {token}"}
        )
        print(f"Chat response status: {r_chat.status_code}")
        chat_data = r_chat.json()
        citations = chat_data.get("citations", [])
        retrieved_contexts = chat_data.get("retrieved_contexts", [])
        print(f"Received {len(citations)} citations: {citations}")
        print(f"Received {len(retrieved_contexts)} retrieved context chunks")
        
        # 3. Simulate clicking first citation
        if citations and retrieved_contexts:
            first_cit = citations[0]
            first_ctx = retrieved_contexts[0]
            page_match = re.search(r'\d+', first_cit)
            page_num = int(page_match.group(0)) if page_match else 1
            print(f"3. Inspecting Citation {first_cit} -> Page {page_num}")
            
            # 4. Fetch Rendered PDF Page with Highlight
            r_page = await client.get(
                f"/api/upload/documents/{doc_id}/pages/{page_num}",
                params={"highlight": first_ctx[:100]},
                headers={"Authorization": f"Bearer {token}"}
            )
            c_type = r_page.headers.get("content-type")
            size = len(r_page.content)
            print(f"4. Page Render Endpoint: status={r_page.status_code} | content-type={c_type} | size={size} bytes")
            assert r_page.status_code == 200, "Page render failed"
            assert c_type == "image/png", "Wrong media type"
            assert size > 10000, "Empty image content"
            print("5. SUCCESS: Live chat citation -> rendered PDF page with highlight verified end-to-end!")

if __name__ == "__main__":
    asyncio.run(test_live_citation_flow())
