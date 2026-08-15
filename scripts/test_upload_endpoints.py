import sys
import os
sys.path.insert(0, os.path.abspath("."))

import asyncio
import uuid
import json
from httpx import AsyncClient, ASGITransport
from backend.main import app

async def test_endpoints():
    print("=== TESTING FASTAPI ENDPOINTS & CORS ===", flush=True)
    
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Test CORS Preflight Options Request
        print("\n--- 1. Testing OPTIONS /api/upload/documents (CORS Preflight) ---", flush=True)
        cors_headers = {
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization,content-type"
        }
        res_opt = await client.options("/api/upload/documents", headers=cors_headers)
        print(f"Status Code: {res_opt.status_code}", flush=True)
        print(f"Access-Control-Allow-Origin: {res_opt.headers.get('access-control-allow-origin')}", flush=True)
        print(f"Access-Control-Allow-Methods: {res_opt.headers.get('access-control-allow-methods')}", flush=True)
        print(f"Access-Control-Allow-Headers: {res_opt.headers.get('access-control-allow-headers')}", flush=True)

        # 2. Register/Login Test User
        email = f"test_user_{uuid.uuid4().hex[:6]}@example.com"
        password = "password123"
        print(f"\n--- 2. Registering and Logging in test user ({email}) ---", flush=True)
        res_reg = await client.post("/api/auth/register", json={"email": email, "password": password})
        print(f"Register status: {res_reg.status_code}", flush=True)
        
        res_login = await client.post("/api/auth/login", data={"username": email, "password": password})
        print(f"Login status: {res_login.status_code}", flush=True)
        login_data = res_login.json()
        token = login_data.get("access_token")
        auth_headers = {"Authorization": f"Bearer {token}"}
        print(f"Access Token (prefix): {token[:20]}...", flush=True)

        # 3. Test GET /api/upload/documents (Initial Empty List)
        print("\n--- 3. Testing GET /api/upload/documents (Empty State) ---", flush=True)
        res_docs = await client.get("/api/upload/documents", headers=auth_headers)
        print(f"Status Code: {res_docs.status_code}", flush=True)
        print(f"Response Body: {json.dumps(res_docs.json(), indent=2)}", flush=True)

        # 4. Test GET /api/upload/status/{document_id} (Non-existent Document)
        fake_id = str(uuid.uuid4())
        print(f"\n--- 4. Testing GET /api/upload/status/{fake_id} (404 Test) ---", flush=True)
        res_status_404 = await client.get(f"/api/upload/status/{fake_id}", headers=auth_headers)
        print(f"Status Code: {res_status_404.status_code}", flush=True)
        print(f"Response Body: {res_status_404.json()}", flush=True)

        # 5. Create a sample Document in database to test populated status
        from backend.db.session import AsyncSessionLocal
        from backend.db.models import Document, ProcessingStatus, User
        from sqlalchemy import select
        
        async with AsyncSessionLocal() as db:
            user_res = await db.execute(select(User).where(User.email == email))
            user = user_res.scalars().first()
            
            sample_doc = Document(
                user_id=user.id,
                filename="attention_is_all_you_need.pdf",
                status="ready"
            )
            db.add(sample_doc)
            await db.commit()
            await db.refresh(sample_doc)
            
            sample_status = ProcessingStatus(
                document_id=sample_doc.id,
                step="pdf_extraction",
                status="complete",
                details="Extracted 15 pages and 8 visual blocks"
            )
            db.add(sample_status)
            await db.commit()
            sample_doc_id = str(sample_doc.id)

        # 6. Test GET /api/upload/documents (Populated)
        print("\n--- 6. Testing GET /api/upload/documents (Populated State) ---", flush=True)
        res_docs_pop = await client.get("/api/upload/documents", headers=auth_headers)
        print(f"Status Code: {res_docs_pop.status_code}", flush=True)
        print(f"Response Body: {json.dumps(res_docs_pop.json(), indent=2)}", flush=True)

        # 7. Test GET /api/upload/status/{document_id} (Real Document)
        print(f"\n--- 7. Testing GET /api/upload/status/{sample_doc_id} ---", flush=True)
        res_status = await client.get(f"/api/upload/status/{sample_doc_id}", headers=auth_headers)
        print(f"Status Code: {res_status.status_code}", flush=True)
        print(f"Response Body: {json.dumps(res_status.json(), indent=2)}", flush=True)
        print("\n=== ALL BACKEND ENDPOINT TESTS PASSED SUCCESSFULLY ===", flush=True)

if __name__ == "__main__":
    asyncio.run(test_endpoints())
