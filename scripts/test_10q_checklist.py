import sys
import os
import time
import requests
from qdrant_client import QdrantClient
from qdrant_client.http import models

sys.path.insert(0, os.path.abspath("."))
from backend.core.security import create_access_token

USER_ID = "9ded70ba-d90d-4bc9-947b-ea6db2702023"
DOC_ID = "89d05001-dcd4-4acc-b84f-83042d9df0d5"
BASE_URL = "http://localhost:8000"
COLLECTION_NAME = "visidoc_chunks"

def run_checklist():
    token = create_access_token(data={"sub": USER_ID})
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    print("=================================================================")
    print(f"=== 10-Q VERIFICATION CHECKLIST FOR DOC: {DOC_ID} ===")
    print("=================================================================\n")

    # 1. Inspect Qdrant chunks on Page 5 specifically
    print(">>> 1. RETRIEVED EXCERPT ON PAGE 5 (Condensed Consolidated Statements of Operations):")
    qdrant_url = os.getenv("QDRANT_URL", "http://localhost:6333")
    client = QdrantClient(url=qdrant_url)
    
    scroll_res, _ = client.scroll(
        collection_name=COLLECTION_NAME,
        scroll_filter=models.Filter(
            must=[
                models.FieldCondition(key="metadata.document_id", match=models.MatchValue(value=DOC_ID)),
                models.FieldCondition(key="metadata.page_number", match=models.MatchValue(value=5))
            ]
        ),
        limit=10,
        with_payload=True,
        with_vectors=False
    )
    print(f"Found {len(scroll_res)} chunk(s) on Page 5.\n")
    for idx, pt in enumerate(scroll_res):
        content = pt.payload.get("page_content", "")
        print(f"--- [Page 5 Chunk {idx+1} | ID: {pt.id}] ---")
        print(content)
        print("-" * 65)

    # 2. Obscure / Specific Detail Query
    query_2 = "What was the balance of accounts payable and accrued expenses on the balance sheet as of March 31, 2026 and December 31, 2025?"
    print(f"\n>>> 2. OBSCURE/SPECIFIC DETAIL QUERY:")
    print(f"Query: '{query_2}'")
    t0 = time.time()
    res2 = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={"document_id": DOC_ID, "query": query_2, "bypass_cache": True}
    )
    t1 = time.time()
    data2 = res2.json()
    print(f"Latency: {t1 - t0:.2f}s")
    print(f"Answer:\n{data2['answer']}")
    print(f"Citations: {data2['citations']}")
    print(f"Retrieved Chunks Count: {len(data2['retrieved_contexts'])}")

    # 3. Repeat Total Revenue Query (Cache Hit Test)
    query_3 = "What was the total revenue reported by Apple Hospitality REIT for the quarterly period ended March 31, 2026?"
    print(f"\n>>> 3. REPEAT TOTAL REVENUE QUERY (L1 Exact Cache Test):")
    print(f"Query: '{query_3}'")
    t0 = time.time()
    res3 = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={"document_id": DOC_ID, "query": query_3, "bypass_cache": False}
    )
    t2 = time.time()
    latency_cache = t2 - t0
    data3 = res3.json()
    print(f"Latency (Cache Hit): {latency_cache:.3f}s")
    print(f"Answer:\n{data3['answer']}")
    print(f"Citations: {data3['citations']}")

    # 4. Summary / Synthesis Query
    query_4 = "Summarize the key financial highlights from this quarter"
    print(f"\n>>> 4. SUMMARY / SYNTHESIS QUERY (Testing Updated Prompt):")
    print(f"Query: '{query_4}'")
    t0 = time.time()
    res4 = requests.post(
        f"{BASE_URL}/api/chat/",
        headers=headers,
        json={"document_id": DOC_ID, "query": query_4, "bypass_cache": True}
    )
    t3 = time.time()
    data4 = res4.json()
    print(f"Latency: {t3 - t0:.2f}s")
    print(f"Synthesized Answer:\n{data4['answer']}")
    print(f"Citations: {data4['citations']}")

if __name__ == "__main__":
    run_checklist()
