from datetime import datetime
from sqlalchemy import Column, Integer, String, Date, DateTime, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from .db import Base

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    name = Column(String(255))
    dob = Column(Date)
    gender = Column(String(32))
    place = Column(String(255))
    industry = Column(String(255))
    created_at = Column(DateTime, default=datetime.utcnow)

    questionnaires = relationship("QuestionnaireResponse", back_populates="user")
    assessments = relationship("Assessment", back_populates="user")

class QuestionnaireResponse(Base):
    __tablename__ = "questionnaire_responses"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    session_id = Column(String(64), index=True, nullable=False)
    responses = Column(JSONB, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="questionnaires")

class Assessment(Base):
    __tablename__ = "assessments"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    session_id = Column(String(64), index=True, nullable=False)
    risk_level = Column(String(32), nullable=False)
    risk_score = Column(Integer, nullable=False)
    ml_risk_score = Column(Integer, nullable=True)
    interventions = Column(Text, nullable=True)
    justification = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="assessments")

class AssessmentFeatures(Base):
    __tablename__ = "assessment_features"
    id = Column(Integer, primary_key=True)
    assessment_id = Column(Integer, ForeignKey("assessments.id"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    # Core numeric features
    age = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    weight = Column(Integer, nullable=True)
    # Categorical / boolean as text or small ints for simplicity
    gender = Column(String(32), nullable=True)
    gender_enc = Column(Integer, nullable=True)
    smoking = Column(String(16), nullable=True)
    smoking_enc = Column(Integer, nullable=True)
    polyuria = Column(String(16), nullable=True)
    polyuria_enc = Column(Integer, nullable=True)
    weakness = Column(String(16), nullable=True)
    weakness_enc = Column(Integer, nullable=True)
    follow_up = Column(String(16), nullable=True)
    follow_up_enc = Column(Integer, nullable=True)
    polydipsia = Column(String(16), nullable=True)
    polydipsia_enc = Column(Integer, nullable=True)
    polyphagia = Column(String(16), nullable=True)
    polyphagia_enc = Column(Integer, nullable=True)
    sleep_hours = Column(String(32), nullable=True)
    sleep_hours_enc = Column(Integer, nullable=True)
    diet_pattern = Column(String(32), nullable=True)
    diet_pattern_enc = Column(Integer, nullable=True)
    stress_level = Column(String(32), nullable=True)
    stress_level_enc = Column(Integer, nullable=True)
    family_history = Column(String(16), nullable=True)
    family_history_enc = Column(Integer, nullable=True)
    delayed_healing = Column(String(16), nullable=True)
    delayed_healing_enc = Column(Integer, nullable=True)
    visual_blurring = Column(String(16), nullable=True)
    visual_blurring_enc = Column(Integer, nullable=True)
    physical_activity = Column(String(32), nullable=True)
    physical_activity_enc = Column(Integer, nullable=True)
    cholesterol_levels = Column(String(32), nullable=True)
    cholesterol_levels_enc = Column(Integer, nullable=True)
    sudden_weight_loss = Column(String(16), nullable=True)
    sudden_weight_loss_enc = Column(Integer, nullable=True)
    alcohol_consumption = Column(String(32), nullable=True)
    alcohol_consumption_enc = Column(Integer, nullable=True)
    fasting_blood_sugar = Column(String(32), nullable=True)
    fasting_blood_sugar_enc = Column(Integer, nullable=True)
    waist_circumference = Column(String(64), nullable=True)
    waist_circumference_enc = Column(Integer, nullable=True)
    blood_pressure_status = Column(String(32), nullable=True)
    blood_pressure_status_enc = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User")
    assessment = relationship("Assessment")
