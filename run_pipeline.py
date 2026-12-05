"""
Master pipeline — runs the entire CAD PulseDigitalTwin analysis end-to-end.

Usage: python run_pipeline.py [--data-dir DATA] [--skip-download] [--synthetic-lasi]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def main():
    parser = argparse.ArgumentParser(description="CAD PulseDigitalTwin Pipeline")
    parser.add_argument("--data-dir", default="data", help="Data directory")
    parser.add_argument("--artifacts-dir", default="artifacts", help="Model artifacts directory")
    parser.add_argument("--skip-download", action="store_true", help="Skip NHANES download")
    parser.add_argument("--synthetic-lasi", action="store_true", default=False, help="Use synthetic LASI data (default: use real data)")
    parser.add_argument("--lasi-path", type=str, default=None, help="Path to real LASI data")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    artifacts_dir = Path(args.artifacts_dir)
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    # ================================================================
    # PHASE 1: DATA
    # ================================================================
    print("\n" + "=" * 70)
    print("PHASE 1: DATA PIPELINES")
    print("=" * 70)

    # 1A: NHANES III
    print("\n--- 1A: NHANES III Longitudinal Data ---")
    from src.data.nhanes import run_nhanes_pipeline
    nhanes_cohort = run_nhanes_pipeline(data_dir)

    # 1B: LASI
    print("\n--- 1B: LASI Wave 1 ---")
    from src.data.lasi import run_lasi_pipeline
    lasi_full, lasi_train, lasi_test = run_lasi_pipeline(
        data_dir,
        lasi_path=args.lasi_path,
        use_synthetic=args.synthetic_lasi,
    )

    # 1C: WHO Chart validation
    print("\n--- 1C: WHO 2019 CVD Risk Chart ---")
    from src.data.who_chart import validate_chart
    who_valid = validate_chart()
    print(f"  Chart entries: {who_valid['chart_entries']}")
    print(f"  All monotonic: {who_valid['all_ok']}")
    if not who_valid["all_ok"]:
        for issue in who_valid["issues"]:
            print(f"    ! {issue}")

    # ================================================================
    # PHASE 2: MODELS
    # ================================================================
    print("\n" + "=" * 70)
    print("PHASE 2: MODEL TRAINING")
    print("=" * 70)

    # 2A: NHANES Cox model (THE KEY FIX)
    print("\n--- 2A: NHANES Cox Proportional Hazards ---")
    from src.models.nhanes_cox import run_nhanes_model_pipeline
    cox_results = run_nhanes_model_pipeline(nhanes_cohort, artifacts_dir)
    cph = cox_results["model"]

    # 2B: LASI logistic (for comparison)
    print("\n--- 2B: LASI Logistic Regression ---")
    from src.models.lasi_model import train_lasi_logistic, evaluate_lasi_model, save_lasi_model

    # Map LASI features to match NHANES naming
    lasi_features_available = [f for f in [
        "age", "sex", "sbp", "dbp", "bmi", "diabetes", "tobacco_current",
        "vigorous_activity", "moderate_activity", "family_hx_heart",
    ] if f in lasi_train.columns]

    lasi_pipeline, lasi_features = train_lasi_logistic(lasi_train, lasi_features_available)
    lasi_eval = evaluate_lasi_model(lasi_pipeline, lasi_test, lasi_features)
    print(f"  LASI test AUC: {lasi_eval['test_auc']:.4f}")
    save_lasi_model(lasi_pipeline, lasi_features, artifacts_dir)

    # 2C: Transfer NHANES to LASI
    print("\n--- 2C: NHANES Transfer to LASI ---")
    from src.models.transfer import transfer_risk, compare_directions

    # Map LASI columns to match NHANES features
    lasi_for_transfer = lasi_test.rename(columns={"tobacco_current": "smoking"}).copy()
    if "smoking" not in lasi_for_transfer.columns and "tobacco_current" in lasi_test.columns:
        lasi_for_transfer["smoking"] = lasi_test["tobacco_current"]
    if "smoking" not in lasi_for_transfer.columns:
        lasi_for_transfer["smoking"] = 0

    lasi_target_prev = lasi_full["heart_disease"].mean() if "heart_disease" in lasi_full.columns else 0.07
    transfer_df = transfer_risk(cph, lasi_for_transfer, target_prevalence=lasi_target_prev)
    print(f"  Transferred risk: mean={transfer_df['nhanes_risk_10yr'].mean():.4f}")
    print(f"  Risk bands: {transfer_df['nhanes_risk_band'].value_counts().to_dict()}")

    # Compare directions
    if "heart_disease" in lasi_test.columns:
        lasi_preds = lasi_eval["predictions"]
        direction = compare_directions(
            pd.Series(lasi_preds),
            transfer_df["nhanes_risk_10yr"],
            lasi_test["sbp"],
        )
        print(f"\n  SBP-Risk Correlation:")
        print(f"    LASI model:    r={direction['lasi_sbp_correlation']:.4f} ({direction['lasi_direction']})")
        print(f"    NHANES transfer: r={direction['nhanes_sbp_correlation']:.4f} ({direction['nhanes_direction']})")

    # ================================================================
    # PHASE 3: VALIDATION
    # ================================================================
    print("\n" + "=" * 70)
    print("PHASE 3: VALIDATION")
    print("=" * 70)

    if "heart_disease" in lasi_test.columns:
        y_true = lasi_test["heart_disease"].values
        nhanes_preds = transfer_df["nhanes_risk_10yr"].values
        lasi_preds_arr = np.array(lasi_preds)

        # Discrimination
        print("\n--- 3A: Discrimination (AUC) ---")
        from src.validation.discrimination import auc_with_ci
        nhanes_auc = auc_with_ci(y_true, nhanes_preds)
        lasi_auc = auc_with_ci(y_true, lasi_preds_arr)
        age_preds = lasi_test["age"].values / 90.0
        age_auc = auc_with_ci(y_true, age_preds)

        print(f"  Age-only AUC:      {age_auc['auc']:.4f} [{age_auc['ci_low']:.4f}-{age_auc['ci_high']:.4f}]")
        print(f"  LASI logistic AUC: {lasi_auc['auc']:.4f} [{lasi_auc['ci_low']:.4f}-{lasi_auc['ci_high']:.4f}]")
        print(f"  NHANES transfer AUC: {nhanes_auc['auc']:.4f} [{nhanes_auc['ci_low']:.4f}-{nhanes_auc['ci_high']:.4f}]")

        # Calibration
        print("\n--- 3B: Calibration ---")
        from src.validation.calibration import full_calibration_report
        cal_nhanes = full_calibration_report(y_true, nhanes_preds)
        print(f"  NHANES transfer E/O: {cal_nhanes['eo_ratio']['eo_ratio']:.3f}")
        print(f"  NHANES transfer slope: {cal_nhanes['slope']['slope']:.3f}")

        # Decision Curve Analysis
        print("\n--- 3C: Decision Curve Analysis (DCA) ---")
        from src.validation.decision_curve import compare_models_dca, useful_range
        dca = compare_models_dca(y_true, {
            "age_only": age_preds,
            "lasi_logistic": lasi_preds_arr,
            "nhanes_transfer": nhanes_preds,
        })
        for model_name in ["age_only", "lasi_logistic", "nhanes_transfer"]:
            ur = useful_range(dca, model_name)
            if ur["useful"]:
                print(f"  {model_name}: useful at thresholds {ur['range_low']:.0%}-{ur['range_high']:.0%}")
            else:
                print(f"  {model_name}: NOT useful at any threshold")

        # NRI
        print("\n--- 3D: Net Reclassification Index (NRI) ---")
        from src.validation.reclassification import categorical_nri, continuous_nri
        cat_nri = categorical_nri(y_true, age_preds, nhanes_preds)
        cont_nri = continuous_nri(y_true, age_preds, nhanes_preds)
        print(f"  Categorical NRI (NHANES vs age-only): {cat_nri['total_nri']:.4f}")
        print(f"    Event NRI: {cat_nri['event_nri']:.4f}, Non-event NRI: {cat_nri['nonevent_nri']:.4f}")
        print(f"  Continuous NRI: {cont_nri['total_nri']:.4f}")

        # Fairness
        print("\n--- 3E: Fairness Analysis ---")
        from src.validation.fairness import fairness_report, age_band
        groups = pd.DataFrame({
            "sex": lasi_test["sex"].map({0: "Female", 1: "Male"}),
            "age_band": age_band(lasi_test["age"]),
        })
        fairness = fairness_report(y_true, nhanes_preds, groups)
        print(f"  Subgroups evaluated: {fairness['summary']['n_subgroups_evaluated']}")
        print(f"  Flags: {fairness['summary']['n_flags']}")
        for flag in fairness["flags"]:
            print(f"    ! {flag}")

    # ================================================================
    # PHASE 4: MONOTONICITY
    # ================================================================
    print("\n" + "=" * 70)
    print("PHASE 4: MONOTONICITY CHECKS")
    print("=" * 70)

    from src.models.nhanes_cox import predict_single_patient
    from src.whatif.monotonic import run_all_monotonicity_checks

    def score_fn(patient):
        result = predict_single_patient(cph, patient)
        return result["risk_10yr"]

    mono_results = run_all_monotonicity_checks(score_fn)
    n_pass = sum(1 for r in mono_results if r["monotonic"])
    n_total = len(mono_results)
    print(f"\nMonotonicity: {n_pass}/{n_total} checks passed")

    # ================================================================
    # SAVE COMPARISON RESULTS
    # ================================================================
    print("\n" + "=" * 70)
    print("SAVING RESULTS")
    print("=" * 70)

    comparison = {
        "nhanes_cox": {
            "concordance": cox_results["evaluation"]["concordance"],
            "sbp_hr": cox_results["evaluation"]["sbp_hr"],
            "sbp_direction_correct": cox_results["evaluation"]["sbp_direction_correct"],
        },
        "monotonicity": {"passed": n_pass, "total": n_total},
    }

    if "heart_disease" in lasi_test.columns:
        comparison["discrimination"] = {
            "age_only_auc": age_auc,
            "lasi_logistic_auc": lasi_auc,
            "nhanes_transfer_auc": nhanes_auc,
        }
        comparison["nri"] = {"categorical": cat_nri, "continuous": cont_nri}

    with open(artifacts_dir / "model_comparison.json", "w") as f:
        json.dump(comparison, f, indent=2, default=str)

    print(f"\nResults saved to {artifacts_dir / 'model_comparison.json'}")
    print("\n" + "=" * 70)
    print("PIPELINE COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    main()
