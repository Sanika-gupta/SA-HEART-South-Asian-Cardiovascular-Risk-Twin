"""
LASI Wave 1 data pipeline.

Processes the Longitudinal Ageing Study in India (LASI) Wave 1 data.
Accepts raw Stata .dta files, standardized CSVs, or the processed LASI Wave 1
release CSVs (e.g., lasi_model_ready_bpfix.csv / lasi_model_ready.csv).

LASI Wave 1 is a single-visit cross-sectional survey (66,859 adults), so comparisons
against LASI evaluate discrimination against prevalent (existing) heart disease rather
than 10-year incident risk.
"""

from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit


LASI_FEATURES = [
    "age", "sex", "sbp", "dbp", "pulse", "bmi", "diabetes",
    "smoking", "tobacco_use", "tobacco_current", "vigorous_activity",
    "moderate_activity", "family_hx_heart", "family_hx_stroke",
    "family_hx_diabetes",
]

OUTCOME = "heart_disease"


def _yes_no_to_binary(series: pd.Series) -> pd.Series:
    """Convert Yes/No or 1/0 series to float (0.0/1.0/NaN)."""
    if pd.api.types.is_numeric_dtype(series):
        return series.astype(float)
    mapping = {"yes": 1.0, "no": 0.0, "1": 1.0, "0": 0.0, "true": 1.0, "false": 0.0}
    return series.astype(str).str.strip().str.lower().map(mapping)


def _activity_to_binary(series: pd.Series) -> pd.Series:
    """Convert LASI activity frequency strings to binary (0=never/hardly ever, 1=active)."""
    if pd.api.types.is_numeric_dtype(series):
        return series.astype(float)
    def _conv(v):
        if pd.isna(v):
            return np.nan
        s = str(v).strip().lower()
        if s in ("hardly ever or never", "never", "no", "0"):
            return 0.0
        return 1.0
    return series.map(_conv)


def standardize_lasi_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Standardize real LASI Wave 1 processed CSV columns to the project schema.
    If the DataFrame already uses standardized columns, returns a clean copy.
    """
    if "age_years" not in df.columns and "average_systolic_bp_mmHg" not in df.columns:
        return df.copy()

    out = pd.DataFrame(index=df.index)
    for id_col in ("prim_key", "household_id", "state_code"):
        if id_col in df.columns:
            out[id_col] = df[id_col]

    out["age"] = pd.to_numeric(df["age_years"], errors="coerce")

    if pd.api.types.is_numeric_dtype(df["sex"]):
        out["sex"] = (df["sex"] == 1).astype(int)
    else:
        out["sex"] = (df["sex"].astype(str).str.strip().str.lower() == "male").astype(int)

    out["sbp"] = pd.to_numeric(df["average_systolic_bp_mmHg"], errors="coerce")
    out["dbp"] = pd.to_numeric(df["average_diastolic_bp_mmHg"], errors="coerce")
    if "average_pulse_bpm" in df.columns:
        out["pulse"] = pd.to_numeric(df["average_pulse_bpm"], errors="coerce")
    out["bmi"] = pd.to_numeric(df["BMI"], errors="coerce")

    out["diabetes"] = _yes_no_to_binary(df["diabetes"])
    if "current_smoking_only" in df.columns:
        out["smoking"] = _yes_no_to_binary(df["current_smoking_only"])
    if "current_tobacco_any" in df.columns:
        out["tobacco_current"] = _yes_no_to_binary(df["current_tobacco_any"])
    if "ever_tobacco" in df.columns:
        out["tobacco_use"] = _yes_no_to_binary(df["ever_tobacco"])
    elif "tobacco_status" in df.columns:
        out["tobacco_use"] = df["tobacco_status"].map(
            lambda x: np.nan if pd.isna(x) else (0.0 if str(x).strip().lower() == "never" else 1.0)
        )

    if "vigorous_activity_frequency" in df.columns:
        out["vigorous_activity"] = _activity_to_binary(df["vigorous_activity_frequency"])
    if "moderate_activity_frequency" in df.columns:
        out["moderate_activity"] = _activity_to_binary(df["moderate_activity_frequency"])

    if "family_history_heart_disease_any" in df.columns:
        out["family_hx_heart"] = _yes_no_to_binary(df["family_history_heart_disease_any"])
    if "family_history_stroke_any" in df.columns:
        out["family_hx_stroke"] = _yes_no_to_binary(df["family_history_stroke_any"])
    if "family_history_diabetes_any" in df.columns:
        out["family_hx_diabetes"] = _yes_no_to_binary(df["family_history_diabetes_any"])

    if "chronic_heart_disease" in df.columns:
        out["heart_disease"] = _yes_no_to_binary(df["chronic_heart_disease"])
    if "ihd_composite" in df.columns:
        out["ihd_composite"] = _yes_no_to_binary(df["ihd_composite"])
    if "coronary_disease_fixed" in df.columns:
        out["coronary_disease_fixed"] = _yes_no_to_binary(df["coronary_disease_fixed"])

    if "on_bp_medicine" in df.columns:
        out["on_bp_medication"] = _yes_no_to_binary(df["on_bp_medicine"])
    if "on_heart_medicine" in df.columns:
        out["on_heart_medication"] = _yes_no_to_binary(df["on_heart_medicine"])
    if "sbp_adj" in df.columns:
        out["sbp_adj"] = pd.to_numeric(df["sbp_adj"], errors="coerce")
    if "dbp_adj" in df.columns:
        out["dbp_adj"] = pd.to_numeric(df["dbp_adj"], errors="coerce")

    return out


def load_lasi_csv(path: Path) -> pd.DataFrame:
    """Load and standardize real LASI Wave 1 data from CSV."""
    df = pd.read_csv(path)
    df = standardize_lasi_dataframe(df)
    print(f"Loaded LASI CSV: {len(df):,} rows, {len(df.columns)} columns")
    return df


def load_lasi_stata(path: Path) -> pd.DataFrame:
    """Load LASI from raw Stata .dta file and extract relevant variables."""
    df = pd.read_stata(path, convert_categoricals=False)
    print(f"Loaded LASI Stata: {len(df):,} rows")
    return df


def import_lasi_processed_zip(zip_path: Path, processed_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Extract and standardize the real LASI Wave 1 processed dataset from zip archive,
    preserving the locked household-level train/test split.
    """
    zip_path = Path(zip_path)
    processed_dir = Path(processed_dir)
    processed_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path) as z:
        names = set(z.namelist())
        full_member = (
            "processed/lasi_model_ready_bpfix.csv"
            if "processed/lasi_model_ready_bpfix.csv" in names
            else "processed/lasi_model_ready.csv"
        )
        raw_full = pd.read_csv(z.open(full_member))
        full_df = standardize_lasi_dataframe(raw_full)

        if "processed/split_membership_locked.csv" in names:
            split_df = pd.read_csv(z.open("processed/split_membership_locked.csv"))
            train_keys = set(split_df.loc[split_df["set"] == "train", "prim_key"])
            test_keys = set(split_df.loc[split_df["set"] == "test", "prim_key"])
            train_df = full_df[full_df["prim_key"].isin(train_keys)].copy()
            test_df = full_df[full_df["prim_key"].isin(test_keys)].copy()
        elif "processed/lasi_train.csv" in names and "processed/lasi_test.csv" in names:
            train_df = standardize_lasi_dataframe(pd.read_csv(z.open("processed/lasi_train.csv")))
            test_df = standardize_lasi_dataframe(pd.read_csv(z.open("processed/lasi_test.csv")))
        else:
            valid_df = full_df.dropna(subset=[OUTCOME]).copy()
            train_df, test_df = household_split(valid_df)

    full_df.to_csv(processed_dir / "lasi_full.csv", index=False)
    train_df.to_csv(processed_dir / "lasi_train.csv", index=False)
    test_df.to_csv(processed_dir / "lasi_test.csv", index=False)

    print(
        f"Imported real LASI Wave 1: full={len(full_df):,}, "
        f"train={len(train_df):,}, test={len(test_df):,}"
    )
    return full_df, train_df, test_df


def generate_synthetic_lasi(
    n: int = 20000,
    seed: int = 42,
    prevalence: float = 0.07,
) -> pd.DataFrame:
    """
    Generate synthetic LASI-like data ONLY for unit testing when real data is absent.
    Never used for reported validation or production artifacts.
    """
    rng = np.random.RandomState(seed)

    n_households = n // 2
    household_id = rng.choice(n_households, size=n, replace=True)

    sex = rng.binomial(1, 0.48, n)
    age = rng.normal(60, 10, n).clip(45, 90).astype(int)

    sbp_base = 115 + 0.5 * (age - 45) + 5 * sex
    sbp = (sbp_base + rng.normal(0, 15, n)).clip(80, 220).astype(int)
    dbp = (sbp * 0.6 + rng.normal(5, 8, n)).clip(40, 130).astype(int)
    pulse = rng.normal(72, 10, n).clip(45, 110).astype(int)

    bmi = (rng.normal(23.5, 4.2, n) + 0.5 * sex).clip(14, 45).round(1)

    diabetes = rng.binomial(1, 0.12 + 0.003 * (age - 45), n)
    smoke_rate = np.where(sex == 1, 0.20, 0.02)
    tobacco_current = rng.binomial(1, smoke_rate)
    tobacco_use = np.maximum(tobacco_current, rng.binomial(1, smoke_rate * 1.5))

    vigorous = rng.binomial(1, 0.08, n)
    moderate = rng.binomial(1, 0.25, n)
    fhx_heart = rng.binomial(1, 0.12, n)
    fhx_stroke = rng.binomial(1, 0.08, n)
    fhx_diabetes = rng.binomial(1, 0.15, n)

    logit = (
        -3.5
        + 0.05 * (age - 45)
        + 0.3 * sex
        + 0.012 * (sbp - 130)
        + 0.5 * diabetes
        + 0.3 * tobacco_current
        - 0.2 * moderate
        + 0.2 * fhx_heart
        + 0.01 * (bmi - 23)
    )

    prob = 1 / (1 + np.exp(-logit))
    heart_disease = rng.binomial(1, prob)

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
        "sbp": sbp_observed,
        "sbp_true": sbp,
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

    target_n_cases = int(n * prevalence)
    actual_cases = df["heart_disease"].sum()
    if actual_cases > target_n_cases:
        excess = actual_cases - target_n_cases
        case_idx = df[df["heart_disease"] == 1].index
        drop_idx = rng.choice(case_idx, size=min(excess, len(case_idx)), replace=False)
        df.loc[drop_idx, "heart_disease"] = 0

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
    use_synthetic: bool = False,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Full LASI pipeline: load real LASI Wave 1 processed data (or explicit path) -> split -> save.

    Returns (full_df, train_df, test_df).
    """
    data_dir = Path(data_dir)
    processed_dir = data_dir / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)

    full_csv = processed_dir / "lasi_full.csv"
    train_csv = processed_dir / "lasi_train.csv"
    test_csv = processed_dir / "lasi_test.csv"

    if lasi_path and Path(lasi_path).exists():
        p = Path(lasi_path)
        suffix = p.suffix.lower()
        if suffix == ".zip":
            return import_lasi_processed_zip(p, processed_dir)
        elif suffix == ".dta":
            df = load_lasi_stata(p)
        else:
            df = load_lasi_csv(p)
        valid_df = df.dropna(subset=[OUTCOME]).copy()
        train, test = household_split(valid_df)
        df.to_csv(full_csv, index=False)
        train.to_csv(train_csv, index=False)
        test.to_csv(test_csv, index=False)
        return df, train, test

    if full_csv.exists() and train_csv.exists() and test_csv.exists():
        print(f"Loading real LASI Wave 1 processed files from {processed_dir}")
        df = load_lasi_csv(full_csv)
        train = load_lasi_csv(train_csv)
        test = load_lasi_csv(test_csv)
        return df, train, test

    if full_csv.exists():
        df = load_lasi_csv(full_csv)
        valid_df = df.dropna(subset=[OUTCOME]).copy()
        train, test = household_split(valid_df)
        train.to_csv(train_csv, index=False)
        test.to_csv(test_csv, index=False)
        return df, train, test

    if use_synthetic:
        print("Real LASI data not found — generating synthetic dataset for unit testing only")
        df = generate_synthetic_lasi()
        train, test = household_split(df)
        df.to_csv(full_csv, index=False)
        train.to_csv(train_csv, index=False)
        test.to_csv(test_csv, index=False)
        return df, train, test

    raise FileNotFoundError(
        "Real LASI Wave 1 data not found in data/processed/. "
        "Pass --lasi-path to load processed LASI Wave 1 CSV or zip."
    )
