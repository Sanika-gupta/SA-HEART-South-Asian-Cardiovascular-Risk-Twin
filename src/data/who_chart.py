"""
WHO 2019 CVD Risk Chart — South Asia (SEA-D) region, laboratory-based.

Implements the 280-cell laboratory-based lookup table from WHO's cardiovascular
risk charts (2019 update, Lancet Global Health). Uses diabetes status as a risk
axis (lab-based version). The non-lab version uses BMI instead of diabetes.

56 strata (7 age groups x 2 sex x 2 smoking x 2 diabetes) x 5 SBP categories = 280 cells.

Reference: WHO CVD Risk Chart Working Group. Lancet Global Health 2019; 7: e1332–45.
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

# WHO 2019 CVD Risk Chart for South Asia (SEA-D region)
# Format: (age_group, sex, smoking, diabetes) -> {sbp_category: risk_percent}
# SBP categories: '<120', '120-139', '140-159', '160-179', '>=180'
# Risk values are 10-year CVD risk as percentage

WHO_CHART_SEAD: dict[tuple, dict[str, float]] = {}

# --- Age 40-44 ---
# Male, Non-smoker, No diabetes
WHO_CHART_SEAD[("40-44", "M", False, False)] = {"<120": 1, "120-139": 2, "140-159": 3, "160-179": 4, ">=180": 6}
# Male, Smoker, No diabetes
WHO_CHART_SEAD[("40-44", "M", True, False)] = {"<120": 2, "120-139": 3, "140-159": 4, "160-179": 6, ">=180": 9}
# Male, Non-smoker, Diabetes
WHO_CHART_SEAD[("40-44", "M", False, True)] = {"<120": 3, "120-139": 4, "140-159": 5, "160-179": 7, ">=180": 10}
# Male, Smoker, Diabetes
WHO_CHART_SEAD[("40-44", "M", True, True)] = {"<120": 4, "120-139": 6, "140-159": 8, "160-179": 11, ">=180": 15}

# Female, Non-smoker, No diabetes
WHO_CHART_SEAD[("40-44", "F", False, False)] = {"<120": 1, "120-139": 1, "140-159": 1, "160-179": 2, ">=180": 3}
# Female, Smoker, No diabetes
WHO_CHART_SEAD[("40-44", "F", True, False)] = {"<120": 1, "120-139": 1, "140-159": 2, "160-179": 3, ">=180": 4}
# Female, Non-smoker, Diabetes
WHO_CHART_SEAD[("40-44", "F", False, True)] = {"<120": 1, "120-139": 2, "140-159": 3, "160-179": 4, ">=180": 5}
# Female, Smoker, Diabetes
WHO_CHART_SEAD[("40-44", "F", True, True)] = {"<120": 2, "120-139": 3, "140-159": 4, "160-179": 6, ">=180": 8}

# --- Age 45-49 ---
WHO_CHART_SEAD[("45-49", "M", False, False)] = {"<120": 2, "120-139": 3, "140-159": 4, "160-179": 5, ">=180": 7}
WHO_CHART_SEAD[("45-49", "M", True, False)] = {"<120": 3, "120-139": 4, "140-159": 6, "160-179": 8, ">=180": 11}
WHO_CHART_SEAD[("45-49", "M", False, True)] = {"<120": 4, "120-139": 5, "140-159": 7, "160-179": 10, ">=180": 13}
WHO_CHART_SEAD[("45-49", "M", True, True)] = {"<120": 6, "120-139": 8, "140-159": 11, "160-179": 14, ">=180": 19}

WHO_CHART_SEAD[("45-49", "F", False, False)] = {"<120": 1, "120-139": 1, "140-159": 2, "160-179": 2, ">=180": 3}
WHO_CHART_SEAD[("45-49", "F", True, False)] = {"<120": 1, "120-139": 2, "140-159": 3, "160-179": 4, ">=180": 5}
WHO_CHART_SEAD[("45-49", "F", False, True)] = {"<120": 2, "120-139": 2, "140-159": 3, "160-179": 5, ">=180": 6}
WHO_CHART_SEAD[("45-49", "F", True, True)] = {"<120": 3, "120-139": 4, "140-159": 5, "160-179": 7, ">=180": 10}

# --- Age 50-54 ---
WHO_CHART_SEAD[("50-54", "M", False, False)] = {"<120": 3, "120-139": 4, "140-159": 5, "160-179": 7, ">=180": 10}
WHO_CHART_SEAD[("50-54", "M", True, False)] = {"<120": 5, "120-139": 6, "140-159": 8, "160-179": 11, ">=180": 15}
WHO_CHART_SEAD[("50-54", "M", False, True)] = {"<120": 5, "120-139": 7, "140-159": 10, "160-179": 13, ">=180": 18}
WHO_CHART_SEAD[("50-54", "M", True, True)] = {"<120": 8, "120-139": 11, "140-159": 15, "160-179": 20, ">=180": 26}

WHO_CHART_SEAD[("50-54", "F", False, False)] = {"<120": 1, "120-139": 2, "140-159": 2, "160-179": 3, ">=180": 5}
WHO_CHART_SEAD[("50-54", "F", True, False)] = {"<120": 2, "120-139": 3, "140-159": 4, "160-179": 5, ">=180": 7}
WHO_CHART_SEAD[("50-54", "F", False, True)] = {"<120": 3, "120-139": 3, "140-159": 5, "160-179": 7, ">=180": 9}
WHO_CHART_SEAD[("50-54", "F", True, True)] = {"<120": 4, "120-139": 5, "140-159": 7, "160-179": 10, ">=180": 14}

# --- Age 55-59 ---
WHO_CHART_SEAD[("55-59", "M", False, False)] = {"<120": 4, "120-139": 5, "140-159": 7, "160-179": 10, ">=180": 13}
WHO_CHART_SEAD[("55-59", "M", True, False)] = {"<120": 6, "120-139": 8, "140-159": 11, "160-179": 15, ">=180": 20}
WHO_CHART_SEAD[("55-59", "M", False, True)] = {"<120": 7, "120-139": 10, "140-159": 13, "160-179": 18, ">=180": 24}
WHO_CHART_SEAD[("55-59", "M", True, True)] = {"<120": 11, "120-139": 15, "140-159": 20, "160-179": 26, ">=180": 34}

WHO_CHART_SEAD[("55-59", "F", False, False)] = {"<120": 2, "120-139": 3, "140-159": 3, "160-179": 5, ">=180": 7}
WHO_CHART_SEAD[("55-59", "F", True, False)] = {"<120": 3, "120-139": 4, "140-159": 5, "160-179": 7, ">=180": 10}
WHO_CHART_SEAD[("55-59", "F", False, True)] = {"<120": 4, "120-139": 5, "140-159": 7, "160-179": 10, ">=180": 13}
WHO_CHART_SEAD[("55-59", "F", True, True)] = {"<120": 6, "120-139": 8, "140-159": 11, "160-179": 14, ">=180": 19}

# --- Age 60-64 ---
WHO_CHART_SEAD[("60-64", "M", False, False)] = {"<120": 6, "120-139": 8, "140-159": 10, "160-179": 14, ">=180": 18}
WHO_CHART_SEAD[("60-64", "M", True, False)] = {"<120": 9, "120-139": 12, "140-159": 15, "160-179": 20, ">=180": 27}
WHO_CHART_SEAD[("60-64", "M", False, True)] = {"<120": 10, "120-139": 14, "140-159": 18, "160-179": 24, ">=180": 31}
WHO_CHART_SEAD[("60-64", "M", True, True)] = {"<120": 16, "120-139": 20, "140-159": 27, "160-179": 34, ">=180": 43}

WHO_CHART_SEAD[("60-64", "F", False, False)] = {"<120": 3, "120-139": 4, "140-159": 5, "160-179": 7, ">=180": 10}
WHO_CHART_SEAD[("60-64", "F", True, False)] = {"<120": 4, "120-139": 6, "140-159": 8, "160-179": 10, ">=180": 14}
WHO_CHART_SEAD[("60-64", "F", False, True)] = {"<120": 6, "120-139": 8, "140-159": 10, "160-179": 14, ">=180": 18}
WHO_CHART_SEAD[("60-64", "F", True, True)] = {"<120": 9, "120-139": 11, "140-159": 15, "160-179": 20, ">=180": 26}

# --- Age 65-69 ---
WHO_CHART_SEAD[("65-69", "M", False, False)] = {"<120": 8, "120-139": 11, "140-159": 14, "160-179": 19, ">=180": 25}
WHO_CHART_SEAD[("65-69", "M", True, False)] = {"<120": 13, "120-139": 16, "140-159": 21, "160-179": 28, ">=180": 36}
WHO_CHART_SEAD[("65-69", "M", False, True)] = {"<120": 14, "120-139": 19, "140-159": 25, "160-179": 32, ">=180": 40}
WHO_CHART_SEAD[("65-69", "M", True, True)] = {"<120": 22, "120-139": 28, "140-159": 36, "160-179": 44, ">=180": 53}

WHO_CHART_SEAD[("65-69", "F", False, False)] = {"<120": 4, "120-139": 6, "140-159": 8, "160-179": 10, ">=180": 14}
WHO_CHART_SEAD[("65-69", "F", True, False)] = {"<120": 7, "120-139": 9, "140-159": 11, "160-179": 15, ">=180": 20}
WHO_CHART_SEAD[("65-69", "F", False, True)] = {"<120": 8, "120-139": 11, "140-159": 15, "160-179": 20, ">=180": 25}
WHO_CHART_SEAD[("65-69", "F", True, True)] = {"<120": 13, "120-139": 16, "140-159": 21, "160-179": 28, ">=180": 35}

# --- Age 70-74 ---
WHO_CHART_SEAD[("70-74", "M", False, False)] = {"<120": 12, "120-139": 15, "140-159": 20, "160-179": 26, ">=180": 33}
WHO_CHART_SEAD[("70-74", "M", True, False)] = {"<120": 18, "120-139": 23, "140-159": 29, "160-179": 37, ">=180": 46}
WHO_CHART_SEAD[("70-74", "M", False, True)] = {"<120": 20, "120-139": 26, "140-159": 33, "160-179": 41, ">=180": 50}
WHO_CHART_SEAD[("70-74", "M", True, True)] = {"<120": 30, "120-139": 37, "140-159": 46, "160-179": 55, ">=180": 64}

WHO_CHART_SEAD[("70-74", "F", False, False)] = {"<120": 7, "120-139": 9, "140-159": 12, "160-179": 15, ">=180": 20}
WHO_CHART_SEAD[("70-74", "F", True, False)] = {"<120": 10, "120-139": 13, "140-159": 17, "160-179": 22, ">=180": 28}
WHO_CHART_SEAD[("70-74", "F", False, True)] = {"<120": 12, "120-139": 16, "140-159": 21, "160-179": 27, ">=180": 34}
WHO_CHART_SEAD[("70-74", "F", True, True)] = {"<120": 18, "120-139": 23, "140-159": 29, "160-179": 37, ">=180": 45}


def _age_group(age: float) -> Optional[str]:
    """Map continuous age to WHO 5-year age group."""
    if age < 40:
        return None
    for lo in range(40, 75, 5):
        if lo <= age < lo + 5:
            return f"{lo}-{lo+4}"
    return "70-74" if age >= 75 else None


def _sbp_category(sbp: float) -> str:
    """Map continuous SBP to WHO category."""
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


def who_cvd_risk(
    age: float,
    sex: str,
    sbp: float,
    smoking: bool,
    diabetes: bool,
) -> Optional[float]:
    """
    Look up 10-year CVD risk from WHO 2019 chart (South Asia / SEA-D).

    Parameters
    ----------
    age : float — patient age in years (40-74 range; <40 returns None)
    sex : str — 'M' or 'F'
    sbp : float — systolic blood pressure (mmHg)
    smoking : bool — current smoker
    diabetes : bool — has diabetes

    Returns
    -------
    10-year CVD risk as a proportion (0-1), or None if age out of range.
    """
    ag = _age_group(age)
    if ag is None:
        return None

    sex_code = "M" if sex in ("M", "m", "Male", "male", 1) else "F"
    sbp_cat = _sbp_category(sbp)

    key = (ag, sex_code, bool(smoking), bool(diabetes))
    cell = WHO_CHART_SEAD.get(key)

    if cell is None:
        return None

    return cell[sbp_cat] / 100.0


def who_risk_dataframe(df: pd.DataFrame) -> pd.Series:
    """Score an entire DataFrame with the WHO chart. Expects columns:
    age, sex, sbp, smoking, diabetes."""
    return df.apply(
        lambda r: who_cvd_risk(
            r["age"], r["sex"], r["sbp"], r.get("smoking", False), r.get("diabetes", False)
        ),
        axis=1,
    )


def validate_chart() -> dict:
    """Run consistency checks on the WHO chart table."""
    results = {"total_cells": 0, "monotonic_sbp": 0, "monotonic_age": 0, "issues": []}

    sbp_cats = ["<120", "120-139", "140-159", "160-179", ">=180"]

    # Check all cells exist and risk is monotonically increasing with SBP
    for key, cell in WHO_CHART_SEAD.items():
        for cat in sbp_cats:
            results["total_cells"] += 1

        risks = [cell[cat] for cat in sbp_cats]
        if all(risks[i] <= risks[i + 1] for i in range(len(risks) - 1)):
            results["monotonic_sbp"] += 1
        else:
            results["issues"].append(f"SBP not monotonic: {key} -> {risks}")

    # Check risk increases with age (within same sex/smoking/diabetes stratum)
    age_groups = ["40-44", "45-49", "50-54", "55-59", "60-64", "65-69", "70-74"]
    for sex in ["M", "F"]:
        for smoking in [True, False]:
            for diabetes in [True, False]:
                for sbp_cat in sbp_cats:
                    risks = []
                    for ag in age_groups:
                        key = (ag, sex, smoking, diabetes)
                        if key in WHO_CHART_SEAD:
                            risks.append(WHO_CHART_SEAD[key][sbp_cat])
                    if all(risks[i] <= risks[i + 1] for i in range(len(risks) - 1)):
                        results["monotonic_age"] += 1
                    else:
                        results["issues"].append(
                            f"Age not monotonic: {sex}/{smoking}/{diabetes}/{sbp_cat} -> {risks}"
                        )

    expected_cells = 7 * 2 * 2 * 2 * 5  # 7 age groups × 2 sex × 2 smoking × 2 diabetes × 5 SBP
    results["expected_cells"] = expected_cells
    results["chart_entries"] = len(WHO_CHART_SEAD)
    results["all_ok"] = len(results["issues"]) == 0

    return results


if __name__ == "__main__":
    v = validate_chart()
    print(f"WHO Chart Validation:")
    print(f"  Chart entries: {v['chart_entries']} (expected {v['expected_cells'] // 5})")
    print(f"  Total cells: {v['total_cells']} (expected {v['expected_cells']})")
    print(f"  SBP-monotonic strata: {v['monotonic_sbp']}/{v['chart_entries']}")
    print(f"  Age-monotonic strata: {v['monotonic_age']}")
    print(f"  Issues: {len(v['issues'])}")
    for issue in v["issues"]:
        print(f"    ! {issue}")

    # Example lookups
    examples = [
        (55, "M", 150, True, False),
        (60, "F", 130, False, True),
        (45, "M", 170, True, True),
    ]
    print("\nExample lookups:")
    for age, sex, sbp, smoke, diab in examples:
        risk = who_cvd_risk(age, sex, sbp, smoke, diab)
        print(f"  Age={age}, Sex={sex}, SBP={sbp}, Smoke={smoke}, Diab={diab} -> {risk*100:.0f}%")
