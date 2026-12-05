"""
Discrimination metrics: AUC-ROC with bootstrap CIs, subgroup AUCs.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, roc_curve


def auc_with_ci(
    y_true: np.ndarray,
    y_score: np.ndarray,
    n_bootstrap: int = 1000,
    seed: int = 42,
    cluster_ids: np.ndarray | None = None,
) -> dict:
    """
    AUC-ROC with bootstrap 95% confidence intervals.

    If cluster_ids provided, uses cluster bootstrap (e.g., household-level
    for LASI to account for family correlation).
    """
    y_true = np.asarray(y_true)
    y_score = np.asarray(y_score)

    if len(np.unique(y_true)) < 2:
        return {"auc": float("nan"), "ci_low": float("nan"), "ci_high": float("nan")}

    point_auc = roc_auc_score(y_true, y_score)

    rng = np.random.RandomState(seed)
    boot_aucs = []

    for _ in range(n_bootstrap):
        if cluster_ids is not None:
            unique_clusters = np.unique(cluster_ids)
            sampled = rng.choice(unique_clusters, size=len(unique_clusters), replace=True)
            idx = np.concatenate([np.where(cluster_ids == c)[0] for c in sampled])
        else:
            idx = rng.choice(len(y_true), size=len(y_true), replace=True)

        y_t = y_true[idx]
        y_s = y_score[idx]

        if len(np.unique(y_t)) < 2:
            continue

        boot_aucs.append(roc_auc_score(y_t, y_s))

    boot_aucs = np.array(boot_aucs)

    return {
        "auc": float(point_auc),
        "ci_low": float(np.percentile(boot_aucs, 2.5)),
        "ci_high": float(np.percentile(boot_aucs, 97.5)),
        "n_bootstrap": len(boot_aucs),
    }


def subgroup_auc(
    y_true: np.ndarray,
    y_score: np.ndarray,
    groups: pd.Series,
    n_bootstrap: int = 500,
) -> dict:
    """AUC by subgroup (e.g., sex, age band)."""
    results = {}
    for group_name in sorted(groups.unique()):
        mask = groups == group_name
        if mask.sum() < 20 or len(np.unique(y_true[mask])) < 2:
            results[str(group_name)] = {"auc": float("nan"), "n": int(mask.sum())}
            continue

        result = auc_with_ci(y_true[mask], y_score[mask], n_bootstrap=n_bootstrap)
        result["n"] = int(mask.sum())
        result["n_events"] = int(y_true[mask].sum())
        results[str(group_name)] = result

    return results


def roc_curve_data(y_true: np.ndarray, y_score: np.ndarray) -> dict:
    """Get ROC curve points for plotting."""
    fpr, tpr, thresholds = roc_curve(y_true, y_score)
    return {
        "fpr": fpr.tolist(),
        "tpr": tpr.tolist(),
        "thresholds": thresholds.tolist(),
        "auc": float(roc_auc_score(y_true, y_score)),
    }
