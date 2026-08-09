import requests
import time
import sys
import json

BASE_URL = "http://localhost:8000/api"
EMAIL = "test_phase4@example.com"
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

# 2. Upload MP4
file_path = "data/jfk_rice_speech.mp4"
try:
    with open(file_path, "rb") as f:
        resp = requests.post(f"{BASE_URL}/upload/", headers=headers, files={"file": ("jfk_rice_speech.mp4", f, "video/mp4")})
except FileNotFoundError:
    print(f"File not found: {file_path}")
    sys.exit(1)

if resp.status_code != 200:
    print("Failed to upload:", resp.text)
    sys.exit(1)

doc_id = resp.json()["document_id"]
print("Uploaded document. ID:", doc_id)

# 3. Poll chat until ready
query1 = "What does JFK say about choosing to go to the moon?"
query2 = "Look closely at the keyframes: How many microphones are visible on the podium? And what is the exact color and pattern of the tie worn by the person standing immediately to JFK's right?"

print("Waiting for video processing to complete. This might take a while...")
max_retries = 120 # 120 * 5s = 10 minutes (generous timeout)
ready = False
for _ in range(max_retries):
    chat_resp = requests.post(f"{BASE_URL}/chat/", headers=headers, json={
        "document_id": doc_id,
        "query": "Is the document ready?"
    })
    
    if chat_resp.status_code == 200:
        ready = True
        break
    elif chat_resp.status_code == 400 and "not ready" in chat_resp.text:
        time.sleep(5)
    else:
        print("Chat failed unexpectedly during polling:", chat_resp.status_code, chat_resp.text)
        sys.exit(1)

if not ready:
    print("Timeout waiting for document processing.")
    sys.exit(1)

print("Video processing complete!")

# 4. Run queries
print("\n--- Query 1: Audio Transcript ---")
print(f"Query: {query1}")
chat_resp1 = requests.post(f"{BASE_URL}/chat/", headers=headers, json={
    "document_id": doc_id,
    "query": query1
})
if chat_resp1.status_code == 200:
    print(json.dumps(chat_resp1.json(), indent=2))
else:
    print("Query 1 failed:", chat_resp1.status_code, chat_resp1.text)

print("\n--- Query 2: Visual Keyframe ---")
print(f"Query: {query2}")
chat_resp2 = requests.post(f"{BASE_URL}/chat/", headers=headers, json={
    "document_id": doc_id,
    "query": query2
})
if chat_resp2.status_code == 200:
    print(json.dumps(chat_resp2.json(), indent=2))
else:
    print("Query 2 failed:", chat_resp2.status_code, chat_resp2.text)
