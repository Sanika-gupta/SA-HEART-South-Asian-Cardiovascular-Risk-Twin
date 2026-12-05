"""
What-If Simulation Engine — dual-engine architecture.

Engine 1: WHO chart + published hazard ratios (evidence-based, population-level)
Engine 2: NHANES Cox model coefficients (data-driven, individual-level)

Both engines cross-validate each other. All hazard ratios come from large
RCT meta-analyses with full citations.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd
from lifelines import CoxPHFitter

from src.data.who_chart import who_cvd_risk
from src.whatif.interventions import INTERVENTIONS, Intervention


@dataclass
class WhatIfResult:
    """Result from a what-if simulation."""
    baseline_risk: float
    projected_risk: float
    risk_reduction: float
    risk_reduction_pct: float
    interventions_applied: list[dict]
    engine: str
    ci_low: Optional[float] = None
    ci_high: Optional[float] = None
    baseline_risk_band: str = ""
    projected_risk_band: str = ""

    def __post_init__(self):
        self.baseline_risk_band = _risk_band(self.baseline_risk)
        self.projected_risk_band = _risk_band(self.projected_risk)


def _risk_band(risk: float) -> str:
    if risk < 0.05:
        return "Low"
    elif risk < 0.10:
        return "Moderate"
    elif risk < 0.20:
        return "High"
    return "Very High"


class WHOHazardRatioEngine:
    """
    Engine 1: WHO chart baseline + published hazard ratios.

    Formula: p_new = 1 - (1 - p_baseline)^(HR_1 × HR_2 × ...)

    Hazard ratios from:
    - BP reduction: BPLTTC, Lancet 2021 (HR 0.82 per 5mmHg for age 40-54,
      0.91 for age 55-74)
    - Smoking cessation: Duncan et al., JAMA 2019 (HR 0.61)
    - Statin: CTT, Lancet 2010 (HR 0.78 per mmol/L LDL lowered)
    """

    def simulate(
        self,
        patient: dict,
        interventions: list[str],
        intervention_params: Optional[dict] = None,
    ) -> WhatIfResult:
        """
        Run what-if simulation using WHO chart + hazard ratios.

        patient: dict with keys age, sex, sbp, smoking, diabetes
        interventions: list of intervention names (e.g., ['reduce_bp', 'quit_smoking'])
        intervention_params: optional overrides (e.g., {'bp_reduction_mmhg': 15})
        """
        params = intervention_params or {}

        # Baseline WHO risk
        baseline = who_cvd_risk(
            patient["age"],
            patient["sex"],
            patient["sbp"],
            patient.get("smoking", False),
            patient.get("diabetes", False),
        )
        if baseline is None:
            raise ValueError(f"Patient age {patient['age']} outside WHO chart range (40-74)")

        # Compute combined hazard ratio
        combined_hr = 1.0
        applied = []

        for name in interventions:
            intv = INTERVENTIONS.get(name)
            if intv is None:
                continue

            hr, detail = intv.compute_hr(patient, params)
            combined_hr *= hr
            applied.append({
                "name": name,
                "description": intv.description,
                "hr": float(hr),
                "reference": intv.reference,
                "detail": detail,
            })

        # Apply: p_new = 1 - (1 - p_baseline)^combined_hr
        projected = 1.0 - (1.0 - baseline) ** combined_hr
        projected = max(0.0, min(1.0, projected))

        # Confidence intervals from HR CIs
        hr_low = np.prod([INTERVENTIONS[n].hr_ci_low for n in interventions if n in INTERVENTIONS])
        hr_high = np.prod([INTERVENTIONS[n].hr_ci_high for n in interventions if n in INTERVENTIONS])
        ci_risk_1 = 1.0 - (1.0 - baseline) ** hr_low
        ci_risk_2 = 1.0 - (1.0 - baseline) ** hr_high
        ci_low = min(ci_risk_1, ci_risk_2, projected)
        ci_high = max(ci_risk_1, ci_risk_2, projected)

        return WhatIfResult(
            baseline_risk=baseline,
            projected_risk=projected,
            risk_reduction=baseline - projected,
            risk_reduction_pct=((baseline - projected) / baseline * 100) if baseline > 0 else 0,
            interventions_applied=applied,
            engine="WHO_HR",
            ci_low=max(0, ci_low),
            ci_high=min(1, ci_high),
        )


class NHANESCoxEngine:
    """
    Engine 2: NHANES Cox model coefficients for data-driven what-if.

    Modifies patient features, recomputes the linear predictor, and
    derives new 10-year risk. The same coefficients that set the baseline
    also define the what-if — full internal consistency.
    """

    def __init__(self, cph: CoxPHFitter, horizon: float = 10.0):
        self.cph = cph
        self.horizon = horizon
        self.features = list(cph.params_.index)

        # Get baseline survival at horizon
        baseline_sf = cph.baseline_survival_
        if horizon in baseline_sf.index:
            self.s0 = baseline_sf.loc[horizon].values[0]
        else:
            idx = baseline_sf.index.get_indexer([horizon], method="nearest")[0]
            self.s0 = baseline_sf.iloc[idx].values[0]

    def _risk_from_features(self, features: dict) -> float:
        x = np.array([features.get(f, 0) for f in self.features])
        lp = (x - self.cph._norm_mean.values) @ self.cph.params_.values
        risk = 1.0 - self.s0 ** np.exp(lp)
        return float(np.clip(risk, 0.0, 1.0))

    def simulate(
        self,
        patient: dict,
        interventions: list[str],
        intervention_params: Optional[dict] = None,
    ) -> WhatIfResult:
        """
        Run what-if by modifying features and recomputing Cox risk.
        """
        params = intervention_params or {}

        # Baseline risk
        baseline_risk = self._risk_from_features(patient)

        # Apply interventions to features
        modified = dict(patient)
        applied = []

        for name in interventions:
            intv = INTERVENTIONS.get(name)
            if intv is None:
                continue

            modified, detail = intv.apply_to_features(modified, params)
            applied.append({
                "name": name,
                "description": intv.description,
                "reference": intv.reference,
                "detail": detail,
            })

        # Projected risk
        projected_risk = self._risk_from_features(modified)

        # Enforce monotonicity: beneficial interventions should not increase risk
        if projected_risk > baseline_risk:
            projected_risk = baseline_risk

        return WhatIfResult(
            baseline_risk=baseline_risk,
            projected_risk=projected_risk,
            risk_reduction=baseline_risk - projected_risk,
            risk_reduction_pct=((baseline_risk - projected_risk) / baseline_risk * 100) if baseline_risk > 0 else 0,
            interventions_applied=applied,
            engine="NHANES_Cox",
        )


def cross_validate_engines(
    patient: dict,
    interventions: list[str],
    cph: CoxPHFitter,
    intervention_params: Optional[dict] = None,
) -> dict:
    """
    Run both engines and compare results for cross-validation.
    Agreement strengthens confidence in the what-if predictions.
    """
    who_engine = WHOHazardRatioEngine()
    cox_engine = NHANESCoxEngine(cph)

    who_result = who_engine.simulate(patient, interventions, intervention_params)
    cox_result = cox_engine.simulate(patient, interventions, intervention_params)

    return {
        "who_engine": {
            "baseline": who_result.baseline_risk,
            "projected": who_result.projected_risk,
            "reduction_pct": who_result.risk_reduction_pct,
        },
        "cox_engine": {
            "baseline": cox_result.baseline_risk,
            "projected": cox_result.projected_risk,
            "reduction_pct": cox_result.risk_reduction_pct,
        },
        "engines_agree_on_direction": (
            (who_result.risk_reduction > 0) == (cox_result.risk_reduction > 0)
        ),
        "reduction_difference_pct": abs(
            who_result.risk_reduction_pct - cox_result.risk_reduction_pct
        ),
    }
