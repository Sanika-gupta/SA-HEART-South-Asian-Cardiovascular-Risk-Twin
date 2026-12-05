"""
Fairness / equity analysis — model performance across demographic subgroups.

Checks: AUC by subgroup, calibration by subgroup, equalized odds.
Flags groups where the model is unreliable.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from src.validation.calibration import expected_observed_ratio, calibration_slope


def fairness_report(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    groups: pd.DataFrame,
    min_group_size: int = 50,
    min_events: int = 10,
    auc_threshold: float = 0.60,
) -> dict:
    """
    Comprehensive fairness analysis across all group columns.

    Parameters
    ----------
    y_true : binary outcome
    y_pred : predicted probabilities
    groups : DataFrame with columns like 'sex', 'age_band', 'region', 'urban_rural'
    min_group_size : minimum N to evaluate a subgroup
    min_events : minimum events to compute AUC
    auc_threshold : flag groups below this AUC
    """
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)

    report = {"subgroups": {}, "flags": [], "summary": {}}

    for col in groups.columns:
        col_results = {}
        for group_name in sorted(groups[col].dropna().unique()):
            mask = groups[col] == group_name
            n = mask.sum()
            n_events = y_true[mask].sum()

            if n < min_group_size:
                col_results[str(group_name)] = {"n": int(n), "skip": "too_small"}
                continue

            result = {"n": int(n), "n_events": int(n_events), "prevalence": float(y_true[mask].mean())}

            if n_events >= min_events and n_events < n:
                result["auc"] = float(roc_auc_score(y_true[mask], y_pred[mask]))
                if result["auc"] < auc_threshold:
                    report["flags"].append(
                        f"{col}={group_name}: AUC={result['auc']:.3f} < {auc_threshold}"
                    )
            else:
                result["auc"] = None

            eo = expected_observed_ratio(y_true[mask], y_pred[mask])
            result["eo_ratio"] = eo["eo_ratio"]

            # Equalized odds components
            if n_events > 0:
                result["tpr_at_10pct"] = float(
                    ((y_pred[mask] >= 0.10) & (y_true[mask] == 1)).sum() / n_events
                )
            if (n - n_events) > 0:
                result["fpr_at_10pct"] = float(
                    ((y_pred[mask] >= 0.10) & (y_true[mask] == 0)).sum() / (n - n_events)
                )

            col_results[str(group_name)] = result

        report["subgroups"][col] = col_results

    # Overall equalized odds check
    report["summary"]["n_flags"] = len(report["flags"])
    report["summary"]["n_subgroups_evaluated"] = sum(
        len(v) for v in report["subgroups"].values()
    )

    return report


def age_band(age: pd.Series) -> pd.Series:
    """Convert continuous age to 10-year bands."""
    return pd.cut(
        age,
        bins=[0, 49, 59, 69, 100],
        labels=["40-49", "50-59", "60-69", "70+"],
        right=True,
    )
