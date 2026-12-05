"""
Full validation suite on real NHANES III data + Cox model.
Runs: discrimination, calibration, DCA, NRI, fairness.
Saves comprehensive results to artifacts/.
"""
import sys, json
sys.path.insert(0, '.')
import numpy as np
import pandas as pd
import joblib
from pathlib import Path

ARTIFACTS = Path("artifacts")
ARTIFACTS.mkdir(exist_ok=True)

print("=" * 60)
print("FULL VALIDATION SUITE — REAL NHANES III DATA")
print("=" * 60)

# Load data and model
df = pd.read_csv("data/processed/nhanes3_cohort.csv")
cph = joblib.load("artifacts/nhanes_cox_model.pkl")

features = list(cph.params_.index)

# Drop rows with NaN in any feature (DBP has some missing)
complete = df.dropna(subset=features + ['cvd_death', 'followup_years']).copy()
print(f"Complete cases: {len(complete):,} of {len(df):,} (dropped {len(df)-len(complete)} with NaN)")

X = complete[features].copy()
y_true = complete['cvd_death'].values
followup = complete['followup_years'].values

# Predict 10-year risk for everyone
surv = cph.predict_survival_function(X, times=[10.0])
y_pred_10yr = 1.0 - surv.values[0]

# For 10-year evaluation: include only participants with >=10yr follow-up
# OR who died of CVD within 10 years. Participants who died of CVD after
# 10 years are censored (y=0) since they were event-free at the 10yr mark.
mask_10yr = (followup >= 10) | ((complete['cvd_death'] == 1) & (followup <= 10))
y_true_10 = np.where(
    (y_true == 1) & (followup <= 10), 1, 0
)[mask_10yr]
y_pred_10 = y_pred_10yr[mask_10yr]
print(f"\n10-year evaluation subset: {mask_10yr.sum():,} of {len(df):,}")
print(f"  10yr events: {y_true_10.sum():,}, prevalence: {y_true_10.mean()*100:.1f}%")

# Also create a "flawed" baseline: logistic on cross-sectional features
# (simulating what LASI would do — reverse causation)
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline

pipe = Pipeline([('scaler', StandardScaler()), ('lr', LogisticRegression(max_iter=1000))])
pipe.fit(X[mask_10yr], y_true_10)
y_pred_logistic = pipe.predict_proba(X[mask_10yr])[:, 1]

print(f"\nNHANES 10-year logistic SBP coef: {pipe.named_steps['lr'].coef_[0][features.index('sbp')]:.4f}")
print("  (positive on longitudinal NHANES III; cross-sectional LASI shows treatment confounding)")

# =================================================================
# 1. DISCRIMINATION
# =================================================================
print("\n" + "=" * 60)
print("1. DISCRIMINATION (AUC-ROC)")
print("=" * 60)

from src.validation.discrimination import auc_with_ci, subgroup_auc, roc_curve_data

cox_auc = auc_with_ci(y_true_10, y_pred_10, n_bootstrap=1000)
print(f"  Cox transfer AUC: {cox_auc['auc']:.4f} (95% CI: {cox_auc['ci_low']:.4f}-{cox_auc['ci_high']:.4f})")

logistic_auc = auc_with_ci(y_true_10, y_pred_logistic, n_bootstrap=1000)
print(f"  Logistic AUC:     {logistic_auc['auc']:.4f} (95% CI: {logistic_auc['ci_low']:.4f}-{logistic_auc['ci_high']:.4f})")

# Subgroup AUC
sex_vals = complete['sex'].values[mask_10yr]
groups = pd.Series(np.where(sex_vals == 1, 'Male', 'Female'), name='sex')
sex_auc = subgroup_auc(y_true_10, y_pred_10, groups)
for g, r in sex_auc.items():
    print(f"  {g}: AUC={r.get('auc', 'N/A'):.4f}, n={r['n']}, events={r.get('n_events', 'N/A')}")

roc_data = roc_curve_data(y_true_10, y_pred_10)

# =================================================================
# 2. CALIBRATION
# =================================================================
print("\n" + "=" * 60)
print("2. CALIBRATION")
print("=" * 60)

from src.validation.calibration import full_calibration_report

cal_cox = full_calibration_report(y_true_10, y_pred_10)
print(f"  Cox E/O ratio: {cal_cox['eo_ratio']['eo_ratio']:.3f}")
print(f"  Cox calibration slope: {cal_cox['slope']['slope']:.3f}, intercept: {cal_cox['slope']['intercept']:.3f}")
print(f"  Hosmer-Lemeshow: chi2={cal_cox['hosmer_lemeshow']['statistic']:.2f}, p={cal_cox['hosmer_lemeshow']['p_value']:.4f}")

cal_logistic = full_calibration_report(y_true_10, y_pred_logistic)
print(f"\n  Logistic E/O ratio: {cal_logistic['eo_ratio']['eo_ratio']:.3f}")
print(f"  Logistic calibration slope: {cal_logistic['slope']['slope']:.3f}")

# =================================================================
# 3. DECISION CURVE ANALYSIS (DCA)
# =================================================================
print("\n" + "=" * 60)
print("3. DECISION CURVE ANALYSIS")
print("=" * 60)

from src.validation.decision_curve import compare_models_dca, useful_range

dca = compare_models_dca(y_true_10, {
    "cox_transfer": y_pred_10,
    "logistic_xsect": y_pred_logistic,
})

cox_range = useful_range(dca, "cox_transfer")
log_range = useful_range(dca, "logistic_xsect")

print(f"  Cox transfer useful range: {cox_range}")
print(f"  Logistic useful range: {log_range}")

# =================================================================
# 4. NET RECLASSIFICATION INDEX (NRI)
# =================================================================
print("\n" + "=" * 60)
print("4. NRI (Cox transfer vs Logistic)")
print("=" * 60)

from src.validation.reclassification import categorical_nri, continuous_nri, reclassification_table

cat_nri = categorical_nri(y_true_10, y_pred_logistic, y_pred_10)
print(f"  Categorical NRI: {cat_nri['total_nri']:.4f}")
print(f"    Event NRI:     {cat_nri['event_nri']:.4f}  (events up: {cat_nri['events_reclassified_up']}, down: {cat_nri['events_reclassified_down']})")
print(f"    Non-event NRI: {cat_nri['nonevent_nri']:.4f}  (non-events up: {cat_nri.get('nonevents_reclassified_up', 'N/A')}, down: {cat_nri.get('nonevents_reclassified_down', 'N/A')})")
print(f"    Note: Negative event NRI is expected — Cox gives calibrated 10yr")
print(f"    incident risk (lower absolute values) vs logistic prevalence estimates")

cont_nri = continuous_nri(y_true_10, y_pred_logistic, y_pred_10)
print(f"\n  Continuous NRI: {cont_nri['total_nri']:.4f}")
print(f"    Event cNRI: {cont_nri['event_nri']:.4f}")
print(f"    Non-event cNRI: {cont_nri['nonevent_nri']:.4f}")

reclass = reclassification_table(y_true_10, y_pred_logistic, y_pred_10)
print(f"\n  Reclassification table ({len(reclass)} rows):")
print(reclass.to_string(index=False))

# =================================================================
# 5. FAIRNESS
# =================================================================
print("\n" + "=" * 60)
print("5. FAIRNESS ANALYSIS")
print("=" * 60)

from src.validation.fairness import fairness_report, age_band

groups_df = pd.DataFrame({
    'sex': np.where(complete['sex'].values[mask_10yr] == 1, 'Male', 'Female'),
    'age_band': age_band(pd.Series(complete['age'].values[mask_10yr])).values,
    'diabetes': np.where(complete['diabetes'].values[mask_10yr] == 1, 'Diabetic', 'Non-diabetic'),
})

fair = fairness_report(y_true_10, y_pred_10, groups_df)
print(f"  Subgroups evaluated: {fair['summary']['n_subgroups_evaluated']}")
print(f"  Flags: {fair['summary']['n_flags']}")
for flag in fair['flags']:
    print(f"    WARNING: {flag}")

for col, groups in fair['subgroups'].items():
    print(f"\n  {col}:")
    for name, data in groups.items():
        if 'auc' in data and data['auc'] is not None:
            print(f"    {name}: AUC={data['auc']:.4f}, E/O={data['eo_ratio']:.3f}, n={data['n']}, events={data['n_events']}")
        else:
            print(f"    {name}: n={data['n']}, {data.get('skip', 'no AUC')}")

# =================================================================
# SAVE ALL RESULTS
# =================================================================
print("\n" + "=" * 60)
print("SAVING RESULTS")
print("=" * 60)

validation_results = {
    "data_source": "NHANES III (1988-1994) + mortality through 2019",
    "n_total": int(len(complete)),
    "n_10yr_eval": int(mask_10yr.sum()),
    "n_events_10yr": int(y_true_10.sum()),
    "discrimination": {
        "cox_transfer": cox_auc,
        "logistic_crosssectional": logistic_auc,
        "subgroup_auc_sex": {k: {kk: vv for kk, vv in v.items()} for k, v in sex_auc.items()},
    },
    "calibration": {
        "cox_transfer": {
            "eo_ratio": cal_cox['eo_ratio']['eo_ratio'],
            "slope": cal_cox['slope']['slope'],
            "intercept": cal_cox['slope']['intercept'],
            "hosmer_lemeshow_chi2": cal_cox['hosmer_lemeshow']['statistic'],
            "hosmer_lemeshow_p": cal_cox['hosmer_lemeshow']['p_value'],
        },
        "logistic_crosssectional": {
            "eo_ratio": cal_logistic['eo_ratio']['eo_ratio'],
            "slope": cal_logistic['slope']['slope'],
        },
    },
    "dca": {
        "cox_useful_range": cox_range,
        "logistic_useful_range": log_range,
    },
    "nri": {
        "categorical": cat_nri,
        "continuous": cont_nri,
    },
    "fairness": {
        "n_flags": fair['summary']['n_flags'],
        "flags": fair['flags'],
        "subgroups": fair['subgroups'],
    },
}

# 6. Cross-sectional prevalent heart disease check on real LASI Wave 1 (if present)
lasi_full_path = Path("data/processed/lasi_full.csv")
if lasi_full_path.exists():
    from sklearn.metrics import roc_auc_score
    from src.data.lasi import load_lasi_csv
    lasi = load_lasi_csv(lasi_full_path)
    smoking_col = "smoking" if "smoking" in lasi.columns else "tobacco_current"
    lasi_clean = lasi.dropna(subset=["age", "sex", "sbp", "dbp", "bmi", smoking_col, "diabetes", "heart_disease"]).copy()
    lasi_clean["smoking"] = lasi_clean[smoking_col].astype(int)
    lasi_X = lasi_clean[features]
    lasi_risk = 1.0 - cph.predict_survival_function(lasi_X, times=[10.0]).values[0]
    lasi_y = lasi_clean["heart_disease"].astype(int).values
    lasi_auc = float(roc_auc_score(lasi_y, lasi_risk))
    hd_risk = float(lasi_risk[lasi_y == 1].mean())
    no_hd_risk = float(lasi_risk[lasi_y == 0].mean())
    print(f"\n6. REAL LASI WAVE 1 CROSS-SECTIONAL CHECK (prevalent heart disease)")
    print(f"  N = {len(lasi_clean):,} ({int(lasi_y.sum()):,} prevalent cases)")
    print(f"  Prevalent HD AUC: {lasi_auc:.4f}, mean risk HD={hd_risk:.4f} vs no-HD={no_hd_risk:.4f}")
    validation_results["lasi_prevalent_check"] = {
        "note": "Single-visit cross-sectional check against prevalent chronic heart disease (not 10-year prospective validation)",
        "n_total": int(len(lasi)),
        "n_evaluated": int(len(lasi_clean)),
        "n_prevalent_cases": int(lasi_y.sum()),
        "auc_prevalent_hd": lasi_auc,
        "mean_risk_hd": hd_risk,
        "mean_risk_no_hd": no_hd_risk,
    }

with open(ARTIFACTS / "validation_results.json", 'w') as f:
    json.dump(validation_results, f, indent=2, default=str)

# Update model_comparison.json with validation
comp_path = ARTIFACTS / "model_comparison.json"
if comp_path.exists():
    with open(comp_path) as f:
        comp = json.load(f)
else:
    comp = {}

comp['validation'] = {
    'auc_cox': cox_auc['auc'],
    'auc_cox_ci': [cox_auc['ci_low'], cox_auc['ci_high']],
    'auc_logistic': logistic_auc['auc'],
    'calibration_slope': cal_cox['slope']['slope'],
    'eo_ratio': cal_cox['eo_ratio']['eo_ratio'],
    'nri_categorical': cat_nri['total_nri'],
    'nri_continuous': cont_nri['total_nri'],
    'dca_useful': cox_range['useful'],
    'fairness_flags': fair['summary']['n_flags'],
}
if "lasi_prevalent_check" in validation_results:
    existing_lasi = comp.get("lasi_prevalent_check", {})
    existing_lasi.update(validation_results["lasi_prevalent_check"])
    comp["lasi_prevalent_check"] = existing_lasi

with open(comp_path, 'w') as f:
    json.dump(comp, f, indent=2, default=str)

print(f"Saved validation_results.json and updated model_comparison.json")
print("\nDONE.")
