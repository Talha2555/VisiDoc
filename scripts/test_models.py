import os
from backend.core.config import settings
from google import genai
from google.genai.errors import APIError

def test_model(client, model_name):
    print(f"Testing model: {model_name}...")
    try:
        response = client.models.generate_content(
            model=model_name,
            contents="Hi, say hello in one word."
        )
        print(f"  SUCCESS! Response: {response.text.strip()}")
        return True
    except APIError as e:
        print(f"  FAILED: APIError: {e}")
    except Exception as e:
        print(f"  FAILED: General Exception: {e}")
    return False

def main():
    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    
    models_to_test = [
        "gemini-1.5-flash",
        "gemini-1.5-pro",
        "gemini-2.0-flash-exp"
    ]
    
    for m in models_to_test:
        test_model(client, m)
        print("-" * 40)

if __name__ == "__main__":
    main()
