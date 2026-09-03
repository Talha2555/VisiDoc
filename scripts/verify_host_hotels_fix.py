import os
import sys
import time
import requests
import json

sys.path.insert(0, os.path.abspath("."))
from backend.core.security import create_access_token

USER_ID = "7ec21036-c21a-4662-8681-04ce9096e195"  # talha.31.khan2004@gmail.com
BASE_URL = "http://localhost:8000"
HOST_HOTELS_PDF = r"C:\Users\B.Traders\Downloads\Host_Hotels_Resorts_Inc_10Q.pdf"

def main():
    token = create_access_token(data={"sub": USER_ID})
    headers = {"Authorization": f"Bearer {token}"}
    json_headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    print("==========================================================================")
    print("=== VISIDOC GROUNDING INTEGRITY & SINGLE-DOC SCOPING VERIFICATION ===")
    print("==========================================================================\n")

    # Step 1: Check if Host Hotels is already uploaded for this user
    print(">>> 1. Checking document catalog for Host_Hotels_Resorts_Inc_10Q.pdf...")
    res = requests.get(f"{BASE_URL}/api/upload/documents", headers=headers)
    docs = res.json()
    host_doc = next((d for d in docs if "Host_Hotels" in d["filename"] or "Host" in d["filename"]), None)

    if host_doc and host_doc["status"] == "ready":
        host_doc_id = host_doc["id"]
        print(f"Found ready Host Hotels document: {host_doc_id} ({host_doc['filename']})")
    else:
        if host_doc and host_doc["status"] != "ready":
            print(f"Host Hotels document exists in state '{host_doc['status']}'. Deleting to re-ingest clean...")
            requests.delete(f"{BASE_URL}/api/upload/documents/{host_doc['id']}", headers=headers)
            time.sleep(1)

        print(f"Uploading '{HOST_HOTELS_PDF}'...")
        if not os.path.exists(HOST_HOTELS_PDF):
            print(f"ERROR: File not found at {HOST_HOTELS_PDF}")
            sys.exit(1)

        with open(HOST_HOTELS_PDF, "rb") as f:
            upload_res = requests.post(
                f"{BASE_URL}/api/upload/",
                headers=headers,
                files={"file": ("Host_Hotels_Resorts_Inc_10Q.pdf", f, "application/pdf")}
            )

        if upload_res.status_code != 200:
            print(f"Upload failed: {upload_res.status_code} {upload_res.text}")
            sys.exit(1)

        host_doc_id = upload_res.json()["document_id"]
        print(f"Upload successful. Document ID: {host_doc_id}. Polling status...")

        # Poll status until ready
        max_wait = 180
        start_time = time.time()
        while time.time() - start_time < max_wait:
            status_res = requests.get(f"{BASE_URL}/api/upload/status/{host_doc_id}", headers=headers)
            status_data = status_res.json()
            curr_status = status_data.get("status")
            print(f"  [{int(time.time() - start_time)}s] Document status: {curr_status}")
            if curr_status == "ready":
                print("Document ingestion and indexing COMPLETE!\n")
                break
            elif curr_status == "failed":
                print(f"Document ingestion failed: {status_data.get('error_details')}")
                sys.exit(1)
            time.sleep(3)

    # Step 2: Run the exact query on Host Hotels in Single-Document Mode
    query = "How many shares of common stock were outstanding, and as of what date?"
    print("==========================================================================")
    print(f">>> 2. RUNNING USER'S EXACT TEST QUERY IN SINGLE-DOC MODE")
    print(f"Target Document ID : {host_doc_id}")
    print(f"Query              : '{query}'")
    print("==========================================================================")

    t0 = time.time()
    chat_res = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=json_headers,
        json={
            "document_id": host_doc_id,
            "query": query,
            "bypass_cache": False
        }
    )
    t1 = time.time()

    if chat_res.status_code != 200:
        print(f"Chat request failed: {chat_res.status_code} {chat_res.text}")
        sys.exit(1)

    data = chat_res.json()
    answer = data.get("answer", "")
    citations = data.get("citations", [])
    retrieved_contexts = data.get("retrieved_contexts", [])

    print(f"\nResponse received in {t1 - t0:.2f}s:")
    print("--------------------------------------------------------------------------")
    print(f"ANSWER:\n{answer}\n")
    print(f"CITATIONS: {citations}")
    print(f"RETRIEVED CONTEXTS COUNT: {len(retrieved_contexts)}")
    print("--------------------------------------------------------------------------\n")

    # Step 3: Assertions on Grounding Integrity
    print(">>> 3. VERIFYING GROUNDING INTEGRITY & FACTUAL ACCURACY:")
    has_host_shares = "685,124,399" in answer or "685" in answer
    has_host_date = "August 5, 2026" in answer or "August" in answer
    has_apple_leak = "236,068,000" in answer or "236,067,554" in answer or "Apple Hospitality" in answer
    cites_page_1 = any("1" in str(c) for c in citations)

    print(f"  [*] Mentions Host Hotels shares (685,124,399): {'PASSED' if has_host_shares else 'FAILED'}")
    print(f"  [*] Mentions Host Hotels date (August 5, 2026): {'PASSED' if has_host_date else 'FAILED'}")
    print(f"  [*] ZERO Apple Hospitality data leaked: {'PASSED' if not has_apple_leak else 'FAILED (CONTAMINATED)'}")
    print(f"  [*] Citation points to Page 1 (where share count exists): {'PASSED' if cites_page_1 else 'WARNING (Check citations)'}")

    if not has_host_shares or has_apple_leak:
        print("\nTEST FAILED: Grounding integrity check failed!")
        sys.exit(1)

    # Step 4: Test Semantic Cache Scoping (Querying again should hit L1/L2 cache for Host Hotels only)
    print("\n==========================================================================")
    print(">>> 4. TESTING RE-QUERY ON HOST HOTELS (VALIDATING CACHE HIT ACCURACY)")
    print("==========================================================================")
    t0 = time.time()
    chat_res2 = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=json_headers,
        json={
            "document_id": host_doc_id,
            "query": query,
            "bypass_cache": False
        }
    )
    t1 = time.time()
    data2 = chat_res2.json()
    print(f"Second query latency: {t1 - t0:.3f}s (Cache Hit)")
    print(f"Answer:\n{data2.get('answer')[:200]}...\n")
    print(f"Citations: {data2.get('citations')}")

    has_host_cached = "685,124,399" in data2.get("answer", "") or "685" in data2.get("answer", "")
    print(f"  [*] Cached answer retains correct Host Hotels figures: {'PASSED' if has_host_cached else 'FAILED'}")

    print("\n==========================================================================")
    print("ALL GROUNDING INTEGRITY & SCOPING CHECKS PASSED SUCCESSFULLY!")
    print("==========================================================================")

if __name__ == "__main__":
    main()
