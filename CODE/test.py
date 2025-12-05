import requests
import uuid
import sys
import json

BASE = "http://127.0.0.1:5000/api"  # or http://localhost:5000/api

def pretty(title, obj):
    print(f"\n=== {title} ===")
    if isinstance(obj, (dict, list)):
        print(json.dumps(obj, indent=2))
    else:
        print(obj)

def main():
    s = requests.Session()

    # 1) Health
    r = s.get(f"{BASE}/health")
    pretty("Health", r.json())

    # 2) Try signup
    uname = f"tester_{uuid.uuid4().hex[:6]}"
    payload_signup = {
        "username": uname,
        "password": "test123",
        "name": "Tester",
        "dob": "1990-01-01",
        "gender": "Other",
        "place": "City",
        "industry": "Information Technology"
    }
    r = s.post(f"{BASE}/auth/signup", json=payload_signup)
    if r.status_code == 201:
        data = r.json()
        pretty("Signup OK", data)
        user_id = data["user_id"]
    elif r.status_code == 409:
        # Username exists; try login with a known account (adjust if needed)
        pretty("Signup 409", r.json())
        # If you know an existing username/password, set them here:
        login_payload = {"username": uname, "password": "test123"}
        r = s.post(f"{BASE}/auth/login", json=login_payload)
        if r.status_code != 200:
            # fallback: ask for manual creds
            print("Login failed. Provide existing creds:")
            existing_user = input("username: ").strip()
            existing_pass = input("password: ").strip()
            r = s.post(f"{BASE}/auth/login", json={"username": existing_user, "password": existing_pass})
            r.raise_for_status()
        data = r.json()
        pretty("Login OK", data)
        user_id = data["user_id"]
    else:
        print("Unexpected signup status:", r.status_code, r.text)
        sys.exit(1)

    # 3) Create a session (attach user_id)
    r = s.post(f"{BASE}/sessions", json={"user_id": user_id})
    r.raise_for_status()
    session_data = r.json()
    pretty("Create session", session_data)
    session_id = session_data["session_id"]

    # 4) Get current question
    r = s.get(f"{BASE}/sessions/{session_id}/question")
    r.raise_for_status()
    q = r.json()
    pretty("Current question", q)
    if not q.get("current_question"):
        print("No question returned; stopping.")
        return

    # 5) Answer the first question (very simple demo: send 'Yes' or '25')
    question = q["current_question"]
    # crude answer based on type if present
    user_answer = "Yes"
    if "number" in question.get("type", "").lower():
        user_answer = "25"
    elif "text" in question.get("type", "").lower():
        user_answer = "Hello"
    elif "options" in question.get("type", "").lower():
        # pick the first option if present
        opts = question.get("options") or []
        if opts:
            user_answer = opts[0]

    r = s.post(f"{BASE}/sessions/{session_id}/message", json={"message": user_answer})
    r.raise_for_status()
    ans_res = r.json()
    pretty("Answer response", ans_res)

    # 6) If completed, assessment should be present, else fetch again
    if ans_res.get("completed"):
        pretty("Assessment (inline)", ans_res)
    else:
        r = s.get(f"{BASE}/sessions/{session_id}/assessment")
        if r.status_code == 200:
            pretty("Assessment (explicit)", r.json())
        else:
            pretty("Assessment not ready", {"status": r.status_code, "text": r.text})

if __name__ == "__main__":
    main()