"""
Flask REST API for Diabetes Chatbot
"""
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import sys
import os
import uuid
from typing import Dict, Any

# Add chatbot directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'chatbot'))

# Get the directory of this file
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, 'static')

from chatbot.graph_builder import get_graph
from chatbot.graph_state import DiabetesChatbotState
from chatbot.qdrant import get_qdrant_client, check_if_collection_exist
from chatbot.graph_nodes import build_risk_assessment_prompt, process_user_answer
from chatbot.chat_session import ChatSession
from chatbot.static_variables import all_questions
from db.db_helpers import init_db, save_assessment_to_db, save_features_to_db
from db.models import User
from werkzeug.security import generate_password_hash, check_password_hash
from db.db import SessionLocal
from config import Config
from chatbot.ml import train_model, predict_risk_score_from_responses
import datetime

# Debug trace file path (repo-root)
DEBUG_LOG_PATH = os.path.join(BASE_DIR, 'CODE', 'debug_traces.log')


def append_debug(msg: str) -> None:
    try:
        ts = datetime.datetime.utcnow().isoformat() + 'Z'
        with open(DEBUG_LOG_PATH, 'a', encoding='utf-8') as f:
            f.write(f"{ts} {msg}\n")
    except Exception:
        pass

app = Flask(__name__, static_folder=STATIC_DIR, static_url_path='')
CORS(app)  # Enable CORS for all routes

# In-memory session storage
sessions: Dict[str, Dict[str, Any]] = {}

# Initialize Qdrant client
qdrant_client = get_qdrant_client()
check_if_collection_exist(qdrant_client, Config.QDRANT_COLLECTION)

# Initialize database
try:
    init_db()
except Exception as _:
    pass


def create_session() -> str:
    """Create a new chat session"""
    session_id = str(uuid.uuid4())
    graph, session = get_graph()
    
    initial_state: DiabetesChatbotState = {
        "responses": {},
        "history": [],
        "qdrant_client": qdrant_client,
        "risk": "",
        "score": 0,
        "interventions": "",
        "current_id": 0,
        "next_step": "ask_next",
        "completed": False
    }
    
    # Drive graph once to produce the first question (router -> prepare_question -> END)
    print("[TRACE] create_session: INVOKE graph with initial_state", flush=True)
    state_after = graph.invoke(initial_state)
    print(f"[TRACE] create_session: state_after keys={list(state_after.keys())}", flush=True)

    # Normalize state: ensure current_id and responses exist so question resolution is deterministic
    if state_after.get("current_id") is None:
        state_after["current_id"] = 0
    if state_after.get("responses") is None:
        state_after["responses"] = {}

    sessions[session_id] = {
        "graph": graph,
        "session": session,
        "state": state_after,
        "current_question": state_after.get("current_question")
    }
    print(f"[TRACE] create_session: session created id={session_id}, current_question={state_after.get('current_question')}", flush=True)

    return session_id


def get_next_question(state: Dict[str, Any], max_iterations: int = 100) -> Dict[str, Any]:
    """Get the next question to ask based on current state"""
    current_id = state.get("current_id", 0)
    iterations = 0
    
    while iterations < max_iterations:
        iterations += 1
        
        if current_id is None or current_id >= len(all_questions):
            return {
                "question": None,
                "type": "complete",
                "message": "All questions completed. Processing risk assessment..."
            }
        
        question = all_questions[current_id]
        responses = state.get("responses", {})
        
        # Handle conditional questions (e.g., gender == "Female")
        if question.get("condition"):
            condition = question.get("condition", {})
            should_skip = False
            for key, value in condition.items():
                if responses.get(key) != value:
                    should_skip = True
                    break
            if should_skip:
                current_id += 1
                continue
        
        # Handle dependent questions
        if question.get("type") == "dependent":
            depends_on_key = question.get("depends_on")
            if depends_on_key and depends_on_key not in responses:
                # Skip this question and move to next
                current_id += 1
                continue
            options = question.get("options_source", {}).get(responses.get(depends_on_key), [])
            display_question = f"{question['question']} Options: {', '.join(options)}"
        else:
            if question.get("options"):
                display_question = f"{question['question']} Options: {', '.join(question['options'])}"
            else:
                display_question = question["question"]
        
        return {
            "question": display_question,
            "question_key": question["key"],
            "question_type": question["type"],
            "options": question.get("options", []),
            "question_id": current_id
        }
    
    # If we've iterated too many times, return complete
    return {
        "question": None,
        "type": "complete",
        "message": "All questions completed. Processing risk assessment..."
    }


def build_question_from_id(state: Dict[str, Any], qid: int) -> Dict[str, Any]:
    """Fallback: construct a display question dict directly from `all_questions` by id/index."""
    try:
        question = all_questions[qid]
    except Exception:
        return {
            "question": None,
            "type": "complete",
            "message": "All questions completed. Processing risk assessment..."
        }

    if question.get("type") == "dependent":
        depends_on_key = question.get("depends_on")
        options = question.get("options_source", {}).get(state.get("responses", {}).get(depends_on_key), [])
        display_question = f"{question['question']} Options: {', '.join(options)}"
    else:
        if question.get("options"):
            display_question = f"{question['question']} Options: {', '.join(question['options'])}"
        else:
            display_question = question["question"]

    return {
        "question": display_question,
        "question_key": question["key"],
        "question_type": question["type"],
        "options": question.get("options", []),
        "question_id": qid
    }



@app.route('/api', methods=['GET'])
def api_info():
    """API information endpoint"""
    return jsonify({
        "message": "Diabetes Chatbot REST API",
        "version": "1.0.0",
        "endpoints": {
            "health": "/api/health",
            "signup": "POST /api/auth/signup",
            "login": "POST /api/auth/login",
            "create_session": "POST /api/sessions",
            "send_message": "POST /api/sessions/<session_id>/message",
            "get_question": "GET /api/sessions/<session_id>/question",
            "get_history": "GET /api/sessions/<session_id>/history",
            "get_assessment": "GET /api/sessions/<session_id>/assessment"
        },
        "documentation": "See README.md for API documentation"
    }), 200


@app.route('/api/debug/users', methods=['GET'])
def debug_list_users():
    try:
        with SessionLocal() as db:
            rows = (
                db.query(User.id, User.username, User.created_at)
                .order_by(User.id.desc())
                .limit(50)
                .all()
            )
            users = [
                {"id": r.id, "username": r.username, "created_at": r.created_at.isoformat() if r.created_at else None}
                for r in rows
            ]
            return jsonify({"count": len(users), "users": users}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/auth/signup', methods=['POST'])
def signup():
    data = request.get_json() or {}
    required = ["username", "password"]
    for k in required:
        if not data.get(k):
            return jsonify({"error": f"{k} is required"}), 400
    username = data["username"].strip().lower()
    password_hash = generate_password_hash(data["password"].strip())
    try:
        with SessionLocal() as db:
            existing = db.query(User).filter(User.username == username).first()
            if existing:
                return jsonify({"error": "Username already exists"}), 409
            user = User(
                username=username,
                password_hash=password_hash,
                name=data.get("name"),
                dob=data.get("dob"),
                gender=data.get("gender"),
                place=data.get("place"),
                industry=data.get("industry"),
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            return jsonify({"message": "Signup successful", "user_id": user.id}), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.get_json() or {}
    username = (data.get("username") or "").strip().lower()
    password = (data.get("password") or "").strip()
    if not username or not password:
        return jsonify({"error": "username and password are required"}), 400
    try:
        with SessionLocal() as db:
            user = db.query(User).filter(User.username == username).first()
            if not user or not check_password_hash(user.password_hash, password):
                return jsonify({"error": "Invalid credentials"}), 401
            return jsonify({"message": "Login successful", "user_id": user.id}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({"status": "healthy", "message": "Diabetes Chatbot API is running"})


@app.route('/api/sessions', methods=['POST'])
def create_chat_session():
    """Create a new chat session"""
    try:
        session_id = create_session()
        payload = request.get_json(silent=True) or {}
        user_id = payload.get("user_id") if isinstance(payload, dict) else None
        session_data = sessions[session_id]
        if user_id is not None:
            session_data["user_id"] = user_id
        
        # First question is prepared by the graph during session creation
        first_question = session_data["state"].get("current_question") or {
            "question": None,
            "type": "complete",
            "message": "All questions completed. Processing risk assessment..."
        }
        
        return jsonify({
            "session_id": session_id,
            "message": "Session created successfully",
            "current_question": first_question
        }), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/sessions/<session_id>/message', methods=['POST'])
def send_message(session_id: str):
    """Send a message to the chatbot"""
    if session_id not in sessions:
        return jsonify({"error": "Session not found"}), 404
    
    # Debug: log incoming request payload
    try:
        raw_incoming = request.get_data(as_text=True)
        print(f"[DEBUG] /api/sessions/{session_id}/message incoming payload: {raw_incoming}", flush=True)
        print(f"[TRACE] send_message: payload parsed -> {raw_incoming}", flush=True)
        try:
            append_debug(f"/api/sessions/{session_id}/message incoming payload: {raw_incoming}")
        except Exception:
            pass
    except Exception:
        print(f"[DEBUG] /api/sessions/{session_id}/message failed to read raw body", flush=True)
        try:
            append_debug(f"/api/sessions/{session_id}/message failed to read raw body")
        except Exception:
            pass

    data = request.get_json()
    if not data or "message" not in data:
        return jsonify({"error": "Message is required"}), 400
    
    user_message = data["message"].strip()
    if not user_message:
        return jsonify({"error": "Message cannot be empty"}), 400
    
    try:
        session_data = sessions[session_id]
        state = session_data["state"]
        graph = session_data["graph"]
        session = session_data["session"]
        print(f"[TRACE] send_message: ENTER session_id={session_id}", flush=True)
        print(f"[TRACE] send_message: pre-state keys={list(state.keys())}", flush=True)
        
        # Special case: first-call bootstrap. If client sends 'start' on a fresh session,
        # prepare and return the first question without requiring a real answer.
        if user_message.lower() == "start" and not state.get("responses") and (state.get("current_id", 0) == 0 or state.get("current_id") is None):
            try:
                # Drive graph to prepare the first question
                pre_state = {**state}
                pre_state["user_input"] = ""
                print("[TRACE] send_message: START bootstrap -> invoking graph for first question", flush=True)
                updated_state = session_data["graph"].invoke(pre_state)
                print(f"[TRACE] send_message: START updated_state keys={list(updated_state.keys())}", flush=True)
            except Exception:
                updated_state = state
            sessions[session_id]["state"] = updated_state
            next_question = get_next_question(updated_state)
            print(f"[TRACE] send_message: START next_question -> {next_question}", flush=True)
            return jsonify({
                "message": "Question ready",
                "next_question": next_question,
                "history": session.get_messages(),
                "completed": False
            }), 200

        # Drive the graph: if we have user_input, call the REST-facing
        # `process_user_answer` node directly to ensure parsing runs.
        state["user_input"] = user_message
        try:
            current_id = state.get("current_id", 0)
            # Build question dict safely
            try:
                question = all_questions[current_id]
            except Exception:
                question = None
            uid = session_data.get("user_id")
            if question is not None:
                print(f"[TRACE] send_message: processing answer for qid={current_id} key={question.get('key')}", flush=True)
                updated_state = process_user_answer(state, session, user_message, question, current_id, session_id, user_id=uid)
                print(f"[TRACE] send_message: updated_state after process_user_answer keys={list(updated_state.keys())}", flush=True)
            else:
                print("[TRACE] send_message: no question, invoking graph", flush=True)
                updated_state = graph.invoke(state)
                print(f"[TRACE] send_message: updated_state after graph.invoke keys={list(updated_state.keys())}", flush=True)
        except Exception:
            # Fallback to graph.invoke if direct processing fails
            print("[TRACE] send_message: Exception; fallback graph.invoke", flush=True)
            updated_state = graph.invoke(state)
            print(f"[TRACE] send_message: updated_state after fallback keys={list(updated_state.keys())}", flush=True)
        # Debug: print some key parts of the updated state (avoid non-serializable items)
        try:
            print(f"[DEBUG] session={session_id} updated_state.keys={list(updated_state.keys())}", flush=True)
            print(f"[DEBUG] session={session_id} responses={updated_state.get('responses')}", flush=True)
            print(f"[DEBUG] session={session_id} next_step={updated_state.get('next_step')}, current_id={updated_state.get('current_id')}", flush=True)
            print(f"[DEBUG] session={session_id} history_len={len(updated_state.get('history', []))}", flush=True)
        except Exception as _:
            print(f"[DEBUG] session={session_id} could not stringify updated_state", flush=True)
        sessions[session_id]["state"] = updated_state
        print(f"[TRACE] send_message: state persisted; next_step={updated_state.get('next_step')} current_id={updated_state.get('current_id')}", flush=True)
        # Ensure `completed` is set when there are no more questions
        try:
            if updated_state.get("current_id") is None or updated_state.get("current_id", 0) >= len(all_questions):
                updated_state["completed"] = True
                sessions[session_id]["state"] = updated_state
            append_debug(f"auto-mark completed for session={session_id} current_id={updated_state.get('current_id')}")
            print(f"[TRACE] send_message: auto-mark completed TRUE", flush=True)
        except Exception:
            pass
        try:
            append_debug(f"session={session_id} after_invoke next_step={updated_state.get('next_step')} current_id={updated_state.get('current_id')} responses={updated_state.get('responses')}")
        except Exception:
            pass

        # If questionnaire is completed, run the risk-assessment node to populate
        # risk/score/interventions (graph may not have run the final node when we
        # processed the last answer directly). Only proceed if the 'completed'
        # flag is set to True to ensure all questions were asked and answered.
        if updated_state.get("completed"):
            print("[TRACE] send_message: ENTER completed branch", flush=True)
            try:
                # If risk hasn't been populated yet, invoke the graph to compute it.
                if not updated_state.get("risk") and graph is not None:
                    print("[TRACE] send_message: risk empty -> invoking graph to build assessment", flush=True)
                    try:
                        updated_state["route"] = "complete"
                        # Invoke the graph to compute final risk assessment
                        updated_state = graph.invoke(updated_state)
                        print(f"[TRACE] send_message: post assessment graph.invoke; risk={updated_state.get('risk')} score={updated_state.get('score')}", flush=True)
                        # Debug: record identity and values before persisting
                        try:
                            print(f"[DEBUG] after graph.invoke id(updated_state)={id(updated_state)}", flush=True)
                            append_debug(f"after graph.invoke id(updated_state)={id(updated_state)}")
                            print(f"[DEBUG] after graph.invoke risk={updated_state.get('risk')} score={updated_state.get('score')}", flush=True)
                            append_debug(f"after graph.invoke risk={updated_state.get('risk')} score={updated_state.get('score')}")
                        except Exception:
                            pass
                        # Persist the updated state back to the in-memory session storage
                        try:
                            before_id = id(sessions[session_id].get('state'))
                        except Exception:
                            before_id = None
                        sessions[session_id]["state"] = updated_state
                        try:
                            after_id = id(sessions[session_id].get('state'))
                        except Exception:
                            after_id = None
                        try:
                            print(f"[DEBUG] persisted state id before={before_id} after={after_id}", flush=True)
                            append_debug(f"persisted state id before={before_id} after={after_id}")
                            print(f"[DEBUG] persisted state risk={sessions[session_id]['state'].get('risk')} score={sessions[session_id]['state'].get('score')}", flush=True)
                            append_debug(f"persisted state risk={sessions[session_id]['state'].get('risk')} score={sessions[session_id]['state'].get('score')}")
                            print(f"[TRACE] send_message: persisted state interventions_len={len(str(sessions[session_id]['state'].get('interventions','')))} justification_len={len(str(sessions[session_id]['state'].get('justification','')))}", flush=True)
                        except Exception:
                            pass

                        
                    except Exception:
                        pass

                uid = sessions.get(session_id, {}).get("user_id")
                ml_score = predict_risk_score_from_responses(updated_state.get("responses", {}))
                try:
                    append_debug(f"saving assessment: session={session_id} risk={updated_state.get('risk')} score={updated_state.get('score')} ml_score={ml_score}")
                except Exception:
                    pass
                aid = save_assessment_to_db(
                    session_id=session_id,
                    risk_level=updated_state.get("risk", "Unknown"),
                    risk_score=int(updated_state.get("score", 0) or 0),
                    ml_risk_score=ml_score,
                    interventions=str(updated_state.get("interventions", "")),
                    justification=str(updated_state.get("justification", "")),
                    user_id=uid,
                )
                try:
                    save_features_to_db(updated_state.get("responses", {}), assessment_id=aid, user_id=uid)
                    if Config.TRAIN_MODEL_ENABLED:
                        train_model()
                except Exception:
                    pass
            except Exception as _:
                pass

            try:
                append_debug(f"session={session_id} completed risk={updated_state.get('risk')} score={updated_state.get('score')}")
            except Exception:
                pass

            # Build response; include raw LLM debug fields when enabled
            resp = {
                "message": "Risk assessment completed",
                "risk_level": updated_state.get("risk", "Unknown"),
                "risk_score": updated_state.get("score", 0),
                "interventions": updated_state.get("interventions", ""),
                "justification": updated_state.get("justification", ""),
                "history": session.get_messages(),
                "completed": True
            }
            try:
                if getattr(Config, 'DEBUG', False):
                    resp["raw_llm_response"] = updated_state.get("raw_llm_response", "")
                    resp["llm_prompt_snippet"] = updated_state.get("llm_prompt_snippet", "")
            except Exception:
                pass

            return jsonify(resp), 200
        # Note: the above return happens earlier; unreachable here normally.

        # Otherwise, return the next question derived from current state
        next_question = get_next_question(updated_state)
        print(f"[TRACE] send_message: returning next_question -> {next_question}", flush=True)
        return jsonify({
            "message": "Answer processed successfully",
            "next_question": next_question,
            "history": session.get_messages(),
            "completed": False
        }), 200
        
    except Exception as e:
        import traceback
        return jsonify({
            "error": str(e),
            "traceback": traceback.format_exc()
        }), 500


@app.route('/api/sessions/<session_id>/question', methods=['GET'])
def get_current_question(session_id: str):
    """Get the current question for a session"""
    if session_id not in sessions:
        return jsonify({"error": "Session not found"}), 404
    
    try:
        session_data = sessions[session_id]
        state = session_data["state"]
        session_data = sessions[session_id]
        state = session_data["state"]
        question = state.get("current_question") or {
            "question": None,
            "type": "complete",
            "message": "All questions completed. Processing risk assessment..."
        }

        return jsonify({
            "current_question": question,
            "progress": {
                "current_id": state.get("current_id", 0),
                "total_questions": len(all_questions),
                "completed": state.get("current_id") is None or state.get("current_id") >= len(all_questions)
            }
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/sessions/<session_id>/history', methods=['GET'])
def get_chat_history(session_id: str):
    """Get chat history for a session"""
    if session_id not in sessions:
        return jsonify({"error": "Session not found"}), 404
    
    try:
        session_data = sessions[session_id]
        session = session_data["session"]
        state = session_data["state"]
        
        return jsonify({
            "history": session.get_messages(),
            "responses": state.get("responses", {}),
            "risk_level": state.get("risk", ""),
            "risk_score": state.get("score", 0),
            "interventions": state.get("interventions", "")
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/sessions/<session_id>/state', methods=['GET'])
def get_session_state(session_id: str):
    """Get the current state of a session"""
    if session_id not in sessions:
        return jsonify({"error": "Session not found"}), 404
    
    try:
        session_data = sessions[session_id]
        state = session_data["state"]
        
        # Remove qdrant_client from response (not JSON serializable)
        response_state = {k: v for k, v in state.items() if k != "qdrant_client"}
        
        return jsonify({
            "state": response_state,
            "current_question": get_next_question(state)
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/sessions/<session_id>/assessment', methods=['GET'])
def get_risk_assessment(session_id: str):
    """Get risk assessment results for a session"""
    if session_id not in sessions:
        return jsonify({"error": "Session not found"}), 404
    
    try:
        session_data = sessions[session_id]
        state = session_data["state"]
        # Only return an assessment if questionnaire has been completed
        # If current_id indicates end of questionnaire, mark completed.
        try:
            if not state.get("completed") and (state.get("current_id") is None or state.get("current_id", 0) >= len(all_questions)):
                state["completed"] = True
                sessions[session_id]["state"] = state
                append_debug(f"get_risk_assessment auto-mark completed for session={session_id} current_id={state.get('current_id')}")
        except Exception:
            pass

        if not state.get("completed"):
            return jsonify({
                "message": "Risk assessment not yet completed. Please complete all questions first.",
                "completed": False
            }), 200

        risk_level = state.get("risk", "")
        risk_score = state.get("score", 0)
        interventions = state.get("interventions", "")
        justification = state.get("justification", "")
        raw_llm_response = state.get("raw_llm_response", "")
        llm_prompt_snippet = state.get("llm_prompt_snippet", "")

        # No server-side fallback parsing: rely on graph.invoke to populate
        # the final assessment (risk/score/interventions/justification).

        resp = {
            "risk_level": risk_level,
            "risk_score": risk_score,
            "interventions": interventions,
            "justification": justification,
            "completed": True
        }
        # In debug mode include the raw LLM response and prompt snippet for auditing
        try:
            if getattr(Config, 'DEBUG', False):
                # Prefer state-held raw response; if missing, try to salvage from debug log
                if raw_llm_response:
                    resp["raw_llm_response"] = raw_llm_response
                    resp["llm_prompt_snippet"] = llm_prompt_snippet
                else:
                    # Best-effort: read last raw_llm_response_full from debug_traces.log
                    try:
                        dbg_path = DEBUG_LOG_PATH
                        raw_text = ""
                        if os.path.exists(dbg_path):
                            with open(dbg_path, 'r', encoding='utf-8') as f:
                                for line in f:
                                    if 'raw_llm_response_full' in line:
                                        raw_text = line.strip()
                        if raw_text:
                            # extract after the colon
                            try:
                                part = raw_text.split('raw_llm_response_full:', 1)[1].strip()
                                # strip leading quotes if present
                                if part.startswith("'") or part.startswith('"'):
                                    part = part[1:]
                                # strip trailing quote
                                if part.endswith("'") or part.endswith('"'):
                                    part = part[:-1]
                                resp["raw_llm_response"] = part
                                resp["llm_prompt_snippet"] = llm_prompt_snippet or ""
                                # try to parse JSON and fill justification/interventions if empty
                                try:
                                    import json as _json
                                    parsed = _json.loads(part)
                                    if not resp.get('justification'):
                                        resp['justification'] = parsed.get('Justification') or parsed.get('justification') or resp.get('justification', '')
                                    if not resp.get('interventions'):
                                        resp['interventions'] = parsed.get('Intervention') or parsed.get('interventions') or resp.get('interventions', '')
                                except Exception:
                                    pass
                            except Exception:
                                resp["raw_llm_response"] = ""
                        else:
                            resp["raw_llm_response"] = ""
                    except Exception:
                        resp["raw_llm_response"] = ""
        except Exception:
            pass

        return jsonify(resp), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/sessions/<session_id>', methods=['DELETE'])
def delete_session(session_id: str):
    """Delete a chat session"""
    if session_id not in sessions:
        return jsonify({"error": "Session not found"}), 404
    
    try:
        del sessions[session_id]
        return jsonify({"message": "Session deleted successfully"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/sessions', methods=['GET'])
def list_sessions():
    """List all active sessions"""
    return jsonify({
        "sessions": list(sessions.keys()),
        "count": len(sessions)
    }), 200


# Static file serving routes (must be last to not interfere with API routes)
@app.route('/', methods=['GET'])
def index():
    """Serve the frontend HTML"""
    return send_from_directory(STATIC_DIR, 'index.html')


@app.route('/<path:path>')
def serve_static(path):
    """Serve static files"""
    # Don't serve API routes
    if path.startswith('api/'):
        return jsonify({"error": "Not found"}), 404
    return send_from_directory(STATIC_DIR, path)


if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=5000, use_reloader=False)

