"""Generate all README figures for CAD PulseDigitalTwin."""
import json, sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from pathlib import Path

OUT = Path("docs/figures")
OUT.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    'font.family': 'sans-serif',
    'font.size': 11,
    'axes.titlesize': 14,
    'axes.titleweight': 'bold',
    'figure.facecolor': 'white',
    'axes.facecolor': '#fafafa',
    'axes.grid': True,
    'grid.alpha': 0.3,
    'savefig.dpi': 180,
    'savefig.bbox': 'tight',
    'savefig.pad_inches': 0.2,
})

BLUE = '#2563eb'
RED = '#dc2626'
GREEN = '#16a34a'
AMBER = '#d97706'
PURPLE = '#7c3aed'
TEAL = '#0d9488'
GRAY = '#6b7280'
PINK = '#db2777'

with open('artifacts/validation_results.json') as f:
    val = json.load(f)
with open('artifacts/prs_comparison.json') as f:
    prs = json.load(f)
with open('artifacts/model_comparison.json') as f:
    comp = json.load(f)

# =====================================================
# FIG 1: Hazard Ratio Forest Plot
# =====================================================
print("Generating Fig 1: Hazard ratio forest plot...")
features = ['age', 'sex', 'sbp', 'dbp', 'bmi', 'smoking', 'diabetes']
labels = ['Age (per year)', 'Sex (male)', 'SBP (per mmHg)', 'DBP (per mmHg)',
          'BMI (per kg/m²)', 'Smoking', 'Diabetes']
hrs = [comp['hazard_ratios'][f] for f in features]
import joblib
cph = joblib.load('artifacts/nhanes_cox_model.pkl')
ci_low = [np.exp(cph.confidence_intervals_.loc[f].iloc[0]) for f in features]
ci_high = [np.exp(cph.confidence_intervals_.loc[f].iloc[1]) for f in features]
pvals = [cph.summary.loc[f, 'p'] for f in features]
sig = [p < 0.05 for p in pvals]

fig, ax = plt.subplots(figsize=(9, 5))
y_pos = np.arange(len(features))[::-1]
colors = [BLUE if s else GRAY for s in sig]
for i, (hr, lo, hi, c, yp) in enumerate(zip(hrs, ci_low, ci_high, colors, y_pos)):
    ax.plot([lo, hi], [yp, yp], color=c, linewidth=2.5, zorder=2)
    ax.plot(hr, yp, 'o', color=c, markersize=10, zorder=3)
ax.axvline(x=1.0, color='#ef4444', linestyle='--', linewidth=1.5, alpha=0.7, label='HR = 1 (no effect)')
ax.set_yticks(y_pos)
ax.set_yticklabels(labels, fontsize=12)
ax.set_xlabel('Hazard Ratio (95% CI)', fontsize=12)
ax.set_title('Cox Proportional Hazards — Feature Hazard Ratios', fontsize=14, fontweight='bold')
for i, (hr, lo, hi, p, yp) in enumerate(zip(hrs, ci_low, ci_high, pvals, y_pos)):
    pstr = f'p < 0.001' if p < 0.001 else f'p = {p:.3f}'
    ax.annotate(f'HR = {hr:.3f}  ({pstr})', xy=(max(hi, 1.05) + 0.02, yp),
                fontsize=9, va='center', color='#374151')
ax.set_xlim(0.92, max(ci_high) + 0.52)
ax.legend(loc='upper right', fontsize=10)
plt.tight_layout()
plt.savefig(OUT / 'hazard_ratios.png')
plt.close()
print("  -> hazard_ratios.png")

# =====================================================
# FIG 2: ROC-AUC Comparison
# =====================================================
print("Generating Fig 2: AUC comparison...")
fig, ax = plt.subplots(figsize=(7, 5))
models = ['Cox Transfer\n(Ours)', 'Logistic\n(Cross-sectional)']
aucs = [val['discrimination']['cox_transfer']['auc'],
        val['discrimination']['logistic_crosssectional']['auc']]
ci_lows = [val['discrimination']['cox_transfer']['ci_low'],
           val['discrimination']['logistic_crosssectional']['ci_low']]
ci_highs = [val['discrimination']['cox_transfer']['ci_high'],
            val['discrimination']['logistic_crosssectional']['ci_high']]
errs = [[a - l for a, l in zip(aucs, ci_lows)],
        [h - a for a, h in zip(aucs, ci_highs)]]
bars = ax.bar(models, aucs, color=[BLUE, GRAY], width=0.5, edgecolor='white', linewidth=2, zorder=3)
ax.errorbar(models, aucs, yerr=errs, fmt='none', ecolor='#1f2937', capsize=8, linewidth=2, zorder=4)
for bar, auc in zip(bars, aucs):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.012,
            f'{auc:.3f}', ha='center', fontsize=14, fontweight='bold', color='#1f2937')
ax.set_ylabel('AUC-ROC', fontsize=12)
ax.set_title('Discrimination: AUC-ROC (10-Year CVD Risk)', fontsize=14, fontweight='bold')
ax.set_ylim(0.75, max(ci_highs) + 0.045)
ax.axhline(y=0.80, color=GREEN, linestyle=':', alpha=0.5, label='Good threshold (0.80)')
ax.legend(loc='lower right', fontsize=10)
plt.tight_layout()
plt.savefig(OUT / 'auc_comparison.png')
plt.close()
print("  -> auc_comparison.png")

# =====================================================
# FIG 3: Subgroup AUC
# =====================================================
print("Generating Fig 3: Subgroup AUC...")
fig, ax = plt.subplots(figsize=(9, 5))
subgroups = ['Female', 'Male', 'Age 40-49', 'Age 50-59', 'Age 60-69', 'Age 70+',
             'Diabetic', 'Non-diabetic']
sub_aucs = [
    val['fairness']['subgroups']['sex']['Female']['auc'],
    val['fairness']['subgroups']['sex']['Male']['auc'],
    val['fairness']['subgroups']['age_band']['40-49']['auc'],
    val['fairness']['subgroups']['age_band']['50-59']['auc'],
    val['fairness']['subgroups']['age_band']['60-69']['auc'],
    val['fairness']['subgroups']['age_band']['70+']['auc'],
    val['fairness']['subgroups']['diabetes']['Diabetic']['auc'],
    val['fairness']['subgroups']['diabetes']['Non-diabetic']['auc'],
]
sub_n = [
    val['fairness']['subgroups']['sex']['Female']['n'],
    val['fairness']['subgroups']['sex']['Male']['n'],
    val['fairness']['subgroups']['age_band']['40-49']['n'],
    val['fairness']['subgroups']['age_band']['50-59']['n'],
    val['fairness']['subgroups']['age_band']['60-69']['n'],
    val['fairness']['subgroups']['age_band']['70+']['n'],
    val['fairness']['subgroups']['diabetes']['Diabetic']['n'],
    val['fairness']['subgroups']['diabetes']['Non-diabetic']['n'],
]
colors_sub = [PINK, BLUE, TEAL, TEAL, TEAL, TEAL, AMBER, GREEN]
bars = ax.barh(subgroups[::-1], sub_aucs[::-1], color=colors_sub[::-1], height=0.6, edgecolor='white', linewidth=1.5)
for bar, auc, n in zip(bars, sub_aucs[::-1], sub_n[::-1]):
    ax.text(bar.get_width() + 0.005, bar.get_y() + bar.get_height()/2,
            f'{auc:.3f} (n={n:,})', va='center', fontsize=10, color='#374151')
ax.set_xlabel('AUC-ROC', fontsize=12)
ax.set_title('Fairness Audit — AUC by Subgroup (0 Flags)', fontsize=14, fontweight='bold')
ax.set_xlim(0.55, 1.05)
ax.axvline(x=0.70, color=RED, linestyle=':', alpha=0.5, label='Acceptable (0.70)')
ax.legend(loc='center right', bbox_to_anchor=(0.99, 0.44), fontsize=10)
plt.tight_layout()
plt.savefig(OUT / 'fairness_subgroup_auc.png')
plt.close()
print("  -> fairness_subgroup_auc.png")

# =====================================================
# FIG 4: PRS Quintile Distribution
# =====================================================
print("Generating Fig 4: PRS quintile distribution...")
fig, ax = plt.subplots(figsize=(10, 5.5))
quintiles = ['Q1\n(Lowest)', 'Q2', 'Q3', 'Q4', 'Q5\n(Highest)']
pops = ['SAS', 'EUR', 'EAS', 'AFR', 'AMR']
pop_labels = ['South Asian', 'European', 'East Asian', 'African', 'American']
pop_colors = [RED, BLUE, TEAL, AMBER, PURPLE]
x = np.arange(5)
w = 0.15
for i, (pop, label, color) in enumerate(zip(pops, pop_labels, pop_colors)):
    vals = [prs['quintile_distribution'][pop][f'Q{q}'] for q in range(1, 6)]
    pop_n = prs.get(f"{pop.lower()}_n", prs.get("population_counts", {}).get(pop, "?"))
    bars = ax.bar(x + (i - 2) * w, vals, w, label=f'{label} (n={pop_n})',
                  color=color, alpha=0.85, edgecolor='white', linewidth=1)
ax.axhline(y=20, color=GRAY, linestyle='--', alpha=0.5, label='Uniform (20%)')
ax.set_xticks(x)
ax.set_xticklabels(quintiles, fontsize=11)
ax.set_ylabel('% of Population', fontsize=12)
n_matched = prs.get('n_variants_matched', 203)
n_total_var = prs.get('n_variants_total', 205)
ax.set_title(f'PRS Quintile Distribution by Ancestry (PGS002809, {n_matched}/{n_total_var} variants)', fontsize=14, fontweight='bold')
ax.legend(fontsize=9, ncol=3, loc='upper left')
ax.set_ylim(0, 48)
plt.tight_layout()
plt.savefig(OUT / 'prs_quintiles.png')
plt.close()
print("  -> prs_quintiles.png")

# =====================================================
# FIG 5: Reverse Causation Explanation
# =====================================================
print("Generating Fig 5: Reverse causation diagram...")
fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))

# Left: Cross-sectional (WRONG)
ax = axes[0]
ax.set_xlim(0, 10); ax.set_ylim(0, 10)
ax.set_aspect('equal')
ax.axis('off')
ax.set_title('Cross-Sectional (Single Visit) — TREATMENT CONFOUNDING', fontsize=13, fontweight='bold', color=RED)
# Boxes
for (x, y, w, h, txt, c) in [
    (0.5, 7, 3.5, 2, 'Heart\nDisease', '#fee2e2'),
    (5.5, 7, 3.5, 2, 'Medication\nPrescribed', '#fef3c7'),
    (3, 2, 4, 2, 'Lower BP\n(Measured)', '#dbeafe'),
]:
    rect = mpatches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3",
                                     facecolor=c, edgecolor='#6b7280', linewidth=1.5)
    ax.add_patch(rect)
    ax.text(x + w/2, y + h/2, txt, ha='center', va='center', fontsize=10, fontweight='bold')
ax.annotate('', xy=(5.15, 8), xytext=(4.35, 8), arrowprops=dict(arrowstyle='->', lw=2, color=RED))
ax.annotate('', xy=(5.8, 4.35), xytext=(7.2, 6.65), arrowprops=dict(arrowstyle='->', lw=2, color=RED))
ax.annotate('', xy=(4.2, 4.35), xytext=(2.3, 6.65), arrowprops=dict(arrowstyle='->', lw=2, color=RED, ls='--'))
ax.text(5, 0.3, 'Cross-sectional confounding: Reverse causation in clinical features', ha='center', fontsize=10,
        color=RED, fontweight='bold', style='italic')

# Right: Longitudinal (CORRECT)
ax = axes[1]
ax.set_xlim(0, 10); ax.set_ylim(0, 10)
ax.set_aspect('equal')
ax.axis('off')
ax.set_title('Longitudinal (NHANES III) — PROSPECTIVE', fontsize=13, fontweight='bold', color=GREEN)
for (x, y, w, h, txt, c) in [
    (0.5, 7, 3.5, 2, 'High BP\n(Baseline)', '#dbeafe'),
    (5.5, 7, 3.5, 2, 'CVD Death\n(Follow-up)', '#fee2e2'),
    (3, 2, 4, 2, '20-Year\nFollow-up', '#d1fae5'),
]:
    rect = mpatches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3",
                                     facecolor=c, edgecolor='#6b7280', linewidth=1.5)
    ax.add_patch(rect)
    ax.text(x + w/2, y + h/2, txt, ha='center', va='center', fontsize=10, fontweight='bold')
ax.annotate('', xy=(5.15, 8), xytext=(4.35, 8), arrowprops=dict(arrowstyle='->', lw=2.5, color=GREEN))
ax.annotate('', xy=(4.2, 4.35), xytext=(2.3, 6.65), arrowprops=dict(arrowstyle='->', lw=1.8, color=TEAL))
ax.annotate('', xy=(7.2, 6.65), xytext=(5.8, 4.35), arrowprops=dict(arrowstyle='->', lw=1.8, color=TEAL))
sbp_hr = comp['hazard_ratios']['sbp']
ax.text(5, 0.3, f'Model learns: High BP → CVD Death (HR = {sbp_hr:.3f})', ha='center', fontsize=11,
        color=GREEN, fontweight='bold', style='italic')

plt.tight_layout()
plt.savefig(OUT / 'reverse_causation.png')
plt.close()
print("  -> reverse_causation.png")

# =====================================================
# FIG 6: Validation Dashboard (NRI + DCA + Calibration)
# =====================================================
print("Generating Fig 6: Validation dashboard...")
fig, axes = plt.subplots(1, 3, figsize=(14, 4.5))

# NRI
ax = axes[0]
nri = val['nri']['categorical']
categories = ['Events\nReclassified', 'Non-events\nReclassified', 'Total NRI']
values = [nri['event_nri'], nri['nonevent_nri'], nri['total_nri']]
colors_nri = [RED, GREEN, BLUE]
bars = ax.bar(categories, values, color=colors_nri, width=0.5, edgecolor='white', linewidth=2)
for bar, v in zip(bars, values):
    ypos = v + 0.004 if v >= 0 else v - 0.004
    va = 'bottom' if v >= 0 else 'top'
    ax.text(bar.get_x() + bar.get_width()/2, ypos, f'{v:+.3f}',
            ha='center', va=va, fontsize=11, fontweight='bold')
ymin = min(values) - 0.035 if min(values) < 0 else -0.02
ymax = max(values) + 0.035 if max(values) > 0 else 0.02
ax.set_ylim(ymin, ymax)
ax.axhline(y=0, color='#374151', linewidth=1)
ax.set_title('Net Reclassification Index', fontsize=13, fontweight='bold')
ax.set_ylabel('NRI', fontsize=11)

# DCA
ax = axes[1]
dca = val['dca']
cox_range = dca['cox_useful_range']
log_range = dca['logistic_useful_range']
ax.axvspan(cox_range['range_low'], cox_range['range_high'], alpha=0.15, color=BLUE, label='Cox useful range')
ax.axvspan(log_range['range_low'], log_range['range_high'], alpha=0.1, color=GRAY, label='Logistic useful range')
ax.axhline(y=0, color='#374151', linewidth=1)
ax.set_xlim(0, 0.55)
ax.set_ylim(-0.02, 0.14)
ax.set_xlabel('Threshold Probability', fontsize=11)
ax.set_ylabel('Net Benefit Reference Zone', fontsize=11)
ax.set_title('Decision Curve Analysis', fontsize=13, fontweight='bold')
ax.text(0.5, 0.48, f'Cox useful:\n{cox_range["range_low"]:.0%}–{cox_range["range_high"]:.0%}',
        transform=ax.transAxes, ha='center', va='center', fontsize=11, color=BLUE, fontweight='bold',
        bbox=dict(boxstyle='round', facecolor='#dbeafe', alpha=0.9))
ax.legend(loc='upper right', fontsize=9)

# Calibration
ax = axes[2]
cal = val['calibration']
metrics = ['Cal. Slope\n(Cox)', 'Cal. Slope\n(Logistic)', 'E/O Ratio\n(Cox)', 'E/O Ratio\n(Logistic)']
vals_cal = [cal['cox_transfer']['slope'], cal['logistic_crosssectional']['slope'],
            cal['cox_transfer']['eo_ratio'], cal['logistic_crosssectional']['eo_ratio']]
colors_cal = [BLUE, GRAY, BLUE, GRAY]
bars = ax.bar(metrics, vals_cal, color=colors_cal, width=0.55, edgecolor='white', linewidth=2)
ax.axhline(y=1.0, color=RED, linestyle='--', alpha=0.5, label='Perfect calibration')
for bar, v in zip(bars, vals_cal):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.02,
            f'{v:.3f}', ha='center', va='bottom', fontsize=10, fontweight='bold')
ax.set_ylim(0, max(vals_cal) + 0.28)
ax.set_title('Calibration Metrics', fontsize=13, fontweight='bold')
ax.set_ylabel('Value', fontsize=11)
ax.legend(loc='upper right', fontsize=9)

plt.tight_layout()
plt.savefig(OUT / 'validation_dashboard.png')
plt.close()
print("  -> validation_dashboard.png")

# =====================================================
# FIG 7: App screenshots placeholder (architecture)
# =====================================================
print("Generating Fig 7: Architecture diagram...")
fig, ax = plt.subplots(figsize=(12, 6))
ax.set_xlim(0, 12); ax.set_ylim(0, 7)
ax.axis('off')
ax.set_title('System Architecture', fontsize=16, fontweight='bold', pad=15)

boxes = [
    # (x, y, w, h, text, color, fontsize)
    (0.3, 5, 2.5, 1.5, 'NHANES III\nRaw Data\n(N = 9,673)', '#dbeafe', 10),
    (3.5, 5, 2.5, 1.5, 'Cox PH\nModel Training\n(lifelines)', '#d1fae5', 10),
    (6.7, 5, 2.5, 1.5, 'Validation\n(AUC, DCA, NRI,\nCalibration, Fairness)', '#fef3c7', 9.5),
    (0.3, 2.5, 2.5, 1.5, '1000 Genomes\nVCFs (22 chr)\n+ PGS002809', '#ede9fe', 10),
    (3.5, 2.5, 2.5, 1.5, 'PLINK2\nPRS Scoring\n(203/205 matched)', '#fce7f3', 10),
    (6.7, 2.5, 2.5, 1.5, 'Multi-Ancestry\nComparison\n(5 superpops)', '#fef3c7', 10),
    (9.7, 4.2, 2, 2.3, 'FastAPI\nBackend\n(API + SPA)', '#d1fae5', 10),
    (9.7, 1.0, 2, 2.3, 'React\nFrontend\n(8 pages)', '#dbeafe', 10),
]
for (x, y, w, h, txt, c, fs) in boxes:
    rect = mpatches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.2",
                                     facecolor=c, edgecolor='#6b7280', linewidth=1.5)
    ax.add_patch(rect)
    ax.text(x + w/2, y + h/2, txt, ha='center', va='center', fontsize=fs, fontweight='bold')

arrows = [
    ((3.0, 5.75), (3.3, 5.75)), ((6.2, 5.75), (6.5, 5.75)),
    ((3.0, 3.25), (3.3, 3.25)), ((6.2, 3.25), (6.5, 3.25)),
    ((9.4, 5.75), (9.55, 5.35)), ((9.4, 3.25), (9.55, 3.45)),
    ((10.7, 4.0), (10.7, 3.5)),
]
for (start, end) in arrows:
    ax.annotate('', xy=end, xytext=start, arrowprops=dict(arrowstyle='->', lw=2, color='#6b7280'))

ax.text(6, 0.3, '113 Tests  |  97-Point Audit  |  38-Check Reproducibility Audit',
        ha='center', fontsize=12, fontweight='bold', color=BLUE,
        bbox=dict(boxstyle='round', facecolor='#eff6ff', alpha=0.9, edgecolor=BLUE))

plt.tight_layout()
plt.savefig(OUT / 'architecture.png')
plt.close()
print("  -> architecture.png")

print("\n=== ALL FIGURES GENERATED ===")
print(f"Output directory: {OUT}")
for f in sorted(OUT.glob('*.png')):
    print(f"  {f.name}: {f.stat().st_size:,} bytes")
