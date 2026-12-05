"""
Run 1000 Genomes PRS pipeline with PGS002809 (181 variants).
Uses PLINK2 on Windows. Avoids bcftools by downloading only needed regions.
"""
import sys, os, gzip, json
sys.path.insert(0, '.')
import urllib.request
import subprocess
from pathlib import Path
import numpy as np
import pandas as pd

TOOLS = Path("tools")
PLINK2 = TOOLS / "plink2.exe"
DATA = Path("data/genomics")
DATA.mkdir(parents=True, exist_ok=True)

FTP_1KG = "https://ftp.1000genomes.ebi.ac.uk/vol1/ftp/release/20130502"
PGS_URL = "https://ftp.ebi.ac.uk/pub/databases/spot/pgs/scores/PGS002809/ScoringFiles/Harmonized/PGS002809_hmPOS_GRCh37.txt.gz"

def download_file(url, dest):
    if dest.exists():
        print(f"  Already exists: {dest.name}")
        return dest
    print(f"  Downloading {dest.name}...")
    urllib.request.urlretrieve(url, dest)
    return dest

def step1_download_pgs():
    """Download PGS002809 scoring file (181 variants, Simplified CAD PRS)."""
    print("\n=== Step 1: Download PGS002809 scoring file ===")
    gz_path = DATA / "PGS002809.txt.gz"
    txt_path = DATA / "PGS002809.txt"

    if txt_path.exists():
        print(f"  Already exists: {txt_path}")
        # Verify it's clean (no # lines)
        with open(txt_path) as f:
            first = f.readline()
        if first.startswith('#'):
            print("  Re-creating without comment lines...")
            txt_path.unlink()
        else:
            return txt_path

    if not gz_path.exists():
        download_file(PGS_URL, gz_path)

    with gzip.open(gz_path, 'rt') as fin, open(txt_path, 'w') as fout:
        for line in fin:
            if not line.startswith('#'):
                fout.write(line)

    # Count variants
    n = sum(1 for line in open(txt_path)) - 1
    print(f"  PGS002809: {n} variants")
    return txt_path

def step2_get_chromosomes_needed(pgs_file):
    """Figure out which chromosomes have PGS variants."""
    print("\n=== Step 2: Identify needed chromosomes ===")
    df = pd.read_csv(pgs_file, sep='\t', comment='#')
    chr_col = 'hm_chr' if 'hm_chr' in df.columns else 'chr_name'
    chroms = sorted(df[chr_col].dropna().unique().astype(int))
    print(f"  Variants span chromosomes: {chroms}")
    return chroms

def step3_download_panel():
    """Download sample panel to identify SAS and EUR populations."""
    print("\n=== Step 3: Download 1000 Genomes sample panel ===")
    panel_path = DATA / "panel.tsv"
    download_file(f"{FTP_1KG}/integrated_call_samples_v3.20130502.ALL.panel", panel_path)

    panel = pd.read_csv(panel_path, sep='\t')

    for pop in ['SAS', 'EUR']:
        samples = panel[panel['super_pop'] == pop]['sample'].tolist()
        sample_file = DATA / f"{pop}_samples.txt"
        with open(sample_file, 'w') as f:
            for s in samples:
                f.write(f"{s}\n")
        print(f"  {pop}: {len(samples)} samples")

    return panel

def step4_download_vcfs(chroms):
    """Download 1000 Genomes VCFs for needed chromosomes."""
    print("\n=== Step 4: Download 1000 Genomes VCFs ===")
    vcf_dir = DATA / "vcf"
    vcf_dir.mkdir(exist_ok=True)

    vcf_paths = []
    for chrom in chroms:
        vcf_name = f"ALL.chr{chrom}.phase3_shapeit2_mvncall_integrated_v5b.20130502.genotypes.vcf.gz"
        vcf_path = vcf_dir / vcf_name
        tbi_path = Path(str(vcf_path) + ".tbi")

        download_file(f"{FTP_1KG}/{vcf_name}", vcf_path)
        download_file(f"{FTP_1KG}/{vcf_name}.tbi", tbi_path)
        vcf_paths.append(vcf_path)

    return vcf_paths

def step5_score_with_plink2(vcf_paths, pgs_file):
    """Score each chromosome VCF with PLINK2."""
    print("\n=== Step 5: PLINK2 PRS scoring ===")

    score_files = []
    for vcf_path in vcf_paths:
        chrom = vcf_path.name.split('.')[1]  # e.g. "chr1"
        out_prefix = DATA / f"score_{chrom}"
        sscore = Path(str(out_prefix) + ".sscore")

        if sscore.exists():
            print(f"  {chrom} already scored")
            score_files.append(sscore)
            continue

        print(f"  Scoring {chrom}...")
        cmd = [
            str(PLINK2),
            "--vcf", str(vcf_path),
            "--score", str(pgs_file), "1", "4", "5",
            "header", "cols=+scoresums",
            "--out", str(out_prefix),
            "--threads", "8",
            "--memory", "8000",
        ]

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
            if sscore.exists():
                print(f"    Done: {sscore.stat().st_size:,} bytes")
                score_files.append(sscore)
            else:
                print(f"    Warning: no output for {chrom}")
                if result.stderr:
                    print(f"    stderr: {result.stderr[:300]}")
        except subprocess.TimeoutExpired:
            print(f"    Timeout on {chrom}")

    return score_files

def step6_aggregate(score_files):
    """Aggregate scores across chromosomes."""
    print("\n=== Step 6: Aggregate PRS across chromosomes ===")

    combined = None
    for sf in score_files:
        if not sf.exists():
            continue
        df = pd.read_csv(sf, sep='\t', comment='#')
        id_col = '#IID' if '#IID' in df.columns else 'IID'
        score_cols = [c for c in df.columns if 'SCORE' in c.upper()]
        if not score_cols:
            continue

        sub = df[[id_col, score_cols[0]]].rename(columns={id_col: 'sample_id', score_cols[0]: 'score'})
        if combined is None:
            combined = sub
        else:
            combined = combined.merge(sub, on='sample_id', suffixes=('', '_new'))
            combined['score'] = combined['score'] + combined['score_new']
            combined = combined.drop(columns=['score_new'])

    if combined is not None:
        print(f"  Aggregated {len(combined):,} samples from {len(score_files)} chromosomes")
    return combined

def step7_population_analysis(all_scores):
    """Split by population and compare SAS vs EUR."""
    print("\n=== Step 7: Population-level PRS analysis ===")
    from scipy import stats

    # Load sample-to-population mapping
    panel = pd.read_csv(DATA / "panel.tsv", sep='\t')
    sample_pop = dict(zip(panel['sample'], panel['super_pop']))

    all_scores['population'] = all_scores['sample_id'].map(sample_pop)

    # Z-normalize using EUR as reference
    eur = all_scores[all_scores['population'] == 'EUR']['score']
    eur_mean, eur_std = eur.mean(), eur.std()

    all_scores['z_score'] = (all_scores['score'] - eur_mean) / eur_std
    all_scores['sigmoid'] = 1.0 / (1.0 + np.exp(-all_scores['z_score']))

    sas = all_scores[all_scores['population'] == 'SAS']
    eur = all_scores[all_scores['population'] == 'EUR']

    print(f"\n  SAS (n={len(sas)}): mean Z={sas['z_score'].mean():.3f}, std={sas['z_score'].std():.3f}")
    print(f"  EUR (n={len(eur)}): mean Z={eur['z_score'].mean():.3f}, std={eur['z_score'].std():.3f}")

    t_stat, p_val = stats.ttest_ind(sas['z_score'], eur['z_score'], equal_var=False)
    cohens_d = (sas['z_score'].mean() - eur['z_score'].mean()) / np.sqrt(
        (sas['z_score'].std()**2 + eur['z_score'].std()**2) / 2
    )

    eur_80 = eur['z_score'].quantile(0.80)
    sas_above = (sas['z_score'] > eur_80).mean() * 100

    ks_stat, ks_p = stats.ks_2samp(sas['z_score'], eur['z_score'])

    print(f"\n  Cohen's d (SAS vs EUR): {cohens_d:.3f}")
    print(f"  Welch's t: {t_stat:.3f}, p={p_val:.2e}")
    print(f"  KS test: D={ks_stat:.3f}, p={ks_p:.2e}")
    print(f"  SAS above EUR 80th percentile: {sas_above:.1f}%")

    comparison = {
        "pgs_id": "PGS002809",
        "source": "Simplified CAD PRS (181 variants)",
        "sas_n": int(len(sas)),
        "eur_n": int(len(eur)),
        "sas_mean_z": float(sas['z_score'].mean()),
        "eur_mean_z": float(eur['z_score'].mean()),
        "cohens_d": float(cohens_d),
        "welch_t": float(t_stat),
        "welch_p": float(p_val),
        "ks_stat": float(ks_stat),
        "ks_p": float(ks_p),
        "sas_above_eur_80th_pct": float(sas_above),
    }

    # Save
    all_scores.to_csv(DATA / "PGS002809_all_scores.csv", index=False)
    with open(DATA / "prs_comparison.json", 'w') as f:
        json.dump(comparison, f, indent=2)

    # Also save to artifacts
    artifacts = Path("artifacts")
    artifacts.mkdir(exist_ok=True)
    with open(artifacts / "prs_comparison.json", 'w') as f:
        json.dump(comparison, f, indent=2)

    return comparison


if __name__ == "__main__":
    print("=" * 60)
    print("1000 GENOMES PRS PIPELINE — PGS002809 (181 variants)")
    print("=" * 60)

    pgs_file = step1_download_pgs()
    chroms = step2_get_chromosomes_needed(pgs_file)
    panel = step3_download_panel()
    vcf_paths = step4_download_vcfs(chroms)
    score_files = step5_score_with_plink2(vcf_paths, pgs_file)
    all_scores = step6_aggregate(score_files)

    if all_scores is not None:
        comparison = step7_population_analysis(all_scores)
        print("\n" + "=" * 60)
        print("PIPELINE COMPLETE")
        print("=" * 60)
    else:
        print("\nNo scores produced — check PLINK2 output above")
