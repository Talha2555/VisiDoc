import os
import json
from google import genai
from google.genai.errors import APIError
from backend.core.config import settings

def main():
    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    
    print("=== 1. DISCOVERING AVAILABLE GENERATION MODELS ===", flush=True)
    models = list(client.models.list())
    flash_and_lite_models = []
    for m in models:
        # Check if generateContent is supported
        methods = getattr(m, 'supported_generation_methods', []) or getattr(m, 'supported_actions', [])
        name = getattr(m, 'name', '')
        display_name = getattr(m, 'display_name', '')
        clean_name = name.replace('models/', '')
        if ('flash' in clean_name.lower() or 'lite' in clean_name.lower()) and 'tts' not in clean_name.lower() and 'image' not in clean_name.lower() and 'robotics' not in clean_name.lower():
            flash_and_lite_models.append({
                'name': clean_name,
                'display_name': display_name,
                'input_token_limit': getattr(m, 'input_token_limit', None),
                'output_token_limit': getattr(m, 'output_token_limit', None),
            })
            
    print(f"Found {len(flash_and_lite_models)} Flash/Lite models:", flush=True)
    for item in flash_and_lite_models:
        print(f" - {item['name']} ({item['display_name']})", flush=True)
        
    print("\n=== 2. TESTING CANDIDATE MODELS & CHECKING HEADROOM ===", flush=True)
    candidate_names = [
        "gemini-3.1-flash-lite",
        "gemini-3.1-flash-lite-preview",
        "gemini-2.5-flash-lite",
        "gemini-2.0-flash-lite",
        "gemini-2.0-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.5-flash",
        "gemini-3.6-flash"
    ]
    
    # Filter to only candidates that exist in discovered list
    valid_candidates = [c for c in candidate_names if any(m['name'] == c for m in flash_and_lite_models)]
    print(f"Candidates to probe: {valid_candidates}", flush=True)
    
    results = {}
    for model_name in valid_candidates:
        print(f"\nProbing {model_name}...", flush=True)
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents="Hi, in 3 words describe your model version."
            )
            print(f"  [OK] Success! Output: {resp.text.strip()}", flush=True)
            results[model_name] = {"status": "SUCCESS", "sample_response": resp.text.strip()}
        except APIError as e:
            print(f"  [API ERROR] {e}", flush=True)
            results[model_name] = {"status": "APIError", "details": str(e)}
        except Exception as e:
            print(f"  [FAILED] {e}", flush=True)
            results[model_name] = {"status": "Exception", "details": str(e)}
            
    print("\n=== CANDIDATE COMPARISON SUMMARY ===", flush=True)
    print(json.dumps(results, indent=2), flush=True)

if __name__ == "__main__":
    main()
