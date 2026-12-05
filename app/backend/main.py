"""
FastAPI backend for CAD PulseDigitalTwin.

Serves risk scoring, what-if simulation, WHO non-lab chart lookup, genetics audit,
model comparison endpoints, and the production React frontend (if built).
"""

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
ARTIFACTS_DIR = ROOT_DIR / "artifacts"
FRONTEND_DIST = ROOT_DIR / "app" / "frontend" / "dist"

# Global model references (loaded via lifespan)
_scorer = None
_nhanes_cox = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global _scorer, _nhanes_cox
    if ARTIFACTS_DIR.exists():
        try:
            from src.models.scoring import UnifiedScorer

            _scorer = UnifiedScorer.from_artifacts(ARTIFACTS_DIR)
            _nhanes_cox = _scorer.nhanes_cox
            print("Models loaded successfully")
        except Exception as e:
            print(f"Warning: Could not load models: {e}")
    yield


app = FastAPI(
    title="CAD PulseDigitalTwin API",
    description="Heart Disease Risk Prediction for Indian/South Asian Populations",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class PatientInput(BaseModel):
    age: int = Field(..., ge=40, le=90, description="Age in years")
    sex: int = Field(..., ge=0, le=1, description="0=Female, 1=Male")
    sbp: float = Field(..., ge=70, le=250, description="Systolic BP (mmHg)")
    dbp: float = Field(85, ge=30, le=150, description="Diastolic BP (mmHg)")
    bmi: float = Field(25, ge=12, le=60, description="BMI (kg/m²)")
    smoking: int = Field(0, ge=0, le=1, description="Current smoker (0/1)")
    diabetes: int = Field(0, ge=0, le=1, description="Has diabetes (0/1)")
    total_cholesterol: Optional[float] = Field(None, ge=100, le=400, description="Total cholesterol (mg/dL)")
    hdl: Optional[float] = Field(None, ge=20, le=120, description="HDL cholesterol (mg/dL)")


class WhatIfInput(BaseModel):
    patient: PatientInput
    interventions: list[str] = Field(..., description="List of intervention names")
    bp_reduction_mmhg: Optional[float] = Field(None, ge=0, le=60)
    weight_loss_kg: Optional[float] = Field(None, ge=0, le=50)
    ldl_reduction_mmol: Optional[float] = Field(None, ge=0, le=3)


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "models_loaded": _scorer is not None,
        "nhanes_cox_available": _nhanes_cox is not None,
    }


@app.post("/api/score")
async def score_patient(patient: PatientInput):
    """Score a patient with all available models."""
    if _scorer is None:
        raise HTTPException(503, "Models not loaded. Run the training pipeline first.")

    patient_dict = patient.model_dump(exclude_none=True)
    return _scorer.score(patient_dict)


@app.post("/api/whatif")
async def whatif_simulation(request: WhatIfInput):
    """Run what-if simulation with selected interventions."""
    patient_dict = request.patient.model_dump(exclude_none=True)
    params = {}
    if request.bp_reduction_mmhg is not None:
        params["bp_reduction_mmhg"] = request.bp_reduction_mmhg
    if request.weight_loss_kg is not None:
        params["weight_loss_kg"] = request.weight_loss_kg
    if request.ldl_reduction_mmol is not None:
        params["ldl_reduction_mmol"] = request.ldl_reduction_mmol

    results = {}

    # WHO non-lab + HR engine
    try:
        from src.whatif.engine import WHOHazardRatioEngine

        who_engine = WHOHazardRatioEngine()
        who_result = who_engine.simulate(patient_dict, request.interventions, params)
        results["who_hr_engine"] = {
            "baseline_risk": who_result.baseline_risk,
            "projected_risk": who_result.projected_risk,
            "risk_reduction_pct": who_result.risk_reduction_pct,
            "ci_low": who_result.ci_low,
            "ci_high": who_result.ci_high,
            "baseline_band": who_result.baseline_risk_band,
            "projected_band": who_result.projected_risk_band,
            "interventions": who_result.interventions_applied,
        }
    except Exception as e:
        results["who_hr_engine"] = {"error": str(e)}

    # NHANES Cox engine
    if _nhanes_cox is not None:
        try:
            from src.whatif.engine import NHANESCoxEngine

            cox_engine = NHANESCoxEngine(_nhanes_cox)
            cox_result = cox_engine.simulate(patient_dict, request.interventions, params)
            results["nhanes_cox_engine"] = {
                "baseline_risk": cox_result.baseline_risk,
                "projected_risk": cox_result.projected_risk,
                "risk_reduction_pct": cox_result.risk_reduction_pct,
                "baseline_band": cox_result.baseline_risk_band,
                "projected_band": cox_result.projected_risk_band,
                "interventions": cox_result.interventions_applied,
            }
        except Exception as e:
            results["nhanes_cox_engine"] = {"error": str(e)}

    return results


def _lookup_who(age: int, sex: str, sbp: float, smoking: bool, bmi: float) -> dict:
    from src.data.who_chart import who_cvd_risk

    risk = who_cvd_risk(age, sex, sbp, smoking, bmi=bmi)
    if risk is None:
        raise HTTPException(400, f"Age {age} outside WHO chart range (40+)")
    return {
        "risk_10yr": risk,
        "risk_percent": f"{risk * 100:.0f}%",
        "risk_band": "Low" if risk < 0.05 else "Moderate" if risk < 0.10 else "High" if risk < 0.20 else "Very High",
        "bmi": bmi,
        "source": "WHO 2019 CVD Non-Laboratory Risk Chart (South Asia)",
    }


@app.get("/api/who/{age}/{sex}/{sbp}/{smoking}")
async def who_chart_lookup(
    age: int,
    sex: str,
    sbp: float,
    smoking: bool,
    bmi: float = Query(25.0, ge=10.0, le=80.0, description="BMI (kg/m²)"),
):
    """Official WHO 2019 non-laboratory South Asia CVD risk chart lookup."""
    return _lookup_who(age, sex, sbp, smoking, bmi)


@app.get("/api/who/{age}/{sex}/{sbp}/{smoking}/{bmi_or_legacy}")
async def who_chart_lookup_compat(
    age: int,
    sex: str,
    sbp: float,
    smoking: bool,
    bmi_or_legacy: str,
    bmi: Optional[float] = Query(None, ge=10.0, le=80.0),
):
    """
    Backward-compatible WHO lookup route.
    Accepts either numeric BMI as the 5th path segment or ?bmi= query parameter.
    """
    resolved_bmi = bmi if bmi is not None else 25.0
    if bmi is None:
        try:
            val = float(bmi_or_legacy)
            if val >= 10.0:
                resolved_bmi = val
        except ValueError:
            pass
    return _lookup_who(age, sex, sbp, smoking, resolved_bmi)


@app.get("/api/genetics")
async def genetics_audit():
    """PRS ancestry comparison and bias audit results."""
    for name in ("prs_comparison.json", "genetics_audit.json"):
        results_path = ARTIFACTS_DIR / name
        if results_path.exists():
            data = json.loads(results_path.read_text())
            if "cohens_d" in data and "bias_severity" not in data:
                from src.genetics.ancestry_audit import _classify_bias, _recommendation

                d = abs(float(data["cohens_d"]))
                data["bias_severity"] = _classify_bias(d)
                data["recommendation"] = _recommendation(d)
            return data
    return {"status": "not_yet_computed", "message": "Run the genomics pipeline first"}


@app.get("/api/comparison")
async def model_comparison():
    """Pre-computed model comparison and validation results."""
    comp_path = ARTIFACTS_DIR / "model_comparison.json"
    val_path = ARTIFACTS_DIR / "validation_results.json"

    if not comp_path.exists() and not val_path.exists():
        return {"status": "not_yet_computed", "message": "Run the validation pipeline first"}

    data = json.loads(comp_path.read_text()) if comp_path.exists() else {}
    if val_path.exists():
        val = json.loads(val_path.read_text())
        data["validation_details"] = {
            "n_total": val.get("n_total"),
            "n_10yr_eval": val.get("n_10yr_eval"),
            "n_events_10yr": val.get("n_events_10yr"),
            "discrimination": val.get("discrimination"),
            "calibration": val.get("calibration"),
            "dca": val.get("dca"),
            "nri": val.get("nri"),
            "fairness": val.get("fairness"),
        }
        if "lasi_prevalent_check" in val and "lasi_prevalent_check" not in data:
            data["lasi_prevalent_check"] = val["lasi_prevalent_check"]
    return data


if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path == "api":
            raise HTTPException(404, "API endpoint not found")
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
