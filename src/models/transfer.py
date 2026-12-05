"""
Cross-population transfer: apply NHANES Cox coefficients to LASI participants.

The core idea: train on NHANES (US, longitudinal, BP measured before death)
and apply to LASI (India, cross-sectional) so that BP correctly predicts risk.

Recalibration adjusts the baseline survival to match Indian CVD rates.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from lifelines import CoxPHFitter


def transfer_risk(
    cph: CoxPHFitter,
    lasi_df: pd.DataFrame,
    horizon: float = 10.0,
    target_prevalence: float | None = None,
) -> pd.DataFrame:
    """
    Apply NHANES Cox model to LASI participants to get 10-year CVD risk.

    Parameters
    ----------
    cph : trained NHANES Cox model
    lasi_df : LASI participants with matching feature columns
    horizon : prediction horizon in years
    target_prevalence : if set, recalibrate baseline survival so mean predicted
                        risk matches this value (Indian CVD prevalence, e.g. 0.07)

    Returns
    -------
    DataFrame with columns: original features + nhanes_risk_10yr + risk_band
    """
    features = [c for c in cph.params_.index]

    missing = [f for f in features if f not in lasi_df.columns]
    if missing:
        raise ValueError(f"LASI data missing features: {missing}")

    X = lasi_df[features].copy()
    n_before = len(X)
    X = X.dropna()
    n_after = len(X)
    if n_before != n_after:
        print(f"  Dropped {n_before - n_after} rows with missing features")

    # Compute linear predictor: beta . x
    lp = X.values @ cph.params_.values

    # Get baseline survival at horizon
    baseline_sf = cph.baseline_survival_
    if horizon in baseline_sf.index:
        s0 = baseline_sf.loc[horizon].values[0]
    else:
        idx = baseline_sf.index.get_indexer([horizon], method="nearest")[0]
        s0 = baseline_sf.iloc[idx].values[0]

    # 10-year risk: 1 - S_0(t)^exp(lp)
    risk = 1.0 - s0 ** np.exp(lp)

    # Recalibrate if target prevalence provided
    if target_prevalence is not None and target_prevalence > 0:
        mean_risk = risk.mean()
        if mean_risk > 0:
            calibration_factor = np.log(1 - target_prevalence) / np.log(1 - mean_risk)
            risk_calibrated = 1.0 - (1.0 - risk) ** calibration_factor
            print(f"  Recalibration: mean risk {mean_risk:.4f} -> {risk_calibrated.mean():.4f}")
            print(f"  Target prevalence: {target_prevalence:.4f}")
            risk = risk_calibrated

    risk = np.clip(risk, 0.0, 1.0)

    result = lasi_df.loc[X.index].copy()
    result["nhanes_risk_10yr"] = risk
    result["nhanes_risk_band"] = pd.cut(
        risk,
        bins=[0, 0.05, 0.10, 0.20, 1.0],
        labels=["Low", "Moderate", "High", "Very High"],
        include_lowest=True,
    )

    return result


def compare_directions(
    lasi_model_risks: pd.Series,
    nhanes_transfer_risks: pd.Series,
    sbp: pd.Series,
) -> dict:
    """
    Compare how SBP correlates with risk in both models.
    LASI model should show negative correlation (reverse causation),
    NHANES transfer should show positive (correct).
    """
    from scipy.stats import spearmanr

    lasi_corr, lasi_p = spearmanr(sbp, lasi_model_risks)
    nhanes_corr, nhanes_p = spearmanr(sbp, nhanes_transfer_risks)

    return {
        "lasi_sbp_correlation": float(lasi_corr),
        "lasi_sbp_p_value": float(lasi_p),
        "lasi_direction": "correct" if lasi_corr > 0 else "REVERSED",
        "nhanes_sbp_correlation": float(nhanes_corr),
        "nhanes_sbp_p_value": float(nhanes_p),
        "nhanes_direction": "correct" if nhanes_corr > 0 else "REVERSED",
    }
