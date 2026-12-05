"""
1000 Genomes Phase 3 PRS scoring pipeline.

Downloads VCF data for SAS (489 samples) and EUR (503 samples),
scores PGS000296 (Khera 2018, 6.6M variants) and PGS002809 (181 variants),
and computes per-sample polygenic risk scores via PLINK2.
"""

from __future__ import annotations

import subprocess
import shutil
from pathlib import Path

import numpy as np
import pandas as pd


POPULATIONS = {
    "SAS": ["BEB", "GIH", "ITU", "PJL", "STU"],
    "EUR": ["CEU", "FIN", "GBR", "IBS", "TSI"],
}

PGS_SCORES = {
    "PGS000296": {
        "url": "https://ftp.ebi.ac.uk/pub/databases/spot/pgs/scores/PGS000296/ScoringFiles/Harmonized/PGS000296_hmPOS_GRCh37.txt.gz",
        "n_variants": 6_630_150,
        "source": "Khera 2018",
    },
    "PGS002809": {
        "url": "https://ftp.ebi.ac.uk/pub/databases/spot/pgs/scores/PGS002809/ScoringFiles/Harmonized/PGS002809_hmPOS_GRCh37.txt.gz",
        "n_variants": 205,
        "source": "Ahmed et al. 2022 (GRS_CAD)",
    },
}

CHROMOSOMES = list(range(1, 23))

FTP_1KG_BASE = "https://ftp.1000genomes.ebi.ac.uk/vol1/ftp/release/20130502"


def _check_plink2():
    """Verify PLINK2 is available."""
    if shutil.which("plink2") is None:
        raise RuntimeError(
            "plink2 not found in PATH. Install from https://www.cog-genomics.org/plink/2.0/"
        )


def _check_bcftools():
    """Verify bcftools is available."""
    if shutil.which("bcftools") is None:
        raise RuntimeError(
            "bcftools not found in PATH. Install via conda or from https://www.htslib.org/"
        )


def download_pgs_scoring_file(pgs_id: str, dest_dir: Path) -> Path:
    """Download a PGS Catalog scoring file."""
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)

    info = PGS_SCORES[pgs_id]
    out_gz = dest_dir / f"{pgs_id}.txt.gz"
    out_txt = dest_dir / f"{pgs_id}.txt"

    if out_txt.exists():
        print(f"  {pgs_id} scoring file already exists")
        return out_txt

    import urllib.request
    print(f"  Downloading {pgs_id} ({info['n_variants']:,} variants)...")
    urllib.request.urlretrieve(info["url"], out_gz)

    import gzip
    with gzip.open(out_gz, "rt") as f_in, open(out_txt, "w") as f_out:
        for line in f_in:
            if not line.startswith("##"):
                f_out.write(line)

    return out_txt


def extract_pgs_positions(pgs_file: Path, dest_dir: Path) -> Path:
    """Extract variant positions from PGS file for targeted VCF extraction."""
    bed_file = dest_dir / "pgs_positions.bed"
    if bed_file.exists():
        return bed_file

    positions = set()
    with open(pgs_file) as f:
        header = None
        for line in f:
            if line.startswith("#"):
                continue
            if header is None:
                header = line.strip().split("\t")
                chr_idx = header.index("hm_chr") if "hm_chr" in header else header.index("chr_name")
                pos_idx = header.index("hm_pos") if "hm_pos" in header else header.index("chr_position")
                continue
            parts = line.strip().split("\t")
            try:
                chrom = parts[chr_idx]
                pos = int(parts[pos_idx])
                positions.add((chrom, pos))
            except (ValueError, IndexError):
                continue

    with open(bed_file, "w") as f:
        for chrom, pos in sorted(positions, key=lambda x: (int(x[0]) if x[0].isdigit() else 99, x[1])):
            f.write(f"{chrom}\t{pos - 1}\t{pos}\n")

    print(f"  Extracted {len(positions):,} variant positions")
    return bed_file


def download_1kg_chromosome(chrom: int, dest_dir: Path) -> Path:
    """Download 1000 Genomes Phase 3 VCF for one chromosome."""
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)

    vcf_name = f"ALL.chr{chrom}.phase3_shapeit2_mvncall_integrated_v5b.20130502.genotypes.vcf.gz"
    vcf_path = dest_dir / vcf_name

    if vcf_path.exists():
        return vcf_path

    url = f"{FTP_1KG_BASE}/{vcf_name}"
    print(f"  Downloading chr{chrom}...")

    import urllib.request
    urllib.request.urlretrieve(url, vcf_path)

    tbi_url = url + ".tbi"
    urllib.request.urlretrieve(tbi_url, str(vcf_path) + ".tbi")

    return vcf_path


def extract_population_vcf(
    vcf_path: Path,
    sample_file: Path,
    bed_file: Path,
    out_path: Path,
) -> Path:
    """Extract specific samples and positions from a VCF."""
    if out_path.exists():
        return out_path

    _check_bcftools()

    cmd = [
        "bcftools", "view",
        "-S", str(sample_file),
        "-R", str(bed_file),
        "-O", "z",
        "-o", str(out_path),
        str(vcf_path),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    return out_path


def get_population_samples(pop_code: str, dest_dir: Path) -> Path:
    """Get sample IDs for a super-population from 1000 Genomes panel."""
    dest_dir = Path(dest_dir)
    panel_path = dest_dir / "integrated_call_samples_v3.20130502.ALL.panel"

    if not panel_path.exists():
        import urllib.request
        url = f"{FTP_1KG_BASE}/integrated_call_samples_v3.20130502.ALL.panel"
        urllib.request.urlretrieve(url, panel_path)

    panel = pd.read_csv(panel_path, sep="\t")
    samples = panel[panel["super_pop"] == pop_code]["sample"].tolist()

    sample_file = dest_dir / f"{pop_code}_samples.txt"
    with open(sample_file, "w") as f:
        for s in samples:
            f.write(f"{s}\n")

    print(f"  {pop_code}: {len(samples)} samples")
    return sample_file


def plink2_score(vcf_path: Path, pgs_file: Path, out_prefix: Path) -> Path:
    """Run PLINK2 --score on a VCF (column 5 is effect_weight in PGS Catalog format)."""
    _check_plink2()

    score_path = Path(str(out_prefix) + ".sscore")
    if score_path.exists():
        return score_path

    cmd = [
        "plink2",
        "--vcf", str(vcf_path),
        "--score", str(pgs_file), "1", "4", "5", "header", "cols=+scoresums",
        "--out", str(out_prefix),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    return score_path


def aggregate_chromosome_scores(score_files: list[Path]) -> pd.DataFrame:
    """Sum PRS across chromosomes for each sample."""
    combined = None
    for sf in score_files:
        if not sf.exists():
            continue
        df = pd.read_csv(sf, sep="\t", comment="#")
        id_col = "#IID" if "#IID" in df.columns else "IID"
        score_col = [c for c in df.columns if "SCORESUM" in c or "SCORE" in c.upper()]
        if not score_col:
            continue

        sub = df[[id_col, score_col[0]]].rename(columns={id_col: "sample_id", score_col[0]: "score"})
        if combined is None:
            combined = sub
        else:
            combined = combined.merge(sub, on="sample_id", suffixes=("", "_new"))
            combined["score"] = combined["score"] + combined["score_new"]
            combined = combined.drop(columns=["score_new"])

    return combined


def z_normalize_prs(scores: pd.Series) -> pd.Series:
    """Z-normalize PRS (same approach as our earlier notebooks NB4/NB7)."""
    mean = scores.mean()
    std = scores.std()
    if std < 1e-10:
        return scores * 0
    return (scores - mean) / std


def sigmoid_transform(z_scores: pd.Series, k: float = 1.0) -> pd.Series:
    """Sigmoid transform of Z-normalized PRS to [0, 1] probability space."""
    return 1.0 / (1.0 + np.exp(-k * z_scores))


def run_genomics_pipeline(data_dir: Path, pgs_id: str = "PGS000296") -> dict:
    """
    Full genomics pipeline:
    1. Download PGS scoring file
    2. Download 1000 Genomes VCFs (or use pre-downloaded)
    3. Extract SAS + EUR samples
    4. Score with PLINK2
    5. Aggregate and compare
    """
    data_dir = Path(data_dir)
    genomics_dir = data_dir / "genomics"
    genomics_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n--- Genomics Pipeline: {pgs_id} ---")

    # 1. PGS scoring file
    pgs_file = download_pgs_scoring_file(pgs_id, genomics_dir)
    bed_file = extract_pgs_positions(pgs_file, genomics_dir)

    # 2-4. Per-population scoring
    results = {}
    for pop in ["SAS", "EUR"]:
        print(f"\n  Processing {pop}...")
        sample_file = get_population_samples(pop, genomics_dir)

        score_files = []
        for chrom in CHROMOSOMES:
            vcf_dir = genomics_dir / "vcf"
            vcf_dir.mkdir(exist_ok=True)

            vcf_path = vcf_dir / f"chr{chrom}.vcf.gz"
            if not vcf_path.exists():
                full_vcf = download_1kg_chromosome(chrom, vcf_dir)
                pop_vcf = genomics_dir / f"{pop}_chr{chrom}.vcf.gz"
                extract_population_vcf(full_vcf, sample_file, bed_file, pop_vcf)
                vcf_path = pop_vcf

            out_prefix = genomics_dir / f"{pop}_chr{chrom}_{pgs_id}"
            score_file = plink2_score(vcf_path, pgs_file, out_prefix)
            score_files.append(score_file)

        scores_df = aggregate_chromosome_scores(score_files)
        if scores_df is not None:
            scores_df["population"] = pop
            scores_df["z_score"] = z_normalize_prs(scores_df["score"])
            scores_df["sigmoid"] = sigmoid_transform(scores_df["z_score"])
            results[pop] = scores_df

    # 5. Compare
    if "SAS" in results and "EUR" in results:
        comparison = compare_populations(results["SAS"], results["EUR"])
        comparison["pgs_id"] = pgs_id

        combined = pd.concat([results["SAS"], results["EUR"]], ignore_index=True)
        combined.to_csv(genomics_dir / f"{pgs_id}_all_scores.csv", index=False)

        return {"scores": results, "comparison": comparison}

    return {"scores": results, "comparison": None}


def compare_populations(sas_df: pd.DataFrame, eur_df: pd.DataFrame) -> dict:
    """Compare PRS distributions between SAS and EUR."""
    from scipy import stats

    sas_scores = sas_df["z_score"].dropna()
    eur_scores = eur_df["z_score"].dropna()

    t_stat, p_value = stats.ttest_ind(sas_scores, eur_scores, equal_var=False)
    cohens_d = (sas_scores.mean() - eur_scores.mean()) / np.sqrt(
        (sas_scores.std() ** 2 + eur_scores.std() ** 2) / 2
    )

    eur_80th = eur_scores.quantile(0.80)
    sas_above_eur80 = (sas_scores > eur_80th).mean()

    ks_stat, ks_p = stats.ks_2samp(sas_scores, eur_scores)

    result = {
        "sas_n": len(sas_scores),
        "eur_n": len(eur_scores),
        "sas_mean": float(sas_scores.mean()),
        "eur_mean": float(eur_scores.mean()),
        "sas_std": float(sas_scores.std()),
        "eur_std": float(eur_scores.std()),
        "mean_shift_sd": float(cohens_d),
        "welch_t": float(t_stat),
        "welch_p": float(p_value),
        "ks_stat": float(ks_stat),
        "ks_p": float(ks_p),
        "sas_above_eur_80th_pct": float(sas_above_eur80 * 100),
    }

    print(f"\n  Population comparison:")
    print(f"    SAS: mean={result['sas_mean']:.3f}, std={result['sas_std']:.3f} (n={result['sas_n']})")
    print(f"    EUR: mean={result['eur_mean']:.3f}, std={result['eur_std']:.3f} (n={result['eur_n']})")
    print(f"    Cohen's d: {result['mean_shift_sd']:.3f}")
    print(f"    SAS above EUR 80th percentile: {result['sas_above_eur_80th_pct']:.1f}%")
    print(f"    KS test: D={result['ks_stat']:.3f}, p={result['ks_p']:.2e}")

    return result
