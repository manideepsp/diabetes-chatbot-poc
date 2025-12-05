import time
import requests

BASE = "http://127.0.0.1:5000"

def choose_answer(question):
    # question is a dict with keys like question_type, options, question
    qtype = question.get("question_type")
    opts = question.get("options") or []
    if qtype == "number":
        return "35"
    if qtype == "options":
        return opts[0] if opts else "Yes"
    if qtype == "multioptions":
        return opts[:1] if opts else []
    if qtype == "text":
        return "No relevant text"
    # fallback
    return "Yes"


def run():
    s = requests.Session()

    # If auth needed, try login with default test user
    try:
        r = s.post(BASE + "/api/auth/login", json={"username": "user", "password": "user"}, timeout=5)
        print("login status", r.status_code, r.text)
    except Exception as e:
        print("login failed or not required", e)

    # create session
    r = s.post(BASE + "/api/sessions", json={}, timeout=5)
    print("create session ->", r.status_code)
    if r.status_code != 201:
        print("failed to create session", r.text)
        return
    session_id = r.json().get("session_id")
    print("session_id", session_id)

    while True:
        r = s.get(f"{BASE}/api/sessions/{session_id}/question", timeout=5)
        data = r.json()
        current = data.get("current_question")
        progress = data.get("progress")
        print("current_question ->", current)
        if current.get("type") == "complete" or current.get("question") is None:
            print("Questionnaire complete or no question; fetching assessment...")
            break
        # pick an answer
        ans = choose_answer(current)
        print("Answering:", ans)
        # if it's a list (multioptions), send as list; else send as string
        payload = {"message": ans}
        r = s.post(f"{BASE}/api/sessions/{session_id}/message", json=payload, timeout=10)
        print("post message ->", r.status_code)
        try:
            print(r.json())
        except Exception:
            print(r.text)
        time.sleep(0.2)

    # finally fetch assessment
    r = s.get(f"{BASE}/api/sessions/{session_id}/assessment", timeout=10)
    print("assessment ->", r.status_code)
    try:
        print(r.json())
    except Exception:
        print(r.text)


if __name__ == '__main__':
    run()
