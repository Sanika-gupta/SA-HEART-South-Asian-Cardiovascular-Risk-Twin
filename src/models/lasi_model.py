"""
LASI logistic regression model for prevalent heart disease.

This model has the reverse causation problem (higher BP -> lower predicted risk)
but we include it for comparison with the NHANES transfer model.
"""

from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from src.data.lasi import LASI_FEATURES, OUTCOME


LASI_MODEL_FEATURES = [
    "age", "sex", "sbp", "dbp", "bmi", "diabetes",
    "tobacco_current", "vigorous_activity", "moderate_activity",
    "family_hx_heart",
]


def train_lasi_logistic(
    train_df: pd.DataFrame,
    features: list[str] | None = None,
) -> tuple[Pipeline, list[str]]:
    """Train logistic regression on real LASI Wave 1 cross-sectional data."""
    if features is None:
        features = [f for f in LASI_MODEL_FEATURES if f in train_df.columns]

    clean = train_df[features + [OUTCOME]].dropna().copy()
    X = clean[features]
    y = clean[OUTCOME].astype(int)

    pipeline = Pipeline([
        ("scaler", StandardScaler()),
        ("model", LogisticRegression(C=1.0, max_iter=1000, class_weight="balanced")),
    ])

    pipeline.fit(X, y)

    train_pred = pipeline.predict_proba(X)[:, 1]
    train_auc = roc_auc_score(y, train_pred)
    print(f"LASI Logistic: train AUC = {train_auc:.4f}, n = {len(clean):,}, features = {len(features)}")

    # Check SBP and DBP coefficient direction (cross-sectional reverse causation check)
    model = pipeline.named_steps["model"]
    sbp_idx = features.index("sbp") if "sbp" in features else None
    if sbp_idx is not None:
        sbp_coef = model.coef_[0][sbp_idx]
        print(f"  SBP coefficient (scaled): {sbp_coef:.4f}")
        if sbp_coef < 0:
            print("  CONFIRMED: Reverse causation present (SBP coef is negative)")
        else:
            print("  NOTE: SBP coefficient is positive on this outcome")

    return pipeline, features


def evaluate_lasi_model(
    pipeline: Pipeline,
    test_df: pd.DataFrame,
    features: list[str],
) -> dict:
    """Evaluate on test set (complete cases on model features + outcome)."""
    clean = test_df[features + [OUTCOME]].dropna().copy()
    X = clean[features]
    y = clean[OUTCOME].astype(int)

    pred = pipeline.predict_proba(X)[:, 1]
    auc = roc_auc_score(y, pred)

    return {
        "test_auc": float(auc),
        "n_test": len(y),
        "n_events": int(y.sum()),
        "predictions": pred,
        "y_true": y.values,
        "index": clean.index,
    }


def save_lasi_model(pipeline: Pipeline, features: list[str], artifacts_dir: Path) -> None:
    artifacts_dir = Path(artifacts_dir)
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, artifacts_dir / "lasi_logistic_model.pkl")
    joblib.dump(features, artifacts_dir / "lasi_features.pkl")
    print(f"Saved LASI model to {artifacts_dir}")
