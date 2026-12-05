"""
Calibration metrics: E/O ratio, calibration slope, Hosmer-Lemeshow, plots.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import chi2
from sklearn.linear_model import LogisticRegression


def expected_observed_ratio(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    """E/O ratio: sum of predicted probabilities / count of observed events."""
    expected = np.sum(y_pred)
    observed = np.sum(y_true)
    eo = expected / observed if observed > 0 else float("nan")
    return {"expected": float(expected), "observed": float(observed), "eo_ratio": float(eo)}


def calibration_slope(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    """
    Calibration slope: logistic regression of observed on logit(predicted).
    Perfect calibration: slope=1.0, intercept=0.0.
    """
    logit_pred = np.log(np.clip(y_pred, 1e-7, 1 - 1e-7) / (1 - np.clip(y_pred, 1e-7, 1 - 1e-7)))

    lr = LogisticRegression(penalty=None, solver="lbfgs", max_iter=1000)
    lr.fit(logit_pred.reshape(-1, 1), y_true)

    return {
        "slope": float(lr.coef_[0][0]),
        "intercept": float(lr.intercept_[0]),
    }


def hosmer_lemeshow(y_true: np.ndarray, y_pred: np.ndarray, n_groups: int = 10) -> dict:
    """Hosmer-Lemeshow goodness-of-fit test."""
    order = np.argsort(y_pred)
    y_true = np.asarray(y_true)[order]
    y_pred = np.asarray(y_pred)[order]

    groups = np.array_split(np.arange(len(y_true)), n_groups)

    hl_stat = 0.0
    group_data = []
    for g in groups:
        obs = y_true[g].sum()
        exp = y_pred[g].sum()
        n = len(g)
        pred_mean = y_pred[g].mean()

        if exp > 0 and (n - exp) > 0:
            hl_stat += (obs - exp) ** 2 / exp + ((n - obs) - (n - exp)) ** 2 / (n - exp)

        group_data.append({
            "n": int(n),
            "observed": int(obs),
            "expected": float(exp),
            "mean_predicted": float(pred_mean),
            "observed_rate": float(obs / n) if n > 0 else 0,
        })

    df = n_groups - 2
    p_value = 1 - chi2.cdf(hl_stat, df) if df > 0 else float("nan")

    return {
        "statistic": float(hl_stat),
        "df": df,
        "p_value": float(p_value),
        "groups": group_data,
    }


def calibration_plot_data(y_true: np.ndarray, y_pred: np.ndarray, n_bins: int = 10) -> dict:
    """Get data for calibration plot (predicted vs observed by decile)."""
    order = np.argsort(y_pred)
    y_true = np.asarray(y_true)[order]
    y_pred = np.asarray(y_pred)[order]

    bins = np.array_split(np.arange(len(y_true)), n_bins)

    predicted = []
    observed = []
    sizes = []
    for b in bins:
        predicted.append(float(y_pred[b].mean()))
        observed.append(float(y_true[b].mean()))
        sizes.append(int(len(b)))

    return {"predicted": predicted, "observed": observed, "bin_sizes": sizes}


def full_calibration_report(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    """Complete calibration evaluation."""
    return {
        "eo_ratio": expected_observed_ratio(y_true, y_pred),
        "slope": calibration_slope(y_true, y_pred),
        "hosmer_lemeshow": hosmer_lemeshow(y_true, y_pred),
        "plot_data": calibration_plot_data(y_true, y_pred),
    }
