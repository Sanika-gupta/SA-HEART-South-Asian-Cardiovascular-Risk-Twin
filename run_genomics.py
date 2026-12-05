"""
Run 1000 Genomes Phase 3 PRS pipeline with PGS002809 (205 CAD variants, 203 matched).

Uses PLINK2 position-based matching (--set-missing-var-ids @:#) against
harmonized GRCh37 coordinates (hm_chr:hm_pos) because 1000 Genomes Phase 3 VCFs
have '.' in the ID column. Effect weights come from column 5 (`effect_weight`)
of PGS002809_hmPOS_GRCh37.txt.gz (extracted into PGS002809_posid.txt).

Reproduces artifacts/prs_comparison.json and data/genomics/PGS002809_all_scores.csv.
"""

from __future__ import annotations

import gzip
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, ".")
import numpy as np
import pandas as pd
from scipy import stats

TOOLS = Path("tools")
DATA = Path("data/genomics")
ARTIFACTS = Path("artifacts")
DATA.mkdir(parents=True, exist_ok=True)
ARTIFACTS.mkdir(parents=True, exist_ok=True)

FTP_1KG = "https://ftp.1000genomes.ebi.ac.uk/vol1/ftp/release/20130502"
PGS_URL = (
    "https://ftp.ebi.ac.uk/pub/databases/spot/pgs/scores/PGS002809/"
    "ScoringFiles/Harmonized/PGS002809_hmPOS_GRCh37.txt.gz"
)
SUPER_POPS = ["SAS", "EUR", "EAS", "AFR", "AMR"]


def _resolve_plink2() -> str:
    local_bin = TOOLS / ("plink2.exe" if platform.system() == "Windows" else "plink2")
    if local_bin.exists():
        return str(local_bin)
    found = shutil.which("plink2")
    if found:
        return found
    raise FileNotFoundError(
        "PLINK2 binary not found in tools/ or PATH. Download from https://www.cog-genomics.org/plink/2.0/"
    )


def download_file(url: str, dest: Path) -> Path:
    if dest.exists():
        print(f"  Already exists: {dest.name}")
        return dest
    print(f"  Downloading {dest.name}...")
    urllib.request.urlretrieve(url, dest)
    return dest


def step1_prepare_pgs() -> tuple[Path, Path, int]:
    """Download PGS002809 (hmPOS GRCh37) and build position-based scoring file."""
    print("\n=== Step 1: Prepare PGS002809 scoring file ===")
    gz_path = DATA / "PGS002809.txt.gz"
    txt_path = DATA / "PGS002809.txt"
    posid_path = DATA / "PGS002809_posid.txt"

    if not txt_path.exists():
        if not gz_path.exists():
            download_file(PGS_URL, gz_path)
        with gzip.open(gz_path, "rt") as fin, open(txt_path, "w") as fout:
            for line in fin:
                if not line.startswith("#"):
                    fout.write(line)

    pgs = pd.read_csv(txt_path, sep="\t", comment="#")
    n_variants = len(pgs)
    print(f"  PGS002809 variants: {n_variants} (effect_weight in column 5)")

    if "hm_chr" in pgs.columns and "hm_pos" in pgs.columns:
        pgs["var_id"] = (
            pgs["hm_chr"].astype(int).astype(str)
            + ":"
            + pgs["hm_pos"].astype(int).astype(str)
        )
        print("  Using harmonized GRCh37 positions (hm_chr:hm_pos)")
    else:
        pgs["var_id"] = (
            pgs["chr_name"].astype(int).astype(str)
            + ":"
            + pgs["chr_position"].astype(int).astype(str)
        )
        print("  Using original positions (chr_name:chr_position)")

    score_df = pgs[["var_id", "effect_allele", "effect_weight"]].copy()
    score_df.to_csv(posid_path, sep="\t", index=False)
    print(f"  Position-ID scoring file: {posid_path} ({len(score_df)} variants)")
    return txt_path, posid_path, n_variants


def step2_get_chromosomes_needed(pgs_file: Path) -> list[int]:
    """Identify chromosomes with PGS variants."""
    print("\n=== Step 2: Identify needed chromosomes ===")
    df = pd.read_csv(pgs_file, sep="\t", comment="#")
    chr_col = "hm_chr" if "hm_chr" in df.columns else "chr_name"
    chroms = sorted(df[chr_col].dropna().unique().astype(int).tolist())
    print(f"  Variants span {len(chroms)} chromosomes: {chroms}")
    return chroms


def step3_prepare_panel() -> pd.DataFrame:
    """Load or download 1000 Genomes sample panel."""
    print("\n=== Step 3: Prepare 1000 Genomes sample panel ===")
    panel_path = DATA / "panel.tsv"
    if not panel_path.exists():
        download_file(f"{FTP_1KG}/integrated_call_samples_v3.20130502.ALL.panel", panel_path)

    panel = pd.read_csv(panel_path, sep="\t")
    for pop in ["SAS", "EUR"]:
        samples = panel[panel["super_pop"] == pop]["sample"].tolist()
        sample_file = DATA / f"{pop}_samples.txt"
        with open(sample_file, "w") as f:
            for s in samples:
                f.write(f"{s}\n")
        print(f"  {pop}: {len(samples)} samples")
    return panel


def step4_download_vcfs(chroms: list[int]) -> list[Path]:
    """Ensure 1000 Genomes Phase 3 VCFs are available locally (if scoring needed)."""
    print("\n=== Step 4: Check / download 1000 Genomes VCFs ===")
    vcf_dir = DATA / "vcf"
    vcf_dir.mkdir(exist_ok=True)
    vcf_paths = []
    for chrom in chroms:
        vcf_name = f"ALL.chr{chrom}.phase3_shapeit2_mvncall_integrated_v5b.20130502.genotypes.vcf.gz"
        vcf_path = vcf_dir / vcf_name
        tbi_path = Path(str(vcf_path) + ".tbi")
        sscore = DATA / f"score_pos_chr{chrom}.sscore"
        if sscore.exists() and sscore.stat().st_size > 100:
            vcf_paths.append(vcf_path)
            continue
        download_file(f"{FTP_1KG}/{vcf_name}", vcf_path)
        download_file(f"{FTP_1KG}/{vcf_name}.tbi", tbi_path)
        vcf_paths.append(vcf_path)
    return vcf_paths


def step5_score_with_plink2(chroms: list[int], posid_file: Path) -> tuple[list[Path], int]:
    """Score each chromosome VCF with PLINK2 using position-based chr:pos IDs."""
    print("\n=== Step 5: PLINK2 position-based PRS scoring ===")
    vcf_dir = DATA / "vcf"
    score_files: list[Path] = []
    matched_total = 0
    plink2_bin = None

    for chrom in chroms:
        out_prefix = DATA / f"score_pos_chr{chrom}"
        sscore = Path(str(out_prefix) + ".sscore")
        log_path = Path(str(out_prefix) + ".log")

        if sscore.exists() and sscore.stat().st_size > 100:
            print(f"  chr{chrom} already scored ({sscore.stat().st_size:,} bytes)")
            score_files.append(sscore)
        else:
            vcf_name = f"ALL.chr{chrom}.phase3_shapeit2_mvncall_integrated_v5b.20130502.genotypes.vcf.gz"
            vcf_path = vcf_dir / vcf_name
            if not vcf_path.exists():
                print(f"  chr{chrom} VCF missing, skipping")
                continue
            if plink2_bin is None:
                plink2_bin = _resolve_plink2()

            print(f"  Scoring chr{chrom}...")
            cmd = [
                plink2_bin,
                "--vcf", str(vcf_path),
                "--set-missing-var-ids", "@:#",
                "--score", str(posid_file), "1", "2", "3",
                "header", "cols=+scoresums",
                "--out", str(out_prefix),
                "--threads", "8",
                "--memory", "8000",
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
            if sscore.exists():
                score_files.append(sscore)
            else:
                print(f"    Warning: no output for chr{chrom}: {result.stderr[:300]}")

        if log_path.exists():
            m = re.search(r"--score:\s+(\d+)\s+variants?\s+processed", log_path.read_text())
            if m:
                matched_total += int(m.group(1))

    if matched_total == 0 and score_files:
        # Fallback: sum ALLELE_CT / 2 across diploid autosomes from first sample
        matched_total = int(sum(pd.read_csv(sf, sep="\t")["ALLELE_CT"].iloc[0] for sf in score_files) // 2)

    print(f"  Chromosomes scored: {len(score_files)}/{len(chroms)}, variants matched: {matched_total}")
    return score_files, matched_total


def step6_aggregate(score_files: list[Path]) -> pd.DataFrame | None:
    """Aggregate SCORE1_SUM across all scored chromosomes."""
    print("\n=== Step 6: Aggregate PRS across chromosomes ===")
    combined = None
    for sf in score_files:
        if not sf.exists():
            continue
        # Do NOT pass comment='#' because header line starts with '#IID'
        df = pd.read_csv(sf, sep="\t")
        id_col = "#IID" if "#IID" in df.columns else "IID"
        score_cols = [c for c in df.columns if "SCORE1_SUM" in c.upper() or "SCORE" in c.upper()]
        if not score_cols:
            continue

        col_name = "SCORE1_SUM" if "SCORE1_SUM" in df.columns else score_cols[0]
        sub = df[[id_col, col_name]].rename(columns={id_col: "sample_id", col_name: "score"})
        if combined is None:
            combined = sub
        else:
            combined = combined.merge(sub, on="sample_id", suffixes=("", "_new"))
            combined["score"] = combined["score"] + combined["score_new"]
            combined = combined.drop(columns=["score_new"])

    if combined is not None:
        print(f"  Aggregated {len(combined):,} samples from {len(score_files)} chromosomes")
    return combined


def step7_population_analysis(
    all_scores: pd.DataFrame,
    n_chromosomes_scored: int,
    n_variants_total: int,
    n_variants_matched: int,
) -> dict:
    """Compute EUR-referenced Z-scores, SAS vs EUR tests, and 5-population quintiles."""
    print("\n=== Step 7: Multi-ancestry PRS analysis ===")
    panel = pd.read_csv(DATA / "panel.tsv", sep="\t")
    sample_pop = dict(zip(panel["sample"], panel["super_pop"]))
    all_scores["population"] = all_scores["sample_id"].map(sample_pop)

    eur = all_scores[all_scores["population"] == "EUR"]["score"]
    eur_mean, eur_std = eur.mean(), eur.std()

    all_scores["z_score"] = (all_scores["score"] - eur_mean) / eur_std
    all_scores["sigmoid"] = 1.0 / (1.0 + np.exp(-all_scores["z_score"]))

    sas = all_scores[all_scores["population"] == "SAS"]
    eur_df = all_scores[all_scores["population"] == "EUR"]

    t_stat, p_val = stats.ttest_ind(sas["z_score"], eur_df["z_score"], equal_var=False)
    cohens_d = (sas["z_score"].mean() - eur_df["z_score"].mean()) / np.sqrt(
        (sas["z_score"].std() ** 2 + eur_df["z_score"].std() ** 2) / 2
    )
    eur_80 = eur_df["z_score"].quantile(0.80)
    sas_above = (sas["z_score"] > eur_80).mean() * 100
    ks_stat, ks_p = stats.ks_2samp(sas["z_score"], eur_df["z_score"])

    all_scores["quintile"] = pd.qcut(all_scores["z_score"], 5, labels=["Q1", "Q2", "Q3", "Q4", "Q5"])
    quintile_counts = {}
    pop_counts = {}
    for pop in SUPER_POPS:
        pop_df = all_scores[all_scores["population"] == pop]
        pop_counts[pop] = int(len(pop_df))
        if len(pop_df) == 0:
            continue
        q_pct = pop_df["quintile"].value_counts(normalize=True).sort_index() * 100
        quintile_counts[pop] = {str(k): round(float(v), 1) for k, v in q_pct.items()}

    print(f"  SAS (n={len(sas)}): mean Z={sas['z_score'].mean():.4f}, std={sas['z_score'].std():.4f}")
    print(f"  EUR (n={len(eur_df)}): mean Z={eur_df['z_score'].mean():.4f}, std={eur_df['z_score'].std():.4f}")
    print(f"  Cohen's d={cohens_d:.4f}, Welch p={p_val:.4f}, KS D={ks_stat:.4f}")
    print(f"  Variants matched: {n_variants_matched}/{n_variants_total}")

    comparison = {
        "pgs_id": "PGS002809",
        "source": f"1000 Genomes Phase 3 + PGS Catalog ({n_variants_total} variants, {n_variants_matched} matched, CAD PRS)",
        "scoring_file": "PGS002809_hmPOS_GRCh37.txt.gz (harmonized GRCh37; column 5 = effect_weight)",
        "matching": "position-based (hm_chr:hm_pos via --set-missing-var-ids @:#) — 1000G VCFs use '.' for variant IDs",
        "n_variants_total": int(n_variants_total),
        "n_variants_matched": int(n_variants_matched),
        "n_chromosomes_scored": int(n_chromosomes_scored),
        "total_samples": int(len(all_scores)),
        "population_counts": pop_counts,
        "sas_n": int(len(sas)),
        "eur_n": int(len(eur_df)),
        "eas_n": pop_counts.get("EAS", 0),
        "afr_n": pop_counts.get("AFR", 0),
        "amr_n": pop_counts.get("AMR", 0),
        "sas_mean_z": round(float(sas["z_score"].mean()), 4),
        "sas_std_z": round(float(sas["z_score"].std()), 4),
        "eur_mean_z": round(float(eur_df["z_score"].mean()), 4),
        "eur_std_z": round(float(eur_df["z_score"].std()), 4),
        "cohens_d": round(float(cohens_d), 4),
        "welch_t": round(float(t_stat), 4),
        "welch_p": float(p_val),
        "ks_stat": round(float(ks_stat), 4),
        "ks_p": float(ks_p),
        "sas_above_eur_80th_pct": round(float(sas_above), 1),
        "quintile_distribution": quintile_counts,
    }

    all_scores.to_csv(DATA / "PGS002809_all_scores.csv", index=False)
    with open(DATA / "prs_comparison.json", "w") as f:
        json.dump(comparison, f, indent=2)
    with open(ARTIFACTS / "prs_comparison.json", "w") as f:
        json.dump(comparison, f, indent=2)

    comp_path = ARTIFACTS / "model_comparison.json"
    comp = json.loads(comp_path.read_text()) if comp_path.exists() else {}
    comp["genomics"] = {
        "prs_source": f"PGS002809 ({n_variants_matched}/{n_variants_total} variants matched)",
        "reference_population": f"1000 Genomes Phase 3 ({len(all_scores):,} samples)",
        "sas_vs_eur_cohens_d": round(float(cohens_d), 4),
        "sas_above_eur_80th_pct": round(float(sas_above), 1),
        "welch_p": float(p_val),
    }
    with open(comp_path, "w") as f:
        json.dump(comp, f, indent=2, default=str)

    return comparison


if __name__ == "__main__":
    print("=" * 60)
    print("1000 GENOMES PRS PIPELINE — PGS002809 (205 variants)")
    print("=" * 60)

    pgs_file, posid_file, n_total = step1_prepare_pgs()
    chroms = step2_get_chromosomes_needed(pgs_file)
    step3_prepare_panel()
    step4_download_vcfs(chroms)
    score_files, n_matched = step5_score_with_plink2(chroms, posid_file)
    all_scores = step6_aggregate(score_files)

    if all_scores is not None:
        step7_population_analysis(all_scores, len(score_files), n_total, n_matched)
        print("\n" + "=" * 60)
        print("GENOMICS PIPELINE COMPLETE")
        print("=" * 60)
    else:
        print("\nNo scores produced — check PLINK2 output above")
