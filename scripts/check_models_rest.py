import os
import json
import requests
from backend.core.config import settings

API_KEY = settings.GEMINI_API_KEY
BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

def main():
    print("=== 1. CALLING LIST MODELS VIA REST API ===", flush=True)
    resp = requests.get(f"{BASE_URL}/models?key={API_KEY}")
    if resp.status_code != 200:
        print(f"Failed to list models: {resp.status_code} {resp.text}", flush=True)
        return
        
    data = resp.json()
    models = data.get("models", [])
    print(f"Total models returned: {len(models)}", flush=True)
    
    flash_and_lite = []
    for m in models:
        name = m.get("name", "").replace("models/", "")
        methods = m.get("supportedGenerationMethods", [])
        if "generateContent" in methods:
            if ("flash" in name.lower() or "lite" in name.lower()) and "tts" not in name.lower() and "robotics" not in name.lower():
                flash_and_lite.append({
                    "name": name,
                    "displayName": m.get("displayName", ""),
                    "description": m.get("description", ""),
                    "inputTokenLimit": m.get("inputTokenLimit"),
                    "outputTokenLimit": m.get("outputTokenLimit")
                })
                
    print(f"\nDiscovered {len(flash_and_lite)} Generation Flash/Lite Models:", flush=True)
    for m in flash_and_lite:
        print(f" - {m['name']} ({m['displayName']})", flush=True)
        
    candidates = [
        "gemini-3.1-flash-lite",
        "gemini-3.1-flash-lite-preview",
        "gemini-2.5-flash-lite",
        "gemini-2.0-flash-lite",
        "gemini-2.0-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.5-flash",
        "gemini-3.6-flash"
    ]
    
    print("\n=== 2. PROBING CANDIDATES TO CHECK STATUS & QUOTA DETAILS ===", flush=True)
    results = {}
    for candidate in candidates:
        print(f"\n--- Testing candidate: {candidate} ---", flush=True)
        post_url = f"{BASE_URL}/models/{candidate}:generateContent?key={API_KEY}"
        payload = {
            "contents": [{"parts": [{"text": "Reply in 3 words: Model name?"}]}]
        }
        try:
            r = requests.post(post_url, json=payload, timeout=10)
            if r.status_code == 200:
                body = r.json()
                text = body.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "").strip()
                print(f"  [SUCCESS] Status 200: '{text}'", flush=True)
                results[candidate] = {
                    "status": "AVAILABLE_AND_ACTIVE",
                    "sample_response": text
                }
            else:
                err_data = r.json().get("error", {})
                msg = err_data.get("message", r.text)
                details = err_data.get("details", [])
                violations = []
                for d in details:
                    if d.get("@type", "").endswith("QuotaFailure"):
                        violations = d.get("violations", [])
                print(f"  [ERROR] Status {r.status_code}: {msg[:200]}...", flush=True)
                if violations:
                    print(f"  Quota Violations: {violations}", flush=True)
                results[candidate] = {
                    "status": f"ERROR_{r.status_code}",
                    "message": msg,
                    "violations": violations
                }
        except Exception as ex:
            print(f"  [EXCEPTION] {ex}", flush=True)
            results[candidate] = {
                "status": "EXCEPTION",
                "details": str(ex)
            }
            
    print("\n=== FINAL CANDIDATE COMPARISON REPORT ===", flush=True)
    print(json.dumps(results, indent=2), flush=True)
    
    os.makedirs("data", exist_ok=True)
    out_file = "data/models_quota_report.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump({
            "discovered_flash_lite_models": flash_and_lite,
            "probed_candidates": results
        }, f, indent=2)
    print(f"Results saved to {out_file}", flush=True)

if __name__ == "__main__":
    main()
