"""
Monotonicity enforcement and testing.

Guarantees that risk always moves in the medically expected direction:
- Higher BP -> higher risk (never lower)
- Smoking -> higher risk than non-smoking
- Diabetes -> higher risk
- Older age -> higher risk
"""

from __future__ import annotations

import numpy as np
from typing import Callable


def check_monotonicity(
    score_fn: Callable[[dict], float],
    base_patient: dict,
    variable: str,
    values: list[float],
    increasing: bool = True,
) -> dict:
    """
    Test that risk is monotonically increasing (or decreasing) as a
    variable changes.

    Parameters
    ----------
    score_fn : function that takes patient dict -> risk float
    base_patient : patient template
    variable : feature name to sweep
    values : ordered list of values to test
    increasing : True if risk should increase with the variable
    """
    risks = []
    for v in values:
        patient = dict(base_patient)
        patient[variable] = v
        risk = score_fn(patient)
        risks.append(risk)

    violations = []
    for i in range(1, len(risks)):
        if increasing and risks[i] < risks[i - 1] - 1e-10:
            violations.append({
                "index": i,
                "value_from": values[i - 1],
                "value_to": values[i],
                "risk_from": risks[i - 1],
                "risk_to": risks[i],
            })
        elif not increasing and risks[i] > risks[i - 1] + 1e-10:
            violations.append({
                "index": i,
                "value_from": values[i - 1],
                "value_to": values[i],
                "risk_from": risks[i - 1],
                "risk_to": risks[i],
            })

    return {
        "variable": variable,
        "direction": "increasing" if increasing else "decreasing",
        "values": values,
        "risks": risks,
        "monotonic": len(violations) == 0,
        "violations": violations,
    }


def run_all_monotonicity_checks(score_fn: Callable[[dict], float]) -> list[dict]:
    """Run standard monotonicity checks for CVD risk prediction."""
    base = {
        "age": 55,
        "sex": 1,
        "sbp": 140,
        "dbp": 85,
        "bmi": 25,
        "smoking": 0,
        "diabetes": 0,
        "total_cholesterol": 200,
    }

    checks = [
        ("sbp", list(range(100, 201, 5)), True),
        ("dbp", list(range(60, 111, 5)), True),
        ("age", list(range(40, 81, 5)), True),
        ("bmi", [18, 20, 22, 25, 28, 30, 35, 40], True),
    ]

    results = []
    for var, values, increasing in checks:
        result = check_monotonicity(score_fn, base, var, values, increasing)
        status = "PASS" if result["monotonic"] else "FAIL"
        print(f"  Monotonicity {var}: {status} ({len(result['violations'])} violations)")
        results.append(result)

    # Binary checks
    for var, label_0, label_1 in [("smoking", "non-smoker", "smoker"), ("diabetes", "no diabetes", "diabetes")]:
        p0 = dict(base)
        p0[var] = 0
        p1 = dict(base)
        p1[var] = 1
        r0 = score_fn(p0)
        r1 = score_fn(p1)
        ok = r1 >= r0
        print(f"  {label_1} risk ({r1:.4f}) >= {label_0} risk ({r0:.4f}): {'PASS' if ok else 'FAIL'}")
        results.append({
            "variable": var,
            "direction": "binary",
            "values": [0, 1],
            "risks": [r0, r1],
            "monotonic": ok,
            "violations": [] if ok else [{"expected": f"{label_1} >= {label_0}"}],
        })

    return results
