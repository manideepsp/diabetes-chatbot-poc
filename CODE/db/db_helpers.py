from typing import Optional, Dict, Any
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import select, text
from .db import SessionLocal, Base, engine
import os
import subprocess
import shutil
from .models import QuestionnaireResponse, Assessment, AssessmentFeatures


def init_db():
    # Ensure the public schema exists
    try:
        with engine.connect() as conn:
            conn.execute(text("CREATE SCHEMA IF NOT EXISTS public"))
    except Exception:
        # If this fails, we'll still attempt create_all which will raise
        # a clearer error for the caller.
        pass

    # If core tables are missing, try restoring from the SQL backup if present.
    try:
        with engine.connect() as conn:
            # Check for a sentinel table (users)
            r = conn.execute(text("SELECT to_regclass('public.users')")).scalar()
            if not r:
                # Attempt to restore using psql if available and backup exists
                repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
                sql_path = os.path.join(repo_root, 'db_bkp', 'postgres_db_bkp.sql')
                if os.path.exists(sql_path):
                    psql_path = shutil.which('psql')
                    if psql_path:
                        # Build psql command using credentials from Config via engine.url
                        try:
                            url = engine.url
                            host = url.host or 'localhost'
                            port = str(url.port or 5432)
                            user = url.username or ''
                            dbname = url.database or ''
                            env = os.environ.copy()
                            # try to pick password from the URL if present
                            if url.password:
                                env['PGPASSWORD'] = url.password
                            cmd = [psql_path, '-h', host, '-p', port, '-U', user, '-d', dbname, '-f', sql_path]
                            proc = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=300)
                            if proc.returncode != 0:
                                print(f"PSQL restore failed: {proc.returncode} stdout={proc.stdout} stderr={proc.stderr}")
                            else:
                                print(f"PSQL restore succeeded: stdout={proc.stdout}")
                        except Exception as e:
                            print(f"psql restore error: {e}")
                    else:
                        # No psql available; fall back to create_all after warning
                        print("psql not found in PATH; falling back to SQLAlchemy create_all")
                else:
                    print("No SQL backup found at db_bkp/postgres_db_bkp.sql; using create_all")
    except Exception as _:
        pass

    # Finally, ensure tables exist (create missing ones). This is the fallback
    # when restore is not possible or incomplete.
    Base.metadata.create_all(bind=engine)


def save_responses_to_db(session_id: str, responses: Dict[str, Any], user_id: Optional[int] = None) -> Optional[int]:
    """Persist questionnaire responses keyed by session_id (and optional user_id). Returns record id."""
    try:
        with SessionLocal() as db:
            existing = db.execute(
                select(QuestionnaireResponse).where(QuestionnaireResponse.session_id == session_id)
            ).scalar_one_or_none()
            if existing:
                existing.responses = responses
                existing.user_id = user_id or existing.user_id
                db.add(existing)
                db.commit()
                db.refresh(existing)
                return existing.id
            rec = QuestionnaireResponse(session_id=session_id, responses=responses, user_id=user_id)
            db.add(rec)
            db.commit()
            db.refresh(rec)
            return rec.id
    except SQLAlchemyError as e:
        print(f"DB error saving responses: {e}")
        return None


def _coerce_int(val):
    try:
        if val is None:
            return None
        return int(str(val).strip())
    except Exception:
        return None


def _coerce_str(val):
    if val is None:
        return None
    return str(val).strip()


def _process_features(responses: Dict[str, Any]) -> Dict[str, Any]:
    """Map raw questionnaire responses to model columns with basic coercion."""
    def norm(s: Any) -> str:
        return str(s).strip().lower() if s is not None else ""

    yes_no = {"yes": 1, "no": 0}
    gender_map = {"male": 1, "female": 0, "other": 2}
    stress_map = {"low": 0, "moderate": 1, "medium": 1, "high": 2}
    act_map = {"never": 0, "rarely": 1, "sometimes": 2, "regularly": 3, "often": 3}
    diet_map = {"vegetarian": 0, "non-vegetarian": 1, "non vegetarian": 1, "mixed": 2}
    chol_map = {"normal": 0, "borderline": 1, "high": 2}
    alcohol_map = {"none": 0, "no": 0, "occasional": 1, "moderate": 2, "high": 3}
    fbs_map = {"not measured": -1, "normal": 0, "impaired": 1, "prediabetic": 1, "diabetic": 2}
    bp_map = {"normal": 0, "elevated": 1, "hypertension stage 1": 2, "hypertension stage 2": 3, "stage 1": 2, "stage 2": 3}

    # Waist circumference ordinal bins (example mapping; adjust per guideline)
    wc_map = {
        "male <90 cm / female <80 cm": 0,
        "male 90–99 cm / female 80–89 cm": 1,
        "male 90-99 cm / female 80-89 cm": 1,
        "male 100–109 cm / female 90–99 cm": 2,
        "male 100-109 cm / female 90-99 cm": 2,
        "male >=110 cm / female >=100 cm": 3,
    }

    # Sleep hours categories (example mapping)
    sleep_map = {"<5": 0, "5–6": 1, "5-6": 1, "7–8": 2, "7-8": 2, ">8": 3}

    # Core values
    gender = _coerce_str(responses.get("gender"))
    smoking = _coerce_str(responses.get("smoking"))
    polyuria = _coerce_str(responses.get("polyuria"))
    weakness = _coerce_str(responses.get("weakness"))
    follow_up = _coerce_str(responses.get("follow_up"))
    polydipsia = _coerce_str(responses.get("polydipsia"))
    polyphagia = _coerce_str(responses.get("polyphagia"))
    sleep_hours = _coerce_str(responses.get("sleep_hours"))
    diet_pattern = _coerce_str(responses.get("diet_pattern"))
    stress_level = _coerce_str(responses.get("stress_level"))
    family_history = _coerce_str(responses.get("family_history"))
    delayed_healing = _coerce_str(responses.get("delayed_healing"))
    visual_blurring = _coerce_str(responses.get("visual_blurring"))
    physical_activity = _coerce_str(responses.get("physical_activity"))
    cholesterol_levels = _coerce_str(responses.get("cholesterol_levels"))
    sudden_weight_loss = _coerce_str(responses.get("sudden_weight_loss"))
    alcohol_consumption = _coerce_str(responses.get("alcohol_consumption"))
    fasting_blood_sugar = _coerce_str(responses.get("fasting_blood_sugar"))
    waist_circumference = _coerce_str(responses.get("waist_circumference"))
    blood_pressure_status = _coerce_str(responses.get("blood_pressure_status"))

    return {
        "age": _coerce_int(responses.get("age")),
        "gender": gender,
        "gender_enc": gender_map.get(norm(gender), None),
        "height": _coerce_int(responses.get("height")),
        "weight": _coerce_int(responses.get("weight")),
        "smoking": smoking,
        "smoking_enc": yes_no.get(norm(smoking), None),
        "polyuria": polyuria,
        "polyuria_enc": yes_no.get(norm(polyuria), None),
        "weakness": weakness,
        "weakness_enc": yes_no.get(norm(weakness), None),
        "follow_up": follow_up,
        "follow_up_enc": yes_no.get(norm(follow_up), None),
        "polydipsia": polydipsia,
        "polydipsia_enc": yes_no.get(norm(polydipsia), None),
        "polyphagia": polyphagia,
        "polyphagia_enc": yes_no.get(norm(polyphagia), None),
        "sleep_hours": sleep_hours,
        "sleep_hours_enc": sleep_map.get(norm(sleep_hours), None),
        "diet_pattern": diet_pattern,
        "diet_pattern_enc": diet_map.get(norm(diet_pattern), None),
        "stress_level": stress_level,
        "stress_level_enc": stress_map.get(norm(stress_level), None),
        "family_history": family_history,
        "family_history_enc": yes_no.get(norm(family_history), None),
        "delayed_healing": delayed_healing,
        "delayed_healing_enc": yes_no.get(norm(delayed_healing), None),
        "visual_blurring": visual_blurring,
        "visual_blurring_enc": yes_no.get(norm(visual_blurring), None),
        "physical_activity": physical_activity,
        "physical_activity_enc": act_map.get(norm(physical_activity), None),
        "cholesterol_levels": cholesterol_levels,
        "cholesterol_levels_enc": chol_map.get(norm(cholesterol_levels), None),
        "sudden_weight_loss": sudden_weight_loss,
        "sudden_weight_loss_enc": yes_no.get(norm(sudden_weight_loss), None),
        "alcohol_consumption": alcohol_consumption,
        "alcohol_consumption_enc": alcohol_map.get(norm(alcohol_consumption), None),
        "fasting_blood_sugar": fasting_blood_sugar,
        "fasting_blood_sugar_enc": fbs_map.get(norm(fasting_blood_sugar), None),
        "waist_circumference": waist_circumference,
        "waist_circumference_enc": wc_map.get(norm(waist_circumference), None),
        "blood_pressure_status": blood_pressure_status,
        "blood_pressure_status_enc": bp_map.get(norm(blood_pressure_status), None),
    }


def save_features_to_db(
    responses: Dict[str, Any],
    *,
    assessment_id: Optional[int] = None,
    user_id: Optional[int] = None,
) -> Optional[int]:
    """Persist processed features for model training; returns record id.

    You can pass an `assessment_id` once available to link rows.
    """
    try:
        features = _process_features(responses or {})
        with SessionLocal() as db:
            rec = AssessmentFeatures(
                assessment_id=assessment_id,
                user_id=user_id,
                **features,
            )
            db.add(rec)
            db.commit()
            db.refresh(rec)
            return rec.id
    except SQLAlchemyError as e:
        print(f"DB error saving features: {e}")
        return None


def save_assessment_to_db(
    session_id: str,
    risk_level: str,
    risk_score: int,
    interventions: str,
    justification: str,
    user_id: Optional[int] = None,
    ml_risk_score: Optional[int] = None,
) -> Optional[int]:
    """Persist assessment results."""
    try:
        with SessionLocal() as db:
            rec = Assessment(
                session_id=session_id,
                risk_level=risk_level,
                risk_score=risk_score,
                ml_risk_score=ml_risk_score,
                interventions=interventions,
                justification=justification,
                user_id=user_id,
            )
            db.add(rec)
            db.commit()
            db.refresh(rec)
            return rec.id
    except SQLAlchemyError as e:
        print(f"DB error saving assessment: {e}")
        return None
