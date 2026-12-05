"""
Decision Curve Analysis (DCA) — Vickers & Elkin 2006.

Shows the clinical utility of a prediction model by computing net benefit
at each treatment threshold. A model is useful if its net benefit exceeds
both "treat all" and "treat none" strategies.

Reference: Vickers AJ, Elkin EB. Med Decis Making 2006; 26(6): 565-74.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def net_benefit(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    threshold: float,
) -> float:
    """Net benefit at a single threshold."""
    n = len(y_true)
    if n == 0:
        return 0.0

    positive = (y_pred >= threshold)
    tp = ((positive) & (y_true == 1)).sum()
    fp = ((positive) & (y_true == 0)).sum()

    weight = threshold / (1.0 - threshold) if threshold < 1.0 else float("inf")
    nb = tp / n - fp / n * weight
    return float(nb)


def treat_all_benefit(y_true: np.ndarray, threshold: float) -> float:
    """Net benefit of treating everyone."""
    prevalence = y_true.mean()
    weight = threshold / (1.0 - threshold) if threshold < 1.0 else float("inf")
    return float(prevalence - (1 - prevalence) * weight)


def decision_curve(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    thresholds: np.ndarray | None = None,
) -> dict:
    """
    Compute full decision curve for a model.

    Returns threshold-indexed net benefit for model, treat-all, and treat-none.
    """
    y_true = np.asarray(y_true, dtype=int)
    y_pred = np.asarray(y_pred, dtype=float)

    if thresholds is None:
        thresholds = np.arange(0.01, 0.50, 0.01)

    model_nb = []
    all_nb = []

    for t in thresholds:
        model_nb.append(net_benefit(y_true, y_pred, t))
        all_nb.append(treat_all_benefit(y_true, t))

    return {
        "thresholds": thresholds.tolist(),
        "model": model_nb,
        "treat_all": all_nb,
        "treat_none": [0.0] * len(thresholds),
    }


def compare_models_dca(
    y_true: np.ndarray,
    models: dict[str, np.ndarray],
    thresholds: np.ndarray | None = None,
) -> dict:
    """
    Decision curve analysis comparing multiple models.

    Parameters
    ----------
    y_true : binary outcome
    models : dict mapping model name to predicted probabilities
    thresholds : threshold range (default 1-50%)
    """
    y_true = np.asarray(y_true, dtype=int)
    if thresholds is None:
        thresholds = np.arange(0.01, 0.50, 0.01)

    results = {
        "thresholds": thresholds.tolist(),
        "treat_all": [treat_all_benefit(y_true, t) for t in thresholds],
        "treat_none": [0.0] * len(thresholds),
    }

    for name, y_pred in models.items():
        y_pred = np.asarray(y_pred, dtype=float)
        results[name] = [net_benefit(y_true, y_pred, t) for t in thresholds]

    return results


def useful_range(dca_result: dict, model_name: str) -> dict:
    """Find the threshold range where the model has positive net benefit
    exceeding both treat-all and treat-none."""
    thresholds = dca_result["thresholds"]
    model_nb = dca_result[model_name]
    all_nb = dca_result["treat_all"]

    useful = []
    for i, t in enumerate(thresholds):
        if model_nb[i] > 0 and model_nb[i] > max(all_nb[i], 0):
            useful.append(t)

    if not useful:
        return {"useful": False, "range_low": None, "range_high": None}

    return {
        "useful": True,
        "range_low": float(min(useful)),
        "range_high": float(max(useful)),
        "peak_threshold": float(useful[np.argmax([model_nb[thresholds.index(t)] for t in useful])]),
    }
