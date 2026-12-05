"""
PRS ancestry bias audit — compares SAS vs EUR PRS distributions.

Quantifies the transferability gap when European-derived polygenic risk scores
are applied to South Asian populations.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


def load_scores(scores_csv: Path) -> pd.DataFrame:
    """Load pre-computed PRS scores with population labels."""
    return pd.read_csv(scores_csv)


def ancestry_bias_report(scores: pd.DataFrame) -> dict:
    """
    Generate a full ancestry bias audit report.

    Expects columns: sample_id, score, z_score, sigmoid, population (SAS/EUR).
    """
    from scipy import stats

    sas = scores[scores["population"] == "SAS"]
    eur = scores[scores["population"] == "EUR"]

    # Distribution statistics
    sas_z = sas["z_score"].dropna()
    eur_z = eur["z_score"].dropna()

    t_stat, t_p = stats.ttest_ind(sas_z, eur_z, equal_var=False)

    pooled_std = np.sqrt((sas_z.std() ** 2 + eur_z.std() ** 2) / 2)
    cohens_d = (sas_z.mean() - eur_z.mean()) / pooled_std if pooled_std > 0 else 0

    ks_stat, ks_p = stats.ks_2samp(sas_z, eur_z)

    # Percentile analysis
    eur_percentiles = [20, 50, 80]
    percentile_results = {}
    for pct in eur_percentiles:
        threshold = eur_z.quantile(pct / 100)
        sas_above = (sas_z > threshold).mean() * 100
        percentile_results[f"sas_above_eur_p{pct}"] = float(sas_above)

    # Risk reclassification impact
    # Using sigmoid-transformed scores as proxy for risk
    sas_sig = sas["sigmoid"].dropna()
    eur_sig = eur["sigmoid"].dropna()

    risk_categories = {"low": (0, 0.3), "moderate": (0.3, 0.6), "high": (0.6, 1.0)}
    reclassification = {}
    for cat, (lo, hi) in risk_categories.items():
        sas_in_cat = ((sas_sig >= lo) & (sas_sig < hi)).mean() * 100
        eur_in_cat = ((eur_sig >= lo) & (eur_sig < hi)).mean() * 100
        reclassification[cat] = {
            "sas_pct": float(sas_in_cat),
            "eur_pct": float(eur_in_cat),
            "difference_pct": float(sas_in_cat - eur_in_cat),
        }

    report = {
        "n_sas": len(sas),
        "n_eur": len(eur),
        "distribution": {
            "sas_mean_z": float(sas_z.mean()),
            "sas_std_z": float(sas_z.std()),
            "eur_mean_z": float(eur_z.mean()),
            "eur_std_z": float(eur_z.std()),
            "shift_cohens_d": float(cohens_d),
        },
        "tests": {
            "welch_t": float(t_stat),
            "welch_p": float(t_p),
            "ks_d": float(ks_stat),
            "ks_p": float(ks_p),
        },
        "percentile_comparison": percentile_results,
        "risk_reclassification": reclassification,
        "bias_severity": _classify_bias(abs(cohens_d)),
        "recommendation": _recommendation(abs(cohens_d)),
    }

    return report


def _classify_bias(cohens_d: float) -> str:
    """Classify bias severity by Cohen's d."""
    if cohens_d < 0.2:
        return "negligible"
    elif cohens_d < 0.5:
        return "small"
    elif cohens_d < 0.8:
        return "medium"
    return "large"


def _recommendation(cohens_d: float) -> str:
    """Generate recommendation based on bias severity."""
    if cohens_d < 0.2:
        return "PRS transferable with minor recalibration"
    elif cohens_d < 0.5:
        return "PRS requires population-specific recalibration before clinical use"
    elif cohens_d < 0.8:
        return "PRS shows substantial ancestry bias; use ancestry-adjusted thresholds"
    return "PRS not directly transferable; South Asian-specific PRS development needed"


def generate_audit_summary(report: dict) -> str:
    """Generate human-readable audit summary."""
    lines = [
        "PRS Ancestry Bias Audit Summary",
        "=" * 40,
        f"Samples: SAS={report['n_sas']}, EUR={report['n_eur']}",
        f"Mean shift: {report['distribution']['shift_cohens_d']:.3f} SD (Cohen's d)",
        f"Bias severity: {report['bias_severity']}",
        f"",
        f"SAS above EUR 80th percentile: {report['percentile_comparison'].get('sas_above_eur_p80', 'N/A'):.1f}%",
        f"  (expected if unbiased: 20.0%)",
        f"",
        f"Statistical tests:",
        f"  Welch t-test: t={report['tests']['welch_t']:.2f}, p={report['tests']['welch_p']:.2e}",
        f"  KS test: D={report['tests']['ks_d']:.3f}, p={report['tests']['ks_p']:.2e}",
        f"",
        f"Recommendation: {report['recommendation']}",
    ]
    return "\n".join(lines)


def save_audit(report: dict, artifacts_dir: Path) -> None:
    """Save audit report as JSON."""
    import json
    artifacts_dir = Path(artifacts_dir)
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    with open(artifacts_dir / "genetics_audit.json", "w") as f:
        json.dump(report, f, indent=2, default=str)

    summary = generate_audit_summary(report)
    with open(artifacts_dir / "genetics_audit_summary.txt", "w") as f:
        f.write(summary)

    print(f"Saved genetics audit to {artifacts_dir}")
