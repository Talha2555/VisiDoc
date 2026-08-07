import requests
import time
import sys

BASE_URL = "http://localhost:8000/api"
EMAIL = "test_upload@example.com"
PASSWORD = "testpassword123"

# 1. Register/Login to get token
resp = requests.post(f"{BASE_URL}/auth/register", json={"email": EMAIL, "password": PASSWORD})
if resp.status_code not in (200, 400):
    print("Failed to register:", resp.text)
    sys.exit(1)

resp = requests.post(f"{BASE_URL}/auth/login", data={"username": EMAIL, "password": PASSWORD})
if resp.status_code != 200:
    print("Failed to login:", resp.text)
    sys.exit(1)
token = resp.json()["access_token"]
headers = {"Authorization": f"Bearer {token}"}
print("Got token")

# 2. Upload PDF
with open("attention_is_all_you_need.pdf", "rb") as f:
    resp = requests.post(f"{BASE_URL}/upload/", headers=headers, files={"file": ("attention_is_all_you_need.pdf", f, "application/pdf")})

if resp.status_code != 200:
    print("Failed to upload:", resp.text)
    sys.exit(1)

doc_id = resp.json()["document_id"]
print("Uploaded document. ID:", doc_id)

# 3. Wait for processing_status vector_storage to be complete
while True:
    # Actually we don't have an endpoint to poll processing_status, but we can poll the document status directly (or we can just check if chat works)
    # Since we can't fetch document status directly without an endpoint, I will just poll chat until it doesn't give 400 "Document is not ready"
    
    chat_resp = requests.post(f"{BASE_URL}/chat/", headers=headers, json={
        "document_id": doc_id,
        "query": "Based on Figure 2, what are the three inputs to the Scaled Dot-Product Attention?"
    })
    
    if chat_resp.status_code == 200:
        print("Chat successful!")
        print("Answer:", chat_resp.json()["answer"])
        print("Citations:", chat_resp.json()["citations"])
        break
    elif chat_resp.status_code == 400 and "not ready" in chat_resp.text:
        print("Document not ready, waiting...")
        time.sleep(5)
    else:
        print("Chat failed:", chat_resp.status_code, chat_resp.text)
        sys.exit(1)
