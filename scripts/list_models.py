import os
import requests
import json

api_key = os.environ.get("GEMINI_API_KEY")
if not api_key:
    from dotenv import load_dotenv
    load_dotenv()
    api_key = os.environ.get("GEMINI_API_KEY")

url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
response = requests.get(url)

if response.status_code == 200:
    models = response.json().get("models", [])
    print("Available Models:")
    for m in models:
        methods = m.get("supportedGenerationMethods", [])
        if "generateContent" in methods:
            print(f"Name: {m['name']}")
            print(f"  Display: {m.get('displayName')}")
            print(f"  Version: {m.get('version')}")
            print(f"  Methods: {methods}")
else:
    print(f"Failed to fetch models: {response.status_code} {response.text}")
