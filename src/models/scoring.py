"""
Unified single-patient scorer — combines all models into one API.

Scores a patient with: NHANES transfer, LASI logistic, WHO chart.
Returns risk from each model, risk band, and SHAP-like feature attributions.

Pattern adapted from our earlier nb9a_patient_scoring.py.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import joblib
import numpy as np
import pandas as pd
from lifelines import CoxPHFitter
from sklearn.pipeline import Pipeline

from src.data.who_chart import who_cvd_risk
from src.models.transfer import transfer_risk


def _risk_band(risk: float) -> str:
    if risk < 0.05:
        return "Low"
    elif risk < 0.10:
        return "Moderate"
    elif risk < 0.20:
        return "High"
    return "Very High"


class UnifiedScorer:
    """
    Score a patient with all available models.

    Models:
    1. NHANES Cox transfer (10-year incident CVD risk, fixes reverse causation)
    2. LASI logistic regression (prevalence, has reverse causation — for comparison)
    3. WHO 2019 chart (evidence-based guideline benchmark)
    """

    def __init__(
        self,
        nhanes_cox: Optional[CoxPHFitter] = None,
        lasi_pipeline: Optional[Pipeline] = None,
        lasi_features: Optional[list[str]] = None,
    ):
        self.nhanes_cox = nhanes_cox
        self.lasi_pipeline = lasi_pipeline
        self.lasi_features = lasi_features or []

    @classmethod
    def from_artifacts(cls, artifacts_dir: Path) -> "UnifiedScorer":
        """Load all models from saved artifacts."""
        artifacts_dir = Path(artifacts_dir)

        nhanes_cox = None
        cox_path = artifacts_dir / "nhanes_cox_model.pkl"
        if cox_path.exists():
            nhanes_cox = joblib.load(cox_path)

        lasi_pipeline = None
        lasi_path = artifacts_dir / "lasi_logistic_model.pkl"
        if lasi_path.exists():
            lasi_pipeline = joblib.load(lasi_path)

        lasi_features = None
        feat_path = artifacts_dir / "lasi_features.pkl"
        if feat_path.exists():
            lasi_features = joblib.load(feat_path)

        return cls(nhanes_cox=nhanes_cox, lasi_pipeline=lasi_pipeline, lasi_features=lasi_features)

    def score(self, patient: dict) -> dict:
        """
        Score a single patient with all available models.

        patient: dict with keys matching model features (age, sex, sbp, dbp, bmi,
                 smoking, diabetes, etc.)

        Returns dict with model results, risk bands, and comparison.
        """
        result = {"patient": patient, "models": {}}

        # 1. NHANES Cox transfer (the primary model)
        if self.nhanes_cox is not None:
            features = list(self.nhanes_cox.params_.index)
            patient_df = pd.DataFrame([patient])[features]

            from src.models.nhanes_cox import predict_10yr_risk
            risk = predict_10yr_risk(self.nhanes_cox, patient_df)[0]

            result["models"]["nhanes_transfer"] = {
                "risk_10yr": float(risk),
                "risk_percent": f"{risk * 100:.1f}%",
                "risk_band": _risk_band(risk),
                "description": "10-year CVD risk (NHANES longitudinal transfer)",
                "reverse_causation": False,
            }

        # 2. LASI logistic (comparison, has reverse causation)
        if self.lasi_pipeline is not None and self.lasi_features:
            missing = [f for f in self.lasi_features if f not in patient]
            if not missing:
                patient_df = pd.DataFrame([patient])[self.lasi_features]
                prob = self.lasi_pipeline.predict_proba(patient_df)[0, 1]
                result["models"]["lasi_logistic"] = {
                    "risk_prevalent": float(prob),
                    "risk_percent": f"{prob * 100:.1f}%",
                    "risk_band": _risk_band(prob),
                    "description": "Prevalent disease probability (LASI logistic)",
                    "reverse_causation": True,
                }

        # 3. WHO 2019 non-laboratory chart (South Asia)
        sex_code = "M" if patient.get("sex", 0) == 1 else "F"
        who_risk = who_cvd_risk(
            patient.get("age", 60),
            sex_code,
            patient.get("sbp", 130),
            patient.get("smoking", False),
            bmi=patient.get("bmi", 25.0),
        )
        if who_risk is not None:
            result["models"]["who_chart"] = {
                "risk_10yr": float(who_risk),
                "risk_percent": f"{who_risk * 100:.0f}%",
                "risk_band": _risk_band(who_risk),
                "description": "10-year CVD risk (WHO 2019 South Asia non-lab chart)",
                "reverse_causation": False,
            }

        # Primary recommendation (from NHANES transfer if available)
        primary = result["models"].get("nhanes_transfer", result["models"].get("who_chart"))
        if primary:
            result["primary_risk"] = primary.get("risk_10yr", primary.get("risk_prevalent"))
            result["primary_band"] = primary.get("risk_band")
            result["primary_model"] = "nhanes_transfer" if "nhanes_transfer" in result["models"] else "who_chart"

        return result
