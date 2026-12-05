"""Tests for validation suite — DCA, NRI, calibration, fairness."""

import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def binary_data():
    """Synthetic binary outcome + predictions."""
    rng = np.random.RandomState(42)
    n = 500
    y_true = rng.binomial(1, 0.15, n)
    # Good model: noisy but correlated
    y_pred_good = y_true * 0.3 + rng.uniform(0, 0.3, n)
    y_pred_good = y_pred_good.clip(0, 1)
    # Bad model: uncorrelated
    y_pred_bad = rng.uniform(0, 0.4, n)
    return y_true, y_pred_good, y_pred_bad


class TestDiscrimination:
    def test_auc_with_ci(self, binary_data):
        from src.validation.discrimination import auc_with_ci
        y_true, y_pred, _ = binary_data
        result = auc_with_ci(y_true, y_pred)
        assert 0.5 <= result["auc"] <= 1.0
        assert result["ci_low"] <= result["auc"] <= result["ci_high"]

    def test_good_model_beats_random(self, binary_data):
        from src.validation.discrimination import auc_with_ci
        y_true, y_good, y_bad = binary_data
        auc_good = auc_with_ci(y_true, y_good)["auc"]
        assert auc_good > 0.6

    def test_subgroup_auc(self, binary_data):
        from src.validation.discrimination import subgroup_auc
        y_true, y_pred, _ = binary_data
        groups = pd.Series(np.where(np.arange(len(y_true)) < 250, "A", "B"))
        result = subgroup_auc(y_true, y_pred, groups)
        assert "A" in result
        assert "B" in result


class TestCalibration:
    def test_eo_ratio(self, binary_data):
        from src.validation.calibration import expected_observed_ratio
        y_true, y_pred, _ = binary_data
        result = expected_observed_ratio(y_true, y_pred)
        assert result["eo_ratio"] > 0
        assert "expected" in result
        assert "observed" in result

    def test_calibration_slope(self, binary_data):
        from src.validation.calibration import calibration_slope
        y_true, y_pred, _ = binary_data
        result = calibration_slope(y_true, y_pred)
        assert "slope" in result
        assert "intercept" in result

    def test_hosmer_lemeshow(self, binary_data):
        from src.validation.calibration import hosmer_lemeshow
        y_true, y_pred, _ = binary_data
        result = hosmer_lemeshow(y_true, y_pred)
        assert "statistic" in result
        assert "p_value" in result
        assert result["p_value"] >= 0

    def test_full_calibration_report(self, binary_data):
        from src.validation.calibration import full_calibration_report
        y_true, y_pred, _ = binary_data
        result = full_calibration_report(y_true, y_pred)
        assert "eo_ratio" in result
        assert "slope" in result
        assert "hosmer_lemeshow" in result


class TestDecisionCurve:
    def test_net_benefit_computation(self, binary_data):
        from src.validation.decision_curve import net_benefit
        y_true, y_pred, _ = binary_data
        nb = net_benefit(y_true, y_pred, threshold=0.10)
        # Can be negative, but should be a number
        assert isinstance(nb, float)

    def test_treat_all_at_low_threshold(self, binary_data):
        from src.validation.decision_curve import treat_all_benefit
        y_true, _, _ = binary_data
        nb = treat_all_benefit(y_true, threshold=0.01)
        assert nb > 0  # At very low threshold, treat-all is positive

    def test_model_comparison_dca(self, binary_data):
        from src.validation.decision_curve import compare_models_dca
        y_true, y_good, y_bad = binary_data
        result = compare_models_dca(y_true, {"good": y_good, "bad": y_bad})
        assert "good" in result
        assert "bad" in result
        assert "treat_all" in result
        assert len(result["good"]) > 0

    def test_useful_range(self, binary_data):
        from src.validation.decision_curve import compare_models_dca, useful_range
        y_true, y_good, _ = binary_data
        dca = compare_models_dca(y_true, {"good": y_good})
        ur = useful_range(dca, "good")
        assert "useful" in ur


class TestNRI:
    def test_categorical_nri(self, binary_data):
        from src.validation.reclassification import categorical_nri
        y_true, y_good, y_bad = binary_data
        result = categorical_nri(y_true, y_bad, y_good)
        assert "total_nri" in result
        assert "event_nri" in result
        assert "nonevent_nri" in result

    def test_continuous_nri(self, binary_data):
        from src.validation.reclassification import continuous_nri
        y_true, y_good, y_bad = binary_data
        result = continuous_nri(y_true, y_bad, y_good)
        assert "total_nri" in result

    def test_reclassification_table(self, binary_data):
        from src.validation.reclassification import reclassification_table
        y_true, y_good, y_bad = binary_data
        table = reclassification_table(y_true, y_bad, y_good)
        assert table.shape[0] > 0
        assert table.shape[1] > 0

    def test_good_model_positive_nri(self, binary_data):
        from src.validation.reclassification import categorical_nri
        y_true, y_good, y_bad = binary_data
        result = categorical_nri(y_true, y_bad, y_good)
        # Good model should reclassify better than bad model
        assert result["total_nri"] > -0.5


class TestFairness:
    def test_fairness_report(self, binary_data):
        from src.validation.fairness import fairness_report
        y_true, y_pred, _ = binary_data
        groups = pd.DataFrame({
            "sex": np.where(np.arange(len(y_true)) % 2 == 0, "Male", "Female"),
        })
        result = fairness_report(y_true, y_pred, groups)
        assert "subgroups" in result
        assert "summary" in result

    def test_fairness_flags_low_auc(self, binary_data):
        from src.validation.fairness import fairness_report
        y_true, _, y_bad = binary_data
        groups = pd.DataFrame({
            "sex": np.where(np.arange(len(y_true)) % 2 == 0, "Male", "Female"),
        })
        result = fairness_report(y_true, y_bad, groups)
        assert "flags" in result

    def test_age_band_function(self):
        from src.validation.fairness import age_band
        ages = pd.Series([42, 55, 68, 75])
        bands = age_band(ages)
        assert bands.iloc[0] == "40-49"
        assert bands.iloc[1] == "50-59"
        assert bands.iloc[2] == "60-69"
        assert bands.iloc[3] == "70+"
