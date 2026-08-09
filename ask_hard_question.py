import requests
import json
import time

BASE_URL = "http://localhost:8000/api"
EMAIL = "test_phase4@example.com"
PASSWORD = "testpassword123"

def main():
    print("Logging in...")
    resp = requests.post(f"{BASE_URL}/auth/login", data={"username": EMAIL, "password": PASSWORD})
    token = resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    doc_id = "581aa4d1-8ceb-44ab-8d53-459c1b86823f"
    
    query = "Look closely at the keyframes: How many microphones are visible on the podium? And what is the exact color and pattern of the tie worn by the person standing immediately to JFK's right?"
    print(f"\nQuery: {query}")
    chat_resp = requests.post(f"{BASE_URL}/chat/", headers=headers, json={
        "document_id": doc_id,
        "query": query
    })
    
    if chat_resp.status_code == 200:
        print(json.dumps(chat_resp.json(), indent=2))
    else:
        print("Query failed:", chat_resp.status_code, chat_resp.text)

if __name__ == "__main__":
    main()
