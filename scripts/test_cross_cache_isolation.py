import os
import sys
import requests

sys.path.insert(0, os.path.abspath("."))
from backend.core.security import create_access_token

USER_ID = "7ec21036-c21a-4662-8681-04ce9096e195"
BASE_URL = "http://localhost:8000"
HOST_DOC_ID = "fdaa558a-0c03-4150-bdf0-e1ea01030814"

# User d99924e1-496c-45ce-8f57-633ccac16c6e owns apple_10.pdf (503effc7-8626-4a88-8af5-83fbd3d86db6)
APPLE_USER_ID = "d99924e1-496c-45ce-8f57-633ccac16c6e"
APPLE_DOC_ID = "503effc7-8626-4a88-8af5-83fbd3d86db6"

def main():
    host_token = create_access_token(data={"sub": USER_ID})
    apple_token = create_access_token(data={"sub": APPLE_USER_ID})
    
    query = "How many shares of common stock were outstanding, and as of what date?"
    print("=== CROSS-DOCUMENT CACHE ISOLATION STRESS TEST ===")
    
    # 1. Query Apple Hospitality
    print("\n1. Querying Apple Hospitality REIT...")
    res_apple = requests.post(
        f"{BASE_URL}/api/chat/",
        headers={"Authorization": f"Bearer {apple_token}", "Content-Type": "application/json"},
        json={"document_id": APPLE_DOC_ID, "query": query, "bypass_cache": False}
    )
    print("Apple Response:", res_apple.json().get("answer", "")[:180])
    print("Apple Citations:", res_apple.json().get("citations"))
    
    # 2. Query Host Hotels again with identical query
    print("\n2. Re-querying Host Hotels with IDENTICAL query...")
    res_host = requests.post(
        f"{BASE_URL}/api/chat/",
        headers={"Authorization": f"Bearer {host_token}", "Content-Type": "application/json"},
        json={"document_id": HOST_DOC_ID, "query": query, "bypass_cache": False}
    )
    host_ans = res_host.json().get("answer", "")
    print("Host Hotels Response:", host_ans[:180])
    print("Host Hotels Citations:", res_host.json().get("citations"))
    
    assert "685" in host_ans and "236" not in host_ans, "Host Hotels cache was contaminated!"
    print("\n>>> SUCCESS: Complete cache isolation verified between Apple Hospitality and Host Hotels!")

if __name__ == "__main__":
    main()
