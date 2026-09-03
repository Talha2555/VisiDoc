import os
import sys
import time
import json
import httpx
from backend.core.security import create_access_token
from backend.db.vector_store import get_qdrant_client, COLLECTION_NAME
from qdrant_client.http import models as qmodels

USER_ID = "7ec21036-c21a-4662-8681-04ce9096e195"
BASE_URL = "http://127.0.0.1:8000"

token = create_access_token(data={"sub": USER_ID})
headers = {"Authorization": f"Bearer {token}"}
qclient = get_qdrant_client()

modalities = [
    {
        "modality": "PDF",
        "file_path": "test_assets/test_attention.pdf",
        "mime_type": "application/pdf",
        "query": "What is the primary advantage of the Transformer model described in this paper?"
    },
    {
        "modality": "Image",
        "file_path": "test_assets/test_transformer_diagram.png",
        "mime_type": "image/png",
        "query": "Describe the encoder and decoder components shown in this diagram."
    },
    {
        "modality": "Audio",
        "file_path": "test_assets/test_jfk.mp3",
        "mime_type": "audio/mpeg",
        "query": "What speech or topic is being discussed in this audio recording?"
    },
    {
        "modality": "Video",
        "file_path": "test_assets/test_jfk_clip.mp4",
        "mime_type": "video/mp4",
        "query": "What is occurring visually and what is being said in this video clip?"
    }
]

results = []

for item in modalities:
    mod = item["modality"]
    fpath = item["file_path"]
    mime = item["mime_type"]
    query = item["query"]
    fname = os.path.basename(fpath)
    
    print(f"\n==================================================")
    print(f"[*] Testing Modality: {mod} ({fname})")
    print(f"==================================================")
    
    # 1. Upload
    with open(fpath, "rb") as f:
        file_bytes = f.read()
        
    with httpx.Client(base_url=BASE_URL, timeout=120.0) as client:
        r_up = client.post(
            "/api/upload/",
            files={"file": (fname, file_bytes, mime)},
            headers=headers
        )
        assert r_up.status_code == 200, f"Upload failed: {r_up.status_code} - {r_up.text}"
        up_data = r_up.json()
        doc_id = up_data["document_id"]
        print(f"[+] Uploaded successfully. Document ID: {doc_id}")
        
        # 2. Poll status
        max_wait = 180
        start_t = time.time()
        final_status = "unknown"
        error_details = None
        
        while time.time() - start_t < max_wait:
            r_stat = client.get(f"/api/upload/status/{doc_id}", headers=headers)
            if r_stat.status_code == 200:
                s_data = r_stat.json()
                final_status = s_data.get("status")
                error_details = s_data.get("error_details")
                print(f"    Status check ({int(time.time() - start_t)}s): {final_status}")
                if final_status in ["ready", "partial", "failed"]:
                    break
            time.sleep(3)
            
        print(f"[+] Final Status: {final_status}")
        if error_details:
            print(f"    Error details: {error_details}")
            
        # 3. Query Qdrant for Chunk Count
        count_res = qclient.count(
            collection_name=COLLECTION_NAME,
            count_filter=qmodels.Filter(
                must=[
                    qmodels.FieldCondition(
                        key="metadata.document_id",
                        match=qmodels.MatchValue(value=doc_id)
                    )
                ]
            )
        )
        chunk_count = count_res.count
        print(f"[+] Qdrant Chunk Count: {chunk_count}")
        
        # 4. Ask query
        print(f"[+] Asking query: \"{query}\"")
        r_chat = client.post(
            "/api/chat/",
            json={"document_id": doc_id, "query": query, "bypass_cache": True},
            headers=headers
        )
        assert r_chat.status_code == 200, f"Chat failed: {r_chat.status_code} - {r_chat.text}"
        chat_data = r_chat.json()
        answer = chat_data.get("answer", "")
        citations = chat_data.get("citations", [])
        
        print(f"[+] Citations ({len(citations)}): {citations}")
        print(f"[+] Answer Excerpt: {answer[:250]}...")
        
        results.append({
            "modality": mod,
            "filename": fname,
            "document_id": doc_id,
            "status": final_status,
            "chunk_count": chunk_count,
            "citations": citations,
            "answer": answer
        })

print("\n\n" + "="*70)
print("FINAL SECTION 1 RESULTS SUMMARY JSON:")
print("="*70)
print(json.dumps(results, indent=2))
