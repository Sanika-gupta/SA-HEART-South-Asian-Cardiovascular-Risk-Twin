"""
LASI Wave 1 data pipeline.

Processes the Longitudinal Ageing Study in India (LASI) Wave 1 data.
Accepts either raw Stata .dta files or pre-processed CSV.
If data is unavailable, generates a synthetic LASI-like dataset using
published Indian CVD prevalence rates for downstream code testing.

LASI: 66,859 adults aged 45+, conducted by IIPS/Harvard.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit


LASI_FEATURES = [
    "age", "sex", "sbp", "dbp", "pulse", "bmi", "diabetes",
    "tobacco_use", "tobacco_current", "vigorous_activity",
    "moderate_activity", "family_hx_heart", "family_hx_stroke",
    "family_hx_diabetes",
]

OUTCOME = "heart_disease"


def load_lasi_csv(path: Path) -> pd.DataFrame:
    """Load LASI data from pre-processed CSV (if students provide it)."""
    df = pd.read_csv(path)
    print(f"Loaded LASI CSV: {len(df):,} rows, {len(df.columns)} columns")
    return df


def load_lasi_stata(path: Path) -> pd.DataFrame:
    """Load LASI from raw Stata .dta file and extract relevant variables."""
    df = pd.read_stata(path, convert_categoricals=False)
    print(f"Loaded LASI Stata: {len(df):,} rows")
    return df


def generate_synthetic_lasi(
    n: int = 20000,
    seed: int = 42,
    prevalence: float = 0.07,
) -> pd.DataFrame:
    """
    Generate synthetic LASI-like data for testing when real data unavailable.

    Uses published Indian CVD epidemiology parameters:
    - CVD prevalence ~7% in adults 45+ (ICMR-INDIAB, Lancet 2017)
    - SBP distribution: mean ~130, sd ~20 mmHg
    - Diabetes prevalence ~15% (ICMR)
    - Smoking prevalence ~20% males, ~2% females (GATS India 2017)
    - BMI: mean ~23, sd ~4 (LASI Wave 1 published stats)
    """
    rng = np.random.RandomState(seed)

    n_households = n // 2
    household_id = rng.choice(n_households, size=n, replace=True)

    sex = rng.binomial(1, 0.48, n)  # 48% male
    age = rng.normal(60, 10, n).clip(45, 90).astype(int)

    # BP: correlated with age, higher in males
    sbp_base = 115 + 0.5 * (age - 45) + 5 * sex
    sbp = (sbp_base + rng.normal(0, 15, n)).clip(80, 220).astype(int)
    dbp = (sbp * 0.6 + rng.normal(5, 8, n)).clip(40, 130).astype(int)
    pulse = rng.normal(72, 10, n).clip(45, 110).astype(int)

    bmi = (rng.normal(23.5, 4.2, n) + 0.5 * sex).clip(14, 45).round(1)

    # Risk factors
    diabetes = rng.binomial(1, 0.12 + 0.003 * (age - 45), n)
    smoke_rate = np.where(sex == 1, 0.20, 0.02)
    tobacco_current = rng.binomial(1, smoke_rate)
    tobacco_use = np.maximum(tobacco_current, rng.binomial(1, smoke_rate * 1.5))

    vigorous = rng.binomial(1, 0.08, n)
    moderate = rng.binomial(1, 0.25, n)
    fhx_heart = rng.binomial(1, 0.12, n)
    fhx_stroke = rng.binomial(1, 0.08, n)
    fhx_diabetes = rng.binomial(1, 0.15, n)

    # Outcome: logistic model with realistic coefficients
    logit = (
        -6.5
        + 0.05 * (age - 45)
        + 0.3 * sex
        + 0.012 * (sbp - 130)
        + 0.5 * diabetes
        + 0.3 * tobacco_current
        - 0.2 * moderate
        + 0.2 * fhx_heart
        + 0.01 * (bmi - 23)
    )

    # SIMULATE REVERSE CAUSATION: people with heart disease get treated
    # This mimics the real LASI problem
    prob = 1 / (1 + np.exp(-logit))
    heart_disease = rng.binomial(1, prob)

    # Treatment effect: diagnosed people get BP medication -> lower observed BP
    on_meds = (heart_disease == 1) & (rng.uniform(0, 1, n) < 0.6)
    n_on_meds = on_meds.sum()
    sbp_observed = sbp.copy()
    if n_on_meds > 0:
        reduction = rng.randint(10, 30, n_on_meds).astype(float)
        sbp_observed[on_meds] = sbp_observed[on_meds] - reduction
    sbp_observed = sbp_observed.clip(80, 220)

    df = pd.DataFrame({
        "household_id": household_id,
        "age": age,
        "sex": sex,
        "sbp": sbp_observed,  # observed (post-medication) SBP
        "sbp_true": sbp,      # pre-medication SBP (for validation only)
        "dbp": dbp,
        "pulse": pulse,
        "bmi": bmi,
        "diabetes": diabetes,
        "tobacco_use": tobacco_use,
        "tobacco_current": tobacco_current,
        "vigorous_activity": vigorous,
        "moderate_activity": moderate,
        "family_hx_heart": fhx_heart,
        "family_hx_stroke": fhx_stroke,
        "family_hx_diabetes": fhx_diabetes,
        "heart_disease": heart_disease,
        "on_bp_medication": on_meds.astype(int),
    })

    # Adjust to target prevalence
    target_n_cases = int(n * prevalence)
    actual_cases = df["heart_disease"].sum()
    if actual_cases > target_n_cases:
        excess = actual_cases - target_n_cases
        case_idx = df[df["heart_disease"] == 1].index
        drop_idx = rng.choice(case_idx, size=min(excess, len(case_idx)), replace=False)
        df.loc[drop_idx, "heart_disease"] = 0

    print(f"Generated synthetic LASI: {len(df):,} rows, {df['heart_disease'].mean()*100:.1f}% prevalence")
    return df


def household_split(
    df: pd.DataFrame,
    test_size: float = 0.3,
    seed: int = 42,
    household_col: str = "household_id",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Household-level train/test split.
    Ensures no family members leak between train and test.
    """
    if household_col not in df.columns:
        from sklearn.model_selection import train_test_split
        return train_test_split(df, test_size=test_size, random_state=seed, stratify=df[OUTCOME])

    gss = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=seed)
    train_idx, test_idx = next(gss.split(df, df[OUTCOME], groups=df[household_col]))

    train = df.iloc[train_idx].copy()
    test = df.iloc[test_idx].copy()

    print(f"Household-level split: {len(train):,} train / {len(test):,} test")
    print(f"  Train prevalence: {train[OUTCOME].mean()*100:.1f}%")
    print(f"  Test prevalence:  {test[OUTCOME].mean()*100:.1f}%")

    return train, test


def run_lasi_pipeline(
    data_dir: Path,
    lasi_path: Optional[Path] = None,
    use_synthetic: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Full LASI pipeline: load or generate → split → save.

    Returns (full_df, train_df, test_df).
    """
    data_dir = Path(data_dir)
    processed_dir = data_dir / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)

    # Load data
    if lasi_path and Path(lasi_path).exists():
        suffix = Path(lasi_path).suffix.lower()
        if suffix == ".dta":
            df = load_lasi_stata(lasi_path)
        else:
            df = load_lasi_csv(lasi_path)
    elif use_synthetic:
        print("LASI data not found — generating synthetic dataset for testing")
        df = generate_synthetic_lasi()
    else:
        raise FileNotFoundError("LASI data not available and synthetic mode disabled")

    # Split
    train, test = household_split(df)

    # Save
    df.to_csv(processed_dir / "lasi_full.csv", index=False)
    train.to_csv(processed_dir / "lasi_train.csv", index=False)
    test.to_csv(processed_dir / "lasi_test.csv", index=False)

    return df, train, test
