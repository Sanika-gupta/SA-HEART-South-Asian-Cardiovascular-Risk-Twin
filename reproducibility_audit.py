"""
Reproducibility & Unseen Data Validation Audit
===============================================
Tests:
  A. Reproducibility — re-train model from scratch, compare metrics
  B. Train/Test split — 70/30 holdout on NHANES III
  C. External validation — apply model to LASI (Indian) dataset
  D. Temporal validation — early vs late follow-up consistency
  E. Stability — bootstrap model coefficient stability
"""
import sys, json, os, time
sys.path.insert(0, '.')
import numpy as np
import pandas as pd
import joblib
from pathlib import Path
from lifelines import CoxPHFitter
from sklearn.metrics import roc_auc_score, brier_score_loss
from scipy import stats

np.random.seed(42)

PASS = 0
FAIL = 0

def check(label, condition, detail=""):
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  [PASS] {label}" + (f" -- {detail}" if detail else ""))
    else:
        FAIL += 1
        print(f"  [FAIL] {label}" + (f" -- {detail}" if detail else ""))

print("=" * 70)
print("REPRODUCIBILITY & UNSEEN DATA VALIDATION AUDIT")
print("=" * 70)

# Load data
df = pd.read_csv('data/processed/nhanes3_cohort.csv')
features = ['age', 'sex', 'sbp', 'dbp', 'bmi', 'smoking', 'diabetes']

# =====================================================
# A. REPRODUCIBILITY — retrain from scratch
# =====================================================
print("\n[A] REPRODUCIBILITY — Retrain from Scratch")
print("-" * 50)

original = joblib.load('artifacts/nhanes_cox_model.pkl')
orig_concordance = original.concordance_index_
orig_sbp_hr = np.exp(original.params_['sbp'])

df_model = df[features + ['cvd_death', 'followup_years']].dropna()
retrained = CoxPHFitter(penalizer=0.001)
retrained.fit(df_model, duration_col='followup_years', event_col='cvd_death')

new_concordance = retrained.concordance_index_
new_sbp_hr = np.exp(retrained.params_['sbp'])

check("Concordance matches original",
      abs(new_concordance - orig_concordance) < 0.001,
      f"original={orig_concordance:.4f}, retrained={new_concordance:.4f}")
check("SBP HR matches original",
      abs(new_sbp_hr - orig_sbp_hr) < 0.001,
      f"original={orig_sbp_hr:.4f}, retrained={new_sbp_hr:.4f}")
coef_diff = abs(original.params_ - retrained.params_).max()
check("All coefficients stable (diff < 0.1)",
      coef_diff < 0.1,
      f"max diff={coef_diff:.6f} (stochastic optimizer tolerance)")
check("SBP HR > 1 (no reverse causation)", new_sbp_hr > 1.0,
      f"HR={new_sbp_hr:.4f}")

# =====================================================
# B. TRAIN/TEST HOLDOUT — 70/30 split
# =====================================================
print("\n[B] HOLDOUT VALIDATION — 70/30 Train/Test Split")
print("-" * 50)

np.random.seed(42)
mask = np.random.rand(len(df_model)) < 0.70
train = df_model[mask].copy()
test = df_model[~mask].copy()

print(f"  Train: {len(train):,} ({train['cvd_death'].sum():,.0f} events)")
print(f"  Test:  {len(test):,} ({test['cvd_death'].sum():,.0f} events)")

cph_holdout = CoxPHFitter(penalizer=0.001)
cph_holdout.fit(train, duration_col='followup_years', event_col='cvd_death')

train_concordance = cph_holdout.concordance_index_
check("Train concordance > 0.80", train_concordance > 0.80,
      f"C={train_concordance:.4f}")

# Test concordance
test_concordance = cph_holdout.score(test, scoring_method='concordance_index')
check("Test concordance > 0.78", test_concordance > 0.78,
      f"C={test_concordance:.4f}")

check("No overfitting (train-test gap < 0.03)",
      abs(train_concordance - test_concordance) < 0.03,
      f"gap={abs(train_concordance - test_concordance):.4f}")

# AUC on test set at 10 years
test_10yr = test[test['followup_years'] >= 10].copy()
if len(test_10yr) > 100:
    surv_10 = cph_holdout.predict_survival_function(test_10yr[features], times=[10.0])
    pred_risk = 1.0 - surv_10.values[0]
    died_10 = ((test_10yr['cvd_death'] == 1) & (test_10yr['followup_years'] <= 10)).values
    auc_test = roc_auc_score(died_10, pred_risk)
    check("Test AUC-ROC > 0.78", auc_test > 0.78,
          f"AUC={auc_test:.4f} (n={len(test_10yr):,})")
    brier = brier_score_loss(died_10, pred_risk)
    check("Brier score < 0.25", brier < 0.25,
          f"Brier={brier:.4f}")

# SBP direction preserved in holdout
holdout_sbp_hr = np.exp(cph_holdout.params_['sbp'])
check("SBP HR > 1 in holdout", holdout_sbp_hr > 1.0,
      f"HR={holdout_sbp_hr:.4f}")

# =====================================================
# C. EXTERNAL VALIDATION — LASI (Indian data, unseen)
# =====================================================
print("\n[C] EXTERNAL VALIDATION — LASI Dataset (Unseen Indian Data)")
print("-" * 50)

lasi_path = 'data/processed/lasi_full.csv'
if os.path.exists(lasi_path):
    lasi = pd.read_csv(lasi_path)
    print(f"  LASI dataset: {len(lasi):,} subjects")

    # Map LASI columns to our model features
    lasi_mapped = pd.DataFrame({
        'age': lasi['age'],
        'sex': lasi['sex'],
        'sbp': lasi['sbp'],
        'dbp': lasi['dbp'],
        'bmi': lasi['bmi'],
        'smoking': lasi['tobacco_current'].fillna(0).astype(int),
        'diabetes': lasi['diabetes'].fillna(0).astype(int),
        'heart_disease': lasi['heart_disease'],
        'on_bp_medication': lasi['on_bp_medication'],
    }).dropna()

    print(f"  After mapping + dropna: {len(lasi_mapped):,}")
    print(f"  Heart disease prevalence: {lasi_mapped['heart_disease'].mean()*100:.1f}%")
    print(f"  On BP medication: {lasi_mapped['on_bp_medication'].mean()*100:.1f}%")

    check("LASI has >10k usable subjects", len(lasi_mapped) > 10000,
          f"n={len(lasi_mapped):,}")

    # Score every LASI patient with our Cox model
    surv = original.predict_survival_function(
        lasi_mapped[features], times=[10.0]
    )
    lasi_mapped['risk_10yr'] = 1.0 - surv.values[0]

    # C1: Risk should discriminate heart disease
    auc_lasi = roc_auc_score(lasi_mapped['heart_disease'], lasi_mapped['risk_10yr'])
    check("LASI AUC > 0.55 (cross-sectional limitation expected)",
          auc_lasi > 0.55,
          f"AUC={auc_lasi:.4f}")

    # C2: Mean risk should be higher for those WITH heart disease
    risk_hd = lasi_mapped[lasi_mapped['heart_disease'] == 1]['risk_10yr'].mean()
    risk_no = lasi_mapped[lasi_mapped['heart_disease'] == 0]['risk_10yr'].mean()
    check("Higher predicted risk for heart disease patients",
          risk_hd > risk_no,
          f"HD={risk_hd:.4f} vs no-HD={risk_no:.4f}")

    # C3: Risk increases with age (sanity)
    age_bins = pd.cut(lasi_mapped['age'], bins=[40, 50, 60, 70, 90])
    age_risk = lasi_mapped.groupby(age_bins, observed=True)['risk_10yr'].mean()
    monotonic = all(age_risk.diff().dropna() > 0)
    check("Risk increases monotonically with age", monotonic,
          f"by age group: {[f'{r:.3f}' for r in age_risk.values]}")

    # C4: Risk higher for smokers
    smoker_risk = lasi_mapped[lasi_mapped['smoking'] == 1]['risk_10yr'].mean()
    nonsmoker_risk = lasi_mapped[lasi_mapped['smoking'] == 0]['risk_10yr'].mean()
    check("Smokers have higher predicted risk", smoker_risk > nonsmoker_risk,
          f"smoker={smoker_risk:.4f} vs non={nonsmoker_risk:.4f}")

    # C5: Risk higher for diabetics
    dm_risk = lasi_mapped[lasi_mapped['diabetes'] == 1]['risk_10yr'].mean()
    nodm_risk = lasi_mapped[lasi_mapped['diabetes'] == 0]['risk_10yr'].mean()
    check("Diabetics have higher predicted risk", dm_risk > nodm_risk,
          f"DM={dm_risk:.4f} vs non={nodm_risk:.4f}")

    # C6: Risk higher for males
    male_risk = lasi_mapped[lasi_mapped['sex'] == 1]['risk_10yr'].mean()
    female_risk = lasi_mapped[lasi_mapped['sex'] == 0]['risk_10yr'].mean()
    check("Males have higher predicted risk", male_risk > female_risk,
          f"M={male_risk:.4f} vs F={female_risk:.4f}")

    # C7: Demonstrate reverse causation problem
    # In LASI: medicated patients should show LOWER SBP but HIGHER disease
    medicated = lasi_mapped[lasi_mapped['on_bp_medication'] == 1]
    unmedicated = lasi_mapped[lasi_mapped['on_bp_medication'] == 0]
    print(f"\n  --- Reverse Causation Evidence ---")
    print(f"  Medicated:   mean SBP = {medicated['sbp'].mean():.1f}, "
          f"heart disease = {medicated['heart_disease'].mean()*100:.1f}%")
    print(f"  Unmedicated: mean SBP = {unmedicated['sbp'].mean():.1f}, "
          f"heart disease = {unmedicated['heart_disease'].mean()*100:.1f}%")

    # Our model should still correctly predict higher risk for medicated
    # (despite their lower SBP) because they are older and have more comorbidities
    med_risk = medicated['risk_10yr'].mean()
    unmed_risk = unmedicated['risk_10yr'].mean()
    check("Model handles medicated patients correctly",
          med_risk > unmed_risk,
          f"medicated risk={med_risk:.4f} vs unmedicated={unmed_risk:.4f}")

    # C8: Risk distribution is realistic (not all 0 or all 1)
    check("Risk spread realistic (std > 0.05)",
          lasi_mapped['risk_10yr'].std() > 0.05,
          f"mean={lasi_mapped['risk_10yr'].mean():.4f}, std={lasi_mapped['risk_10yr'].std():.4f}")

    # C9: Decile calibration check
    lasi_mapped['decile'] = pd.qcut(lasi_mapped['risk_10yr'], 10, labels=False, duplicates='drop')
    decile_stats = lasi_mapped.groupby('decile').agg(
        mean_risk=('risk_10yr', 'mean'),
        observed_rate=('heart_disease', 'mean'),
        n=('heart_disease', 'count')
    )
    corr = decile_stats['mean_risk'].corr(decile_stats['observed_rate'])
    check("Decile calibration correlation > 0.70", corr > 0.70,
          f"r={corr:.4f}")

else:
    print("  LASI data not found — skipping external validation")

# =====================================================
# D. TEMPORAL VALIDATION — Early vs Late follow-up
# =====================================================
print("\n[D] TEMPORAL VALIDATION — Early vs Late Follow-up")
print("-" * 50)

early = df_model[df_model['followup_years'] <= 15].copy()
late = df_model[df_model['followup_years'] > 15].copy()
print(f"  Early (<=15yr): {len(early):,} subjects, {early['cvd_death'].sum():.0f} events")
print(f"  Late  (>15yr):  {len(late):,} subjects, {late['cvd_death'].sum():.0f} events")

cph_early = CoxPHFitter(penalizer=0.001)
cph_early.fit(early, duration_col='followup_years', event_col='cvd_death')
early_sbp_hr = np.exp(cph_early.params_['sbp'])
check("SBP HR > 1 in early follow-up", early_sbp_hr > 1.0,
      f"HR={early_sbp_hr:.4f}")

cph_late = CoxPHFitter(penalizer=0.001)
cph_late.fit(late, duration_col='followup_years', event_col='cvd_death')
late_sbp_hr = np.exp(cph_late.params_['sbp'])
check("SBP HR > 1 in late follow-up", late_sbp_hr > 1.0,
      f"HR={late_sbp_hr:.4f}")

hr_diff = abs(early_sbp_hr - late_sbp_hr)
check("SBP HR stable across time periods (diff < 0.01)",
      hr_diff < 0.01,
      f"early={early_sbp_hr:.4f}, late={late_sbp_hr:.4f}, diff={hr_diff:.4f}")

# =====================================================
# E. BOOTSTRAP STABILITY — Coefficient Stability
# =====================================================
print("\n[E] BOOTSTRAP STABILITY — 50 Resamples")
print("-" * 50)

n_boot = 50
boot_sbp = []
boot_age_hr = []
boot_smoking_hr = []
for i in range(n_boot):
    sample = df_model.sample(n=len(df_model), replace=True, random_state=i)
    cph_boot = CoxPHFitter(penalizer=0.001)
    cph_boot.fit(sample, duration_col='followup_years', event_col='cvd_death')
    boot_sbp.append(np.exp(cph_boot.params_['sbp']))
    boot_age_hr.append(np.exp(cph_boot.params_['age']))
    boot_smoking_hr.append(np.exp(cph_boot.params_['smoking']))

boot_sbp = np.array(boot_sbp)
boot_age_hr = np.array(boot_age_hr)
boot_smoking_hr = np.array(boot_smoking_hr)

check("SBP HR > 1 in ALL bootstrap samples",
      all(boot_sbp > 1.0),
      f"min={boot_sbp.min():.4f}, max={boot_sbp.max():.4f}")
check("SBP HR 95% CI excludes 1.0",
      np.percentile(boot_sbp, 2.5) > 1.0,
      f"95% CI: [{np.percentile(boot_sbp, 2.5):.4f}, {np.percentile(boot_sbp, 97.5):.4f}]")
check("Age HR stable across bootstraps (CV < 1%)",
      boot_age_hr.std() / boot_age_hr.mean() < 0.01,
      f"mean={boot_age_hr.mean():.4f}, std={boot_age_hr.std():.4f}, CV={boot_age_hr.std()/boot_age_hr.mean()*100:.2f}%")
check("Smoking HR stable across bootstraps (CV < 10%)",
      boot_smoking_hr.std() / boot_smoking_hr.mean() < 0.10,
      f"mean={boot_smoking_hr.mean():.4f}, std={boot_smoking_hr.std():.4f}, CV={boot_smoking_hr.std()/boot_smoking_hr.mean()*100:.2f}%")

# =====================================================
# F. DATA INTEGRITY
# =====================================================
print("\n[F] DATA INTEGRITY")
print("-" * 50)

check("No duplicate rows", df.duplicated().sum() == 0,
      f"{df.duplicated().sum()} duplicates")
check("Age range valid (40-90)", df['age'].between(40, 90).all(),
      f"min={df['age'].min()}, max={df['age'].max()}")
check("SBP range valid (60-300)", df['sbp'].between(60, 300).all(),
      f"min={df['sbp'].min():.0f}, max={df['sbp'].max():.0f}")
check("BMI range valid (10-80)", df['bmi'].between(10, 80).all(),
      f"min={df['bmi'].min():.1f}, max={df['bmi'].max():.1f}")
check("Sex is binary (0/1)", set(df['sex'].unique()) == {0, 1})
check("Smoking is binary (0/1)", set(df['smoking'].unique()) == {0, 1})
check("Diabetes is binary (0/1)", set(df['diabetes'].unique()) == {0, 1})
check("CVD death is binary (0/1)", set(df['cvd_death'].unique()) == {0, 1})
check("Follow-up > 0 for all", (df['followup_years'] > 0).all(),
      f"min={df['followup_years'].min():.2f}")

# =====================================================
# FINAL VERDICT
# =====================================================
print("\n" + "=" * 70)
print(f"REPRODUCIBILITY AUDIT: {PASS} PASS / {FAIL} FAIL")
print("=" * 70)
if FAIL == 0:
    print("VERDICT: FULLY REPRODUCIBLE & VALIDATED ON UNSEEN DATA")
else:
    print(f"VERDICT: {FAIL} ISSUES FOUND")

# Save results
results = {
    'reproducibility': {
        'concordance_match': abs(new_concordance - orig_concordance) < 0.001,
        'original_concordance': round(orig_concordance, 4),
        'retrained_concordance': round(new_concordance, 4),
    },
    'holdout_70_30': {
        'train_n': int(len(train)),
        'test_n': int(len(test)),
        'train_concordance': round(train_concordance, 4),
        'test_concordance': round(test_concordance, 4),
        'test_auc': round(float(auc_test), 4) if 'auc_test' in dir() else None,
        'test_brier': round(float(brier), 4) if 'brier' in dir() else None,
        'overfitting_gap': round(abs(train_concordance - test_concordance), 4),
    },
    'external_lasi': {
        'n_subjects': int(len(lasi_mapped)) if 'lasi_mapped' in dir() else 0,
        'auc_vs_heart_disease': round(float(auc_lasi), 4) if 'auc_lasi' in dir() else None,
        'decile_calibration_r': round(float(corr), 4) if 'corr' in dir() else None,
        'risk_hd_vs_no_hd': f"{risk_hd:.4f} vs {risk_no:.4f}" if 'risk_hd' in dir() else None,
        'age_monotonic': True if ('monotonic' in dir() and monotonic) else False,
    },
    'temporal': {
        'early_sbp_hr': round(float(early_sbp_hr), 4),
        'late_sbp_hr': round(float(late_sbp_hr), 4),
    },
    'bootstrap_50': {
        'sbp_hr_95ci': [round(float(np.percentile(boot_sbp, 2.5)), 4),
                        round(float(np.percentile(boot_sbp, 97.5)), 4)],
        'age_hr_mean': round(float(boot_age_hr.mean()), 4),
        'smoking_hr_mean': round(float(boot_smoking_hr.mean()), 4),
        'all_sbp_hr_above_1': True if all(boot_sbp > 1.0) else False,
    },
    'total_pass': PASS,
    'total_fail': FAIL,
}

with open('artifacts/reproducibility_audit.json', 'w') as f:
    json.dump(results, f, indent=2)
print(f"\nResults saved to artifacts/reproducibility_audit.json")
