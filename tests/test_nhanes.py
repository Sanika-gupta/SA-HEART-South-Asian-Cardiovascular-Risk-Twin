"""Tests for NHANES III data pipeline and Cox model."""

import numpy as np
import pandas as pd
import pytest


def _make_synthetic_cohort(n: int = 500, seed: int = 42) -> pd.DataFrame:
    """Create a synthetic NHANES-like cohort for testing."""
    rng = np.random.RandomState(seed)
    age = rng.uniform(40, 85, n)
    sex = rng.binomial(1, 0.5, n)
    sbp = rng.normal(130, 20, n).clip(80, 220)
    dbp = rng.normal(80, 12, n).clip(40, 130)
    bmi = rng.normal(27, 5, n).clip(15, 50)
    smoking = rng.binomial(1, 0.25, n)
    diabetes = rng.binomial(1, 0.15, n)
    cholesterol = rng.normal(200, 40, n).clip(100, 400)

    # Event probability increases with age, sbp, smoking, diabetes
    linear = 0.03 * (age - 50) + 0.01 * (sbp - 120) + 0.5 * smoking + 0.4 * diabetes
    prob = 1 / (1 + np.exp(-0.1 * linear))
    cvd_death = rng.binomial(1, prob)

    followup = rng.uniform(1, 25, n)
    # Shorter follow-up for deaths
    followup[cvd_death == 1] *= 0.5

    return pd.DataFrame({
        "age": age, "sex": sex, "sbp": sbp, "dbp": dbp,
        "bmi": bmi, "smoking": smoking, "diabetes": diabetes,
        "cholesterol": cholesterol, "cvd_death": cvd_death,
        "followup_years": followup,
    })


class TestNHANESCoxModel:
    @pytest.fixture
    def cohort(self):
        return _make_synthetic_cohort()

    def test_cox_converges(self, cohort):
        from src.models.nhanes_cox import train_nhanes_cox
        cph = train_nhanes_cox(cohort)
        assert cph is not None
        assert hasattr(cph, "params_")

    def test_sbp_coefficient_positive(self, cohort):
        from src.models.nhanes_cox import train_nhanes_cox, evaluate_cox
        cph = train_nhanes_cox(cohort)
        evaluation = evaluate_cox(cph, cohort)
        assert evaluation["sbp_direction_correct"], (
            f"SBP coefficient should be positive (HR > 1), got HR={evaluation['sbp_hr']:.4f}"
        )

    def test_concordance_above_chance(self, cohort):
        from src.models.nhanes_cox import train_nhanes_cox, evaluate_cox
        cph = train_nhanes_cox(cohort)
        evaluation = evaluate_cox(cph, cohort)
        assert evaluation["concordance"] > 0.5

    def test_predict_10yr_risk_bounded(self, cohort):
        from src.models.nhanes_cox import train_nhanes_cox, predict_10yr_risk
        cph = train_nhanes_cox(cohort)
        risks = predict_10yr_risk(cph, cohort)
        assert all(0 <= r <= 1 for r in risks)

    def test_predict_single_patient(self, cohort):
        from src.models.nhanes_cox import train_nhanes_cox, predict_single_patient
        cph = train_nhanes_cox(cohort)
        patient = {"age": 55, "sex": 1, "sbp": 140, "dbp": 85, "bmi": 25,
                   "smoking": 0, "diabetes": 0, "cholesterol": 200}
        result = predict_single_patient(cph, patient)
        assert 0 <= result["risk_10yr"] <= 1
        assert result["risk_band"] in ["Low", "Moderate", "High", "Very High"]

    def test_higher_sbp_higher_risk(self, cohort):
        from src.models.nhanes_cox import train_nhanes_cox, predict_single_patient
        cph = train_nhanes_cox(cohort)
        base = {"age": 55, "sex": 1, "sbp": 120, "dbp": 80, "bmi": 25,
                "smoking": 0, "diabetes": 0, "cholesterol": 200}
        high = dict(base, sbp=180)
        r_base = predict_single_patient(cph, base)["risk_10yr"]
        r_high = predict_single_patient(cph, high)["risk_10yr"]
        assert r_high > r_base

    def test_smoker_higher_risk(self, cohort):
        from src.models.nhanes_cox import train_nhanes_cox, predict_single_patient
        cph = train_nhanes_cox(cohort)
        base = {"age": 55, "sex": 1, "sbp": 140, "dbp": 85, "bmi": 25,
                "smoking": 0, "diabetes": 0, "cholesterol": 200}
        smoker = dict(base, smoking=1)
        r_base = predict_single_patient(cph, base)["risk_10yr"]
        r_smoker = predict_single_patient(cph, smoker)["risk_10yr"]
        assert r_smoker > r_base

    def test_diabetes_higher_risk(self, cohort):
        from src.models.nhanes_cox import train_nhanes_cox, predict_single_patient
        cph = train_nhanes_cox(cohort)
        base = {"age": 55, "sex": 1, "sbp": 140, "dbp": 85, "bmi": 25,
                "smoking": 0, "diabetes": 0, "cholesterol": 200}
        diabetic = dict(base, diabetes=1)
        r_base = predict_single_patient(cph, base)["risk_10yr"]
        r_diab = predict_single_patient(cph, diabetic)["risk_10yr"]
        assert r_diab > r_base


class TestNHANESDataPipeline:
    def test_cohort_columns(self):
        cohort = _make_synthetic_cohort()
        required = ["age", "sex", "sbp", "dbp", "bmi", "smoking",
                     "diabetes", "cvd_death", "followup_years"]
        for col in required:
            assert col in cohort.columns

    def test_cohort_no_nans_in_key_columns(self):
        cohort = _make_synthetic_cohort()
        for col in ["age", "sex", "sbp", "cvd_death", "followup_years"]:
            assert cohort[col].notna().all()

    def test_sbp_in_range(self):
        cohort = _make_synthetic_cohort()
        assert (cohort["sbp"] >= 50).all()
        assert (cohort["sbp"] <= 300).all()

    def test_age_above_40(self):
        cohort = _make_synthetic_cohort()
        assert (cohort["age"] >= 40).all()
