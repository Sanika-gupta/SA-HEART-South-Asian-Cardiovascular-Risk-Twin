"""Final A-to-Z dispatch audit."""
import os, json, sys

print("=" * 70)
print("FINAL DISPATCH AUDIT — A TO Z")
print("=" * 70)

PASS = 0
FAIL = 0
WARN = 0

def check(label, condition, detail=""):
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  [PASS] {label}" + (f" — {detail}" if detail else ""))
    else:
        FAIL += 1
        print(f"  [FAIL] {label}" + (f" — {detail}" if detail else ""))

def warn(label, detail=""):
    global WARN
    WARN += 1
    print(f"  [WARN] {label}" + (f" — {detail}" if detail else ""))

# ===== 1. SOURCE CODE =====
print("\n[1] SOURCE CODE MODULES")
src_files = [
    'src/__init__.py', 'src/data/__init__.py', 'src/data/nhanes.py',
    'src/data/lasi.py', 'src/data/who_chart.py', 'src/data/genomics.py',
    'src/models/__init__.py', 'src/models/nhanes_cox.py', 'src/models/lasi_model.py',
    'src/models/scoring.py', 'src/models/transfer.py',
    'src/validation/__init__.py', 'src/validation/discrimination.py',
    'src/validation/calibration.py', 'src/validation/decision_curve.py',
    'src/validation/reclassification.py', 'src/validation/fairness.py',
    'src/genetics/__init__.py', 'src/genetics/multi_score.py',
    'src/genetics/ancestry_audit.py',
    'src/whatif/__init__.py', 'src/whatif/engine.py',
    'src/whatif/interventions.py', 'src/whatif/monotonic.py',
]
for f in src_files:
    exists = os.path.exists(f) and os.path.getsize(f) > 0
    check(f, exists, f"{os.path.getsize(f):,}B" if exists else "MISSING")

# ===== 2. PIPELINE SCRIPTS =====
print("\n[2] PIPELINE SCRIPTS")
for f in ['parse_nhanes3.py', 'train_cox.py', 'run_validation.py',
          'run_genomics.py', 'run_pipeline.py']:
    exists = os.path.exists(f) and os.path.getsize(f) > 100
    check(f, exists, f"{os.path.getsize(f):,}B" if exists else "MISSING")

# ===== 3. APP =====
print("\n[3] APPLICATION")
check("FastAPI backend", os.path.exists('app/backend/main.py'),
      f"{os.path.getsize('app/backend/main.py'):,}B")
pages = ['Home','RiskAssessment','RiskResult','WhatIf','Genetics',
         'Evidence','ModelComparison','About']
for p in pages:
    f = f"app/frontend/src/pages/{p}.tsx"
    exists = os.path.exists(f)
    check(f"React page: {p}", exists)
check("API client", os.path.exists('app/frontend/src/api/client.ts'))
dist = 'app/frontend/dist'
has_dist = os.path.isdir(dist)
if has_dist:
    total = sum(os.path.getsize(os.path.join(dp,fn))
                for dp,dn,fns in os.walk(dist) for fn in fns)
    check("Frontend production build", True, f"{total:,}B in dist/")
else:
    check("Frontend production build", False, "dist/ missing")

# ===== 4. DATA =====
print("\n[4] DATA FILES")
# Cohort
cohort = 'data/processed/nhanes3_cohort.csv'
if os.path.exists(cohort):
    import pandas as pd
    df = pd.read_csv(cohort)
    check("NHANES III cohort CSV", len(df) > 9000,
          f"{len(df):,} rows, {len(df.columns)} cols")
    check("Cohort has CVD deaths", 'cvd_death' in df.columns,
          f"{df['cvd_death'].sum():,} events")
    check("Cohort has follow-up", 'followup_years' in df.columns,
          f"median {df['followup_years'].median():.1f} years")
    check("SBP realistic", 100 < df['sbp'].mean() < 160,
          f"mean={df['sbp'].mean():.1f}")
    check("BMI realistic", 20 < df['bmi'].mean() < 35,
          f"mean={df['bmi'].mean():.1f}")
    check("Smoking not 0%", df['smoking'].mean() > 0.05,
          f"{df['smoking'].mean()*100:.1f}%")
    check("Diabetes not 0%", df['diabetes'].mean() > 0.05,
          f"{df['diabetes'].mean()*100:.1f}%")
else:
    check("NHANES III cohort CSV", False, "MISSING")

# Raw data
for f in ['data/raw/exam.sas', 'data/raw/lab.sas', 'data/raw/adult.sas',
          'data/raw/mortality_readin.sas']:
    check(f"SAS read-in: {os.path.basename(f)}", os.path.exists(f))
# Raw .dat files (not in git but should be on disk)
for f in ['data/raw/exam.dat', 'data/raw/lab.dat', 'data/raw/adult.dat',
          'data/raw/mortality.dat']:
    if os.path.exists(f):
        check(f"Raw data: {os.path.basename(f)}", True,
              f"{os.path.getsize(f)/1e6:.0f}MB")
    else:
        warn(f"Raw data: {os.path.basename(f)} not on disk (OK if .gitignored)")

# ===== 5. MODEL ARTIFACT =====
print("\n[5] MODEL ARTIFACT")
model_path = 'artifacts/nhanes_cox_model.pkl'
if os.path.exists(model_path):
    import joblib
    cph = joblib.load(model_path)
    check("Cox model loads", True, f"{os.path.getsize(model_path):,}B")
    check("Has 7 features", len(cph.params_) == 7,
          str(list(cph.params_.index)))
    import numpy as np
    sbp_hr = np.exp(cph.params_['sbp'])
    check("SBP HR > 1 (no reverse causation)", sbp_hr > 1.0,
          f"HR={sbp_hr:.4f}")
    check("Concordance > 0.75", cph.concordance_index_ > 0.75,
          f"C={cph.concordance_index_:.4f}")

    # Test prediction works
    test_pt = pd.DataFrame([{'age':55,'sex':1,'sbp':140,'dbp':90,
                             'bmi':28,'smoking':1,'diabetes':0}])
    surv = cph.predict_survival_function(test_pt, times=[10.0])
    risk = 1.0 - surv.values[0, 0]
    check("10yr prediction works", 0.0 < risk < 1.0,
          f"55M smoker SBP=140: {risk*100:.1f}%")
else:
    check("Cox model file", False, "MISSING")

# ===== 6. VALIDATION RESULTS =====
print("\n[6] VALIDATION RESULTS")
val_path = 'artifacts/validation_results.json'
if os.path.exists(val_path):
    with open(val_path) as f:
        val = json.load(f)
    auc = val['discrimination']['cox_transfer']['auc']
    check("AUC > 0.75", auc > 0.75, f"AUC={auc:.4f}")
    slope = val['calibration']['cox_transfer']['slope']
    eo = val['calibration']['cox_transfer']['eo_ratio']
    check("Calibration slope in [0.7, 1.35]", 0.7 <= slope <= 1.35, f"slope={slope:.3f}")
    check("Calibration E/O ratio near 1", 0.8 <= eo <= 1.2, f"E/O={eo:.3f}")
    nri = val['nri']['categorical']['total_nri']
    check("NRI computed", nri is not None, f"NRI={nri:.4f}")
    check("DCA useful range", val['dca']['cox_useful_range']['useful'])
    check("Fairness: 0 flags", val['fairness']['n_flags'] == 0,
          f"{val['fairness']['n_flags']} flags")
    n_eval = val.get('n_10yr_eval', 0)
    check("Real evaluation cohort", n_eval > 5000, f"n={n_eval:,}")
else:
    check("Validation results", False, "MISSING")

# Real LASI Wave 1 check
lasi_path = 'data/processed/lasi_full.csv'
if os.path.exists(lasi_path):
    import pandas as pd
    lasi_df = pd.read_csv(lasi_path)
    check("Real LASI Wave 1 dataset (>60k)", len(lasi_df) > 60000, f"{len(lasi_df):,} rows")

# ===== 7. GENOMICS / PRS =====
print("\n[7] GENOMICS / PRS")
prs_path = 'artifacts/prs_comparison.json'
if os.path.exists(prs_path):
    with open(prs_path) as f:
        prs = json.load(f)
    check("PRS scored", True, f"PGS={prs['pgs_id']}")
    check("203/205 variants matched", prs.get('n_variants_matched') == 203,
          f"{prs.get('n_variants_matched')}/{prs.get('n_variants_total')}")
    check("All 22 chromosomes", prs['n_chromosomes_scored'] == 22,
          f"{prs['n_chromosomes_scored']} chromosomes")
    check("SAS samples", prs['sas_n'] > 400, f"n={prs['sas_n']}")
    check("EUR samples", prs['eur_n'] > 400, f"n={prs['eur_n']}")
    check("Total samples", prs['total_samples'] > 2000,
          f"n={prs['total_samples']}")
    check("Cohen's d computed", prs['cohens_d'] is not None,
          f"d={prs['cohens_d']:.4f}")
    check("Quintile distribution present",
          'SAS' in prs.get('quintile_distribution', {}))
else:
    check("PRS comparison", False, "MISSING")

# Score files on disk
pgs_file = 'data/genomics/PGS002809.txt'
check("PGS002809 scoring file", os.path.exists(pgs_file))
panel = 'data/genomics/panel.tsv'
check("1000G sample panel", os.path.exists(panel))
score_count = len([f for f in os.listdir('data/genomics')
                   if f.startswith('score_pos_chr') and f.endswith('.sscore')])
check("PLINK2 score files", score_count == 22, f"{score_count}/22 chromosomes")
vcf_count = len([f for f in os.listdir('data/genomics/vcf')
                 if f.endswith('.vcf.gz') and not f.endswith('.tbi')])
check("1000G VCF files", vcf_count == 22, f"{vcf_count}/22 chromosomes")

# ===== 8. TESTS =====
print("\n[8] TEST MODULES")
test_files = sorted([f for f in os.listdir('tests')
                     if f.startswith('test_') and f.endswith('.py')])
check(f"Test files present", len(test_files) >= 8, f"{len(test_files)} modules")
for t in test_files:
    sz = os.path.getsize(f'tests/{t}')
    check(f"  {t}", sz > 100, f"{sz:,}B")

# ===== 9. CONFIG =====
print("\n[9] CONFIG + DOCS")
check("pyproject.toml", os.path.exists('pyproject.toml'))
check("README.md", os.path.exists('README.md'),
      f"{os.path.getsize('README.md'):,}B")
check(".gitignore", os.path.exists('.gitignore'))
check("Git repo initialized", os.path.isdir('.git'))

# ===== 10. WHO CHART =====
print("\n[10] WHO CVD RISK CHART")
try:
    from src.data.who_chart import who_cvd_risk, validate_chart
    vc = validate_chart()
    check("WHO non-lab 700-cell chart valid", vc["all_ok"] and vc["total_cells"] == 700,
          f"{vc['total_cells']} cells")
    r = who_cvd_risk(55, 'M', 140, True, 25.0)
    check("WHO chart function works", r is not None, f"55/M/140/smoker/BMI25={r}")
    r2 = who_cvd_risk(70, 'M', 180, True, 35.0)
    check("High risk patient", r2 is not None and r2 > r,
          f"70/M/180/smoke+BMI35={r2}")
except Exception as e:
    check("WHO chart import", False, str(e))

# ===== FINAL VERDICT =====
print("\n" + "=" * 70)
print(f"AUDIT COMPLETE: {PASS} PASS / {FAIL} FAIL / {WARN} WARN")
print("=" * 70)
if FAIL == 0:
    print("VERDICT: READY TO SHIP")
else:
    print(f"VERDICT: {FAIL} ISSUES NEED FIXING")
