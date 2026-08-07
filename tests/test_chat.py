import requests
import json
import sys

BASE_URL = "http://localhost:8000/api"
EMAIL = "test_upload@example.com"
PASSWORD = "testpassword123"

# 1. Login
print("Logging in...")
resp = requests.post(f"{BASE_URL}/auth/login", data={"username": EMAIL, "password": PASSWORD})
if resp.status_code != 200:
    print(f"Login failed: {resp.status_code} {resp.text}")
    sys.exit(1)

token = resp.json()["access_token"]
print("Token acquired.")

# 2. Chat
document_id = "82932ed5-4fbc-4bfe-9059-6a0926a34494"
query = "How many attention heads (h) were used in the base Transformer model?"
print(f"Querying document {document_id}...")

headers = {"Authorization": f"Bearer {token}"}
payload = {
    "document_id": document_id,
    "query": query
}

resp = requests.post(f"{BASE_URL}/chat", headers=headers, json=payload)
print(f"Status: {resp.status_code}")
try:
    print(json.dumps(resp.json(), indent=2))
except:
    print(resp.text)
