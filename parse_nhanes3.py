"""
Parse real NHANES III fixed-width data files and build the analysis cohort.
Uses column positions from the official SAS read-in programs.
"""
import sys, os
sys.path.insert(0, '.')
import numpy as np
import pandas as pd
from pathlib import Path

RAW = Path("data/raw")

MISSING_CODES = {888, 8888, 88888}

def _clean_missing(series):
    """Replace NHANES III missing codes (888, 8888) with NaN."""
    return series.where(~series.isin(MISSING_CODES))

def parse_exam(path):
    """Parse NHANES III Examination data (fixed-width)."""
    colspecs = [
        (0, 5),       # SEQN
        (14, 15),     # HSSEX
        (15, 17),     # HSAGEIR
        (1422, 1425), # PEPMNK1R (mean systolic)
        (1427, 1430), # PEPMNK5R (mean diastolic)
        (1523, 1527), # BMPBMI
    ]
    names = ['seqn', 'sex', 'age', 'sbp', 'dbp', 'bmi_raw']

    df = pd.read_fwf(path, colspecs=colspecs, names=names, header=None)

    for c in ['seqn', 'sex', 'age', 'sbp', 'dbp']:
        df[c] = pd.to_numeric(df[c], errors='coerce')
    df['bmi_raw'] = pd.to_numeric(df['bmi_raw'], errors='coerce')

    df['sbp'] = _clean_missing(df['sbp'])
    df['dbp'] = _clean_missing(df['dbp'])
    df['bmi_raw'] = _clean_missing(df['bmi_raw'])

    df['bmi'] = df['bmi_raw']  # already in correct units (kg/m^2)

    print(f"Exam: {len(df):,} rows, age range {df['age'].min()}-{df['age'].max()}")
    print(f"  SBP non-null: {df['sbp'].notna().sum():,}, mean={df['sbp'].dropna().mean():.1f}")
    print(f"  BMI non-null: {df['bmi'].notna().sum():,}, mean={df['bmi'].dropna().mean():.1f}")
    return df

def parse_adult(path):
    """Parse NHANES III Adult Household questionnaire for smoking and diabetes."""
    colspecs = [
        (0, 5),       # SEQN
        (1560, 1561), # HAD1: doctor told diabetes (1=yes, 2=no) — SAS col 1561, 0-indexed
        (2280, 2281), # HAR1: smoked 100+ cigs ever (1=yes, 2=no) — SAS col 2281
        (2284, 2285), # HAR3: smoke now (1=yes, 2=no) — SAS col 2285
    ]
    names = ['seqn', 'had1_diabetes', 'har1_ever_smoked', 'har3_smoke_now']

    df = pd.read_fwf(path, colspecs=colspecs, names=names, header=None)
    for c in df.columns:
        df[c] = pd.to_numeric(df[c], errors='coerce')

    # 8=DK, 9=refused -> treat as missing
    for c in ['had1_diabetes', 'har1_ever_smoked', 'har3_smoke_now']:
        df.loc[df[c].isin([8, 9]), c] = np.nan

    df['smoking'] = ((df['har1_ever_smoked'] == 1) & (df['har3_smoke_now'] == 1)).astype(int)
    df['diabetes_sr'] = (df['had1_diabetes'] == 1).astype(int)

    n_smoke = df['smoking'].sum()
    n_diab = df['diabetes_sr'].sum()
    print(f"Adult: {len(df):,} rows, smokers={n_smoke:,} ({n_smoke/len(df)*100:.1f}%), diabetes_sr={n_diab:,} ({n_diab/len(df)*100:.1f}%)")
    return df[['seqn', 'smoking', 'diabetes_sr']]

def parse_lab(path):
    """Parse NHANES III Laboratory data (fixed-width)."""
    colspecs = [
        (0, 5),        # SEQN
        (1597, 1600),  # TCP (total cholesterol)
        (1621, 1624),  # HDP (HDL)
        (1757, 1760),  # SGP (glucose)
        (1860, 1864),  # GHP (glycated hemoglobin)
    ]
    names = ['seqn', 'cholesterol', 'hdl', 'glucose', 'hba1c']

    df = pd.read_fwf(path, colspecs=colspecs, names=names, header=None)
    for c in df.columns:
        df[c] = pd.to_numeric(df[c], errors='coerce')

    for c in ['cholesterol', 'hdl', 'glucose', 'hba1c']:
        df[c] = _clean_missing(df[c])

    print(f"Lab: {len(df):,} rows, cholesterol non-null: {df['cholesterol'].notna().sum():,}")
    return df

def parse_mortality(path):
    """Parse NHANES III Linked Mortality file."""
    colspecs = [
        (0, 6),    # SEQN
        (14, 15),  # ELIGSTAT
        (15, 16),  # MORTSTAT
        (16, 19),  # UCOD_LEADING
        (19, 20),  # DIABETES flag
        (45, 48),  # PERMTH_EXM
    ]
    names = ['seqn', 'eligstat', 'mortstat', 'ucod_leading', 'diabetes_mcod', 'permth_exm']

    df = pd.read_fwf(path, colspecs=colspecs, names=names, header=None, dtype=str)

    df['seqn'] = pd.to_numeric(df['seqn'].str.strip(), errors='coerce')
    df['eligstat'] = pd.to_numeric(df['eligstat'], errors='coerce')
    df['mortstat'] = pd.to_numeric(df['mortstat'], errors='coerce')
    df['ucod_leading'] = df['ucod_leading'].str.strip()
    df['diabetes_mcod'] = pd.to_numeric(df['diabetes_mcod'], errors='coerce')
    df['permth_exm'] = pd.to_numeric(df['permth_exm'], errors='coerce')

    df = df[df['eligstat'] == 1].copy()

    df['cvd_death'] = df['ucod_leading'].isin(['001', '005']).astype(int)
    df['dead'] = (df['mortstat'] == 1).astype(int)
    df['followup_years'] = df['permth_exm'] / 12.0

    print(f"Mortality: {len(df):,} eligible, {df['dead'].sum():,} deceased, {df['cvd_death'].sum():,} CVD deaths")
    print(f"  Follow-up: median {df['followup_years'].median():.1f} years")
    return df

def build_cohort(exam_df, adult_df, lab_df, mort_df, min_age=40):
    """Merge and filter to analysis cohort."""
    merged = exam_df.merge(adult_df, on='seqn', how='left')
    merged = merged.merge(lab_df, on='seqn', how='left')
    merged = merged.merge(
        mort_df[['seqn', 'cvd_death', 'dead', 'followup_years', 'diabetes_mcod']],
        on='seqn', how='inner'
    )

    cohort = merged[merged['age'] >= min_age].copy()

    cohort['sex'] = (cohort['sex'] == 1).astype(int)

    # Diabetes: self-reported (HAD1 == 1) OR HbA1c >= 6.5%
    # (serum glucose SGP is non-fasting/mixed in NHANES III and excluded)
    cohort['diabetes'] = (
        (cohort['diabetes_sr'] == 1) |
        (cohort['hba1c'] >= 6.5)
    ).astype(int)

    before = len(cohort)
    cohort = cohort.dropna(subset=['sbp', 'bmi', 'followup_years'])
    cohort['diabetes'] = cohort['diabetes'].fillna(0).astype(int)
    cohort['smoking'] = cohort['smoking'].fillna(0).astype(int)

    key_cols = ['age', 'sex', 'sbp', 'dbp', 'bmi', 'smoking', 'diabetes', 'cvd_death', 'followup_years']
    cohort = cohort[key_cols + ['cholesterol', 'hdl']].copy()
    cohort = cohort[cohort['followup_years'] > 0]

    print(f"\nFinal cohort: {len(cohort):,} adults aged {min_age}+")
    print(f"  Dropped {before - len(cohort):,} with missing BP/BMI/follow-up")
    print(f"  CVD deaths: {cohort['cvd_death'].sum():,} ({cohort['cvd_death'].mean()*100:.1f}%)")
    print(f"  Mean SBP: {cohort['sbp'].mean():.1f}, mean age: {cohort['age'].mean():.1f}")
    print(f"  Mean BMI: {cohort['bmi'].mean():.1f}")
    print(f"  Smokers: {cohort['smoking'].mean()*100:.1f}%, diabetic: {cohort['diabetes'].mean()*100:.1f}%")

    return cohort


if __name__ == "__main__":
    print("=" * 60)
    print("PARSING REAL NHANES III DATA (v2: adult.dat + 888 codes)")
    print("=" * 60)

    exam = parse_exam(RAW / "exam.dat")
    adult = parse_adult(RAW / "adult.dat")
    lab = parse_lab(RAW / "lab.dat")
    mort = parse_mortality(RAW / "mortality.dat")

    cohort = build_cohort(exam, adult, lab, mort, min_age=40)

    out = Path("data/processed")
    out.mkdir(parents=True, exist_ok=True)
    cohort.to_csv(out / "nhanes3_cohort.csv", index=False)
    print(f"\nSaved to {out / 'nhanes3_cohort.csv'}")
