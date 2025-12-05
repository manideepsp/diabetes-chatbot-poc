-- PostgreSQL schema for Diabetes Chatbot
-- Run this script against your target database

-- Users table
CREATE TABLE IF NOT EXISTS users (
    id              INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username        VARCHAR(255) NOT NULL UNIQUE,
    password_hash   VARCHAR(255) NOT NULL,
    name            VARCHAR(255),
    dob             DATE,
    gender          VARCHAR(32),
    place           VARCHAR(255),
    industry        VARCHAR(255),
    created_at      TIMESTAMP WITHOUT TIME ZONE DEFAULT NOW()
);

-- Questionnaire responses
CREATE TABLE IF NOT EXISTS questionnaire_responses (
    id              INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id         INTEGER REFERENCES users(id) ON DELETE SET NULL,
    session_id      VARCHAR(64) NOT NULL,
    responses       JSONB NOT NULL,
    created_at      TIMESTAMP WITHOUT TIME ZONE DEFAULT NOW()
);

-- Assessments
CREATE TABLE IF NOT EXISTS assessments (
    id              INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id         INTEGER REFERENCES users(id) ON DELETE SET NULL,
    session_id      VARCHAR(64) NOT NULL,
    risk_level      VARCHAR(32) NOT NULL,
    risk_score      INTEGER NOT NULL,
    ml_risk_score   INTEGER,
    interventions   TEXT,
    justification   TEXT,
    created_at      TIMESTAMP WITHOUT TIME ZONE DEFAULT NOW()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_questionnaire_responses_session_id ON questionnaire_responses(session_id);
CREATE INDEX IF NOT EXISTS idx_questionnaire_responses_user_id ON questionnaire_responses(user_id);

CREATE INDEX IF NOT EXISTS idx_assessments_session_id ON assessments(session_id);
CREATE INDEX IF NOT EXISTS idx_assessments_user_id ON assessments(user_id);

-- Assessment Features (processed questionnaire features for ML)
CREATE TABLE IF NOT EXISTS assessment_features (
    id                      INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    assessment_id           INTEGER REFERENCES assessments(id) ON DELETE SET NULL,
    user_id                 INTEGER REFERENCES users(id) ON DELETE SET NULL,
    age                     INTEGER,
    height                  INTEGER,
    weight                  INTEGER,
    gender                  VARCHAR(32),
    gender_enc              INTEGER,
    smoking                 VARCHAR(16),
    smoking_enc             INTEGER,
    polyuria                VARCHAR(16),
    polyuria_enc            INTEGER,
    weakness                VARCHAR(16),
    weakness_enc            INTEGER,
    follow_up               VARCHAR(16),
    follow_up_enc           INTEGER,
    polydipsia              VARCHAR(16),
    polydipsia_enc          INTEGER,
    polyphagia              VARCHAR(16),
    polyphagia_enc          INTEGER,
    sleep_hours             VARCHAR(32),
    sleep_hours_enc         INTEGER,
    diet_pattern            VARCHAR(32),
    diet_pattern_enc        INTEGER,
    stress_level            VARCHAR(32),
    stress_level_enc        INTEGER,
    family_history          VARCHAR(16),
    family_history_enc      INTEGER,
    delayed_healing         VARCHAR(16),
    delayed_healing_enc     INTEGER,
    visual_blurring         VARCHAR(16),
    visual_blurring_enc     INTEGER,
    physical_activity       VARCHAR(32),
    physical_activity_enc   INTEGER,
    cholesterol_levels      VARCHAR(32),
    cholesterol_levels_enc  INTEGER,
    sudden_weight_loss      VARCHAR(16),
    sudden_weight_loss_enc  INTEGER,
    alcohol_consumption     VARCHAR(32),
    alcohol_consumption_enc INTEGER,
    fasting_blood_sugar     VARCHAR(32),
    fasting_blood_sugar_enc INTEGER,
    waist_circumference     VARCHAR(64),
    waist_circumference_enc INTEGER,
    blood_pressure_status   VARCHAR(32),
    blood_pressure_status_enc INTEGER,
    created_at              TIMESTAMP WITHOUT TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_assessment_features_assessment_id ON assessment_features(assessment_id);
CREATE INDEX IF NOT EXISTS idx_assessment_features_user_id ON assessment_features(user_id);

-- Optional: helpful view to join assessments and users
CREATE OR REPLACE VIEW v_assessments_detailed AS
SELECT a.id,
       a.session_id,
       a.risk_level,
       a.risk_score,
       a.ml_risk_score,
       a.interventions,
       a.justification,
       a.created_at,
       u.id AS user_id,
       u.username,
       u.name,
       u.gender,
       u.place,
       u.industry
FROM assessments a
LEFT JOIN users u ON u.id = a.user_id;
