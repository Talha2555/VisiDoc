import httpx
import json
import re
from backend.core.security import create_access_token

USER_ID = "7ec21036-c21a-4662-8681-04ce9096e195"
BASE_URL = "http://127.0.0.1:8000"
DOC_ID = "2a6d9800-b7ac-4a7b-ae79-e9f8c22c15e0" # test_attention.pdf

token = create_access_token(data={"sub": USER_ID})
headers = {"Authorization": f"Bearer {token}"}

print("==================================================")
print("[*] SECTION 7.1: Retrieve Historical Chat Session")
print("==================================================")

with httpx.Client(base_url=BASE_URL, timeout=60.0) as client:
    r_hist = client.get(f"/api/chat/history/{DOC_ID}", headers=headers)
    print(f"History fetch status: {r_hist.status_code}")
    assert r_hist.status_code == 200
    hist_messages = r_hist.json()
    print(f"Total historical messages loaded: {len(hist_messages)}")
    assert len(hist_messages) > 0, "Expected historical messages"

    # Find a historical AI message with citations
    ai_hist_msgs = [m for m in hist_messages if m["role"] == "ai" and m.get("citations")]
    print(f"Historical AI messages with citations: {len(ai_hist_msgs)}")
    sample_msg = ai_hist_msgs[0]
    print(f"Sample historical AI message ID: {sample_msg.get('id')}")
    print(f"Sample historical citations: {sample_msg.get('citations')}")
    target_cit = sample_msg.get("citations")[0]
    print(f"Selected historical citation chip to click: \"{target_cit}\"")

    print("\n==================================================")
    print("[*] SECTION 7.2: Trigger Source Viewer Request for Historical Citation")
    print("==================================================")
    # The client resolves target_cit to page number
    cit_digits = re.findall(r"\d+", str(target_cit))
    target_page = int(cit_digits[0]) if cit_digits else 1
    
    r_viewer = client.get(
        f"/api/upload/documents/{DOC_ID}/pages/{target_page}",
        params={"highlight": "attention"},
        headers=headers
    )
    print(f"Source Viewer Page Request: GET /api/upload/documents/{DOC_ID}/pages/{target_page}")
    print(f"Source Viewer Response Status: {r_viewer.status_code}")
    print(f"Source Viewer Content-Type: {r_viewer.headers.get('content-type')}")
    print(f"Source Viewer Payload Size: {len(r_viewer.content)} bytes")
    assert r_viewer.status_code == 200
    assert r_viewer.headers.get("content-type") == "image/png"

    print("\n==================================================")
    print("[*] SECTION 7.3: Citation Variation Resolution Benchmark")
    print("==================================================")
    # Testing frontend regex resolution logic against citation variations:
    variations = [
        "[12]",
        "[Pg. 12]",
        "[Pg. 12, 15]",
        "[Page 2]",
        "test_attention.pdf, Pg. 2",
        "test_attention.pdf, 1"
    ]
    
    # Frontend resolution regex in ChatWorkspace.tsx:
    # const explicitPageMatch = citation.match(/(?:pg\.?|page|pages)\s*(\d+)|\,\s*(?:pg\.?|page)?\s*(\d+)|\[\s*(\d+)\s*\]/i);
    fe_page_regex = re.compile(r'(?:pg\.?|page|pages)\s*(\d+)|,\s*(?:pg\.?|page)?\s*(\d+)|\[\s*(\d+)\s*\]', re.IGNORECASE)
    
    for cit in variations:
        m = fe_page_regex.search(cit)
        resolved_page = None
        if m:
            resolved_page = m.group(1) or m.group(2) or m.group(3)
        else:
            dm = re.search(r'\b\d+\b', cit)
            if dm:
                resolved_page = dm.group(0)
                
        # Send actual verification request for valid pages in test document (pages 1-2)
        test_p = int(resolved_page) if resolved_page and int(resolved_page) <= 2 else 1
        r_var = client.get(
            f"/api/upload/documents/{DOC_ID}/pages/{test_p}",
            headers=headers
        )
        print(f"Format: {cit:<28} -> Parsed Page: {resolved_page:<5} -> Viewer Status: {r_var.status_code} ({len(r_var.content)} bytes)")
        assert resolved_page is not None, f"Failed to parse page from {cit}"
        assert r_var.status_code == 200

print("\n[+] SECTION 7 ALL TESTS COMPLETED SUCCESSFULLY!")
