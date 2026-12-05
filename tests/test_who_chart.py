"""Tests for WHO 2019 CVD Risk Chart (South Asia / SEA-D)."""

import pytest
from src.data.who_chart import who_cvd_risk, validate_chart, WHO_CHART_SEAD


class TestWHOChartCompleteness:
    def test_all_entries_present(self):
        result = validate_chart()
        assert result["chart_entries"] == 56

    def test_all_monotonic(self):
        result = validate_chart()
        assert result["all_ok"], f"Monotonicity issues: {result['issues']}"

    def test_sbp_monotonic_within_cell(self):
        sbp_order = ["<120", "120-139", "140-159", "160-179", ">=180"]
        for key, row in WHO_CHART_SEAD.items():
            risks = [row[s] for s in sbp_order]
            for i in range(1, len(risks)):
                assert risks[i] >= risks[i - 1], (
                    f"SBP monotonicity violated at {key}: "
                    f"{sbp_order[i-1]}={risks[i-1]} > {sbp_order[i]}={risks[i]}"
                )


class TestWHOChartLookup:
    def test_male_55_smoker_diabetic_high_sbp(self):
        risk = who_cvd_risk(55, "M", 170, True, True)
        assert risk is not None
        assert risk > 0.10

    def test_female_45_nonsmoker_nondiabetic_low_sbp(self):
        risk = who_cvd_risk(45, "F", 115, False, False)
        assert risk is not None
        assert risk < 0.10

    def test_age_below_range_returns_none(self):
        risk = who_cvd_risk(30, "M", 140, False, False)
        assert risk is None

    def test_age_above_75_uses_70_74_group(self):
        risk = who_cvd_risk(80, "M", 140, False, False)
        risk_74 = who_cvd_risk(72, "M", 140, False, False)
        assert risk is not None
        assert risk == risk_74

    def test_risk_increases_with_age(self):
        ages = [42, 47, 52, 57, 62, 67, 72]
        risks = [who_cvd_risk(a, "M", 140, False, False) for a in ages]
        for i in range(1, len(risks)):
            assert risks[i] >= risks[i - 1]

    def test_risk_increases_with_sbp(self):
        sbps = [110, 130, 150, 170, 190]
        risks = [who_cvd_risk(55, "M", s, False, False) for s in sbps]
        for i in range(1, len(risks)):
            assert risks[i] >= risks[i - 1]

    def test_smoking_increases_risk(self):
        no_smoke = who_cvd_risk(55, "M", 140, False, False)
        smoke = who_cvd_risk(55, "M", 140, True, False)
        assert smoke >= no_smoke

    def test_diabetes_increases_risk(self):
        no_dm = who_cvd_risk(55, "M", 140, False, False)
        dm = who_cvd_risk(55, "M", 140, False, True)
        assert dm >= no_dm
