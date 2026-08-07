import subprocess
import time
import sys
import os

# Install project requirements and test dependencies
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", "requirements.txt", "aiosqlite", "requests", "pydantic[email]", "bcrypt<4.0.0"], check=True)
import requests

env = os.environ.copy()
env["DATABASE_URL"] = "sqlite+aiosqlite:///./test_local.db"
env["GEMINI_API_KEY"] = "dummy"
env["QDRANT_URL"] = "http://localhost:6333"
env["QDRANT_API_KEY"] = "dummy"
env["JWT_SECRET"] = "supersecret"
env["REDIS_URL"] = "redis://localhost:6379"
env["LANGCHAIN_API_KEY"] = "dummy"

print("Starting FastAPI with uvicorn...")
with open("uvicorn.log", "w") as log_file:
    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.main:app", "--port", "8000"], 
        env=env,
        stdout=log_file,
        stderr=subprocess.STDOUT
    )

time.sleep(5)  # Wait for startup

if process.poll() is not None:
    print("FastAPI failed to start. Uvicorn log:")
    with open("uvicorn.log", "r") as f:
        print(f.read())
    sys.exit(1)

try:
    BASE_URL = "http://localhost:8000/api/auth"
    EMAIL = "test@example.com"
    PASSWORD = "testpassword123"

    print("\n--- Auth Flow Sanity Check ---\n")
    
    # 1. Register
    print("Step 1: Registering user")
    resp = requests.post(f"{BASE_URL}/register", json={"email": EMAIL, "password": PASSWORD})
    if resp.status_code == 200:
        print("   -> PASS: Registered successfully")
    elif resp.status_code == 400 and "already registered" in resp.text:
        print("   -> PASS: Already registered")
    else:
        print(f"   -> FAIL: Expected 200, got {resp.status_code} - {resp.text}")

    # 2. Login
    print("Step 2: Logging in")
    resp = requests.post(f"{BASE_URL}/login", data={"username": EMAIL, "password": PASSWORD})
    access_token = None
    if resp.status_code == 200:
        print("   -> PASS: Logged in successfully")
        access_token = resp.json().get("access_token")
    else:
        print(f"   -> FAIL: Expected 200, got {resp.status_code} - {resp.text}")

    # 3. Profile with valid token
    print("Step 3: Accessing profile with valid token")
    if access_token:
        headers = {"Authorization": f"Bearer {access_token}"}
        resp = requests.get(f"{BASE_URL}/profile", headers=headers)
        if resp.status_code == 200 and resp.json().get("email") == EMAIL:
            print("   -> PASS: Profile fetched successfully")
        else:
            print(f"   -> FAIL: Expected 200 and matching email, got {resp.status_code} - {resp.text}")
    else:
        print("   -> FAIL: No token to fetch profile")

    # 4. Profile with no token
    print("Step 4: Accessing profile with no token")
    resp = requests.get(f"{BASE_URL}/profile")
    if resp.status_code == 401:
        print("   -> PASS: Correctly rejected without token (401)")
    else:
        print(f"   -> FAIL: Expected 401, got {resp.status_code} - {resp.text}")

    # 5. Logout
    print("Step 5: Logging out")
    resp = requests.post(f"{BASE_URL}/logout")
    if resp.status_code == 200:
        print("   -> PASS: Logout endpoint successful")
    else:
        print(f"   -> FAIL: Expected 200, got {resp.status_code} - {resp.text}")

    print("\n------------------------------\n")

finally:
    print("Stopping FastAPI...")
    process.terminate()
    process.wait()
    if os.path.exists("test_local.db"):
        os.remove("test_local.db")
    print("Cleanup complete.")
