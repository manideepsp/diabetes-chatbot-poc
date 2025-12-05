import time
import requests

BASE = "http://127.0.0.1:5000"


def wait_for_server(url: str, timeout: int = 30):
    end = time.time() + timeout
    while time.time() < end:
        try:
            r = requests.get(url + "/api/health", timeout=3)
            if r.status_code == 200:
                print("Server is up")
                return True
        except Exception:
            pass
        time.sleep(1)
    print("Server did not become available within timeout")
    return False


def smoke_test():
    if not wait_for_server(BASE):
        return 1

    # Check API info
    r = requests.get(BASE + "/api")
    print("GET /api ->", r.status_code)
    print(r.json())

    # Create a session
    r = requests.post(BASE + "/api/sessions", json={})
    print("POST /api/sessions ->", r.status_code)
    if r.status_code != 201:
        print("Failed to create session", r.text)
        return 2
    session_id = r.json().get("session_id")
    print("Created session:", session_id)

    # Get question
    r = requests.get(f"{BASE}/api/sessions/{session_id}/question")
    print("GET question ->", r.status_code, r.json())

    # Send a sample message
    payload = {"message": "I feel thirsty and tired frequently"}
    r = requests.post(f"{BASE}/api/sessions/{session_id}/message", json=payload)
    print("POST message ->", r.status_code)
    try:
        print(r.json())
    except Exception:
        print(r.text)

    # Check history
    r = requests.get(f"{BASE}/api/sessions/{session_id}/history")
    print("GET history ->", r.status_code)
    try:
        print(r.json())
    except Exception:
        print(r.text)

    return 0


if __name__ == '__main__':
    exit(smoke_test())