"""
Train Cox PH model on real NHANES III cohort and save artifacts.
"""
import sys
sys.path.insert(0, '.')
import numpy as np
import pandas as pd
import joblib
from pathlib import Path
from lifelines import CoxPHFitter

PROCESSED = Path("data/processed")
ARTIFACTS = Path("artifacts")
ARTIFACTS.mkdir(parents=True, exist_ok=True)

print("Loading real NHANES III cohort...")
df = pd.read_csv(PROCESSED / "nhanes3_cohort.csv")
print(f"Cohort: {len(df):,} rows, {df['cvd_death'].sum():,} CVD deaths")

features = ['age', 'sex', 'sbp', 'dbp', 'bmi', 'smoking', 'diabetes']
duration_col = 'followup_years'
event_col = 'cvd_death'

cox_df = df[features + [duration_col, event_col]].dropna()
print(f"Complete cases for Cox: {len(cox_df):,}")

print("\nFitting Cox PH model...")
cph = CoxPHFitter(penalizer=0.01)
cph.fit(cox_df, duration_col=duration_col, event_col=event_col)

print("\n" + "=" * 60)
print("COX MODEL RESULTS (REAL NHANES III DATA)")
print("=" * 60)
cph.print_summary()

print(f"\nConcordance index: {cph.concordance_index_:.4f}")

print("\nKey hazard ratios:")
for feat in features:
    hr = np.exp(cph.params_[feat])
    ci_lo = np.exp(cph.confidence_intervals_.loc[feat, '95% lower-bound'])
    ci_hi = np.exp(cph.confidence_intervals_.loc[feat, '95% upper-bound'])
    sig = "*" if cph.summary.loc[feat, 'p'] < 0.05 else ""
    print(f"  {feat:12s}: HR={hr:.4f} (95% CI: {ci_lo:.4f}-{ci_hi:.4f}) {sig}")

sbp_hr = np.exp(cph.params_['sbp'])
print(f"\nSBP HR = {sbp_hr:.4f} — {'POSITIVE (correct direction!)' if sbp_hr > 1 else 'NEGATIVE (reverse causation NOT fixed!)'}")

# Save model
model_path = ARTIFACTS / "nhanes_cox_model.pkl"
joblib.dump(cph, model_path)
print(f"\nSaved Cox model to {model_path}")

# Also save the comparison metrics
metrics = {
    "concordance": float(cph.concordance_index_),
    "n_subjects": int(len(cox_df)),
    "n_events": int(cox_df[event_col].sum()),
    "median_followup_years": float(cox_df[duration_col].median()),
    "features": features,
    "hazard_ratios": {f: float(np.exp(cph.params_[f])) for f in features},
    "data_source": "NHANES III (1988-1994) with mortality follow-up through 2019",
}

import json
metrics_path = ARTIFACTS / "model_comparison.json"
with open(metrics_path, 'w') as f:
    json.dump(metrics, f, indent=2)
print(f"Saved metrics to {metrics_path}")

# Quick 10-year risk prediction test
print("\n" + "=" * 60)
print("TEST: 10-year risk predictions")
print("=" * 60)

test_patients = [
    {"age": 55, "sex": 1, "sbp": 140, "dbp": 90, "bmi": 28, "smoking": 1, "diabetes": 0},
    {"age": 55, "sex": 1, "sbp": 120, "dbp": 80, "bmi": 25, "smoking": 0, "diabetes": 0},
    {"age": 70, "sex": 0, "sbp": 160, "dbp": 95, "bmi": 30, "smoking": 1, "diabetes": 1},
    {"age": 45, "sex": 0, "sbp": 110, "dbp": 70, "bmi": 22, "smoking": 0, "diabetes": 0},
]

for i, p in enumerate(test_patients):
    pdf = pd.DataFrame([p])[features]
    surv = cph.predict_survival_function(pdf, times=[10.0])
    risk_10yr = 1.0 - surv.values[0, 0]
    desc = f"age={p['age']}, {'M' if p['sex']==1 else 'F'}, SBP={p['sbp']}, smoke={'Y' if p['smoking'] else 'N'}, DM={'Y' if p['diabetes'] else 'N'}"
    print(f"  Patient {i+1} ({desc}): 10yr CVD risk = {risk_10yr*100:.1f}%")
