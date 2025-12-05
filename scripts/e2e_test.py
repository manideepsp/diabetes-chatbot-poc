#!/usr/bin/env python3
"""
End-to-end test script for Diabetes Chatbot API.
Creates a session, answers several questions automatically, and prints session state/history.
Run inside the host (requires API on http://127.0.0.1:5000) or inside the container (/app).
"""
import time
import requests

BASE_URL = "http://127.0.0.1:5000"

# Predefined answers for question keys (tune as needed)
PREDEFINED_ANSWERS = {
    "age": "30",
    "gender": "Male",
    "height": "170",
    "weight": "70",
    "family_history": "No",
    "waist_circumference": "Male < 90 cm / Female < 80 cm",
    "physical_activity": "3–5 days/week",
    "smoking": "No",
    "alcohol_consumption": "Occasional",
}

import sys

# Safety cap to avoid infinite loops in case of bugs
MAX_ITERATIONS = 300


def create_session():
    r = requests.post(f"{BASE_URL}/api/sessions", json={})
    r.raise_for_status()
    return r.json().get("session_id")


def get_current_question(session_id):
    r = requests.get(f"{BASE_URL}/api/sessions/{session_id}/question")
    r.raise_for_status()
    q = r.json().get("current_question")
    # If the question endpoint doesn't have a display question yet,
    # fall back to the session state endpoint which may include current_question.
    if not q or not q.get("question"):
        s = get_state(session_id)
        q = s.get("current_question") or s.get("state", {}).get("current_question")
    return q


def post_answer(session_id, answer):
    r = requests.post(f"{BASE_URL}/api/sessions/{session_id}/message", json={"message": answer})
    r.raise_for_status()
    return r.json()


def get_state(session_id):
    r = requests.get(f"{BASE_URL}/api/sessions/{session_id}/state")
    r.raise_for_status()
    return r.json()


def get_history(session_id):
    r = requests.get(f"{BASE_URL}/api/sessions/{session_id}/history")
    r.raise_for_status()
    return r.json()


def choose_answer(question):
    if not question:
        return None
    key = question.get("question_key")
    qtype = question.get("question_type")
    options = question.get("options") or []

    # Use predefined mapping if available
    if key and key in PREDEFINED_ANSWERS:
        return PREDEFINED_ANSWERS[key]

    if qtype == "options" and options:
        return options[0]
    if qtype == "number":
        return "30"
    if qtype == "multioptions":
        return options[0] if options else ""
    if qtype == "text":
        return "N/A"
    return "Yes"


def run():
    print("Creating session...")
    sid = create_session()
    print("Session created:", sid)

    iterations = 0
    while iterations < MAX_ITERATIONS:
        iterations += 1
        q = get_current_question(sid)
        if not q or not q.get("question"):
            # check state to determine if complete
            st = get_state(sid)
            current_id = st.get("state", {}).get("current_id")
            if current_id is None:
                print("Questionnaire complete (no current question)")
                break
            # otherwise, try again a short while later
            print("No display question yet; waiting briefly...")
            time.sleep(0.5)
            continue

        print(f"Question #{q.get('question_id')}: {q.get('question')} (type={q.get('question_type')})")
        ans = choose_answer(q)
        print("-> Answering:", ans)
        resp = post_answer(sid, ans)
        print("POST response message:", resp.get("message"))
        time.sleep(0.6)

        # Check if server marked the questionnaire complete
        st = get_state(sid)
        if st.get("state", {}).get("current_id") is None or st.get("state", {}).get("next_step") == "complete":
            print("Server indicates questionnaire complete")
            break
    else:
        print(f"Reached safety iteration limit ({MAX_ITERATIONS}) without completion")
        sys.exit(2)

    print("\nFinal state:")
    try:
        st = get_state(sid)
        print(st)
    except Exception as e:
        print("Failed to get state:", e)

    print("\nHistory:")
    try:
        h = get_history(sid)
        print(h)
    except Exception as e:
        print("Failed to get history:", e)

    # Validate final risk assessment output
    try:
        a = requests.get(f"{BASE_URL}/api/sessions/{sid}/assessment")
        a.raise_for_status()
        assessment = a.json()
        print('\nAssessment:')
        print(assessment)
        # Consider success if server reports completed or returns a non-empty risk_level
        if assessment.get('completed') or assessment.get('risk_level'):
            print('Assessment validation: SUCCESS')
            return 0
        else:
            print('Assessment validation: FAILED (no risk_level / not completed)')
            return 1
    except Exception as e:
        print('Failed to fetch/validate assessment:', e)
        return 1


if __name__ == '__main__':
    run()
