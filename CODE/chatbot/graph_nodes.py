import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from chatbot.static_variables import *
from chatbot.qdrant import *
from chatbot.llm import chat_with_llm
from chatbot.ml import predict_risk_score_from_responses
from config import Config
import json
from typing import Any, Dict
from textwrap import dedent
from chatbot.chat_session import ChatSession
import pathlib
import datetime

# Path for persistent debug traces (repo-root relative)
DEBUG_LOG_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'debug_traces.log'))


def append_debug(msg: str) -> None:
    try:
        ts = datetime.datetime.utcnow().isoformat() + 'Z'
        with open(DEBUG_LOG_PATH, 'a', encoding='utf-8') as f:
            f.write(f"{ts} {msg}\n")
    except Exception:
        # best-effort logging; don't fail the flow
        pass


def router_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Route execution based on whether we have user input and completion status.
    Sets 'route' in state to one of: 'ask', 'answer', 'complete'.
    """
    current_id = state.get("current_id", 0)
    total = len(all_questions)
    if current_id is None or current_id >= total:
        state["route"] = "complete"
        state["next_step"] = "complete"
        return state
    user_input = (state.get("user_input") or "").strip()
    if user_input:
        state["route"] = "answer"
    else:
        state["route"] = "ask"
    return state


def prepare_question_node(state: Dict[str, Any], session: ChatSession) -> Dict[str, Any]:
    """
    Compute and store next question in state['current_question'] and pause.
    """
    responses = dict(state.get("responses", {}))
    current_id = state.get("current_id", 0)

    if current_id is None or current_id >= len(all_questions):
        state["next_step"] = "complete"
        state["current_id"] = None
        return state

    question = all_questions[current_id]

    if question.get("type") == "dependent":
        depends_on_key = question.get("depends_on")
        if depends_on_key and depends_on_key not in responses:
            state["current_id"] = current_id + 1
            state["next_step"] = "ask_next"
            return state
        options = question.get("options_source", {}).get(responses.get(depends_on_key), [])
        display_question = f"{question['question']} Options: {', '.join(options)}"
    else:
        if question.get("options"):
            display_question = f"{question['question']} Options: {', '.join(question['options'])}"
        else:
            display_question = question["question"]

    session.add_bot(display_question)
    state["current_question"] = {
        "question": display_question,
        "question_key": question["key"],
        "question_type": question["type"],
        "options": question.get("options", []),
        "question_id": current_id,
    }
    state["next_step"] = "awaiting_user"
    return state


def process_answer_node(state: Dict[str, Any], session: ChatSession) -> Dict[str, Any]:
    """
    Process state['user_input'] for the current question and advance.
    """
    responses = dict(state.get("responses", {}))
    history = list(state.get("history", []))
    current_id = state.get("current_id", 0)
    user_input = (state.get("user_input") or "").strip()

    if current_id is None or current_id >= len(all_questions):
        state["next_step"] = "complete"
        return state

    question = all_questions[current_id]

    # Build display question for logging only
    if question.get("type") == "dependent":
        depends_on_key = question.get("depends_on")
        options = question.get("options_source", {}).get(responses.get(depends_on_key), [])
        display_question = f"{question['question']} Options: {', '.join(options)}"
    else:
        if question.get("options"):
            display_question = f"{question['question']} Options: {', '.join(question['options'])}"
        else:
            display_question = question["question"]

    session.add_bot(display_question)

    parsed_value = None
    if question.get("type") == "options":
        session.add_user(user_input)
        parsed_value = user_input
    else:
        prompt = dedent(f"""
        You are a strict data validation assistant for a diabetes risk questionnaire.
        Your job is to cleanly and deterministically extract the correct answer 
        based on the question type.

        Question: {display_question}
        Expected Type: {question['type']}
        Available Options: {question.get('options', [])}

        User's Response: {user_input}

        Parse and return the cleaned answer according to these exact rules:

        1. If type == "number":
           - Extract the numeric value only.
           - Return it as an integer only (no units, no text, no decimals).

        2. If type == "options":
           - Find the closest valid option from the provided list.
           - Match case-insensitively.
           - Return only that option string.

        3. If type == "multioptions":
           - Identify all valid options mentioned in the user response.
           - Return them as a JSON list of strings (even if only one match).

        4. If type == "text":
           - Return the user's text as-is, trimmed and cleaned of punctuation.

        5. If type == "end":
           - Return exactly the string "end".

        6. If type is unknown:
           - Return null.

        Output only valid JSON in this format:
        {"{"}"Answer": <parsed_value>{"}"}

        Examples:
        - For number → {"{"}"Answer": 45{"}"}
        - For options → {"{"}"Answer": "Yes"{"}"}
        - For multioptions → {"{"}"Answer": ["Option1", "Option2"]{"}"}
        - For text → {"{"}"Answer": "I sometimes skip breakfast"{"}"}
        """).strip()

        raw_response = chat_with_llm(prompt)
        # Debug: log raw LLM response for inspection
        try:
            print("[DEBUG] process_answer_node raw_response:", repr(raw_response)[:2000], flush=True)
            append_debug(f"process_answer_node raw_response: {repr(raw_response)[:2000]}")
        except Exception:
            print("[DEBUG] process_answer_node raw_response unavailable", flush=True)
            append_debug("process_answer_node raw_response unavailable")
        try:
            parsed_json = json.loads(raw_response.strip())
            parsed_value = parsed_json.get("Answer", None)
            print(f"[DEBUG] process_answer_node parsed_json: {parsed_json}", flush=True)
            append_debug(f"process_answer_node parsed_json: {parsed_json}")
        except Exception as e:
            parsed_value = None
            print(f"[DEBUG] process_answer_node json parse error: {e}", flush=True)
            append_debug(f"process_answer_node json parse error: {e}")
        session.add_user(user_input)

    if parsed_value is not None:
        responses[question["key"]] = parsed_value
        history.append(("bot", question["question"]))
        history.append(("user", parsed_value))
        state["responses"] = responses
        state["history"] = history
        if current_id + 1 < len(all_questions):
            state["current_id"] = current_id + 1
            state["next_step"] = "ask_next"
            state["user_input"] = ""
        else:
            state["current_id"] = None
            state["next_step"] = "complete"
            state["completed"] = True
            state["user_input"] = ""
    else:
        state["next_step"] = "ask_next"
        # keep same current_id to re-ask
    return state

def process_user_answer(
    state: Dict[str, Any], 
    session: ChatSession, 
    user_input: str, 
    question: Dict[str, Any], 
    current_id: int,
    session_id: str,
    user_id: int | None = None
) -> Dict[str, Any]:
    """
    Process user answer for a question. This is used by the REST API.
    """
    responses = dict(state.get("responses", {}))
    history = list(state.get("history", []))
    
    # Handle dependent questions
    if question.get("type") == "dependent":
        depends_on_key = question.get("depends_on")
        if depends_on_key and depends_on_key not in responses:
            return {
                **state,
                "current_id": current_id + 1,
                "next_step": "ask_next"
            }
        options = question.get("options_source", {}).get(responses.get(depends_on_key), [])
        display_question = f"{question['question']} Options: {', '.join(options)}"
    else:
        if question.get("options"):
            display_question = f"{question['question']} Options: {', '.join(question['options'])}"
        else:
            display_question = question["question"]
    
    session.add_bot(display_question)
    
    # For option-type questions, save the selected option directly without LLM parsing
    parsed_value = None
    if question.get("type") == "options":
        session.add_user(user_input)
        parsed_value = user_input
    else:
        # --- LLM prompt to parse/validate ---
        prompt = dedent(f"""
        You are a strict data validation assistant for a diabetes risk questionnaire.
        Your job is to cleanly and deterministically extract the correct answer 
        based on the question type.

        Question: {display_question}
        Expected Type: {question['type']}
        Available Options: {question.get('options', [])}

        User's Response: {user_input}

        Parse and return the cleaned answer according to these exact rules:

        1. If type == "number":
           - Extract the numeric value only.
           - Return it as an integer only (no units, no text, no decimals).

        2. If type == "options":
           - Find the closest valid option from the provided list.
           - Match case-insensitively.
           - Return only that option string.

        3. If type == "multioptions":
           - Identify all valid options mentioned in the user response.
           - Return them as a JSON list of strings (even if only one match).

        4. If type == "text":
           - Return the user's text as-is, trimmed and cleaned of punctuation.

        5. If type == "end":
           - Return exactly the string "end".

        6. If type is unknown:
           - Return null.

        Output only valid JSON in this format:
        {{"Answer": <parsed_value>}}

        Examples:
        - For number → {{"Answer": 45}}
        - For options → {{"Answer": "Yes"}}
        - For multioptions → {{"Answer": ["Option1", "Option2"]}}
        - For text → {{"Answer": "I sometimes skip breakfast"}}
        """).strip()

        raw_response = chat_with_llm(prompt)
        # Debug: log raw LLM response for inspection (process_user_answer)
        try:
            print("[DEBUG] process_user_answer raw_response:", repr(raw_response)[:2000], flush=True)
            append_debug(f"process_user_answer raw_response: {repr(raw_response)[:2000]}")
        except Exception:
            print("[DEBUG] process_user_answer raw_response unavailable", flush=True)
            append_debug("process_user_answer raw_response unavailable")
        try:
            parsed_json = json.loads(raw_response.strip())
            parsed_value = parsed_json.get("Answer", None)
            print(f"[DEBUG] process_user_answer parsed_json: {parsed_json}", flush=True)
            append_debug(f"process_user_answer parsed_json: {parsed_json}")
        except Exception as e:
            parsed_value = None
            print(f"[DEBUG] process_user_answer json parse error: {e}", flush=True)
            append_debug(f"process_user_answer json parse error: {e}")
        
        session.add_user(user_input)

    # If answer is valid, save and move to next
    if parsed_value is not None:
        responses[question["key"]] = parsed_value
        history.append(("bot", question["question"]))
        history.append(("user", parsed_value))
        if current_id + 1 < len(all_questions):
            next_step = "ask_next"
            next_id = current_id + 1
        else:
            # Persist final responses for this session
            try:
                save_responses_to_db(session_id, responses, user_id=user_id)
            except Exception as _:
                pass
            print("✅ All demographic questions completed and saved.")
            next_step = "complete"
            next_id = None
            # Mark completed so the REST layer can trigger prediction/intervention
            state["completed"] = True
    else:
        print("⚠️ I didn't understand your answer, let's try again.")
        next_step = "ask_next"
        next_id = current_id  # repeat same question

    return {
        **state,
        "responses": responses,
        "history": history,
        "current_id": next_id,
        "next_step": next_step
    }

def ask_demographics_node(state: Dict[str, Any], session: ChatSession) -> Dict[str, Any]:
    """
    Ask demographic questions sequentially using LLM to parse/validate answers.
    """
    responses = dict(state.get("responses", {}))
    history = list(state.get("history", []))
    current_id = state.get("current_id", 0)

    # Exit condition
    if current_id >= len(all_questions):
        print("✅ All demographic questions completed.")
        return {
            "next_step": "complete",
            "current_id": None,
            "completed": True
        }

    # Current question
    question = all_questions[current_id]

    # Handle dependent questions
    if question.get("type") == "dependent":
        depends_on_key = question["depends_on"]
        if depends_on_key not in responses:
            print(f"⚠️ Skipping '{question['key']}' because '{depends_on_key}' is not answered yet.")
            return {
                "current_id": current_id + 1,
                "next_step": "ask_next"
            }
        options = question["options_source"].get(responses[depends_on_key], [])
        display_question = f"{question['question']} Options: {', '.join(options)}"
    else:
        if question.get("options"):
            display_question = f"{question['question']} Options: {', '.join(question['options'])}"
        else:
            display_question = question["question"]

    # Ask the user
    print(f"BOT: {display_question}")
    user_input = input("👤 You: ").strip()
    session.add_bot(display_question)
    
    # For option-type questions, save the selected option directly without LLM parsing
    parsed_value = None
    if question.get("type") == "options":
        session.add_user(user_input)
        parsed_value = user_input
    else:
        # --- LLM prompt to parse/validate ---
        prompt = dedent(f"""
        You are a strict data validation assistant for a diabetes risk questionnaire.
        Your job is to cleanly and deterministically extract the correct answer 
        based on the question type.

        Question: {display_question}
        Expected Type: {question['type']}
        Available Options: {question.get('options', [])}

        User's Response: {user_input}

        Parse and return the cleaned answer according to these exact rules:

        1. If type == "number":
           - Extract the numeric value only.
           - Return it as an integer only (no units, no text, no decimals).

        2. If type == "options":
           - Find the closest valid option from the provided list.
           - Match case-insensitively.
           - Return only that option string.

        3. If type == "multioptions":
           - Identify all valid options mentioned in the user response.
           - Return them as a JSON list of strings (even if only one match).

        4. If type == "text":
           - Return the user's text as-is, trimmed and cleaned of punctuation.

        5. If type == "end":
           - Return exactly the string "end".

        6. If type is unknown:
           - Return null.

        Output only valid JSON in this format:
        {{"Answer": <parsed_value>}}a

        Examples:
        - For number → {{"Answer": 45}}
        - For options → {{"Answer": "Yes"}}
        - For multioptions → {{"Answer": ["Option1", "Option2"]}}
        - For text → {{"Answer": "I sometimes skip breakfast"}}
        """).strip()

        raw_response = chat_with_llm(prompt)
        try:
            parsed_json = json.loads(raw_response.strip())
            parsed_value = parsed_json.get("Answer", None)
        except Exception:
            parsed_value = None
        
        session.add_user(user_input)

    # If answer is valid, save and move to next
    if parsed_value is not None:
        responses[question["key"]] = parsed_value
        history.append(("bot", question["question"]))
        history.append(("user", parsed_value))
        if current_id + 1 < len(all_questions):
            next_step = "ask_next"
            next_id = current_id + 1
        else:
            save_responses_to_db(responses)
            print(session.get_messages())
            print("✅ All demographic questions completed and saved.")
            save_features_to_db(responses)
            next_step = "complete"
            next_id = None
    else:
        print("⚠️ I didn't understand your answer, let's try again.")
        next_step = "ask_next"
        next_id = current_id  # repeat same question

    return {
        "responses": responses,
        "history": history,
        "current_id": next_id,
        "next_step": next_step
    }




# assuming this already exists and works fine
# from your existing setup:
# qdrant_client = QdrantClient(...)
# get_response_from_qdrant(...)

client = get_qdrant_client()

def build_risk_assessment_prompt(state, session: ChatSession):
    """
    Builds a comprehensive prompt for diabetes risk scoring using LLM,
    augmented with medical context retrieved from Qdrant.
    """

    print("[TRACE] build_risk_assessment_prompt: ENTER", flush=True)
    print(f"[TRACE] build_risk_assessment_prompt: initial state keys={list(state.keys())}", flush=True)
    responses = state.get("responses", {})
    print(f"[TRACE] build_risk_assessment_prompt: responses keys={list(responses.keys())}", flush=True)
    qdrant_client = state.get("qdrant_client")
    history = state.get("history", [])
    collection_name = Config.QDRANT_COLLECTION

    # 1️⃣ Create a textual summary of user responses
    user_summary = []
    for key, val in responses.items():
        line = f"{key.replace('_', ' ').capitalize()}: {val}"
        user_summary.append(line)
        print(f"[TRACE] build_risk_assessment_prompt: summary add -> {line}", flush=True)
    summary_text = "\n".join(user_summary)

    # 2️⃣ Generate a semantic query based on symptoms/risk
    query_text = (
        "Provide medical knowledge about diabetes risk factors, "
        "related symptoms, and assessment guidelines for a person with the following details:\n"
        + summary_text
    )

    # 3️⃣ Compute ML risk score and derive risk level
    try:
        print("[TRACE] build_risk_assessment_prompt: calling predict_risk_score_from_responses", flush=True)
        ml_score = predict_risk_score_from_responses(responses) or 0
        print(f"[TRACE] build_risk_assessment_prompt: ml_score <- {ml_score}", flush=True)
        append_debug(f"ml_score computed from pipeline: {ml_score} using responses_keys={list(responses.keys())}")
    except Exception as e:
        ml_score = 0
        print(f"[TRACE] build_risk_assessment_prompt: ml_score EXCEPTION -> {e}; default=0", flush=True)
        append_debug(f"ml_score computation failed: {e}. Using 0")
    # Derive risk level thresholds from ML score
    print(f"[TRACE] build_risk_assessment_prompt: deriving ml_risk_level from ml_score={ml_score}", flush=True)
    if ml_score < 34:
        ml_risk_level = "Low"
    elif ml_score < 67:
        ml_risk_level = "Medium"
    else:
        ml_risk_level = "High"
    print(f"[TRACE] build_risk_assessment_prompt: ml_risk_level <- {ml_risk_level}", flush=True)

    # 4️⃣ Fetch contextual data from Qdrant
    try:
        qdrant_results = get_response_from_qdrant(
            qdrant_client,
            collection_name=collection_name,
            query_vector=get_embedding(query_text),  # your working embedding fn
        )
        print("[TRACE] build_risk_assessment_prompt: qdrant retrieval OK", flush=True)
        try:
            length_info = len(str(qdrant_results))
            preview = str(qdrant_results)
            if length_info > 600:
                preview = preview[:600] + "..."
            print(f"[TRACE] build_risk_assessment_prompt: qdrant_results len={length_info}", flush=True)
            print(f"[ASSESSMENT] qdrant_preview: {preview}", flush=True)
            append_debug(f"qdrant_results_len={length_info}")
        except Exception:
            pass
    except Exception as e:
        print(f"⚠️ Qdrant retrieval failed: {e}")
        qdrant_results = ""
        print("[TRACE] build_risk_assessment_prompt: qdrant_results empty due to error", flush=True)
        try:
            append_debug(f"qdrant_retrieval_error: {e}")
        except Exception:
            pass

    # 5️⃣ Build a high-quality prompt for LLM
    system_prompt = (
        "You are a certified endocrinologist with 20+ years of clinical experience. "
        "Your task is to assess the user's likelihood of having diabetes based on their answers. "
        "Be analytical and factual. Use the provided ML-assessed risk score/level, the user responses, and the medical knowledge provided below."
        "Always tak in first person perspective as if you're referring to the patient."
    )

    full_prompt = f"""
        {system_prompt}

        === PATIENT RESPONSES ===
        {summary_text}

        === PROVIDED ML RISK ASSESSMENT ===
        risk_score: {ml_score}
        risk_level: {ml_risk_level}

        === RELEVANT MEDICAL KNOWLEDGE (FROM QDRANT) ===
        {qdrant_results}

        === TASK ===
        1. Analyze the responses and knowledge carefully.
        2. DO NOT estimate a new score. USE the provided risk_score and risk_level above.
        3. Generate evidence-based recommendations (Intervention) and a concise justification (Justification) aligned with the provided risk level.

        Output instructions:
        - Return a concise JSON object
        - Do NOT include any explanations outside the JSON
        - Do NOT include ```JSON``` markdown tags
        - Ensure valid JSON format
        - Do NOT include \n or extra spaces
        - Output must be a valid JSON object
        - Follow this exact format using the PROVIDED values for risk_level and risk_score:{{"risk_level": "{ml_risk_level}","risk_score": {ml_score},"Intervention": <Provide intervention to treat the risk>,"Justification": <detailed reasoning here>}}
        """
    print("[TRACE] build_risk_assessment_prompt: full_prompt constructed (truncated)", flush=True)
    append_debug("calling LLM for interventions/justification with provided ml_score and ml_risk_level")

    # 5️⃣ Send to LLM — log the actual message and lengths to help debug missing keys
    try:
        prompt_len = len(full_prompt)
    except Exception:
        prompt_len = -1
    print(f"[TRACE] build_risk_assessment_prompt: sending prompt len={prompt_len}", flush=True)
    try:
        # write full prompt (best-effort) to debug log, but truncate console output
        append_debug(f"sent_to_llm prompt_len={prompt_len} prompt_snippet:{repr(full_prompt)[:2000]}")
    except Exception:
        pass
    print("[TRACE] build_risk_assessment_prompt: chat_with_llm CALL", flush=True)
    response = chat_with_llm(full_prompt)
    print("[TRACE] build_risk_assessment_prompt: chat_with_llm RETURN", flush=True)
    # Log full raw response and its length for deep inspection
    try:
        llm_len = len(response)
    except Exception:
        llm_len = -1
    try:
        print(f"[TRACE] build_risk_assessment_prompt: raw LLM response len={llm_len}", flush=True)
        print(f"[TRACE] build_risk_assessment_prompt: raw LLM response preview: {repr(response)[:2000]}", flush=True)
    except Exception:
        pass
    try:
        append_debug(f"raw_llm_response_len={llm_len} raw_llm_response_full:{repr(response)[:10000]}")
    except Exception:
        pass

    llm_output = response
    LLM_RISK_ASSESSMENT_RESULT_INTERVENTIONS = llm_output
    # ML_RISK_ASSESSMENT_RESULT = predict_risk_score(responses)
    print("🔹 LLM RISK ASSESSMENT RESULT with INTERVENTIONS:\n", LLM_RISK_ASSESSMENT_RESULT_INTERVENTIONS)
    print("-" * 50)
    print("🔹 ML RISK ASSESSMENT RESULT:\n", )
    # Emit a clear tag for easier log filtering
    try:
        preview_llm = llm_output.strip()
        if len(preview_llm) > 600:
            preview_llm = preview_llm[:600] + "..."
        print("[ASSESSMENT] llm_json:", preview_llm, flush=True)
    except Exception:
        pass
    session.add_bot(LLM_RISK_ASSESSMENT_RESULT_INTERVENTIONS)
    session.add_bot("ML Risk Assessment Result unavailable")

    # 6️⃣ Try parsing the JSON result safely
    import json
    try:
        # Try to clean the output in case it has markdown code blocks
        cleaned_output = llm_output.strip()
        print(f"[TRACE] build_risk_assessment_prompt: raw llm_output len={len(llm_output)}", flush=True)
        if cleaned_output.startswith("```"):
            # Remove markdown code blocks
            cleaned_output = cleaned_output.split("```")[1]
            if cleaned_output.startswith("json"):
                cleaned_output = cleaned_output[4:]
            cleaned_output = cleaned_output.strip()
            print("[TRACE] build_risk_assessment_prompt: cleaned_output trimmed markdown", flush=True)

        # If extra text wraps JSON, isolate outermost braces
        if "{" in cleaned_output and "}" in cleaned_output:
            start = cleaned_output.find("{")
            end = cleaned_output.rfind("}")
            cleaned_output = cleaned_output[start:end+1]
            print("[TRACE] build_risk_assessment_prompt: cleaned_output isolated braces", flush=True)

        result_json = json.loads(cleaned_output)
        print(f"[TRACE] build_risk_assessment_prompt: result_json keys={list(result_json.keys())}", flush=True)
        append_debug(f"llm_result_json keys: {list(result_json.keys())}")

        # Helper: case-insensitive / fuzzy key lookup for common LLM output variations
        def find_key_ci(d: dict, candidates: list):
            lower_map = {k.lower(): k for k in d.keys()}
            for cand in candidates:
                if cand.lower() in lower_map:
                    return d[lower_map[cand.lower()]]
            # fallback: try to match by substring
            for k, v in d.items():
                kl = k.lower()
                for cand in candidates:
                    if cand.lower() in kl or kl in cand.lower():
                        return v
            return None

        risk = find_key_ci(result_json, ["risk_level", "risk", "riskLevel"]) or ml_risk_level
        print(f"[TRACE] build_risk_assessment_prompt: risk <- {risk}", flush=True)
        score = find_key_ci(result_json, ["risk_score", "score", "riskScore"]) or ml_score
        print(f"[TRACE] build_risk_assessment_prompt: score <- {score} (should equal ml_score)", flush=True)
        justification = find_key_ci(result_json, ["Justification", "justification", "reasoning", "explanation", "reason"]) or ""
        print(f"[TRACE] build_risk_assessment_prompt: justification len={len(str(justification))}", flush=True)
        interventions_raw = find_key_ci(result_json, ["Intervention", "interventions", "recommendation", "recommendations"]) or ""
        print(f"[TRACE] build_risk_assessment_prompt: interventions_raw type={type(interventions_raw)}", flush=True)
        # Normalize interventions to user-friendly string (strictly from LLM JSON)
        if isinstance(interventions_raw, list):
            try:
                parts = []
                for item in interventions_raw:
                    if isinstance(item, dict):
                        # Collect any known keys into readable lines
                        name = item.get("name")
                        desc = item.get("description")
                        med = item.get("medication")
                        life = item.get("lifestyle_recommendation")
                        diet = item.get("diet_recommendation")
                        reason = item.get("reason")
                        line = None
                        if name or desc:
                            line = f"{name or ''}{': ' if name and desc else ''}{desc or ''}".strip()
                        elif med:
                            line = f"Medication: {med}{' — ' + reason if reason else ''}"
                        elif life:
                            line = f"Lifestyle: {life}{' — ' + reason if reason else ''}"
                        elif diet:
                            line = f"Diet: {diet}{' — ' + reason if reason else ''}"
                        elif reason:
                            line = f"Reason: {reason}"
                        if line:
                            parts.append(line)
                    elif isinstance(item, str):
                        parts.append(item)
                interventions = "\n".join(parts)
                print(f"[TRACE] build_risk_assessment_prompt: interventions normalized list lines={len(parts)}", flush=True)
            except Exception:
                interventions = json.dumps(interventions_raw)
                print("[TRACE] build_risk_assessment_prompt: interventions list normalize EXCEPTION -> serialized", flush=True)
        elif isinstance(interventions_raw, dict):
            try:
                name = interventions_raw.get("name")
                desc = interventions_raw.get("description")
                interventions = f"{name}: {desc}" if name or desc else json.dumps(interventions_raw)
                print("[TRACE] build_risk_assessment_prompt: interventions dict normalized", flush=True)
            except Exception:
                interventions = json.dumps(interventions_raw)
                print("[TRACE] build_risk_assessment_prompt: interventions dict normalize EXCEPTION -> serialized", flush=True)
        else:
            interventions = interventions_raw or ""
        print(f"[TRACE] build_risk_assessment_prompt: interventions len after normalize={len(str(interventions))}", flush=True)
        # Keep interventions strictly from LLM JSON (RAG); do not hardcode fallbacks
        append_debug("interventions derived from LLM JSON (no hardcoded fallback)")
        # Guard: if LLM omitted interventions, leave empty; do not synthesize
        if not interventions:
            print("[TRACE] build_risk_assessment_prompt: interventions empty (LLM did not provide)", flush=True)
            append_debug("interventions empty: LLM JSON did not include recommendations")
    except Exception as e:
        print(f"Error parsing JSON: {e}")
        risk, score = ml_risk_level, ml_score
        # If LLM JSON failed, keep justification/interventions empty to reflect source unavailability
        justification = ""
        interventions = ""
        append_debug("LLM parse error; interventions left empty (no hardcoded fallback)")

    # 7️⃣ Update state
    state["risk"] = risk
    print(f"[TRACE] build_risk_assessment_prompt: state['risk'] set -> {risk}", flush=True)
    state["score"] = score
    print(f"[TRACE] build_risk_assessment_prompt: state['score'] set -> {score}", flush=True)
    state["interventions"] = interventions
    print(f"[TRACE] build_risk_assessment_prompt: state['interventions'] set len -> {len(str(interventions))}", flush=True)
    state["justification"] = justification
    print(f"[TRACE] build_risk_assessment_prompt: state['justification'] set len -> {len(str(justification))}", flush=True)
    # Print generated interventions and justification to console (concise)
    try:
        preview_inter = str(interventions)
        preview_just = str(justification)
        if len(preview_inter) > 400:
            preview_inter = preview_inter[:400] + "..."
        if len(preview_just) > 400:
            preview_just = preview_just[:400] + "..."
        print("[ASSESSMENT] interventions:", preview_inter, flush=True)
        print("[ASSESSMENT] justification:", preview_just, flush=True)
    except Exception:
        pass
    append_debug(f"final_state set: risk={risk} score={score} interventions_len={len(str(interventions))} justification_len={len(str(justification))}")
    history.append(("bot", f"Risk Level: {risk}\nScore: {score}\nInterventions: {interventions}\nJustification: {justification}"))
    print("[TRACE] build_risk_assessment_prompt: history appended with bot summary", flush=True)
    state["history"] = history

    # Debug: persist LLM and parsing info to debug log before returning
    try:
        append_debug(f"build_risk_assessment_prompt raw_llm_output: {repr(llm_output)[:2000]}")
    except Exception:
        pass
    try:
        append_debug(f"build_risk_assessment_prompt cleaned_output snippet: {repr(cleaned_output)[:1000]}")
    except Exception:
        pass
    try:
        append_debug(f"build_risk_assessment_prompt parsed_keys: {list(result_json.keys())}")
    except Exception:
        pass
    try:
        append_debug(f"build_risk_assessment_prompt final_state risk={state.get('risk')} score={state.get('score')} history_len={len(state.get('history', []))}")
    except Exception:
        pass

    # Persist the raw LLM response and a prompt snippet in the state for debug-mode retrieval
    try:
        state["raw_llm_response"] = llm_output
    except Exception:
        state["raw_llm_response"] = str(llm_output)
    try:
        # store a truncated prompt snippet for auditing (do not store huge prompts fully)
        state["llm_prompt_snippet"] = str(full_prompt)[:2000]
    except Exception:
        state["llm_prompt_snippet"] = ""

    print("[TRACE] build_risk_assessment_prompt: EXIT", flush=True)
    return state


# def save_and_score_node(state):
#     responses = state.get("responses", {})
#     history = state.get("history", [])
#     save_to_db(responses)
#     risk, score = diabetes_risk_score(responses)
#     state["risk"] = risk
#     state["score"] = score
#     result_text = f"\nYour estimated diabetes risk: {risk} (Score: {score})"
#     print(result_text)
#     history.append(("bot", result_text))
#     state["history"] = history
#     return state

# def intervention_node(state):
#     risk = state.get("risk", "Low")
#     responses = state.get("responses", {})
#     history = state.get("history", [])
#     client = state['qdrant_client']
#     collection_name = "diabetes-interventions"
#     # Vector logic—replace with your own if needed
#     vector = np.ones(1024).tolist() if risk == "High" else np.zeros(1024).tolist()
#     results = get_response_from_qdrant(client, collection_name, vector)
#     print(results)
#     history.append(("bot", results))
#     state["interventions"] = results
#     state["history"] = history
#     return state