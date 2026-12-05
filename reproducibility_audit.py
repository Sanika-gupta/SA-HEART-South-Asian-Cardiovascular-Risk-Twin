"""
Reproducibility & Unseen Data Validation Audit
===============================================
Tests:
  A. Reproducibility — re-train model from scratch, compare metrics
  B. Train/Test split — 70/30 holdout on NHANES III (proper 10yr event window)
  C. Cross-sectional check — apply model to real LASI Wave 1 (prevalent heart disease)
  D. Temporal validation — early vs late follow-up consistency
  E. Stability — bootstrap model coefficient stability (50 resamples)
  F. Data integrity — NHANES III schema & physiological bounds
"""
import json
import os
import sys
sys.path.insert(0, '.')
import joblib
import numpy as np
import pandas as pd
from lifelines import CoxPHFitter
from sklearn.metrics import brier_score_loss, roc_auc_score

np.random.seed(42)

PASS = 0
FAIL = 0


def check(label, condition, detail=""):
    global PASS, FAIL
    if bool(condition):
        PASS += 1
        print(f"  [PASS] {label}" + (f" -- {detail}" if detail else ""))
    else:
        FAIL += 1
        print(f"  [FAIL] {label}" + (f" -- {detail}" if detail else ""))


print("=" * 70)
print("REPRODUCIBILITY & UNSEEN DATA VALIDATION AUDIT")
print("=" * 70)

df = pd.read_csv('data/processed/nhanes3_cohort.csv')
features = ['age', 'sex', 'sbp', 'dbp', 'bmi', 'smoking', 'diabetes']

# =====================================================
# A. REPRODUCIBILITY — retrain from scratch
# =====================================================
print("\n[A] REPRODUCIBILITY — Retrain from Scratch")
print("-" * 50)

original = joblib.load('artifacts/nhanes_cox_model.pkl')
orig_concordance = float(original.concordance_index_)
orig_sbp_hr = float(np.exp(original.params_['sbp']))

df_model = df[features + ['cvd_death', 'followup_years']].dropna()
retrained = CoxPHFitter(penalizer=0.01)
retrained.fit(df_model, duration_col='followup_years', event_col='cvd_death')

new_concordance = float(retrained.concordance_index_)
new_sbp_hr = float(np.exp(retrained.params_['sbp']))

check("Concordance matches original",
      abs(new_concordance - orig_concordance) < 0.001,
      f"original={orig_concordance:.4f}, retrained={new_concordance:.4f}")
check("SBP HR matches original",
      abs(new_sbp_hr - orig_sbp_hr) < 0.001,
      f"original={orig_sbp_hr:.4f}, retrained={new_sbp_hr:.4f}")
coef_diff = float(abs(original.params_ - retrained.params_).max())
check("All coefficients stable (diff < 0.05)",
      coef_diff < 0.05,
      f"max diff={coef_diff:.6f}")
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

cph_holdout = CoxPHFitter(penalizer=0.01)
cph_holdout.fit(train, duration_col='followup_years', event_col='cvd_death')

train_concordance = float(cph_holdout.concordance_index_)
check("Train concordance > 0.80", train_concordance > 0.80,
      f"C={train_concordance:.4f}")

test_concordance = float(cph_holdout.score(test, scoring_method='concordance_index'))
check("Test concordance > 0.78", test_concordance > 0.78,
      f"C={test_concordance:.4f}")

check("No overfitting (train-test gap < 0.03)",
      abs(train_concordance - test_concordance) < 0.03,
      f"gap={abs(train_concordance - test_concordance):.4f}")

# Proper 10-year evaluation subset: >=10yr follow-up OR died of CVD within 10 years
mask_train_10 = (train['followup_years'] >= 10) | ((train['cvd_death'] == 1) & (train['followup_years'] <= 10))
train_10yr = train[mask_train_10].copy()
y_train_10 = ((train_10yr['cvd_death'] == 1) & (train_10yr['followup_years'] <= 10)).astype(int).values
pred_train_10 = 1.0 - cph_holdout.predict_survival_function(train_10yr[features], times=[10.0]).values[0]
auc_train = float(roc_auc_score(y_train_10, pred_train_10))

mask_test_10 = (test['followup_years'] >= 10) | ((test['cvd_death'] == 1) & (test['followup_years'] <= 10))
test_10yr = test[mask_test_10].copy()
y_test_10 = ((test_10yr['cvd_death'] == 1) & (test_10yr['followup_years'] <= 10)).astype(int).values
pred_test_10 = 1.0 - cph_holdout.predict_survival_function(test_10yr[features], times=[10.0]).values[0]
auc_test = float(roc_auc_score(y_test_10, pred_test_10))
brier = float(brier_score_loss(y_test_10, pred_test_10))

check("Train 10yr AUC-ROC > 0.80", auc_train > 0.80,
      f"AUC={auc_train:.4f} (n={len(train_10yr):,}, events={y_train_10.sum()})")
check("Test 10yr AUC-ROC > 0.80", auc_test > 0.80,
      f"AUC={auc_test:.4f} (n={len(test_10yr):,}, events={y_test_10.sum()})")
check("Train-test AUC gap < 0.03", abs(auc_train - auc_test) < 0.03,
      f"gap={abs(auc_train - auc_test):.4f}")
check("Brier score < 0.25", brier < 0.25,
      f"Brier={brier:.4f}")

holdout_sbp_hr = float(np.exp(cph_holdout.params_['sbp']))
check("SBP HR > 1 in holdout", holdout_sbp_hr > 1.0,
      f"HR={holdout_sbp_hr:.4f}")

# =====================================================
# C. CROSS-SECTIONAL CHECK — Real LASI Wave 1 (prevalent HD)
# =====================================================
print("\n[C] CROSS-SECTIONAL CHECK — Real LASI Wave 1 (Prevalent Heart Disease)")
print("-" * 50)

lasi_path = 'data/processed/lasi_full.csv'
if os.path.exists(lasi_path):
    from src.data.lasi import load_lasi_csv
    lasi = load_lasi_csv(lasi_path)
    print(f"  Real LASI Wave 1 dataset: {len(lasi):,} subjects")

    smoking_src = lasi['smoking'] if 'smoking' in lasi.columns else lasi['tobacco_current']
    lasi_mapped = pd.DataFrame({
        'age': lasi['age'],
        'sex': lasi['sex'],
        'sbp': lasi['sbp'],
        'dbp': lasi['dbp'],
        'bmi': lasi['bmi'],
        'smoking': smoking_src,
        'diabetes': lasi['diabetes'],
        'heart_disease': lasi['heart_disease'],
        'on_bp_medication': lasi['on_bp_medication'] if 'on_bp_medication' in lasi.columns else 0,
        'on_heart_medication': lasi['on_heart_medication'] if 'on_heart_medication' in lasi.columns else lasi['heart_disease'],
    }).dropna()

    print(f"  Complete cases: {len(lasi_mapped):,}")
    print(f"  Prevalent chronic heart disease: {lasi_mapped['heart_disease'].mean()*100:.2f}% ({int(lasi_mapped['heart_disease'].sum()):,})")

    check("Real LASI Wave 1 has >60k usable subjects", len(lasi_mapped) > 60000,
          f"n={len(lasi_mapped):,}")

    surv = original.predict_survival_function(lasi_mapped[features], times=[10.0])
    lasi_mapped['risk_10yr'] = 1.0 - surv.values[0]

    auc_lasi = float(roc_auc_score(lasi_mapped['heart_disease'], lasi_mapped['risk_10yr']))
    check("Prevalent HD AUC > 0.60 (single-visit cross-sectional check)",
          auc_lasi > 0.60,
          f"AUC={auc_lasi:.4f}")

    risk_hd = float(lasi_mapped[lasi_mapped['heart_disease'] == 1]['risk_10yr'].mean())
    risk_no = float(lasi_mapped[lasi_mapped['heart_disease'] == 0]['risk_10yr'].mean())
    check("Higher predicted risk for prevalent heart disease",
          risk_hd > risk_no,
          f"HD={risk_hd:.4f} vs no-HD={risk_no:.4f}")

    age_bins = pd.cut(lasi_mapped['age'], bins=[0, 49, 59, 69, 120])
    age_risk = lasi_mapped.groupby(age_bins, observed=True)['risk_10yr'].mean()
    monotonic = bool(all(age_risk.diff().dropna() > 0))
    check("Risk increases monotonically with age", monotonic,
          f"by age group: {[f'{r:.3f}' for r in age_risk.values]}")

    smoker_risk = float(lasi_mapped[lasi_mapped['smoking'] == 1]['risk_10yr'].mean())
    nonsmoker_risk = float(lasi_mapped[lasi_mapped['smoking'] == 0]['risk_10yr'].mean())
    check("Smokers have higher predicted risk", smoker_risk > nonsmoker_risk,
          f"smoker={smoker_risk:.4f} vs non={nonsmoker_risk:.4f}")

    dm_risk = float(lasi_mapped[lasi_mapped['diabetes'] == 1]['risk_10yr'].mean())
    nodm_risk = float(lasi_mapped[lasi_mapped['diabetes'] == 0]['risk_10yr'].mean())
    check("Diabetics have higher predicted risk", dm_risk > nodm_risk,
          f"DM={dm_risk:.4f} vs non={nodm_risk:.4f}")

    male_risk = float(lasi_mapped[lasi_mapped['sex'] == 1]['risk_10yr'].mean())
    female_risk = float(lasi_mapped[lasi_mapped['sex'] == 0]['risk_10yr'].mean())
    check("Males have higher predicted risk", male_risk > female_risk,
          f"M={male_risk:.4f} vs F={female_risk:.4f}")

    medicated = lasi_mapped[lasi_mapped['on_heart_medication'] == 1]
    unmedicated = lasi_mapped[lasi_mapped['on_heart_medication'] == 0]
    med_risk = float(medicated['risk_10yr'].mean())
    unmed_risk = float(unmedicated['risk_10yr'].mean())
    check("Model assigns higher risk to heart-medicated patients",
          med_risk > unmed_risk,
          f"medicated={med_risk:.4f} (SBP={medicated['sbp'].mean():.1f}) vs unmedicated={unmed_risk:.4f} (SBP={unmedicated['sbp'].mean():.1f})")

    check("Risk spread realistic (std > 0.05)",
          float(lasi_mapped['risk_10yr'].std()) > 0.05,
          f"mean={lasi_mapped['risk_10yr'].mean():.4f}, std={lasi_mapped['risk_10yr'].std():.4f}")

    lasi_mapped['decile'] = pd.qcut(lasi_mapped['risk_10yr'], 10, labels=False, duplicates='drop')
    decile_stats = lasi_mapped.groupby('decile').agg(
        mean_risk=('risk_10yr', 'mean'),
        observed_rate=('heart_disease', 'mean'),
    )
    corr = float(decile_stats['mean_risk'].corr(decile_stats['observed_rate']))
    check("Decile prevalent-rate correlation > 0.70", corr > 0.70,
          f"r={corr:.4f}")
else:
    print("  LASI data not found — skipping LASI check")

# =====================================================
# D. TEMPORAL VALIDATION — Early vs Late follow-up
# =====================================================
print("\n[D] TEMPORAL VALIDATION — Early vs Late Follow-up")
print("-" * 50)

early = df_model[df_model['followup_years'] <= 15].copy()
late = df_model[df_model['followup_years'] > 15].copy()
print(f"  Early (<=15yr): {len(early):,} subjects, {early['cvd_death'].sum():.0f} events")
print(f"  Late  (>15yr):  {len(late):,} subjects, {late['cvd_death'].sum():.0f} events")

cph_early = CoxPHFitter(penalizer=0.01)
cph_early.fit(early, duration_col='followup_years', event_col='cvd_death')
early_sbp_hr = float(np.exp(cph_early.params_['sbp']))
check("SBP HR > 1 in early follow-up", early_sbp_hr > 1.0,
      f"HR={early_sbp_hr:.4f}")

cph_late = CoxPHFitter(penalizer=0.01)
cph_late.fit(late, duration_col='followup_years', event_col='cvd_death')
late_sbp_hr = float(np.exp(cph_late.params_['sbp']))
check("SBP HR > 1 in late follow-up", late_sbp_hr > 1.0,
      f"HR={late_sbp_hr:.4f}")

hr_diff = abs(early_sbp_hr - late_sbp_hr)
check("SBP HR stable across time periods (diff < 0.015)",
      hr_diff < 0.015,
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
    cph_boot = CoxPHFitter(penalizer=0.01)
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

check("No duplicate rows", int(df.duplicated().sum()) == 0,
      f"{int(df.duplicated().sum())} duplicates")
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
    print("VERDICT: FULLY REPRODUCIBLE & VALIDATED")
else:
    print(f"VERDICT: {FAIL} ISSUES FOUND")

results = {
    'reproducibility': {
        'concordance_match': bool(abs(new_concordance - orig_concordance) < 0.001),
        'original_concordance': round(orig_concordance, 4),
        'retrained_concordance': round(new_concordance, 4),
    },
    'holdout_70_30': {
        'train_n': int(len(train)),
        'test_n': int(len(test)),
        'train_concordance': round(train_concordance, 4),
        'test_concordance': round(test_concordance, 4),
        'train_auc_10yr': round(auc_train, 4),
        'test_auc_10yr': round(auc_test, 4),
        'test_brier_10yr': round(brier, 4),
        'overfitting_gap': round(abs(train_concordance - test_concordance), 4),
    },
    'lasi_cross_sectional_check': {
        'note': 'Single-visit prevalent chronic heart disease check on real LASI Wave 1',
        'n_subjects': int(len(lasi_mapped)) if 'lasi_mapped' in dir() else 0,
        'auc_prevalent_hd': round(auc_lasi, 4) if 'auc_lasi' in dir() else None,
        'decile_calibration_r': round(corr, 4) if 'corr' in dir() else None,
        'risk_hd_vs_no_hd': f"{risk_hd:.4f} vs {risk_no:.4f}" if 'risk_hd' in dir() else None,
        'age_monotonic': bool(monotonic) if 'monotonic' in dir() else False,
    },
    'temporal': {
        'early_sbp_hr': round(early_sbp_hr, 4),
        'late_sbp_hr': round(late_sbp_hr, 4),
    },
    'bootstrap_50': {
        'sbp_hr_95ci': [round(float(np.percentile(boot_sbp, 2.5)), 4),
                        round(float(np.percentile(boot_sbp, 97.5)), 4)],
        'age_hr_mean': round(float(boot_age_hr.mean()), 4),
        'smoking_hr_mean': round(float(boot_smoking_hr.mean()), 4),
        'all_sbp_hr_above_1': bool(all(boot_sbp > 1.0)),
    },
    'total_pass': int(PASS),
    'total_fail': int(FAIL),
}

with open('artifacts/reproducibility_audit.json', 'w') as f:
    json.dump(results, f, indent=2)
print("\nResults saved to artifacts/reproducibility_audit.json")
