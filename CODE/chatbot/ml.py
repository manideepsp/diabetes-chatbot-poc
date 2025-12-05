import os
import json
import threading
from typing import Dict, Any, List, Optional, Tuple

import numpy as np
from sklearn.linear_model import LogisticRegression
import time
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score
from joblib import dump, load

from db.db import SessionLocal
from db.models import Assessment, AssessmentFeatures
from db.db_helpers import _process_features


# Where to save model artifacts
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART_DIR = os.path.join(BASE_DIR, "model_artifacts")
MODEL_PATH = os.path.join(ART_DIR, "lr_model.joblib")
FEATURE_META_PATH = os.path.join(ART_DIR, "feature_meta.json")


def _ensure_dirs():
    os.makedirs(ART_DIR, exist_ok=True)


def _feature_list() -> List[str]:
    """Order of features used by the model (encoded-friendly)."""
    return [
        # numeric
        "age", "height", "weight",
        # encoded categoricals
        "gender_enc",
        "smoking_enc", "polyuria_enc", "weakness_enc", "follow_up_enc",
        "polydipsia_enc", "polyphagia_enc", "sleep_hours_enc",
        "diet_pattern_enc", "stress_level_enc", "family_history_enc",
        "delayed_healing_enc", "visual_blurring_enc",
        "physical_activity_enc", "cholesterol_levels_enc",
        "sudden_weight_loss_enc", "alcohol_consumption_enc",
        "fasting_blood_sugar_enc", "waist_circumference_enc",
        "blood_pressure_status_enc",
    ]


def _label_from_risk_level(risk_level: Optional[str]) -> Optional[int]:
    if not risk_level:
        return None
    v = risk_level.strip().lower()
    if v == "low":
        return 0
    if v in ("medium", "moderate", "high"):
        return 1
    return None


def _fetch_training_data() -> Tuple[np.ndarray, np.ndarray]:
    feats = _feature_list()
    X_rows: List[List[float]] = []
    y_vals: List[int] = []
    with SessionLocal() as db:
        q = (
            db.query(AssessmentFeatures, Assessment)
            .join(Assessment, AssessmentFeatures.assessment_id == Assessment.id)
        )
        for f, a in q:
            label = _label_from_risk_level(a.risk_level)
            if label is None:
                continue
            row: List[float] = []
            for name in feats:
                val = getattr(f, name, None)
                # Fill missing with -1 to denote unknown
                row.append(float(val) if val is not None else -1.0)
            X_rows.append(row)
            y_vals.append(label)
    if not X_rows:
        return np.empty((0, len(feats))), np.empty((0,), dtype=int)
    return np.array(X_rows, dtype=np.float32), np.array(y_vals, dtype=int)


def train_model(background: bool = True) -> Optional[Dict[str, Any]]:
    """Train logistic regression on stored features; save model. Returns metrics.

    If background=True runs in a thread.
    """
    def _run():
        _ensure_dirs()
        X, y = _fetch_training_data()
        if X.shape[0] < 20:
            print("[ML] Not enough training samples (need >=20). Skipping.")
            return None
        X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
        
        # Epoch-wise training with progress and ETA
        epochs = 10
        clf = LogisticRegression(max_iter=1, solver="saga", warm_start=True, n_jobs=None, verbose=0)
        start_time = time.time()
        for epoch in range(1, epochs + 1):
            t_epoch_start = time.time()
            # Fit for one extra iteration each epoch (warm_start reuses previous coef_)
            clf.max_iter = epoch
            clf.fit(X_tr, y_tr)
            elapsed = time.time() - start_time
            progress = epoch / epochs
            eta = (elapsed / progress) - elapsed if progress > 0 else 0.0
            print(f"[ML][epoch {epoch}/{epochs}] elapsed={elapsed:.2f}s, eta={eta:.2f}s")
        
        # Evaluate
        try:
            proba = clf.predict_proba(X_te)[:, 1]
            auc = float(roc_auc_score(y_te, proba))
        except Exception:
            auc = None

        # Save artifacts
        dump(clf, MODEL_PATH)
        with open(FEATURE_META_PATH, "w", encoding="utf-8") as f:
            json.dump({
                "features": _feature_list(),
                "model": "sklearn.linear_model.LogisticRegression",
                "version": 1,
                "metrics": {"roc_auc": auc},
            }, f)
        total_time = time.time() - start_time
        used_iter = getattr(clf, "n_iter_", [None])
        print(f"[ML] Model trained in {total_time:.2f}s (n_iter_={used_iter}). ROC-AUC={auc}. Saved to {MODEL_PATH}")
        return {"roc_auc": auc}

    if background:
        t = threading.Thread(target=_run, daemon=True)
        t.start()
        return None
    else:
        return _run()


def _load_model_and_meta() -> Tuple[Optional[LogisticRegression], List[str]]:
    if not (os.path.exists(MODEL_PATH) and os.path.exists(FEATURE_META_PATH)):
        return None, _feature_list()
    try:
        clf = load(MODEL_PATH)
        with open(FEATURE_META_PATH, "r", encoding="utf-8") as f:
            meta = json.load(f)
        feats = meta.get("features", _feature_list())
        return clf, feats
    except Exception:
        return None, _feature_list()


def predict_risk_score_from_responses(responses: Dict[str, Any]) -> Optional[int]:
    """Return ML risk score (0-100) using the saved model. None if model unavailable."""
    clf, feats = _load_model_and_meta()
    if clf is None:
        return None
    # Reuse the same preprocessing
    proc = _process_features(responses or {})
    row: List[float] = []
    for name in feats:
        val = proc.get(name)
        row.append(float(val) if val is not None else -1.0)
    X = np.array([row], dtype=np.float32)
    try:
        proba = clf.predict_proba(X)[0, 1]
    except Exception:
        return None
    return int(round(float(proba) * 100.0))

