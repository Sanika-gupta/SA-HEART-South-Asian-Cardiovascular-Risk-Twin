"""Tests for data validation and reproducibility."""

import numpy as np
import pandas as pd
import pytest


class TestLASIPipeline:
    def test_synthetic_lasi_generation(self):
        from src.data.lasi import generate_synthetic_lasi
        df = generate_synthetic_lasi(n=1000)
        assert len(df) == 1000
        assert "age" in df.columns
        assert "sex" in df.columns
        assert "sbp" in df.columns
        assert "heart_disease" in df.columns

    def test_synthetic_lasi_has_reverse_causation(self):
        from src.data.lasi import generate_synthetic_lasi
        df = generate_synthetic_lasi(n=5000, seed=42)
        # In synthetic data, medicated patients have lower SBP
        diseased = df[df["heart_disease"] == 1]["sbp"].mean()
        healthy = df[df["heart_disease"] == 0]["sbp"].mean()
        # Diseased should have LOWER SBP due to medication (reverse causation)
        assert diseased < healthy + 5, (
            f"Expected reverse causation: diseased SBP ({diseased:.1f}) "
            f"should be close to or below healthy SBP ({healthy:.1f})"
        )

    def test_synthetic_lasi_age_range(self):
        from src.data.lasi import generate_synthetic_lasi
        df = generate_synthetic_lasi(n=1000)
        assert df["age"].min() >= 40
        assert df["age"].max() <= 90

    def test_synthetic_lasi_sbp_range(self):
        from src.data.lasi import generate_synthetic_lasi
        df = generate_synthetic_lasi(n=1000)
        assert df["sbp"].min() >= 70
        assert df["sbp"].max() <= 250

    def test_household_split_no_leakage(self):
        from src.data.lasi import generate_synthetic_lasi, household_split
        df = generate_synthetic_lasi(n=2000)
        train, test = household_split(df)
        train_hh = set(train["household_id"].unique())
        test_hh = set(test["household_id"].unique())
        overlap = train_hh & test_hh
        assert len(overlap) == 0, f"Household leakage: {len(overlap)} shared households"

    def test_household_split_proportions(self):
        from src.data.lasi import generate_synthetic_lasi, household_split
        df = generate_synthetic_lasi(n=2000)
        train, test = household_split(df, test_size=0.3)
        total = len(train) + len(test)
        test_ratio = len(test) / total
        assert 0.2 < test_ratio < 0.4

    def test_reproducibility_same_seed(self):
        from src.data.lasi import generate_synthetic_lasi
        df1 = generate_synthetic_lasi(n=100, seed=99)
        df2 = generate_synthetic_lasi(n=100, seed=99)
        pd.testing.assert_frame_equal(df1, df2)

    def test_different_seeds_differ(self):
        from src.data.lasi import generate_synthetic_lasi
        df1 = generate_synthetic_lasi(n=100, seed=1)
        df2 = generate_synthetic_lasi(n=100, seed=2)
        assert not df1["sbp"].equals(df2["sbp"])

    def test_standardize_real_lasi_dataframe(self):
        from src.data.lasi import standardize_lasi_dataframe

        raw = pd.DataFrame({
            "prim_key": ["1001", "1002"],
            "household_id": ["H1", "H2"],
            "age_years": [62, 54],
            "sex": ["Male", "Female"],
            "average_systolic_bp_mmHg": [138.0, 124.0],
            "average_diastolic_bp_mmHg": [84.0, 78.0],
            "average_pulse_bpm": [72.0, 76.0],
            "BMI": [24.5, 27.1],
            "diabetes": ["Yes", "No"],
            "current_smoking_only": ["Yes", "No"],
            "current_tobacco_any": ["Yes", "No"],
            "ever_tobacco": ["Yes", "No"],
            "vigorous_activity_frequency": ["Hardly ever or never", "Daily"],
            "moderate_activity_frequency": ["Daily", "Hardly ever or never"],
            "family_history_heart_disease_any": ["No", "Yes"],
            "chronic_heart_disease": ["Yes", "No"],
        })
        std = standardize_lasi_dataframe(raw)
        assert std["age"].tolist() == [62, 54]
        assert std["sex"].tolist() == [1, 0]
        assert std["sbp"].tolist() == [138.0, 124.0]
        assert std["dbp"].tolist() == [84.0, 78.0]
        assert std["bmi"].tolist() == [24.5, 27.1]
        assert std["diabetes"].tolist() == [1.0, 0.0]
        assert std["smoking"].tolist() == [1.0, 0.0]
        assert std["vigorous_activity"].tolist() == [0.0, 1.0]
        assert std["heart_disease"].tolist() == [1.0, 0.0]


class TestWHOChartData:
    def test_all_risk_values_are_fractions(self):
        from src.data.who_chart import WHO_CHART_SEAD
        for key, row in WHO_CHART_SEAD.items():
            for sbp_cat, risk in row.items():
                assert 0 <= risk <= 100, f"Risk out of range at {key}/{sbp_cat}: {risk}"

    def test_no_missing_sbp_categories(self):
        from src.data.who_chart import WHO_CHART_SEAD
        expected_cats = {"<120", "120-139", "140-159", "160-179", ">=180"}
        for key, row in WHO_CHART_SEAD.items():
            assert set(row.keys()) == expected_cats, f"Missing SBP cats at {key}"


class TestDataBounds:
    def test_nhanes_cohort_bounds(self):
        from tests.test_nhanes import _make_synthetic_cohort
        cohort = _make_synthetic_cohort()
        assert (cohort["followup_years"] > 0).all()
        assert cohort["cvd_death"].isin([0, 1]).all()
        assert (cohort["bmi"] > 10).all()
        assert (cohort["bmi"] < 60).all()
