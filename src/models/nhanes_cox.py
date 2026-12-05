"""
NHANES III Cox Proportional Hazards Model for incident CVD mortality.

This is THE key model that fixes reverse causation. By training on longitudinal data
where risk factors (BP, smoking, diabetes) are measured BEFORE death, the model learns
the correct direction: higher BP → higher CVD risk.

The trained coefficients are then transferred to LASI participants (see transfer.py).
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import joblib
import numpy as np
import pandas as pd
from lifelines import CoxPHFitter
from lifelines.statistics import proportional_hazard_test


FEATURE_COLS = ["age", "sex", "sbp", "dbp", "bmi", "smoking", "diabetes"]
OPTIONAL_COLS = ["total_cholesterol", "hdl"]
DURATION_COL = "followup_years"
EVENT_COL = "cvd_death"


def train_nhanes_cox(
    cohort: pd.DataFrame,
    features: Optional[list[str]] = None,
    penalizer: float = 0.01,
    l1_ratio: float = 0.0,
) -> CoxPHFitter:
    """
    Train Cox PH model on NHANES III cohort for CVD mortality.

    Parameters
    ----------
    cohort : NHANES III cohort from build_nhanes_cohort()
    features : feature columns (default: FEATURE_COLS + available OPTIONAL_COLS)
    penalizer : L2 regularisation strength
    l1_ratio : elastic net mixing (0=L2 only)

    Returns
    -------
    Fitted CoxPHFitter with 10-year survival prediction capability.
    """
    if features is None:
        features = list(FEATURE_COLS)
        for col in OPTIONAL_COLS:
            if col in cohort.columns and cohort[col].notna().mean() > 0.5:
                features.append(col)

    df = cohort[features + [DURATION_COL, EVENT_COL]].dropna().copy()

    print(f"Training Cox PH on {len(df):,} participants, {df[EVENT_COL].sum():,} CVD deaths")
    print(f"Features: {features}")
    print(f"Median follow-up: {df[DURATION_COL].median():.1f} years")

    cph = CoxPHFitter(penalizer=penalizer, l1_ratio=l1_ratio)
    cph.fit(df, duration_col=DURATION_COL, event_col=EVENT_COL)

    return cph


def evaluate_cox(cph: CoxPHFitter, cohort: pd.DataFrame) -> dict:
    """
    Evaluate the Cox model: concordance, coefficients, PH test, and
    verify that SBP has the correct (positive) hazard ratio.
    """
    features = [c for c in cph.params_.index]
    df = cohort[features + [DURATION_COL, EVENT_COL]].dropna()

    results = {}

    # Concordance index
    results["concordance"] = cph.concordance_index_
    results["n_participants"] = len(df)
    results["n_events"] = int(df[EVENT_COL].sum())

    # Coefficients and hazard ratios
    summary = cph.summary
    results["coefficients"] = {}
    for feat in features:
        coef = summary.loc[feat, "coef"]
        hr = summary.loc[feat, "exp(coef)"]
        p = summary.loc[feat, "p"]
        ci_low = summary.loc[feat, "exp(coef) lower 95%"]
        ci_high = summary.loc[feat, "exp(coef) upper 95%"]
        results["coefficients"][feat] = {
            "coef": float(coef),
            "HR": float(hr),
            "HR_CI": (float(ci_low), float(ci_high)),
            "p_value": float(p),
        }

    # THE CRITICAL CHECK: SBP coefficient must be positive (HR > 1)
    sbp_coef = results["coefficients"].get("sbp", {}).get("coef", 0)
    sbp_hr = results["coefficients"].get("sbp", {}).get("HR", 1)
    results["sbp_direction_correct"] = sbp_coef > 0
    results["sbp_hr"] = sbp_hr

    if sbp_coef > 0:
        print(f"\n  SBP coefficient = {sbp_coef:.4f} (HR = {sbp_hr:.3f})")
        print(f"  CORRECT: Higher SBP -> Higher CVD risk (HR > 1)")
    else:
        print(f"\n  WARNING: SBP coefficient = {sbp_coef:.4f} (HR = {sbp_hr:.3f})")
        print(f"  INCORRECT direction — investigate!")

    # Proportional hazards assumption test
    try:
        ph_test = proportional_hazard_test(cph, df, time_transform="rank")
        results["ph_test_summary"] = ph_test.summary.to_dict()
        results["ph_assumption_holds"] = all(ph_test.summary["p"] > 0.05)
    except Exception as e:
        results["ph_test_error"] = str(e)

    return results


def predict_10yr_risk(
    cph: CoxPHFitter,
    patient_df: pd.DataFrame,
    horizon: float = 10.0,
) -> np.ndarray:
    """
    Compute 10-year CVD risk for patients using the Cox model.

    risk_10yr = 1 - S(10 | x)

    where S(10|x) = S_0(10)^exp(beta . x)
    """
    features = [c for c in cph.params_.index]
    X = patient_df[features].copy()

    survival = cph.predict_survival_function(X, times=[horizon])
    risk = 1.0 - survival.values.flatten()

    return np.clip(risk, 0.0, 1.0)


def predict_single_patient(
    cph: CoxPHFitter,
    patient: dict,
    horizon: float = 10.0,
) -> dict:
    """Predict 10-year risk for a single patient (dict of features)."""
    features = [c for c in cph.params_.index]
    patient_df = pd.DataFrame([patient])[features]
    risk = predict_10yr_risk(cph, patient_df, horizon)[0]

    band = "Low" if risk < 0.05 else "Moderate" if risk < 0.10 else "High" if risk < 0.20 else "Very High"

    return {
        "risk_10yr": float(risk),
        "risk_percent": f"{risk * 100:.1f}%",
        "risk_band": band,
        "model": "NHANES_Cox_Transfer",
        "horizon_years": horizon,
    }


def save_model(cph: CoxPHFitter, path: Path) -> None:
    """Save fitted Cox model."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(cph, path)
    print(f"Saved Cox model to {path}")


def load_model(path: Path) -> CoxPHFitter:
    """Load fitted Cox model."""
    return joblib.load(path)


def run_nhanes_model_pipeline(
    cohort: pd.DataFrame,
    artifacts_dir: Path,
    features: Optional[list[str]] = None,
) -> dict:
    """
    Full pipeline: train Cox model, evaluate, save.

    Returns evaluation results dict.
    """
    artifacts_dir = Path(artifacts_dir)

    # Train
    print("=" * 60)
    print("Training NHANES III Cox Proportional Hazards Model")
    print("=" * 60)
    cph = train_nhanes_cox(cohort, features=features)

    # Print summary
    print("\n--- Model Summary ---")
    cph.print_summary(columns=["coef", "exp(coef)", "exp(coef) lower 95%", "exp(coef) upper 95%", "p"])

    # Evaluate
    print("\n--- Evaluation ---")
    eval_results = evaluate_cox(cph, cohort)

    print(f"\nConcordance Index: {eval_results['concordance']:.4f}")
    print(f"SBP Direction Correct: {eval_results['sbp_direction_correct']}")
    print(f"PH Assumption Holds: {eval_results.get('ph_assumption_holds', 'N/A')}")

    # Save
    model_path = artifacts_dir / "nhanes_cox_model.pkl"
    save_model(cph, model_path)

    return {
        "model": cph,
        "evaluation": eval_results,
        "model_path": str(model_path),
    }


if __name__ == "__main__":
    import sys
    from src.data.nhanes import run_nhanes_pipeline

    data_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data")
    artifacts_dir = Path("artifacts")

    cohort = run_nhanes_pipeline(data_dir)
    results = run_nhanes_model_pipeline(cohort, artifacts_dir)

    print(f"\nDone. Concordance = {results['evaluation']['concordance']:.4f}")
    print(f"SBP HR = {results['evaluation']['sbp_hr']:.3f}")
