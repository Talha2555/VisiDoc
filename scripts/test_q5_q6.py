import requests
import json

base_url = "http://localhost:8000/api/chat"
headers = {"Content-Type": "application/json"}

# Use the Video Document ID we verified earlier
doc_id = "581aa4d1-8ceb-44ab-8d53-459c1b86823f"

print("--- QUERYING Q5 ---")
payload_q5 = {
    "document_id": doc_id,
    "message": "What does JFK say about choosing to go to the moon?",
    "user_id": "test_phase4@example.com",
    "bypass_cache": True
}
response_q5 = requests.post(base_url, headers=headers, json=payload_q5)
print(response_q5.json()["answer"])
print("-" * 50)

print("--- QUERYING Q6 ---")
payload_q6 = {
    "document_id": doc_id,
    "message": "Look closely at the keyframes: How many microphones are visible on the podium? And what is the exact color and pattern of the tie worn by the person standing immediately to JFK's right?",
    "user_id": "test_phase4@example.com",
    "bypass_cache": True
}
response_q6 = requests.post(base_url, headers=headers, json=payload_q6)
print(response_q6.json()["answer"])
