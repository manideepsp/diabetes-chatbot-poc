import os
import sys
import csv
import json
from typing import Dict
from datetime import datetime

# Ensure project CODE directory is on sys.path so 'db' package can be imported
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CODE_DIR = os.path.join(PROJECT_ROOT, "CODE")
if CODE_DIR not in sys.path:
    sys.path.insert(0, CODE_DIR)

from db.db import SessionLocal
from db.models import User, QuestionnaireResponse, Assessment, AssessmentFeatures


def _parse_dt(v: str):
    if not v:
        return None
    return datetime.strptime(v, "%Y-%m-%d %H:%M:%S")

def _parse_date(v: str):
    if not v:
        return None
    return datetime.strptime(v, "%Y-%m-%d").date()


def load_csvs_into_db(csv_dir: str):
    """Load synthetic CSVs into the database using SQLAlchemy models.

    IMPORTANT: Because tables use identity columns, we do not insert CSV IDs.
    Instead, we remap CSV IDs to DB-assigned IDs for foreign keys.
    """
    csv_dir = os.path.abspath(csv_dir)
    users_csv = os.path.join(csv_dir, "users.csv")
    qr_csv = os.path.join(csv_dir, "questionnaire_responses.csv")
    assessments_csv = os.path.join(csv_dir, "assessments.csv")
    af_csv = os.path.join(csv_dir, "assessment_features.csv")

    user_id_map: Dict[int, int] = {}
    assess_id_map: Dict[int, int] = {}

    with SessionLocal() as db:
        # 1) Users (upsert by username)
        existing_users = {u.username: u.id for u in db.query(User.id, User.username).all()}
        with open(users_csv, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                uname = row["username"]
                if uname in existing_users:
                    user_id_map[int(row["id"])] = existing_users[uname]
                    continue
                u = User(
                    username=uname,
                    password_hash=row["password_hash"],
                    name=row.get("name") or None,
                    dob=_parse_date(row.get("dob")) if row.get("dob") else None,
                    gender=row.get("gender") or None,
                    place=row.get("place") or None,
                    industry=row.get("industry") or None,
                    created_at=_parse_dt(row.get("created_at")) or None,
                )
                db.add(u)
                db.flush()
                user_id_map[int(row["id"])] = u.id
                existing_users[uname] = u.id
            db.commit()

        # 2) Questionnaire responses
        # Build existing questionnaire session_id set
        existing_qr_sessions = {sid for (sid,) in db.query(QuestionnaireResponse.session_id).all()}
        with open(qr_csv, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                uid_csv = int(row["user_id"])
                sess = row["session_id"]
                if sess in existing_qr_sessions:
                    continue
                qr = QuestionnaireResponse(
                    user_id=user_id_map.get(uid_csv),
                    session_id=sess,
                    responses=json.loads(row["responses"]),
                    created_at=_parse_dt(row.get("created_at")) or None,
                )
                db.add(qr)
            db.commit()

        # 3) Assessments
        with open(assessments_csv, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                uid_csv = int(row["user_id"])
                mapped_uid = user_id_map.get(uid_csv)
                # Try to find existing assessment by (user_id, session_id)
                existing = db.query(Assessment).filter(
                    Assessment.user_id == mapped_uid,
                    Assessment.session_id == row["session_id"],
                ).first()
                if existing:
                    assess_id_map[int(row["id"])] = existing.id
                else:
                    a = Assessment(
                        user_id=mapped_uid,
                        session_id=row["session_id"],
                        risk_level=row["risk_level"],
                        risk_score=int(row["risk_score"]),
                        ml_risk_score=int(row["ml_risk_score"]) if row.get("ml_risk_score") else None,
                        interventions=row.get("interventions") or "",
                        justification=row.get("justification") or "",
                        created_at=_parse_dt(row.get("created_at")) or None,
                    )
                    db.add(a)
                    db.flush()
                    assess_id_map[int(row["id"])] = a.id
            db.commit()

        # 4) Assessment features
        # Build existing features mapping by assessment_id
        existing_af_assessment_ids = {aid for (aid,) in db.query(AssessmentFeatures.assessment_id).all()}
        with open(af_csv, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                uid_csv = int(row["user_id"])
                aid_csv = int(row["assessment_id"])
                mapped_aid = assess_id_map.get(aid_csv)
                if not mapped_aid:
                    continue
                if mapped_aid in existing_af_assessment_ids:
                    continue
                af = AssessmentFeatures(
                    assessment_id=mapped_aid,
                    user_id=user_id_map.get(uid_csv),
                    age=int(row["age"]) if row.get("age") else None,
                    height=int(float(row["height"])) if row.get("height") else None,
                    weight=int(float(row["weight"])) if row.get("weight") else None,
                    gender=row.get("gender"),
                    smoking=row.get("smoking"),
                    polyuria=row.get("polyuria"),
                    weakness=row.get("weakness"),
                    follow_up=row.get("follow_up"),
                    polydipsia=row.get("polydipsia"),
                    polyphagia=row.get("polyphagia"),
                    sleep_hours=row.get("sleep_hours"),
                    diet_pattern=row.get("diet_pattern"),
                    stress_level=row.get("stress_level"),
                    family_history=row.get("family_history"),
                    delayed_healing=row.get("delayed_healing"),
                    visual_blurring=row.get("visual_blurring"),
                    physical_activity=row.get("physical_activity"),
                    cholesterol_levels=row.get("cholesterol_levels"),
                    sudden_weight_loss=row.get("sudden_weight_loss"),
                    alcohol_consumption=row.get("alcohol_consumption"),
                    fasting_blood_sugar=row.get("fasting_blood_sugar"),
                    waist_circumference=row.get("waist_circumference"),
                    blood_pressure_status=row.get("blood_pressure_status"),
                    gender_enc=int(row["gender_enc"]) if row.get("gender_enc") else None,
                    smoking_enc=int(row["smoking_enc"]) if row.get("smoking_enc") else None,
                    polyuria_enc=int(row["polyuria_enc"]) if row.get("polyuria_enc") else None,
                    weakness_enc=int(row["weakness_enc"]) if row.get("weakness_enc") else None,
                    follow_up_enc=int(row["follow_up_enc"]) if row.get("follow_up_enc") else None,
                    polydipsia_enc=int(row["polydipsia_enc"]) if row.get("polydipsia_enc") else None,
                    polyphagia_enc=int(row["polyphagia_enc"]) if row.get("polyphagia_enc") else None,
                    sleep_hours_enc=int(row["sleep_hours_enc"]) if row.get("sleep_hours_enc") else None,
                    diet_pattern_enc=int(row["diet_pattern_enc"]) if row.get("diet_pattern_enc") else None,
                    stress_level_enc=int(row["stress_level_enc"]) if row.get("stress_level_enc") else None,
                    family_history_enc=int(row["family_history_enc"]) if row.get("family_history_enc") else None,
                    delayed_healing_enc=int(row["delayed_healing_enc"]) if row.get("delayed_healing_enc") else None,
                    visual_blurring_enc=int(row["visual_blurring_enc"]) if row.get("visual_blurring_enc") else None,
                    physical_activity_enc=int(row["physical_activity_enc"]) if row.get("physical_activity_enc") else None,
                    cholesterol_levels_enc=int(row["cholesterol_levels_enc"]) if row.get("cholesterol_levels_enc") else None,
                    sudden_weight_loss_enc=int(row["sudden_weight_loss_enc"]) if row.get("sudden_weight_loss_enc") else None,
                    alcohol_consumption_enc=int(row["alcohol_consumption_enc"]) if row.get("alcohol_consumption_enc") else None,
                    fasting_blood_sugar_enc=int(row["fasting_blood_sugar_enc"]) if row.get("fasting_blood_sugar_enc") else None,
                    waist_circumference_enc=int(row["waist_circumference_enc"]) if row.get("waist_circumference_enc") else None,
                    blood_pressure_status_enc=int(row["blood_pressure_status_enc"]) if row.get("blood_pressure_status_enc") else None,
                )
                db.add(af)
            db.commit()


if __name__ == "__main__":
    default_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "..", "data", "synthetic")
    load_csvs_into_db(default_dir)
    print("CSV import completed.")
