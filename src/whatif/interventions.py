"""
Intervention library — every intervention is backed by a published RCT meta-analysis.

Each intervention knows two things:
1. Its hazard ratio (for the WHO+HR engine)
2. How to modify patient features (for the NHANES Cox engine)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional


@dataclass
class Intervention:
    """A single what-if intervention with published evidence."""
    name: str
    description: str
    reference: str
    hr: float                  # central HR estimate
    hr_ci_low: float          # lower 95% CI
    hr_ci_high: float         # upper 95% CI

    def compute_hr(self, patient: dict, params: dict) -> tuple[float, str]:
        """Compute the HR for this intervention given patient context."""
        return self.hr, f"HR={self.hr:.2f} [{self.hr_ci_low:.2f}-{self.hr_ci_high:.2f}]"

    def apply_to_features(self, patient: dict, params: dict) -> tuple[dict, str]:
        """Modify patient features for Cox engine. Returns (modified_patient, detail)."""
        return patient.copy(), "no feature modification defined"


class BPReductionIntervention(Intervention):
    """
    Blood pressure reduction via medication.
    BPLTTC, Lancet 2021: HR 0.82 per 5 mmHg SBP reduction (age 40-54),
    HR 0.91 per 5 mmHg SBP reduction (age 55-74).
    """

    def compute_hr(self, patient: dict, params: dict) -> tuple[float, str]:
        age = patient.get("age", 60)
        reduction = params.get("bp_reduction_mmhg", 10)

        hr_per_5 = 0.82 if age < 55 else 0.91
        steps = reduction / 5.0
        hr = hr_per_5 ** steps

        detail = f"SBP -{reduction} mmHg -> HR={hr:.3f} (HR/5mmHg={hr_per_5}, {steps:.1f} steps)"
        return hr, detail

    def apply_to_features(self, patient: dict, params: dict) -> tuple[dict, str]:
        p = patient.copy()
        reduction = params.get("bp_reduction_mmhg", 10)
        old_sbp = p.get("sbp", 140)
        new_sbp = max(90, old_sbp - reduction)
        p["sbp"] = new_sbp

        if "dbp" in p:
            dbp_reduction = reduction * 0.5
            p["dbp"] = max(50, p["dbp"] - dbp_reduction)

        detail = f"SBP {old_sbp} -> {new_sbp} mmHg (-{reduction})"
        return p, detail


class SmokingCessationIntervention(Intervention):
    """
    Smoking cessation.
    Duncan et al., JAMA 2019: HR 0.61 for CVD events after quitting.
    """

    def compute_hr(self, patient: dict, params: dict) -> tuple[float, str]:
        if not patient.get("smoking", False):
            return 1.0, "Patient is already a non-smoker"
        return self.hr, f"Quit smoking -> HR={self.hr:.2f}"

    def apply_to_features(self, patient: dict, params: dict) -> tuple[dict, str]:
        p = patient.copy()
        was_smoking = p.get("smoking", 0)
        p["smoking"] = 0
        if was_smoking:
            return p, "smoking: 1 -> 0 (quit)"
        return p, "already non-smoker (no change)"


class ExerciseIntervention(Intervention):
    """
    Regular aerobic exercise.
    Kelley & Kelley 2001, 47 RCTs: hypertensive SBP -6, DBP -5 mmHg;
    normotensive SBP -2, DBP -1 mmHg.
    """

    def compute_hr(self, patient: dict, params: dict) -> tuple[float, str]:
        sbp = patient.get("sbp", 140)
        is_hypertensive = sbp >= 140
        bp_drop = 6 if is_hypertensive else 2

        age = patient.get("age", 60)
        hr_per_5 = 0.82 if age < 55 else 0.91
        steps = bp_drop / 5.0
        hr = hr_per_5 ** steps

        detail = f"Exercise -> SBP -{bp_drop} mmHg -> HR={hr:.3f}"
        return hr, detail

    def apply_to_features(self, patient: dict, params: dict) -> tuple[dict, str]:
        p = patient.copy()
        sbp = p.get("sbp", 140)
        is_hypertensive = sbp >= 140
        sbp_drop = 6 if is_hypertensive else 2
        dbp_drop = 5 if is_hypertensive else 1

        p["sbp"] = max(90, sbp - sbp_drop)
        if "dbp" in p:
            p["dbp"] = max(50, p["dbp"] - dbp_drop)

        detail = f"Exercise: SBP {sbp} -> {p['sbp']} (-{sbp_drop}, {'hypertensive' if is_hypertensive else 'normotensive'})"
        return p, detail


class WeightLossIntervention(Intervention):
    """
    Weight loss.
    Neter et al. 2003, 25 RCTs: per kg lost, SBP -1.05 mmHg, DBP -0.92 mmHg.
    """

    def compute_hr(self, patient: dict, params: dict) -> tuple[float, str]:
        kg_loss = params.get("weight_loss_kg", 5)
        sbp_drop = 1.05 * kg_loss

        age = patient.get("age", 60)
        hr_per_5 = 0.82 if age < 55 else 0.91
        steps = sbp_drop / 5.0
        hr = hr_per_5 ** steps

        detail = f"Lose {kg_loss} kg -> SBP -{sbp_drop:.1f} mmHg -> HR={hr:.3f}"
        return hr, detail

    def apply_to_features(self, patient: dict, params: dict) -> tuple[dict, str]:
        p = patient.copy()
        kg_loss = params.get("weight_loss_kg", 5)
        sbp_drop = 1.05 * kg_loss
        dbp_drop = 0.92 * kg_loss

        old_sbp = p.get("sbp", 140)
        p["sbp"] = max(90, old_sbp - sbp_drop)
        if "dbp" in p:
            p["dbp"] = max(50, p["dbp"] - dbp_drop)
        if "bmi" in p:
            height_m = params.get("height_m", 1.70)
            old_weight = p["bmi"] * height_m ** 2
            new_weight = max(40, old_weight - kg_loss)
            p["bmi"] = new_weight / (height_m ** 2)

        detail = f"Lose {kg_loss} kg: SBP {old_sbp} -> {p['sbp']:.0f} (-{sbp_drop:.1f})"
        return p, detail


class StatinIntervention(Intervention):
    """
    Statin therapy (LDL lowering).
    CTT Collaborators, Lancet 2010: 22% CVD reduction per mmol/L LDL lowered.
    Typical statin reduces LDL by ~1 mmol/L.
    """

    def compute_hr(self, patient: dict, params: dict) -> tuple[float, str]:
        ldl_reduction_mmol = params.get("ldl_reduction_mmol", 1.0)
        hr = 0.78 ** ldl_reduction_mmol
        detail = f"Statin: LDL -{ldl_reduction_mmol:.1f} mmol/L -> HR={hr:.3f}"
        return hr, detail

    def apply_to_features(self, patient: dict, params: dict) -> tuple[dict, str]:
        p = patient.copy()
        ldl_reduction_mmol = params.get("ldl_reduction_mmol", 1.0)
        ldl_reduction_mgdl = ldl_reduction_mmol * 38.67
        if "total_cholesterol" in p:
            old = p["total_cholesterol"]
            p["total_cholesterol"] = max(100, old - ldl_reduction_mgdl)
            return p, f"Total cholesterol {old:.0f} -> {p['total_cholesterol']:.0f} mg/dL"
        return p, f"LDL reduction ~{ldl_reduction_mgdl:.0f} mg/dL (cholesterol not in features)"


# Registry of all available interventions
INTERVENTIONS: dict[str, Intervention] = {
    "reduce_bp": BPReductionIntervention(
        name="reduce_bp",
        description="Blood pressure reduction (medication or lifestyle)",
        reference="BPLTTC, Lancet 2021; 397(10285): 1625-36",
        hr=0.87,  # ~10 mmHg reduction average
        hr_ci_low=0.84,
        hr_ci_high=0.90,
    ),
    "quit_smoking": SmokingCessationIntervention(
        name="quit_smoking",
        description="Smoking cessation",
        reference="Duncan MS et al., JAMA 2019; 322(7): 642-50",
        hr=0.61,
        hr_ci_low=0.49,
        hr_ci_high=0.75,
    ),
    "exercise": ExerciseIntervention(
        name="exercise",
        description="Regular aerobic exercise (≥30 min, ≥5 days/week)",
        reference="Kelley GA & Kelley KS, Prev Med 2001; 33(2): 120-7",
        hr=0.90,
        hr_ci_low=0.86,
        hr_ci_high=0.95,
    ),
    "weight_loss": WeightLossIntervention(
        name="weight_loss",
        description="Weight loss (sustained, via diet/exercise)",
        reference="Neter JE et al., Hypertension 2003; 42(5): 878-84",
        hr=0.90,
        hr_ci_low=0.85,
        hr_ci_high=0.95,
    ),
    "statin": StatinIntervention(
        name="statin",
        description="Statin therapy (LDL cholesterol lowering)",
        reference="CTT Collaborators, Lancet 2010; 376(9753): 1670-81",
        hr=0.78,
        hr_ci_low=0.76,
        hr_ci_high=0.80,
    ),
}

# Aliases so both naming conventions work
INTERVENTIONS["bp_reduction"] = INTERVENTIONS["reduce_bp"]
INTERVENTIONS["smoking_cessation"] = INTERVENTIONS["quit_smoking"]
