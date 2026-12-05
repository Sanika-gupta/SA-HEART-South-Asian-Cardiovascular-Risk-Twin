# CAD PulseDigitalTwin

**Cardiovascular Disease Risk Prediction & Genomic Stratification**
*A Longitudinal Cox Modeling Approach (NHANES III) with Real LASI Wave 1 Prevalent Check, Official WHO 2019 Non-Laboratory South Asia Chart, and 1000 Genomes PRS Audit*

> B.Tech Capstone Project PW26_SVM_06 — PES University, Department of Computer Science & Engineering

---

## The Problem We Solved

Single-visit cross-sectional surveys often suffer from **reverse causation / treatment confounding**: patients already diagnosed with heart disease receive blood-pressure-lowering therapy, which lowers their measured BP at examination. A cross-sectional model can therefore assign lower risk to treated patients or distort biomarker effects.

<p align="center">
  <img src="docs/figures/reverse_causation.png" alt="Reverse Causation Diagram" width="850"/>
</p>

**Our fix:** Train a time-to-event Cox Proportional Hazards model on **NHANES III** — a US CDC longitudinal survey (1988–1994) with mortality follow-up through December 2019 (median follow-up 20.0 years). Baseline measurements precede cardiovascular mortality, giving biologically consistent causal directions (**SBP HR = 1.011, 95% CI 1.009–1.013, p < 0.001**; **Diabetes HR = 1.700, p < 0.001**).

---

## Summary of Key Metrics

| Component | Details & Verified Results |
|-----------|------------------------------|
| **Primary Longitudinal Cohort** | Real NHANES III (1988–1994 + mortality through 2019), `N = 9,674` adults aged 40+ (`9,673` complete cases, `2,448` CVD deaths) |
| **Diabetes Definition (Default)** | Self-reported doctor diagnosis (`HAD1 == 1`) **or** HbA1c >= 6.5% (`1,643` cases, 17.0%; non-fasting serum glucose >= 126 dropped from primary, retained in sensitivity analysis) |
| **10-Year Evaluation Subset** | `n = 8,258` with complete 10-year window (`1,117` 10-year CVD deaths, 13.5%) |
| **NHANES Cox C-index** | **0.8222** (`penalizer=0.01`, 7 features: age, sex, SBP, DBP, BMI, smoking, diabetes) |
| **10-Year AUC-ROC** | **0.8786** (95% bootstrap CI: `0.8688–0.8889`) vs Logistic **0.8799** (`0.8700–0.8900`) |
| **CVD-Free Sensitivity Cohort** | `N = 8,369` (`704` 10-yr events in `7,266` eval) — C-index **0.8283**, 10-yr AUC **0.8836**, SBP HR **1.0123** |
| **Calibration (NHANES 10-yr)** | E/O ratio = **0.873**, Calibration slope = **1.293** |
| **Decision Curve Analysis (DCA)** | Net clinical benefit across **1% – 49%** risk thresholds |
| **Categorical NRI (Cox vs Logistic)** | Total **-0.0692** (Event NRI **-0.0466**, Non-event NRI **-0.0227**) |
| **Fairness Audit (NHANES 10-yr)** | **0 disparity flags** across 8 subgroups (sex × age band × diabetes) |
| **Real LASI Wave 1 Check (Single Visit)** | Real LASI Wave 1 (`66,859` adults; `65,894` complete cases, `2,229` prevalent HD cases) — single-visit cross-sectional check against **prevalent (existing) chronic heart disease** (NOT a 10-year prospective validation): NHANES Cox AUC **0.6655** full / **0.6606** held-out (`n = 19,743`, decile r = `0.8928`) |
| **WHO 2019 Risk Chart** | Official **700-cell non-laboratory South Asia** chart (140 strata across age, sex, smoking, BMI × 5 SBP bands) |
| **Genomics / PRS Audit** | **PGS002809** (`PGS002809_hmPOS_GRCh37.txt.gz`, col 5 = `effect_weight`), **203 / 205 variants matched** via PLINK2 position matching across **22 chromosomes** on **2,504** 1000 Genomes Phase 3 samples (5 superpopulations) |
| **Dual What-If Engine** | Engine 1: WHO 2019 non-lab baseline + RCT meta-analysis HRs; Engine 2: direct NHANES Cox predictions |
| **Quality Assurance** | **111 passed, 2 xfailed** (113 pytest cases across 9 modules), **97/97 PASS** dispatch audit, **38/38 PASS** reproducibility audit |

---

## Key Results

### Hazard Ratios (Real NHANES III Data, N = 9,673)

<p align="center">
  <img src="docs/figures/hazard_ratios.png" alt="Hazard Ratio Forest Plot" width="750"/>
</p>

| Feature | Hazard Ratio | 95% CI | p-value | Interpretation |
|---------|:-----------:|:------:|:-------:|----------------|
| **Age** (per year) | 1.094 | 1.089 – 1.098 | < 0.001 | +9.4% hazard per year |
| **Sex** (male) | 1.327 | 1.225 – 1.439 | < 0.001 | 32.7% higher hazard in males |
| **SBP** (per mmHg) | 1.011 | 1.009 – 1.013 | < 0.001 | +1.1% hazard per mmHg |
| **DBP** (per mmHg) | 0.997 | 0.993 – 1.001 | 0.159 | Not statistically significant (collinear with SBP) |
| **BMI** (per kg/m²) | 1.007 | 0.999 – 1.015 | 0.093 | Weak independent effect after BP/diabetes |
| **Smoking** | 1.477 | 1.330 – 1.640 | < 0.001 | 47.7% higher hazard in smokers |
| **Diabetes** | 1.700 | 1.546 – 1.869 | < 0.001 | 70.0% higher hazard with SR + HbA1c >= 6.5% |

> **SBP HR = 1.011 confirms prospective biological direction** — elevated baseline systolic BP predicts future CVD mortality across 20-year median follow-up.

---

### Model Discrimination (10-Year Incident CVD Mortality)

<p align="center">
  <img src="docs/figures/auc_comparison.png" alt="AUC Comparison" width="550"/>
</p>

| Metric | Cox Transfer (Primary) | 10-yr Logistic Baseline |
|--------|:----------------------:|:-----------------------:|
| **AUC-ROC** | **0.8786** | **0.8799** |
| **95% Bootstrap CI** | 0.8688 – 0.8889 | 0.8700 – 0.8900 |
| **Concordance (C-index)** | **0.8222** | — |
| **Bootstrap Iterations** | 1,000 | 1,000 |

---

### Validation Dashboard (NRI + DCA + Calibration)

<p align="center">
  <img src="docs/figures/validation_dashboard.png" alt="Validation Dashboard" width="850"/>
</p>

| Metric | Value | Interpretation |
|--------|:-----:|----------------|
| **Calibration E/O Ratio (Cox)** | 0.873 | Expected vs Observed 10-year events (`n = 8,258`, `1,117` deaths) |
| **Calibration Slope (Cox)** | 1.293 | Moderate spread across risk quantiles (intercept `0.627`) |
| **NRI Categorical (Total / Event / Non-event)** | **-0.0692** / -0.0466 / -0.0227 | Cox yields slightly lower calibrated survival risks than logistic probability cutoffs |
| **NRI Continuous (Total)** | -1.1418 | Continuous comparison against logistic baseline |
| **DCA Useful Range** | **1% – 49%** | Positive net clinical benefit over treat-all / treat-none |
| **Fairness Flags** | **0** | Zero disparity flags across 8 demographic/clinical subgroups |

---

### Fairness Audit — NHANES III Subgroup Performance

<p align="center">
  <img src="docs/figures/fairness_subgroup_auc.png" alt="Fairness Subgroup AUC" width="750"/>
</p>

| Subgroup | N (10-yr Eval) | 10-yr Events | AUC-ROC | E/O Ratio |
|----------|:--------------:|:------------:|:-------:|:---------:|
| Female | 4,405 | 512 | 0.8860 | 0.929 |
| Male | 3,853 | 605 | 0.8694 | 0.825 |
| Age 40–49 | 2,482 | 36 | 0.8033 | 1.037 |
| Age 50–59 | 1,711 | 57 | 0.7644 | 1.264 |
| Age 60–69 | 1,949 | 201 | 0.7085 | 1.038 |
| Age 70+ | 2,116 | 823 | 0.7456 | 0.798 |
| Diabetic (SR or HbA1c >= 6.5%) | 1,308 | 308 | 0.8145 | 0.833 |
| Non-diabetic | 6,950 | 809 | 0.8863 | 0.888 |

> **Zero fairness flags.** All 8 evaluated subgroups maintain AUC > 0.70 across sex, age bands, and diabetes strata.

---

### Real LASI Wave 1 Single-Visit Check (Prevalent Chronic Heart Disease)

> **Methodological Note:** LASI Wave 1 is a **single-visit cross-sectional survey** (`66,859` processed adults aged 45+ across 40,419 households, split into `46,748` train / `20,100` held-out test with zero household overlap). Because Wave 1 has no longitudinal follow-up, results below evaluate discrimination against **existing (prevalent) self-reported chronic heart disease** rather than 10-year incident cardiovascular events.

| Evaluation Metric (Real LASI Wave 1) | Result |
|--------------------------------------|:------:|
| **Full Complete-Case Set** | `n = 65,894` (`2,229` prevalent chronic HD cases, 3.38%) |
| **NHANES Cox Prevalent HD AUC (Full Set)** | **0.6655** |
| **Mean Predicted 10-yr Cox Risk (Prevalent HD vs No HD)** | **12.85%** vs **7.84%** |
| **Mean Risk on Heart-Medicated vs Unmedicated Patients** | **13.24%** (SBP `130.8` mmHg) vs **7.88%** (SBP `128.0` mmHg) |
| **Age-Gradient Risk (40–49 / 50–59 / 60–69 / 70+)** | **1.4%** -> **3.6%** -> **8.9%** -> **25.6%** |
| **Risk-Factor Separation (Smokers / Diabetics / Males)** | Smokers `11.4%` vs `7.5%`; Diabetics `14.2%` vs `7.2%`; Males `10.5%` vs `6.2%` |
| **Decile Prevalent-Rate Correlation** | **r = 0.8928** |
| **Held-Out Split (`n = 19,743`, 662 cases)** | Age-only AUC **0.6397**, NHANES Cox AUC **0.6606**, LASI Logistic AUC **0.7277** |

> Due to data usage agreements, processed LASI CSVs (`data/processed/lasi_*.csv`) are excluded from git via `.gitignore`. To reproduce the LASI Wave 1 pipeline locally from the processed release archive, place/pass the zip via `python run_pipeline.py --lasi-path path/to/lasi-processed.zip`.

---

### Genomic Risk Stratification (PRS — PGS002809)

<p align="center">
  <img src="docs/figures/prs_quintiles.png" alt="PRS Quintile Distribution" width="800"/>
</p>

Exact pipeline details (`run_genomics.py`):
- **Scoring file:** `PGS002809_hmPOS_GRCh37.txt.gz` (harmonized GRCh37 build from PGS Catalog; **column 5 is `effect_weight`** — verified identically across both plain `PGS002809` and `hmPOS` files; extracted to `data/genomics/PGS002809_posid.txt`).
- **Variant matching:** Position-based matching (`hm_chr:hm_pos` with PLINK2 `--set-missing-var-ids @:#`) because 1000 Genomes Phase 3 VCFs use `.` in the ID column. **203 / 205 variants matched** across all **22 autosomes** (`7:6486067` / `rs7797644` and `14:75614505` / `rs3832966` indel were not present in the 1000G Phase 3 genotype calls).

| Population | N | Mean Z (EUR-ref) | Q1 (%) | Q2 (%) | Q3 (%) | Q4 (%) | Q5 (%) |
|------------|--:|:----------------:|:------:|:------:|:------:|:------:|:------:|
| **South Asian (SAS)** | 489 | +0.0323 | 12.9 | 17.2 | 21.5 | 20.9 | **27.6** |
| **European (EUR)** | 503 | 0.0000 | 14.1 | 18.7 | 20.3 | 22.1 | 24.9 |
| **East Asian (EAS)** | 504 | — | 4.6 | 17.3 | 20.8 | 25.2 | **32.1** |
| **African (AFR)** | 661 | — | 30.1 | 25.9 | 20.3 | 16.6 | 7.1 |
| **American (AMR)** | 347 | — | 41.8 | 18.7 | 15.6 | 14.7 | 9.2 |

| Statistic (SAS vs EUR) | Value |
|------------------------|:-----:|
| PGS Score | PGS002809 (205 variants total, **203 matched**) |
| Chromosomes Scored | **22 / 22** |
| Total 1000G Phase 3 Samples | **2,504** |
| Cohen's d (SAS vs EUR) | **0.0345** |
| Welch's t-test | t = `0.5441`, p = **0.5865** |
| Kolmogorov–Smirnov D-statistic | D = `0.0498`, p = `0.5463` |
| SAS above EUR 80th Percentile | **19.6%** (vs 20.0% expected baseline) |

---

### Sensitivity Analysis (NHANES III CVD-Free & Diabetes Definition)

| Scenario | Complete N | 10-yr Eval N (Events) | C-index | SBP HR | 10-yr AUC |
|----------|:----------:|:---------------------:|:-------:|:------:|:---------:|
| **Full cohort (Default: SR + HbA1c >= 6.5%)** | 9,673 | 8,258 (1,117) | 0.8222 | 1.0111 | 0.8786 |
| **CVD-free cohort (SR + HbA1c >= 6.5%)** | 8,369 | 7,266 (704) | 0.8283 | 1.0123 | 0.8836 |
| **Full cohort (+ serum glucose >= 126)** | 9,673 | 8,258 (1,117) | 0.8219 | 1.0112 | 0.8783 |
| **CVD-free (+ serum glucose >= 126)** | 8,369 | 7,266 (704) | 0.8281 | 1.0124 | 0.8836 |

> Excluding 1,304 participants with baseline prevalent CVD increases C-index from `0.8222` to `0.8283` and 10-yr AUC from `0.8786` to `0.8836`, while adding non-fasting serum glucose >= 126 (176 additional labels) leaves discrimination virtually unchanged.

---

## System Architecture

<p align="center">
  <img src="docs/figures/architecture.png" alt="System Architecture" width="850"/>
</p>

---

## Project Structure

```
CAD_PulseDigitalTwin/
├── src/
│   ├── data/              # NHANES III parser, LASI Wave 1 importer, 700-cell WHO non-lab chart, genomics
│   ├── models/            # Cox PH model, LASI logistic model, unified scorer, prevalence recalibration
│   ├── genetics/          # PRS pipeline, multi-score aggregation, ancestry audit
│   ├── validation/        # Discrimination, calibration, DCA, NRI, fairness
│   └── whatif/            # Dual what-if engine (WHO non-lab + NHANES Cox), RCT interventions, monotonicity
├── app/
│   ├── backend/           # FastAPI API + production SPA serving (port 8000)
│   └── frontend/          # React + TypeScript + Vite (8 pages)
├── tests/                 # 113 tests across 9 modules
├── data/
│   ├── raw/               # NHANES III SAS read-in files (+ .dat downloads)
│   ├── processed/         # nhanes3_cohort.csv (and local gitignored lasi_*.csv)
│   └── genomics/          # PGS002809, 1000G panel.tsv, prs_comparison.json
├── artifacts/             # Trained models, validation_results.json, model_comparison.json, audits
├── docs/figures/          # Generated validation & architecture plots
├── parse_nhanes3.py       # NHANES III fixed-width data parser (SR + HbA1c >= 6.5% default)
├── train_cox.py           # Cox PH model training pipeline
├── run_validation.py      # Full NHANES III 10-yr validation + LASI prevalent check
├── sensitivity_analysis.py # CVD-free & diabetes definition sensitivity suite
├── reproducibility_audit.py # 38-point reproducibility & unseen data audit
├── run_pipeline.py        # End-to-end orchestration pipeline
├── run_genomics.py        # 1000 Genomes + PGS002809 position-based PLINK2 PRS pipeline
├── gen_readme_figs.py     # Regenerate docs/figures/*.png from artifacts
├── audit.py               # 97-point dispatch & integrity audit
└── pyproject.toml         # Project & pytest configuration
```

---

## API Endpoints

| Endpoint | Method | Description |
|----------|:------:|-------------|
| `/api/health` | GET | Health check + model load status |
| `/api/score` | POST | Multi-model cardiovascular risk prediction (NHANES Cox transfer + WHO non-lab chart) |
| `/api/whatif` | POST | Dual-engine what-if intervention simulation |
| `/api/who/{age}/{sex}/{sbp}/{smoking}?bmi=25` | GET | Official WHO 2019 **non-laboratory** South Asia chart lookup (700 cells) |
| `/api/genetics` | GET | 1000 Genomes PRS ancestry comparison (`PGS002809`, 203/205 variants) |
| `/api/comparison` | GET | Unified validation, Cox HRs, fairness, monotonicity, and LASI prevalent check |

---

## Setup & Reproduction Guide

### 1. Environment Installation

```bash
git clone https://github.com/Sanika-gupta/SA-HEART-South-Asian-Cardiovascular-Risk-Twin.git
cd SA-HEART-South-Asian-Cardiovascular-Risk-Twin
```

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

**macOS / Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
pip install -e ".[dev]"
```

### 2. Datasets

- **NHANES III raw `.dat` files** (~320 MB total) for running `parse_nhanes3.py` from scratch:
  - [`exam.dat`](https://wwwn.cdc.gov/nchs/data/nhanes3/1a/exam.dat) -> `data/raw/exam.dat`
  - [`lab.dat`](https://wwwn.cdc.gov/nchs/data/nhanes3/1a/lab.dat) -> `data/raw/lab.dat`
  - [`adult.dat`](https://wwwn.cdc.gov/nchs/data/nhanes3/1a/adult.dat) -> `data/raw/adult.dat`
  - [`NHANES_III_MORT_2019_PUBLIC.dat`](https://ftp.cdc.gov/pub/Health_Statistics/NCHS/datalinkage/linked_mortality/NHANES_III_MORT_2019_PUBLIC.dat) -> `data/raw/mortality.dat`
- **Processed NHANES III cohort** (`data/processed/nhanes3_cohort.csv`), SAS read-in files, `PGS002809` scoring files, 1000G `panel.tsv`, trained `.pkl` artifacts, and JSON results are already included.
- **LASI Wave 1 (Restricted)**: Obtain LASI Wave 1 through IIPS/Gateway to Global Aging and import with `python run_pipeline.py --lasi-path /path/to/lasi-processed.zip`.
- **1000 Genomes VCFs + PLINK2 (Optional for re-running genomics)**: `python run_genomics.py` downloads `PGS002809_hmPOS_GRCh37.txt.gz`, 1000G Phase 3 VCFs (chr 1–22), and scores with PLINK2 using position IDs (`@:#`).

### 3. Run Pipeline & Audits

```bash
python parse_nhanes3.py
python train_cox.py
python run_pipeline.py          # Requires local LASI Wave 1 data or --lasi-path
python run_validation.py
python sensitivity_analysis.py
python reproducibility_audit.py
python gen_readme_figs.py
python audit.py
pytest tests/ -v
```

### 4. Start the Web Application

**One-click (Windows):** Double-click `start_server.bat` (starts FastAPI + built React SPA at `http://localhost:8000`).

**Command line:**
```bash
# Build frontend (if editing UI)
cd app/frontend && npm install && npm run build && cd ../..

# Start API + production UI on port 8000
python -m uvicorn app.backend.main:app --host 0.0.0.0 --port 8000
```

In development mode, run Vite on port `3000` (`cd app/frontend && npm run dev`), which proxies `/api` requests to `http://localhost:8000`.

### 5. Example API Calls (Port 8000)

```bash
# Score patient
curl -X POST http://localhost:8000/api/score \
  -H "Content-Type: application/json" \
  -d '{"age": 55, "sex": 1, "sbp": 140, "dbp": 90, "bmi": 28, "smoking": 1, "diabetes": 0}'

# Official WHO 2019 non-lab South Asia chart (BMI = 28)
curl "http://localhost:8000/api/who/55/M/140/true?bmi=28"

# What-if simulation
curl -X POST http://localhost:8000/api/whatif \
  -H "Content-Type: application/json" \
  -d '{"patient": {"age": 55, "sex": 1, "sbp": 140, "dbp": 90, "bmi": 28, "smoking": 1, "diabetes": 0}, "interventions": ["quit_smoking", "reduce_bp"], "bp_reduction_mmhg": 15}'
```

---

## References

1. CDC NHANES III & Linked Mortality Files — [cdc.gov/nchs/nhanes](https://www.cdc.gov/nchs/nhanes/)
2. WHO CVD Risk Chart Working Group (2019), *Lancet Global Health* — Non-laboratory South Asia charts:
   - [WHO Non-Laboratory CVD Risk Charts PDF](https://www.who.int/docs/default-source/ncds/cvd-risk-non-laboratory-based-charts.pdf)
   - [WHO South Asia Chart PDF](https://www.who.int/docs/default-source/cardiovascular-diseases/south-asia.pdf?sfvrsn=c5b0d9a32)
3. IIPS Longitudinal Ageing Study in India (LASI) Wave 1 — [iipsindia.ac.in/lasi](https://www.iipsindia.ac.in/lasi)
4. PGS Catalog PGS002809 — [pgscatalog.org/score/PGS002809](https://www.pgscatalog.org/score/PGS002809/)
5. 1000 Genomes Project Phase 3 — [internationalgenome.org](https://www.internationalgenome.org/)
6. PLINK2 — [cog-genomics.org/plink/2.0](https://www.cog-genomics.org/plink/2.0/)
7. `lifelines` — [lifelines.readthedocs.io](https://lifelines.readthedocs.io/)
