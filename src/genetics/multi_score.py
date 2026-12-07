"""
NOTE: NOT USED. Planned comparison only; no score other than PGS002809 was run,
and the metadata below is not verified (PGS000296 is described in the report as
the South-Asian-validated score, Wang 2020). Nothing in the app or results uses this file.

Multi-PGS comparison — scores multiple CAD polygenic risk scores and ranks
them by ancestry bias magnitude.

Extends our earlier single-score approach to a systematic audit of
which PRS transfers best to South Asian populations.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


CANDIDATE_PGS = {
    "PGS000296": {
        "n_variants": 6_630_150,
        "ancestry": "EUR",
        "method": "LDpred",
        "source": "Khera et al. 2018",
    },
    "PGS002809": {
        "n_variants": 205,
        "ancestry": "EUR",
        "method": "P+T",
        "source": "Ahmed et al. 2022 (GRS_CAD)",
    },
    "PGS000018": {
        "n_variants": 46,
        "ancestry": "EUR",
        "method": "P+T (genome-wide significant)",
        "source": "Abraham et al. 2016",
    },
    "PGS000337": {
        "n_variants": 1_745_180,
        "ancestry": "EUR",
        "method": "PRS-CS",
        "source": "Mars et al. 2020",
    },
    "PGS001839": {
        "n_variants": 241,
        "ancestry": "Multi",
        "method": "P+T",
        "source": "Riveros-Mckay et al. 2021",
    },
}


def compare_multiple_prs(
    score_files: dict[str, Path],
    population_col: str = "population",
) -> pd.DataFrame:
    """
    Compare multiple PGS scores for ancestry bias.

    score_files: {pgs_id: path_to_csv} where CSV has columns:
        sample_id, score, z_score, population (SAS/EUR)
    """
    from scipy import stats

    results = []

    for pgs_id, path in score_files.items():
        df = pd.read_csv(path)

        sas = df[df[population_col] == "SAS"]["z_score"].dropna()
        eur = df[df[population_col] == "EUR"]["z_score"].dropna()

        if len(sas) < 10 or len(eur) < 10:
            continue

        pooled_std = np.sqrt((sas.std() ** 2 + eur.std() ** 2) / 2)
        cohens_d = (sas.mean() - eur.mean()) / pooled_std if pooled_std > 0 else 0

        t_stat, t_p = stats.ttest_ind(sas, eur, equal_var=False)

        eur_80th = eur.quantile(0.80)
        sas_above = (sas > eur_80th).mean() * 100

        info = CANDIDATE_PGS.get(pgs_id, {})

        results.append({
            "pgs_id": pgs_id,
            "n_variants": info.get("n_variants", "unknown"),
            "ancestry": info.get("ancestry", "unknown"),
            "method": info.get("method", "unknown"),
            "source": info.get("source", "unknown"),
            "cohens_d": abs(float(cohens_d)),
            "direction": "SAS > EUR" if cohens_d > 0 else "EUR > SAS",
            "welch_p": float(t_p),
            "sas_above_eur_p80": float(sas_above),
            "sas_mean_z": float(sas.mean()),
            "eur_mean_z": float(eur.mean()),
        })

    comparison = pd.DataFrame(results)
    if len(comparison) > 0:
        comparison = comparison.sort_values("cohens_d", ascending=True)
        comparison["rank_least_biased"] = range(1, len(comparison) + 1)

    return comparison


def rank_transferability(comparison: pd.DataFrame) -> dict:
    """
    Rank PRS by transferability to South Asian populations.
    Lower Cohen's d = better transferability.
    """
    if len(comparison) == 0:
        return {"ranked": [], "best": None, "worst": None}

    ranked = comparison.sort_values("cohens_d").to_dict("records")

    return {
        "ranked": ranked,
        "best": ranked[0]["pgs_id"] if ranked else None,
        "worst": ranked[-1]["pgs_id"] if ranked else None,
        "best_cohens_d": ranked[0]["cohens_d"] if ranked else None,
        "worst_cohens_d": ranked[-1]["cohens_d"] if ranked else None,
        "n_scores_compared": len(ranked),
    }


def variant_count_vs_bias(comparison: pd.DataFrame) -> dict:
    """
    Test whether larger PRS (more variants) have larger ancestry bias.
    This is a key finding: genome-wide scores amplify LD-driven ancestry differences.
    """
    from scipy import stats

    df = comparison.dropna(subset=["n_variants", "cohens_d"])
    df = df[df["n_variants"] != "unknown"]
    df["n_variants"] = pd.to_numeric(df["n_variants"])

    if len(df) < 3:
        return {"correlation": None, "message": "Too few scores to test correlation"}

    log_variants = np.log10(df["n_variants"])
    r, p = stats.spearmanr(log_variants, df["cohens_d"])

    return {
        "spearman_r": float(r),
        "p_value": float(p),
        "n_scores": len(df),
        "finding": (
            "Larger PRS show greater ancestry bias (more variants → more LD differences)"
            if r > 0.3 and p < 0.1
            else "No clear relationship between PRS size and ancestry bias"
        ),
    }


def save_multi_prs_report(
    comparison: pd.DataFrame,
    ranking: dict,
    size_bias: dict,
    artifacts_dir: Path,
) -> None:
    """Save multi-PRS comparison results."""
    import json
    artifacts_dir = Path(artifacts_dir)
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    comparison.to_csv(artifacts_dir / "multi_prs_comparison.csv", index=False)

    report = {
        "ranking": ranking,
        "variant_count_vs_bias": size_bias,
        "n_scores": len(comparison),
    }

    with open(artifacts_dir / "multi_prs_report.json", "w") as f:
        json.dump(report, f, indent=2, default=str)

    print(f"Saved multi-PRS report to {artifacts_dir}")
