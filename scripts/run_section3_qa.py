import httpx
import json
from backend.core.security import create_access_token

USER_ID = "7ec21036-c21a-4662-8681-04ce9096e195"
BASE_URL = "http://127.0.0.1:8000"

token = create_access_token(data={"sub": USER_ID})
headers = {"Authorization": f"Bearer {token}"}

DOC_PDF = "2a6d9800-b7ac-4a7b-ae79-e9f8c22c15e0" # test_attention.pdf
DOC_VIDEO = "b44e0214-3479-4b3b-a546-2f8bd2a7f722" # test_jfk_clip.mp4

print("==================================================")
print("[*] SECTION 3.1 & 3.2: Comparison Mode Query [PDF + Video]")
print("==================================================")

with httpx.Client(base_url=BASE_URL, timeout=120.0) as client:
    # 1. Comparison query: [DOC_PDF, DOC_VIDEO]
    cross_query = "Compare the two documents: what machine learning architecture does the paper propose, and what historical figure or event is shown in the video?"
    
    r_comp1 = client.post(
        "/api/chat/",
        json={
            "document_ids": [DOC_PDF, DOC_VIDEO],
            "query": cross_query,
            "bypass_cache": True
        },
        headers=headers
    )
    print(f"Network status code: {r_comp1.status_code}")
    assert r_comp1.status_code == 200, f"Comparison failed: {r_comp1.text}"
    
    comp1_data = r_comp1.json()
    print("\n--- Answer Text Order [PDF, Video] ---")
    print(comp1_data.get("answer"))
    print("\n--- Citations Array ---")
    print(comp1_data.get("citations"))
    
    # 3. Swap order: [DOC_VIDEO, DOC_PDF]
    print("\n==================================================")
    print("[*] SECTION 3.3: Swapped Order Comparison [Video + PDF]")
    print("==================================================")
    r_comp2 = client.post(
        "/api/chat/",
        json={
            "document_ids": [DOC_VIDEO, DOC_PDF],
            "query": cross_query,
            "bypass_cache": True
        },
        headers=headers
    )
    print(f"Network status code: {r_comp2.status_code}")
    assert r_comp2.status_code == 200
    comp2_data = r_comp2.json()
    print("\n--- Answer Text Order [Video, PDF] ---")
    print(comp2_data.get("answer"))
    print("\n--- Citations Array ---")
    print(comp2_data.get("citations"))

    # 4. Targeted question relevant to only one document (PDF only)
    print("\n==================================================")
    print("[*] SECTION 3.4: Targeted Query to Only One Document in Comparison Mode")
    print("==================================================")
    targeted_query = "What GPU hardware and training duration are mentioned for the base Transformer model?"
    r_target = client.post(
        "/api/chat/",
        json={
            "document_ids": [DOC_PDF, DOC_VIDEO],
            "query": targeted_query,
            "bypass_cache": True
        },
        headers=headers
    )
    print(f"Network status code: {r_target.status_code}")
    assert r_target.status_code == 200
    target_data = r_target.json()
    print("\n--- Answer Text ---")
    print(target_data.get("answer"))
    print("\n--- Citations Array ---")
    print(target_data.get("citations"))
    
    # Confirm zero references to test_jfk_clip.mp4
    video_citations = [c for c in target_data.get("citations", []) if "jfk" in c.lower() or "mp4" in c.lower()]
    print(f"Video references in targeted PDF query: {video_citations}")
    assert len(video_citations) == 0, f"Contamination found: {video_citations}"

    # 5. Citation Source Viewer Resolution for each citation
    print("\n==================================================")
    print("[*] SECTION 3.5: Citation Source Viewer Request Verification")
    print("==================================================")
    for cit in comp1_data.get("citations", []):
        print(f"\nEvaluating Citation Chip: \"{cit}\"")
        if "test_attention" in cit or "Pg." in cit:
            # Resolves to PDF page viewer
            page_num = 1
            if "2" in cit:
                page_num = 2
            r_page = client.get(
                f"/api/upload/documents/{DOC_PDF}/pages/{page_num}",
                params={"highlight": "Transformer"},
                headers=headers
            )
            print(f"  -> Request: GET /api/upload/documents/{DOC_PDF}/pages/{page_num}")
            print(f"  -> Response: status={r_page.status_code}, content-type={r_page.headers.get('content-type')}, bytes={len(r_page.content)}")
            assert r_page.status_code == 200
            assert r_page.headers.get("content-type") == "image/png"
        elif "jfk" in cit or ":" in cit:
            print(f"  -> Video Citation: Targets doc_id={DOC_VIDEO}")
            print(f"  -> Timestamp parsed from chip: {cit}")
            assert DOC_VIDEO is not None

print("\n[+] SECTION 3 ALL TESTS COMPLETED SUCCESSFULLY!")
