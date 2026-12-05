"""Tests for the dual what-if simulation engine."""

import pytest
from src.whatif.interventions import INTERVENTIONS


class TestInterventions:
    def test_bp_reduction_hr_under_55(self):
        intv = INTERVENTIONS["bp_reduction"]
        patient = {"age": 50, "sbp": 150}
        hr, _ = intv.compute_hr(patient, {"bp_reduction_mmhg": 10})
        expected = 0.82 ** 2
        assert abs(hr - expected) < 0.01

    def test_bp_reduction_hr_over_55(self):
        intv = INTERVENTIONS["bp_reduction"]
        patient = {"age": 60, "sbp": 150}
        hr, _ = intv.compute_hr(patient, {"bp_reduction_mmhg": 10})
        expected = 0.91 ** 2
        assert abs(hr - expected) < 0.01

    def test_bp_reduction_zero(self):
        intv = INTERVENTIONS["bp_reduction"]
        patient = {"age": 50, "sbp": 140}
        hr, _ = intv.compute_hr(patient, {"bp_reduction_mmhg": 0})
        assert hr == 1.0

    def test_smoking_cessation_hr(self):
        intv = INTERVENTIONS["smoking_cessation"]
        patient = {"smoking": 1}
        hr, _ = intv.compute_hr(patient, {})
        assert hr == pytest.approx(0.61, abs=0.01)

    def test_exercise_sbp_reduction_hypertensive(self):
        intv = INTERVENTIONS["exercise"]
        patient = {"sbp": 150}
        modified, _ = intv.apply_to_features(dict(patient), {})
        assert modified["sbp"] < patient["sbp"]
        assert modified["sbp"] == pytest.approx(144, abs=1)

    def test_exercise_sbp_reduction_normotensive(self):
        intv = INTERVENTIONS["exercise"]
        patient = {"sbp": 115}
        modified, _ = intv.apply_to_features(dict(patient), {})
        assert modified["sbp"] < patient["sbp"]
        assert modified["sbp"] == pytest.approx(113, abs=1)

    def test_weight_loss_sbp_reduction(self):
        intv = INTERVENTIONS["weight_loss"]
        patient = {"sbp": 150, "dbp": 95, "bmi": 32}
        modified, _ = intv.apply_to_features(dict(patient), {"weight_loss_kg": 10})
        assert modified["sbp"] < patient["sbp"]
        assert modified["sbp"] == pytest.approx(139.5, abs=1)

    def test_statin_hr(self):
        intv = INTERVENTIONS["statin"]
        patient = {}
        hr, _ = intv.compute_hr(patient, {"ldl_reduction_mmol": 1.0})
        assert hr == pytest.approx(0.78, abs=0.01)

    def test_statin_zero_reduction(self):
        intv = INTERVENTIONS["statin"]
        patient = {}
        hr, _ = intv.compute_hr(patient, {"ldl_reduction_mmol": 0})
        assert hr == 1.0

    def test_smoking_cessation_nonsmoker(self):
        intv = INTERVENTIONS["smoking_cessation"]
        patient = {"smoking": 0}
        hr, _ = intv.compute_hr(patient, {})
        assert hr == 1.0

    def test_all_interventions_have_references(self):
        for name, intv in INTERVENTIONS.items():
            assert intv.reference, f"Intervention {name} missing reference"

    def test_all_hrs_less_than_one(self):
        for name, intv in INTERVENTIONS.items():
            assert intv.hr <= 1.0, f"Intervention {name} HR > 1 (should be protective)"


class TestWHOEngine:
    def test_baseline_risk_lookup(self):
        from src.whatif.engine import WHOHazardRatioEngine
        engine = WHOHazardRatioEngine()
        patient = {"age": 55, "sex": 1, "sbp": 150, "smoking": 1, "diabetes": 0}
        result = engine.simulate(patient, [])
        assert result.baseline_risk > 0
        assert abs(result.projected_risk - result.baseline_risk) < 1e-10

    def test_bp_reduction_lowers_risk(self):
        from src.whatif.engine import WHOHazardRatioEngine
        engine = WHOHazardRatioEngine()
        patient = {"age": 55, "sex": 1, "sbp": 160, "smoking": 0, "diabetes": 0}
        result = engine.simulate(patient, ["bp_reduction"], {"bp_reduction_mmhg": 20})
        assert result.projected_risk < result.baseline_risk

    def test_smoking_cessation_lowers_risk(self):
        from src.whatif.engine import WHOHazardRatioEngine
        engine = WHOHazardRatioEngine()
        patient = {"age": 55, "sex": 1, "sbp": 140, "smoking": 1, "diabetes": 0}
        result = engine.simulate(patient, ["smoking_cessation"])
        assert result.projected_risk < result.baseline_risk

    def test_combined_interventions(self):
        from src.whatif.engine import WHOHazardRatioEngine
        engine = WHOHazardRatioEngine()
        patient = {"age": 55, "sex": 1, "sbp": 160, "smoking": 1, "diabetes": 0}
        result = engine.simulate(
            patient,
            ["bp_reduction", "smoking_cessation"],
            {"bp_reduction_mmhg": 20},
        )
        assert result.projected_risk < result.baseline_risk
        assert result.risk_reduction_pct > 0

    def test_risk_reduction_has_ci(self):
        from src.whatif.engine import WHOHazardRatioEngine
        engine = WHOHazardRatioEngine()
        patient = {"age": 55, "sex": 1, "sbp": 160, "smoking": 1, "diabetes": 0}
        result = engine.simulate(patient, ["bp_reduction"], {"bp_reduction_mmhg": 10})
        assert result.ci_low is not None
        assert result.ci_high is not None
        assert result.ci_low <= result.ci_high


class TestNHANESCoxEngine:
    def test_cox_engine_bp_and_smoking_reduce_risk(self):
        from tests.test_nhanes import _make_synthetic_cohort
        from src.models.nhanes_cox import train_nhanes_cox
        from src.whatif.engine import NHANESCoxEngine

        cohort = _make_synthetic_cohort(n=500, seed=42)
        cph = train_nhanes_cox(cohort)
        engine = NHANESCoxEngine(cph)

        patient = {
            "age": 60, "sex": 1, "sbp": 170, "dbp": 95,
            "bmi": 28, "smoking": 1, "diabetes": 0, "cholesterol": 210,
        }
        res = engine.simulate(
            patient,
            ["reduce_bp", "quit_smoking"],
            {"bp_reduction_mmhg": 20},
        )
        assert res.projected_risk < res.baseline_risk
        assert res.risk_reduction_pct > 0
        assert len(res.interventions_applied) == 2
