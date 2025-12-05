from typing import Optional, Dict, Any
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import select
from db import SessionLocal, Base, engine
from models import QuestionnaireResponse, Assessment


def init_db():
    Base.metadata.create_all(bind=engine)


def save_responses_to_db(session_id: str, responses: Dict[str, Any], user_id: Optional[int] = None) -> Optional[int]:
    """Persist questionnaire responses keyed by session_id (and optional user_id). Returns record id."""
    try:
        with SessionLocal() as db:
            # Upsert-like: check existing for session_id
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


def save_assessment_to_db(
    session_id: str,
    risk_level: str,
    risk_score: int,
    interventions: str,
    justification: str,
    user_id: Optional[int] = None,
) -> Optional[int]:
    """Persist assessment results."""
    try:
        with SessionLocal() as db:
            rec = Assessment(
                session_id=session_id,
                risk_level=risk_level,
                risk_score=risk_score,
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
    
def save_features_to_db(responses: Dict[str, Any], user_id: Optional[int] = None) -> Optional[int]:
    """Persist features extracted from questionnaire responses."""
    