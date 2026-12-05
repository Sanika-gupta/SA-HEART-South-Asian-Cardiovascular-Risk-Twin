"""
Sensitivity analysis: exclude participants with pre-existing CVD at baseline.

WHO charts and standard risk models (Framingham, SCORE) are derived from
CVD-free populations. This checks whether our results hold when we follow
the same approach.

Compares: full cohort vs CVD-free cohort (C-index, SBP HR, 10yr AUC).
Also tests diabetes definition with and without glucose >= 126.
"""
import sys, json
sys.path.insert(0, '.')
import numpy as np
import pandas as pd
import joblib
from pathlib import Path
from lifelines import CoxPHFitter

RAW = Path("data/raw")
ARTIFACTS = Path("artifacts")


def parse_preexisting_cvd(adult_path):
    """Parse pre-existing CVD from NHANES III adult questionnaire.

    HAC1C (pos 1467): Doctor told congestive heart failure (1=yes, 2=no)
    HAC1D (pos 1468): Doctor ever told you had stroke (1=yes, 2=no)
    HAF10 (pos 1648): Doctor ever told you had heart attack (1=yes, 2=no)
    """
    colspecs = [
        (0, 5),        # SEQN
        (1466, 1467),  # HAC1C: heart failure
        (1467, 1468),  # HAC1D: stroke
        (1647, 1648),  # HAF10: heart attack
    ]
    names = ['seqn', 'heart_failure', 'stroke', 'heart_attack']

    df = pd.read_fwf(adult_path, colspecs=colspecs, names=names, header=None)
    for c in df.columns:
        df[c] = pd.to_numeric(df[c], errors='coerce')

    # 1 = yes, 2 = no -> convert to binary
    for c in ['heart_failure', 'stroke', 'heart_attack']:
        df[c] = (df[c] == 1).astype(int)

    df['preexisting_cvd'] = ((df['heart_failure'] == 1) |
                              (df['stroke'] == 1) |
                              (df['heart_attack'] == 1)).astype(int)

    print(f"Pre-existing CVD parsed: {len(df):,} rows")
    print(f"  Heart failure: {df['heart_failure'].sum():,}")
    print(f"  Stroke: {df['stroke'].sum():,}")
    print(f"  Heart attack: {df['heart_attack'].sum():,}")
    print(f"  Any pre-existing CVD: {df['preexisting_cvd'].sum():,}")

    return df[['seqn', 'preexisting_cvd', 'heart_failure', 'stroke', 'heart_attack']]


def parse_lab_for_diabetes(lab_path):
    """Parse lab data for the diabetes sensitivity check."""
    colspecs = [
        (0, 5),        # SEQN
        (1757, 1760),  # SGP (glucose)
        (1860, 1864),  # GHP (glycated hemoglobin / HbA1c)
    ]
    names = ['seqn', 'glucose', 'hba1c']

    df = pd.read_fwf(lab_path, colspecs=colspecs, names=names, header=None)
    for c in df.columns:
        df[c] = pd.to_numeric(df[c], errors='coerce')

    MISSING_CODES = {888, 8888, 88888}
    for c in ['glucose', 'hba1c']:
        df[c] = df[c].where(~df[c].isin(MISSING_CODES))

    return df


def parse_diabetes_sr(adult_path):
    """Parse self-reported diabetes."""
    colspecs = [
        (0, 5),        # SEQN
        (1560, 1561),  # HAD1: doctor told diabetes
    ]
    names = ['seqn', 'had1_diabetes']

    df = pd.read_fwf(adult_path, colspecs=colspecs, names=names, header=None)
    for c in df.columns:
        df[c] = pd.to_numeric(df[c], errors='coerce')
    df['diabetes_sr'] = (df['had1_diabetes'] == 1).astype(int)
    return df[['seqn', 'diabetes_sr']]


def run_cox_analysis(cohort, features, label=""):
    """Train Cox model and return key metrics."""
    complete = cohort.dropna(subset=features + ['cvd_death', 'followup_years']).copy()

    cph = CoxPHFitter(penalizer=0.01)
    cph.fit(
        complete[features + ['cvd_death', 'followup_years']],
        duration_col='followup_years',
        event_col='cvd_death',
    )

    concordance = cph.concordance_index_

    sbp_hr = np.exp(cph.params_['sbp'])
    sbp_p = cph.summary.loc['sbp', 'p']

    # 10-year AUC
    from sklearn.metrics import roc_auc_score
    X = complete[features]
    followup = complete['followup_years'].values
    y_true = complete['cvd_death'].values

    surv = cph.predict_survival_function(X, times=[10.0])
    y_pred_10yr = 1.0 - surv.values[0]

    mask_10yr = (followup >= 10) | ((y_true == 1) & (followup <= 10))
    y_true_10 = np.where((y_true == 1) & (followup <= 10), 1, 0)[mask_10yr]
    y_pred_10 = y_pred_10yr[mask_10yr]

    auc = roc_auc_score(y_true_10, y_pred_10)

    print(f"\n{'='*60}")
    print(f"  {label}")
    print(f"{'='*60}")
    print(f"  N = {len(complete):,}, CVD deaths = {y_true.sum():,}")
    print(f"  10yr eval: N = {mask_10yr.sum():,}, events = {y_true_10.sum():,}")
    print(f"  C-index:    {concordance:.4f}")
    print(f"  SBP HR:     {sbp_hr:.4f} (p = {sbp_p:.2e})")
    print(f"  10yr AUC:   {auc:.4f}")

    return {
        'n': int(len(complete)),
        'cvd_deaths': int(y_true.sum()),
        'n_10yr_eval': int(mask_10yr.sum()),
        'events_10yr': int(y_true_10.sum()),
        'concordance': float(concordance),
        'sbp_hr': float(sbp_hr),
        'sbp_p': float(sbp_p),
        'auc_10yr': float(auc),
    }


if __name__ == "__main__":
    print("=" * 60)
    print("SENSITIVITY ANALYSIS")
    print("=" * 60)

    # Load existing cohort
    cohort = pd.read_csv("data/processed/nhanes3_cohort.csv")
    features = ['age', 'sex', 'sbp', 'dbp', 'bmi', 'smoking', 'diabetes']

    # Parse pre-existing CVD
    adult_path = RAW / "adult.dat"

    # Need SEQN to merge — re-parse from exam
    from parse_nhanes3 import parse_exam
    exam = parse_exam(RAW / "exam.dat")

    # Get pre-existing CVD flags
    cvd_flags = parse_preexisting_cvd(adult_path)

    # Merge SEQN into cohort via exam (we need to reconstruct the merge chain)
    # Actually, the cohort lost SEQN. We need to re-create the merge.
    # Re-do the full parse to get SEQN.
    from parse_nhanes3 import parse_adult, parse_lab, parse_mortality

    exam_df = parse_exam(RAW / "exam.dat")
    adult_df = parse_adult(RAW / "adult.dat")
    lab_df = parse_lab(RAW / "lab.dat")
    mort_df = parse_mortality(RAW / "mortality.dat")

    merged = exam_df.merge(adult_df, on='seqn', how='inner')
    merged = merged.merge(lab_df, on='seqn', how='inner')
    merged = merged.merge(mort_df[['seqn', 'cvd_death', 'dead', 'followup_years']], on='seqn', how='inner')
    merged = merged.merge(cvd_flags, on='seqn', how='left')

    # Apply same filters as parse_nhanes3.py (default diabetes = SR + HbA1c >= 6.5%)
    merged = merged[merged['age'] >= 40].copy()
    merged['sex'] = (merged['sex'] == 1).astype(int)
    merged['diabetes'] = (
        (merged['diabetes_sr'] == 1) |
        (merged['hba1c'] >= 6.5)
    ).astype(int)
    merged = merged.dropna(subset=['sbp', 'bmi', 'followup_years'])
    merged['diabetes'] = merged['diabetes'].fillna(0).astype(int)
    merged['smoking'] = merged['smoking'].fillna(0).astype(int)
    merged['preexisting_cvd'] = merged['preexisting_cvd'].fillna(0).astype(int)
    merged = merged[merged['followup_years'] > 0]

    print(f"\nFull cohort: {len(merged):,}")
    print(f"Pre-existing CVD: {merged['preexisting_cvd'].sum():,} ({merged['preexisting_cvd'].mean()*100:.1f}%)")

    # ============================================================
    # Analysis 1: Full cohort (new default: SR + HbA1c >= 6.5%)
    # ============================================================
    result_full = run_cox_analysis(merged, features, "FULL COHORT (default: SR + HbA1c >= 6.5%)")

    # ============================================================
    # Analysis 2: Exclude pre-existing CVD
    # ============================================================
    cvd_free = merged[merged['preexisting_cvd'] == 0].copy()
    print(f"\nCVD-free cohort: {len(cvd_free):,}")
    result_cvdfree = run_cox_analysis(cvd_free, features, "CVD-FREE COHORT (sensitivity)")

    # ============================================================
    # Analysis 3: Sensitivity check adding non-fasting serum glucose >= 126
    # ============================================================
    merged_with_glucose = merged.copy()
    merged_with_glucose['diabetes'] = (
        (merged_with_glucose['diabetes_sr'] == 1) |
        (merged_with_glucose['glucose'] >= 126) |
        (merged_with_glucose['hba1c'] >= 6.5)
    ).astype(int)
    merged_with_glucose['diabetes'] = merged_with_glucose['diabetes'].fillna(0).astype(int)

    n_diab_default = merged['diabetes'].sum()
    n_diab_with_gluc = merged_with_glucose['diabetes'].sum()
    print(f"\nDiabetes counts: default (SR+HbA1c)={n_diab_default:,}, with serum glucose={n_diab_with_gluc:,} (diff: {n_diab_with_gluc - n_diab_default:,})")

    result_with_glucose = run_cox_analysis(merged_with_glucose, features, "DIABETES SENSITIVITY (+ serum glucose >= 126)")

    # ============================================================
    # Combined: CVD-free + serum glucose diabetes
    # ============================================================
    cvd_free_with_glucose = merged_with_glucose[merged_with_glucose['preexisting_cvd'] == 0].copy()
    result_combined = run_cox_analysis(cvd_free_with_glucose, features, "CVD-FREE + serum glucose >= 126")

    # ============================================================
    # Summary table
    # ============================================================
    print("\n" + "=" * 60)
    print("SUMMARY TABLE")
    print("=" * 60)

    header = f"{'Analysis':<38} {'N':>7} {'Events':>7} {'C-index':>8} {'SBP HR':>8} {'AUC':>7}"
    print(header)
    print("-" * len(header))

    for name, r in [
        ("Full cohort (SR+HbA1c default)", result_full),
        ("CVD-free (SR+HbA1c)", result_cvdfree),
        ("Full cohort (+ glucose >= 126)", result_with_glucose),
        ("CVD-free (+ glucose >= 126)", result_combined),
    ]:
        print(f"{name:<38} {r['n']:>7,} {r['events_10yr']:>7,} {r['concordance']:>8.4f} {r['sbp_hr']:>8.4f} {r['auc_10yr']:>7.4f}")

    # Save results
    sensitivity = {
        'full_cohort': result_full,
        'cvd_free': result_cvdfree,
        'with_glucose_diabetes': result_with_glucose,
        'cvd_free_with_glucose_diabetes': result_combined,
        'preexisting_cvd_count': int(merged['preexisting_cvd'].sum()),
        'diabetes_without_glucose': int(n_diab_default),
        'diabetes_with_glucose': int(n_diab_with_gluc),
    }

    with open(ARTIFACTS / "sensitivity_analysis.json", 'w') as f:
        json.dump(sensitivity, f, indent=2)

    print(f"\nSaved to artifacts/sensitivity_analysis.json")
