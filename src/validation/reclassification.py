"""
Net Reclassification Index (NRI) — Pencina et al. 2008.

Quantifies how many people are correctly reclassified into a different risk
category by the new model vs the reference model.

Reference: Pencina MJ et al. Stat Med 2008; 27(2): 157-72.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


DEFAULT_THRESHOLDS = [0.05, 0.10, 0.20]  # Low/Moderate/High/Very High


def categorize_risk(
    probs: np.ndarray,
    thresholds: list[float] | None = None,
) -> np.ndarray:
    """Assign risk categories based on thresholds."""
    if thresholds is None:
        thresholds = DEFAULT_THRESHOLDS

    cats = np.zeros(len(probs), dtype=int)
    for t in sorted(thresholds):
        cats[probs >= t] += 1
    return cats


def categorical_nri(
    y_true: np.ndarray,
    p_old: np.ndarray,
    p_new: np.ndarray,
    thresholds: list[float] | None = None,
) -> dict:
    """
    Categorical NRI: fraction of events correctly reclassified up minus
    fraction incorrectly reclassified down, plus the same for non-events
    (down minus up).
    """
    y = np.asarray(y_true, dtype=int)
    cat_old = categorize_risk(np.asarray(p_old), thresholds)
    cat_new = categorize_risk(np.asarray(p_new), thresholds)

    events = y == 1
    non_events = y == 0

    # Events: want to be reclassified UP (higher risk category)
    event_up = ((cat_new > cat_old) & events).sum()
    event_down = ((cat_new < cat_old) & events).sum()
    n_events = events.sum()

    # Non-events: want to be reclassified DOWN (lower risk category)
    nonevent_down = ((cat_new < cat_old) & non_events).sum()
    nonevent_up = ((cat_new > cat_old) & non_events).sum()
    n_nonevents = non_events.sum()

    event_nri = (event_up - event_down) / n_events if n_events > 0 else 0
    nonevent_nri = (nonevent_down - nonevent_up) / n_nonevents if n_nonevents > 0 else 0
    total_nri = event_nri + nonevent_nri

    return {
        "event_nri": float(event_nri),
        "nonevent_nri": float(nonevent_nri),
        "total_nri": float(total_nri),
        "events_reclassified_up": int(event_up),
        "events_reclassified_down": int(event_down),
        "nonevents_reclassified_down": int(nonevent_down),
        "nonevents_reclassified_up": int(nonevent_up),
        "n_events": int(n_events),
        "n_nonevents": int(n_nonevents),
    }


def continuous_nri(
    y_true: np.ndarray,
    p_old: np.ndarray,
    p_new: np.ndarray,
) -> dict:
    """
    Continuous NRI (Pencina 2008): uses probability changes directly
    without category boundaries.
    """
    y = np.asarray(y_true, dtype=int)
    diff = np.asarray(p_new) - np.asarray(p_old)

    events = y == 1
    non_events = y == 0

    # Events: positive if new model gives higher prob (correctly identifying risk)
    event_nri = (diff[events] > 0).mean() - (diff[events] < 0).mean() if events.sum() > 0 else 0

    # Non-events: positive if new model gives lower prob (correctly de-flagging)
    nonevent_nri = (diff[non_events] < 0).mean() - (diff[non_events] > 0).mean() if non_events.sum() > 0 else 0

    return {
        "event_nri": float(event_nri),
        "nonevent_nri": float(nonevent_nri),
        "total_nri": float(event_nri + nonevent_nri),
    }


def reclassification_table(
    y_true: np.ndarray,
    p_old: np.ndarray,
    p_new: np.ndarray,
    thresholds: list[float] | None = None,
    labels: list[str] | None = None,
) -> pd.DataFrame:
    """
    Cross-tabulation of old vs new risk categories, separately for
    events and non-events.
    """
    if thresholds is None:
        thresholds = DEFAULT_THRESHOLDS
    if labels is None:
        labels = ["Low", "Moderate", "High", "Very High"]

    cat_old = categorize_risk(np.asarray(p_old), thresholds)
    cat_new = categorize_risk(np.asarray(p_new), thresholds)
    y = np.asarray(y_true, dtype=int)

    rows = []
    for event_label, mask in [("Event", y == 1), ("Non-event", y == 0)]:
        for old_cat in range(len(labels)):
            for new_cat in range(len(labels)):
                count = ((cat_old == old_cat) & (cat_new == new_cat) & mask).sum()
                if count > 0:
                    rows.append({
                        "outcome": event_label,
                        "old_category": labels[old_cat],
                        "new_category": labels[new_cat],
                        "count": int(count),
                        "reclassified": "up" if new_cat > old_cat else "down" if new_cat < old_cat else "same",
                    })

    return pd.DataFrame(rows)
