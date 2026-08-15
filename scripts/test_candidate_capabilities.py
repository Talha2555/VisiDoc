import os
import json
import base64
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage
from backend.core.config import settings

def test_candidates():
    candidates = [
        "gemini-3.1-flash-lite",
        "gemini-3.5-flash-lite",
        "gemini-3.6-flash"
    ]
    
    # 1x1 transparent PNG for multimodal vision test
    dummy_png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")
    b64_img = base64.b64encode(dummy_png).decode("utf-8")
    
    results = {}
    for c in candidates:
        print(f"\n--- Testing LangChain ChatGoogleGenerativeAI with: {c} ---", flush=True)
        llm = ChatGoogleGenerativeAI(model=c, google_api_key=settings.GEMINI_API_KEY, temperature=0.0)
        
        # Test 1: Standard Chat / Text Generation
        try:
            resp_text = llm.invoke("What is 15 + 27? Answer in one number.")
            text_ok = resp_text.content.strip()
            print(f"  [Chat Test]: {text_ok}", flush=True)
        except Exception as e:
            text_ok = f"FAILED: {e}"
            print(f"  [Chat Test FAILED]: {e}", flush=True)
            
        # Test 2: Multimodal Vision summary
        try:
            msg = HumanMessage(content=[
                {"type": "text", "text": "Describe this image in 5 words."},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64_img}"}}
            ])
            resp_vision = llm.invoke([msg])
            vision_ok = resp_vision.content if isinstance(resp_vision.content, str) else str(resp_vision.content)
            print(f"  [Vision Test]: {vision_ok.strip()}", flush=True)
        except Exception as e:
            vision_ok = f"FAILED: {e}"
            print(f"  [Vision Test FAILED]: {e}", flush=True)
            
        results[c] = {
            "chat_text": text_ok,
            "multimodal_vision": vision_ok
        }
        
    print("\n=== CAPABILITY VERIFICATION SUMMARY ===", flush=True)
    print(json.dumps(results, indent=2), flush=True)

if __name__ == "__main__":
    test_candidates()
