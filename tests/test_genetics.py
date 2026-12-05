"""Tests for PRS genetics pipeline and ancestry audit."""

import numpy as np
import pandas as pd
import pytest


def _make_synthetic_prs(n_sas: int = 100, n_eur: int = 100, shift: float = 0.4, seed: int = 42):
    """Create synthetic PRS scores with known SAS-EUR shift."""
    rng = np.random.RandomState(seed)

    sas_scores = rng.normal(0 + shift, 1.0, n_sas)
    eur_scores = rng.normal(0, 1.0, n_eur)

    df = pd.DataFrame({
        "sample_id": [f"SAS_{i}" for i in range(n_sas)] + [f"EUR_{i}" for i in range(n_eur)],
        "score": np.concatenate([sas_scores, eur_scores]),
        "population": ["SAS"] * n_sas + ["EUR"] * n_eur,
    })

    from src.data.genomics import z_normalize_prs, sigmoid_transform
    df["z_score"] = z_normalize_prs(df["score"])
    df["sigmoid"] = sigmoid_transform(df["z_score"])

    return df


class TestGenomicsUtilities:
    def test_z_normalize(self):
        from src.data.genomics import z_normalize_prs
        scores = pd.Series([1, 2, 3, 4, 5])
        z = z_normalize_prs(scores)
        assert abs(z.mean()) < 1e-10
        assert abs(z.std() - 1.0) < 0.1

    def test_sigmoid_transform(self):
        from src.data.genomics import sigmoid_transform
        z = pd.Series([-3, -1, 0, 1, 3])
        sig = sigmoid_transform(z)
        assert all(0 < s < 1 for s in sig)
        assert sig.iloc[2] == pytest.approx(0.5, abs=0.01)
        assert sig.iloc[0] < sig.iloc[4]

    def test_z_normalize_constant(self):
        from src.data.genomics import z_normalize_prs
        scores = pd.Series([5.0, 5.0, 5.0])
        z = z_normalize_prs(scores)
        assert all(z == 0)


class TestAncestryAudit:
    @pytest.fixture
    def scores(self):
        return _make_synthetic_prs()

    def test_audit_report_structure(self, scores):
        from src.genetics.ancestry_audit import ancestry_bias_report
        report = ancestry_bias_report(scores)
        assert "n_sas" in report
        assert "n_eur" in report
        assert "distribution" in report
        assert "tests" in report
        assert "bias_severity" in report
        assert "recommendation" in report

    def test_detects_bias(self, scores):
        from src.genetics.ancestry_audit import ancestry_bias_report
        report = ancestry_bias_report(scores)
        assert report["distribution"]["shift_cohens_d"] > 0.1

    def test_percentile_comparison(self, scores):
        from src.genetics.ancestry_audit import ancestry_bias_report
        report = ancestry_bias_report(scores)
        assert "sas_above_eur_p80" in report["percentile_comparison"]

    def test_summary_generation(self, scores):
        from src.genetics.ancestry_audit import ancestry_bias_report, generate_audit_summary
        report = ancestry_bias_report(scores)
        summary = generate_audit_summary(report)
        assert "PRS Ancestry Bias Audit" in summary
        assert "Cohen's d" in summary


class TestMultiScore:
    def test_compare_multiple_empty(self):
        from src.genetics.multi_score import compare_multiple_prs
        result = compare_multiple_prs({})
        assert len(result) == 0

    def test_rank_transferability_empty(self):
        from src.genetics.multi_score import rank_transferability
        result = rank_transferability(pd.DataFrame())
        assert result["best"] is None

    def test_bias_classification(self):
        from src.genetics.ancestry_audit import _classify_bias
        assert _classify_bias(0.1) == "negligible"
        assert _classify_bias(0.3) == "small"
        assert _classify_bias(0.6) == "medium"
        assert _classify_bias(0.9) == "large"
