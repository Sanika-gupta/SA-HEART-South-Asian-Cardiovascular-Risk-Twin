"""
WHO 2019 CVD Risk Chart — South Asia region, non-laboratory-based.

Implements the official 700-cell non-laboratory-based lookup table from the
WHO cardiovascular disease risk charts (2019 update, Lancet Global Health 2019;
7: e1332-45) for South Asia (Bangladesh, Bhutan, India, Nepal, Pakistan).

Axes (700 cells total):
- 7 age groups: '40-44', '45-49', '50-54', '55-59', '60-64', '65-69', '70-74'
- 2 sexes: 'M', 'F'
- 2 smoking statuses: False (non-smoker), True (smoker)
- 5 BMI categories (kg/m^2): '<20', '20-24', '25-29', '30-35', '>=35'
- 5 SBP categories (mmHg): '<120', '120-139', '140-159', '160-179', '>=180'

140 (age_group, sex, smoking, bmi_cat) strata x 5 SBP categories = 700 cells.

Official WHO PDF references:
- https://www.who.int/docs/default-source/cardiovascular-diseases/south-asia.pdf
- https://www.who.int/docs/default-source/ncds/cvd-risk-non-laboratory-based-charts.pdf
"""

from __future__ import annotations

from typing import Optional

import pandas as pd

AGE_GROUPS = ["40-44", "45-49", "50-54", "55-59", "60-64", "65-69", "70-74"]
BMI_CATEGORIES = ["<20", "20-24", "25-29", "30-35", ">=35"]
SBP_CATEGORIES = ["<120", "120-139", "140-159", "160-179", ">=180"]

# Raw rows ordered from SBP >=180 down to <120, matching the official chart layout.
# Each entry maps (age_group, sex, smoking) -> dict[sbp_cat, list[5 risk% across BMI_CATEGORIES]]
_RAW_SOUTH_ASIA_NONLAB: dict[tuple[str, str, bool], dict[str, list[int]]] = {
    # --- Age 70-74 ---
    ("70-74", "M", False): {
        ">=180":  [24, 26, 28, 30, 32],
        "160-179": [20, 22, 23, 25, 27],
        "140-159": [17, 18, 19, 21, 22],
        "120-139": [14, 15, 16, 17, 18],
        "<120":    [11, 12, 13, 14, 15],
    },
    ("70-74", "M", True): {
        ">=180":  [31, 33, 35, 37, 40],
        "160-179": [26, 28, 30, 32, 34],
        "140-159": [22, 23, 25, 27, 28],
        "120-139": [18, 19, 21, 22, 24],
        "<120":    [15, 16, 17, 18, 20],
    },
    ("70-74", "F", False): {
        ">=180":  [21, 21, 22, 23, 24],
        "160-179": [17, 18, 19, 19, 20],
        "140-159": [15, 15, 16, 16, 17],
        "120-139": [12, 13, 13, 14, 14],
        "<120":    [10, 11, 11, 12, 12],
    },
    ("70-74", "F", True): {
        ">=180":  [29, 30, 31, 32, 33],
        "160-179": [25, 26, 26, 27, 28],
        "140-159": [21, 22, 22, 23, 24],
        "120-139": [18, 18, 19, 20, 20],
        "<120":    [15, 15, 16, 17, 17],
    },
    # --- Age 65-69 ---
    ("65-69", "M", False): {
        ">=180":  [19, 20, 22, 24, 26],
        "160-179": [15, 17, 18, 20, 22],
        "140-159": [12, 14, 15, 16, 18],
        "120-139": [10, 11, 12, 13, 14],
        "<120":    [8, 9, 10, 11, 12],
    },
    ("65-69", "M", True): {
        ">=180":  [26, 28, 30, 33, 36],
        "160-179": [21, 23, 25, 27, 30],
        "140-159": [17, 19, 21, 22, 25],
        "120-139": [14, 15, 17, 18, 20],
        "<120":    [11, 12, 14, 15, 16],
    },
    ("65-69", "F", False): {
        ">=180":  [16, 17, 18, 18, 19],
        "160-179": [13, 14, 14, 15, 16],
        "140-159": [11, 11, 12, 12, 13],
        "120-139": [9, 9, 10, 10, 11],
        "<120":    [7, 8, 8, 8, 9],
    },
    ("65-69", "F", True): {
        ">=180":  [25, 26, 27, 28, 29],
        "160-179": [21, 21, 22, 23, 24],
        "140-159": [17, 18, 19, 19, 20],
        "120-139": [14, 15, 15, 16, 17],
        "<120":    [12, 12, 13, 13, 14],
    },
    # --- Age 60-64 ---
    ("60-64", "M", False): {
        ">=180":  [15, 16, 18, 20, 22],
        "160-179": [12, 13, 14, 16, 18],
        "140-159": [9, 10, 11, 13, 14],
        "120-139": [7, 8, 9, 10, 11],
        "<120":    [6, 6, 7, 8, 9],
    },
    ("60-64", "M", True): {
        ">=180":  [21, 24, 26, 29, 32],
        "160-179": [17, 19, 21, 24, 26],
        "140-159": [14, 15, 17, 19, 21],
        "120-139": [11, 12, 14, 15, 17],
        "<120":    [9, 10, 11, 12, 13],
    },
    ("60-64", "F", False): {
        ">=180":  [13, 13, 14, 14, 15],
        "160-179": [10, 11, 11, 12, 12],
        "140-159": [8, 9, 9, 9, 10],
        "120-139": [7, 7, 7, 8, 8],
        "<120":    [5, 5, 6, 6, 6],
    },
    ("60-64", "F", True): {
        ">=180":  [21, 22, 23, 24, 26],
        "160-179": [17, 18, 19, 20, 21],
        "140-159": [14, 15, 15, 16, 17],
        "120-139": [11, 12, 12, 13, 14],
        "<120":    [9, 9, 10, 11, 11],
    },
    # --- Age 55-59 ---
    ("55-59", "M", False): {
        ">=180":  [11, 13, 14, 16, 18],
        "160-179": [9, 10, 11, 13, 14],
        "140-159": [7, 8, 9, 10, 11],
        "120-139": [5, 6, 7, 8, 9],
        "<120":    [4, 5, 5, 6, 7],
    },
    ("55-59", "M", True): {
        ">=180":  [18, 20, 23, 26, 29],
        "160-179": [14, 16, 18, 20, 23],
        "140-159": [11, 12, 14, 16, 18],
        "120-139": [9, 10, 11, 12, 14],
        "<120":    [7, 7, 8, 10, 11],
    },
    ("55-59", "F", False): {
        ">=180":  [10, 10, 11, 11, 12],
        "160-179": [8, 8, 9, 9, 10],
        "140-159": [6, 6, 7, 7, 7],
        "120-139": [5, 5, 5, 6, 6],
        "<120":    [4, 4, 4, 4, 5],
    },
    ("55-59", "F", True): {
        ">=180":  [18, 19, 20, 21, 22],
        "160-179": [14, 15, 16, 17, 18],
        "140-159": [11, 12, 13, 13, 14],
        "120-139": [9, 9, 10, 11, 11],
        "<120":    [7, 7, 8, 8, 9],
    },
    # --- Age 50-54 ---
    ("50-54", "M", False): {
        ">=180":  [9, 10, 11, 13, 15],
        "160-179": [7, 8, 9, 10, 11],
        "140-159": [5, 6, 7, 8, 9],
        "120-139": [4, 4, 5, 6, 7],
        "<120":    [3, 3, 4, 4, 5],
    },
    ("50-54", "M", True): {
        ">=180":  [15, 17, 20, 22, 26],
        "160-179": [11, 13, 15, 17, 20],
        "140-159": [9, 10, 12, 13, 15],
        "120-139": [7, 8, 9, 10, 12],
        "<120":    [5, 6, 7, 8, 9],
    },
    ("50-54", "F", False): {
        ">=180":  [8, 8, 9, 9, 10],
        "160-179": [6, 6, 7, 7, 7],
        "140-159": [5, 5, 5, 5, 6],
        "120-139": [3, 4, 4, 4, 4],
        "<120":    [3, 3, 3, 3, 3],
    },
    ("50-54", "F", True): {
        ">=180":  [15, 16, 17, 18, 19],
        "160-179": [12, 13, 13, 14, 15],
        "140-159": [9, 10, 10, 11, 12],
        "120-139": [7, 7, 8, 9, 9],
        "<120":    [5, 6, 6, 7, 7],
    },
    # --- Age 45-49 ---
    ("45-49", "M", False): {
        ">=180":  [7, 8, 9, 11, 12],
        "160-179": [5, 6, 7, 8, 9],
        "140-159": [4, 4, 5, 6, 7],
        "120-139": [3, 3, 4, 4, 5],
        "<120":    [2, 2, 3, 3, 4],
    },
    ("45-49", "M", True): {
        ">=180":  [12, 14, 17, 20, 23],
        "160-179": [9, 11, 13, 15, 17],
        "140-159": [7, 8, 9, 11, 13],
        "120-139": [5, 6, 7, 8, 10],
        "<120":    [4, 4, 5, 6, 7],
    },
    ("45-49", "F", False): {
        ">=180":  [6, 6, 7, 7, 8],
        "160-179": [5, 5, 5, 5, 6],
        "140-159": [3, 4, 4, 4, 4],
        "120-139": [2, 3, 3, 3, 3],
        "<120":    [2, 2, 2, 2, 2],
    },
    ("45-49", "F", True): {
        ">=180":  [13, 14, 15, 16, 17],
        "160-179": [10, 10, 11, 12, 13],
        "140-159": [7, 8, 8, 9, 10],
        "120-139": [6, 6, 6, 7, 7],
        "<120":    [4, 4, 5, 5, 6],
    },
    # --- Age 40-44 ---
    ("40-44", "M", False): {
        ">=180":  [5, 6, 7, 9, 10],
        "160-179": [4, 5, 5, 6, 7],
        "140-159": [3, 3, 4, 5, 5],
        "120-139": [2, 2, 3, 3, 4],
        "<120":    [2, 2, 2, 2, 3],
    },
    ("40-44", "M", True): {
        ">=180":  [10, 12, 14, 17, 20],
        "160-179": [8, 9, 11, 13, 15],
        "140-159": [5, 6, 8, 9, 11],
        "120-139": [4, 5, 6, 7, 8],
        "<120":    [3, 3, 4, 5, 6],
    },
    ("40-44", "F", False): {
        ">=180":  [5, 5, 5, 6, 6],
        "160-179": [3, 4, 4, 4, 4],
        "140-159": [2, 3, 3, 3, 3],
        "120-139": [2, 2, 2, 2, 2],
        "<120":    [1, 1, 1, 2, 2],
    },
    ("40-44", "F", True): {
        ">=180":  [11, 12, 13, 14, 15],
        "160-179": [8, 9, 9, 10, 11],
        "140-159": [6, 6, 7, 7, 8],
        "120-139": [4, 5, 5, 6, 6],
        "<120":    [3, 3, 4, 4, 4],
    },
}

# Build flattened lookup: (age_group, sex, smoking, bmi_cat) -> {sbp_cat: risk_percent}
WHO_CHART_SEAD: dict[tuple[str, str, bool, str], dict[str, float]] = {}
for (ag, sex, smoking), sbp_map in _RAW_SOUTH_ASIA_NONLAB.items():
    for bmi_idx, bmi_cat in enumerate(BMI_CATEGORIES):
        WHO_CHART_SEAD[(ag, sex, smoking, bmi_cat)] = {
            sbp_cat: float(sbp_map[sbp_cat][bmi_idx]) for sbp_cat in SBP_CATEGORIES
        }


def _age_group(age: float) -> Optional[str]:
    """Map continuous age to WHO 5-year age group (40-74; >=75 maps to 70-74)."""
    if age < 40:
        return None
    for lo in range(40, 75, 5):
        if lo <= age < lo + 5:
            return f"{lo}-{lo+4}"
    return "70-74" if age >= 75 else None


def _sbp_category(sbp: float) -> str:
    """Map continuous SBP (mmHg) to WHO category."""
    if sbp < 120:
        return "<120"
    elif sbp < 140:
        return "120-139"
    elif sbp < 160:
        return "140-159"
    elif sbp < 180:
        return "160-179"
    else:
        return ">=180"


def _bmi_category(bmi: float) -> str:
    """Map continuous BMI (kg/m^2) to WHO non-lab chart category."""
    if bmi < 20:
        return "<20"
    elif bmi < 25:
        return "20-24"
    elif bmi < 30:
        return "25-29"
    elif bmi < 35:
        return "30-35"
    else:
        return ">=35"


def who_cvd_risk(
    age: float,
    sex: str | int,
    sbp: float,
    smoking: bool | int,
    bmi: float = 25.0,
) -> Optional[float]:
    """
    Look up 10-year CVD risk from WHO 2019 non-laboratory chart (South Asia).

    Parameters
    ----------
    age : float — patient age in years (40-74 range, >=75 uses 70-74; <40 returns None)
    sex : str | int — 'M'/'Male'/1 or 'F'/'Female'/0
    sbp : float — systolic blood pressure (mmHg)
    smoking : bool | int — current smoker
    bmi : float — body mass index (kg/m^2), defaults to 25.0

    Returns
    -------
    10-year CVD risk as a proportion (0-1), or None if age < 40.
    """
    if isinstance(bmi, bool):
        raise TypeError("bmi must be a numeric BMI (kg/m^2), not a boolean")

    ag = _age_group(age)
    if ag is None:
        return None

    sex_code = "M" if sex in ("M", "m", "Male", "male", 1, "1") else "F"
    sbp_cat = _sbp_category(sbp)
    bmi_cat = _bmi_category(float(bmi))

    key = (ag, sex_code, bool(smoking), bmi_cat)
    cell = WHO_CHART_SEAD.get(key)
    if cell is None:
        return None

    return cell[sbp_cat] / 100.0


def who_risk_dataframe(df: pd.DataFrame) -> pd.Series:
    """Score an entire DataFrame with the WHO non-lab chart. Expects columns:
    age, sex, sbp, smoking, bmi."""
    return df.apply(
        lambda r: who_cvd_risk(
            r["age"], r["sex"], r["sbp"], r.get("smoking", False), r.get("bmi", 25.0)
        ),
        axis=1,
    )


def validate_chart() -> dict:
    """Run completeness and monotonicity checks across SBP, age, and BMI."""
    results = {
        "total_cells": 0,
        "monotonic_sbp": 0,
        "monotonic_age": 0,
        "monotonic_bmi": 0,
        "issues": [],
    }

    for key, cell in WHO_CHART_SEAD.items():
        results["total_cells"] += len(SBP_CATEGORIES)
        risks = [cell[cat] for cat in SBP_CATEGORIES]
        if all(risks[i] <= risks[i + 1] for i in range(len(risks) - 1)):
            results["monotonic_sbp"] += 1
        else:
            results["issues"].append(f"SBP not monotonic: {key} -> {risks}")

    for sex in ["M", "F"]:
        for smoking in [False, True]:
            for bmi_cat in BMI_CATEGORIES:
                for sbp_cat in SBP_CATEGORIES:
                    risks = [WHO_CHART_SEAD[(ag, sex, smoking, bmi_cat)][sbp_cat] for ag in AGE_GROUPS]
                    if all(risks[i] <= risks[i + 1] for i in range(len(risks) - 1)):
                        results["monotonic_age"] += 1
                    else:
                        results["issues"].append(
                            f"Age not monotonic: {sex}/{smoking}/{bmi_cat}/{sbp_cat} -> {risks}"
                        )

    for ag in AGE_GROUPS:
        for sex in ["M", "F"]:
            for smoking in [False, True]:
                for sbp_cat in SBP_CATEGORIES:
                    risks = [WHO_CHART_SEAD[(ag, sex, smoking, bmi_cat)][sbp_cat] for bmi_cat in BMI_CATEGORIES]
                    if all(risks[i] <= risks[i + 1] for i in range(len(risks) - 1)):
                        results["monotonic_bmi"] += 1
                    else:
                        results["issues"].append(
                            f"BMI not monotonic: {ag}/{sex}/{smoking}/{sbp_cat} -> {risks}"
                        )

    expected_cells = 7 * 2 * 2 * 5 * 5  # 700 cells
    results["expected_cells"] = expected_cells
    results["chart_entries"] = len(WHO_CHART_SEAD)
    results["all_ok"] = (
        results["total_cells"] == expected_cells
        and len(results["issues"]) == 0
    )

    return results


if __name__ == "__main__":
    v = validate_chart()
    print("WHO Non-Laboratory Chart Validation (South Asia):")
    print(f"  Strata entries: {v['chart_entries']} (expected {v['expected_cells'] // 5})")
    print(f"  Total cells: {v['total_cells']} (expected {v['expected_cells']})")
    print(f"  SBP-monotonic strata: {v['monotonic_sbp']}/{v['chart_entries']}")
    print(f"  Age-monotonic slices: {v['monotonic_age']}/100")
    print(f"  BMI-monotonic slices: {v['monotonic_bmi']}/140")
    print(f"  Issues: {len(v['issues'])}")
    for issue in v["issues"]:
        print(f"    ! {issue}")

    examples = [
        (55, "M", 150, True, 27.0),
        (60, "F", 130, False, 23.0),
        (45, "M", 170, True, 31.0),
    ]
    print("\nExample lookups:")
    for age, sex, sbp, smoke, bmi in examples:
        risk = who_cvd_risk(age, sex, sbp, smoke, bmi)
        print(f"  Age={age}, Sex={sex}, SBP={sbp}, Smoke={smoke}, BMI={bmi} -> {risk*100:.0f}%")
