import asyncio
import uuid
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import httpx
from backend.core.config import settings
from backend.api.auth import send_discord_signup_notification

async def test_direct_notification():
    test_email = f"dr.scholar_{uuid.uuid4().hex[:6]}@stanford.edu"
    print(f"[TEST] Testing direct Discord notification for: {test_email}")
    print(f"[TEST] Configured webhook URL: {settings.DISCORD_SIGNUP_WEBHOOK_URL[:35]}... (length: {len(settings.DISCORD_SIGNUP_WEBHOOK_URL)})")
    
    await send_discord_signup_notification(test_email)
    print("[TEST] Direct notification test function executed.")

async def test_api_registration():
    test_email = f"visidoc_user_{uuid.uuid4().hex[:6]}@example.org"
    print(f"\n[TEST] Testing API registration for: {test_email}")
    
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            resp = await client.post(
                "http://localhost:8000/api/auth/register",
                json={"email": test_email, "password": "SecurePassword123!"}
            )
            print(f"[TEST] Register API response status: {resp.status_code}")
            print(f"[TEST] Register API response body: {resp.text}")
        except Exception as err:
            print(f"[TEST] Note: Backend API server might not be running on localhost:8000: {err}")

async def main():
    await test_direct_notification()
    await test_api_registration()

if __name__ == "__main__":
    asyncio.run(main())
