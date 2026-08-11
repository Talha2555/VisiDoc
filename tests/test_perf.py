import time
import requests

API_URL = "http://localhost:8000"
TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIzNGM4NjNjYi1mODllLTRiMTYtOGQ5Yi1hMjA0YWQ3OGE5NTQiLCJleHAiOjE3ODYzNzM0ODN9.OgpK__3ApJtyxA-gkHOpPuKcHu-FnORIUeKrqQH_Sk4"
DOC_ID = "9d9a45d8-ef2e-4288-a070-9b9718ba66d2"
QUERY = "What is the core idea of the attention mechanism in this paper?"

def test_cache():
    headers = {"Authorization": f"Bearer {TOKEN}"}
    chat_payload = {"document_id": DOC_ID, "query": QUERY}
    
    # 2. First request (Miss)
    print("\n--- FIRST REQUEST (Expected Miss) ---")
    start = time.time()
    r1 = requests.post(f"{API_URL}/api/chat/", json=chat_payload, headers=headers)
    t1 = time.time() - start
    if r1.status_code == 200:
        res1 = r1.json()
        print(f"Time: {t1:.2f}s")
        print(f"Response: {res1['answer'][:100]}...")
        print(f"Citations: {res1.get('citations')}")
    else:
        print(f"Error {r1.status_code}: {r1.text}")
        return

    # 3. Second request (Hit)
    print("\n--- SECOND REQUEST (Expected Hit) ---")
    start2 = time.time()
    r2 = requests.post(f"{API_URL}/api/chat/", json=chat_payload, headers=headers)
    t2 = time.time() - start2
    if r2.status_code == 200:
        res2 = r2.json()
        print(f"Time: {t2:.2f}s")
        print(f"Response: {res2['answer'][:100]}...")
        print(f"Citations: {res2.get('citations')}")
    else:
        print(f"Error {r2.status_code}: {r2.text}")
        return
        
    print("\n--- PERFORMANCE ---")
    print(f"Cache Miss: {t1:.2f}s")
    print(f"Cache Hit: {t2:.2f}s")
    print(f"Speedup: {t1/t2:.2f}x")

if __name__ == "__main__":
    test_cache()
