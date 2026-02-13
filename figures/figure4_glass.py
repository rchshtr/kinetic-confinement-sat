"""
Figure 4: Ab Initio Glass Transition Prediction
================================================

Shows predictive power of εc = 2/3 for glass physics.
R = 0.85, MAE = 3.9%, p = 0.031
"""

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
from scipy import stats
import json
import os

# Load data
data_file = os.path.join(os.path.dirname(__file__), 'glass_data.json')
with open(data_file) as f:
    data = json.load(f)

materials = data['materials']
metrics = data['metrics']

# Extract data
names = [m['name'] for m in materials]
epsilon = np.array([m['epsilon'] for m in materials])
observed = np.array([m['observed'] for m in materials])
predicted = np.array([m['predicted'] for m in materials])
categories = [m['category'] for m in materials]
errors = np.abs(predicted - observed)

# Constants
EPSILON_C = 2/3
R = metrics['R']
MAE = metrics['MAE']

# Publication-quality settings
plt.rcParams.update({
    'font.family': 'sans-serif',
    'font.sans-serif': ['Helvetica', 'Arial', 'DejaVu Sans'],
    'font.size': 11,
    'axes.labelsize': 12,
    'axes.titlesize': 13,
    'xtick.labelsize': 10,
    'ytick.labelsize': 10,
    'legend.fontsize': 10,
    'figure.dpi': 300,
    'savefig.dpi': 300,
    'axes.linewidth': 1.2,
})

# Color palette
BLUE = '#0072B2'
RED = '#D55E00'
GREEN = '#009E73'
PURPLE = '#CC79A7'
ORANGE = '#E69F00'

# Category colors
cat_colors = {
    'oxide': BLUE,
    'metallic': RED,
    'chalcogenide': GREEN,
    'organic': PURPLE,
    'halide': ORANGE
}

# Create figure
fig, axes = plt.subplots(1, 3, figsize=(14, 4.5))

# ═══════════════════════════════════════════════════════════════════════════
# Panel A: Predicted vs Observed
# ═══════════════════════════════════════════════════════════════════════════
ax = axes[0]

# Plot by category
for cat in set(categories):
    mask = [c == cat for c in categories]
    ax.scatter(np.array(observed)[mask], np.array(predicted)[mask], 
               c=cat_colors.get(cat, 'gray'), s=80, alpha=0.8,
               label=cat.capitalize(), edgecolors='black', linewidths=0.5)

# Perfect prediction line
line_range = np.array([0.55, 0.85])
ax.plot(line_range, line_range, 'k--', linewidth=2, label='Perfect prediction')

# 5% error bounds
ax.fill_between(line_range, line_range * 0.95, line_range * 1.05, 
                alpha=0.15, color='gray', label='±5% error')

# Regression line
slope, intercept, r_val, _, _ = stats.linregress(observed, predicted)
ax.plot(line_range, slope * line_range + intercept, 
        color=BLUE, linewidth=2, linestyle=':', label=f'Fit (R={R:.2f})')

# Statistics box
ax.text(0.56, 0.82, f'R = {R:.3f}\nMAE = {MAE:.1f}%\nn = {len(materials)}', 
        fontsize=10, ha='left', va='top',
        bbox=dict(boxstyle='round,pad=0.4', facecolor='lightyellow', edgecolor='gray'))

ax.set_xlabel('Observed $T_g/T_m$')
ax.set_ylabel('Predicted $T_g/T_m$')
ax.set_xlim(0.55, 0.85)
ax.set_ylim(0.55, 0.85)
ax.set_aspect('equal')
ax.legend(loc='lower right', fontsize=8)
ax.set_title('A. Ab Initio Prediction of Glass Transition', fontweight='bold')

# ═══════════════════════════════════════════════════════════════════════════
# Panel B: εc Separation (Strong vs Fragile)
# ═══════════════════════════════════════════════════════════════════════════
ax = axes[1]

below_ec = [(obs, eps, cat) for obs, eps, cat in zip(observed, epsilon, categories) if eps < EPSILON_C]
above_ec = [(obs, eps, cat) for obs, eps, cat in zip(observed, epsilon, categories) if eps >= EPSILON_C]

below_tg = [x[0] for x in below_ec]
above_tg = [x[0] for x in above_ec]

# Box plots
bp = ax.boxplot([below_tg, above_tg], positions=[0.4, 0.8], widths=0.25,
                patch_artist=True,
                boxprops=dict(facecolor='lightblue'),
                medianprops=dict(color='red', linewidth=2))

bp['boxes'][0].set_facecolor(GREEN)
bp['boxes'][0].set_alpha(0.5)
bp['boxes'][1].set_facecolor(RED)
bp['boxes'][1].set_alpha(0.5)

# Scatter overlay
np.random.seed(42)
for i, (tg, eps, cat) in enumerate(below_ec):
    ax.scatter(0.4 + np.random.uniform(-0.08, 0.08), tg, 
               c=cat_colors.get(cat, 'gray'), s=60, alpha=0.8,
               edgecolors='black', linewidths=0.5, zorder=10)

for i, (tg, eps, cat) in enumerate(above_ec):
    ax.scatter(0.8 + np.random.uniform(-0.08, 0.08), tg, 
               c=cat_colors.get(cat, 'gray'), s=60, alpha=0.8,
               edgecolors='black', linewidths=0.5, zorder=10)

# Statistical annotation
t_stat, p_val = stats.ttest_ind(below_tg, above_tg)

y_max = max(max(below_tg), max(above_tg)) + 0.03
ax.plot([0.4, 0.4, 0.8, 0.8], [y_max-0.01, y_max, y_max, y_max-0.01], 'k-', lw=1.5)
sig = '**' if p_val < 0.01 else '*' if p_val < 0.05 else 'ns'
ax.text(0.6, y_max + 0.01, f'p = {p_val:.3f} {sig}', ha='center', fontsize=11, fontweight='bold')

# Labels
ax.set_xticks([0.4, 0.8])
ax.set_xticklabels([f'ε < 2/3\n(Strong, n={len(below_ec)})', 
                    f'ε ≥ 2/3\n(Fragile, n={len(above_ec)})'])
ax.set_ylabel('$T_g/T_m$')
ax.set_xlim(0.1, 1.1)
ax.set_ylim(0.55, 0.90)

# Add εc annotation
ax.axhline(np.mean(below_tg), color=GREEN, linestyle=':', alpha=0.5, xmin=0.2, xmax=0.45)
ax.axhline(np.mean(above_tg), color=RED, linestyle=':', alpha=0.5, xmin=0.55, xmax=0.8)

ax.text(0.15, np.mean(below_tg), f'{np.mean(below_tg):.3f}', fontsize=9, va='center', color=GREEN)
ax.text(0.95, np.mean(above_tg), f'{np.mean(above_tg):.3f}', fontsize=9, va='center', color=RED)

ax.set_title('B. εc = 2/3 Separates Strong vs Fragile Glasses', fontweight='bold')

# ═══════════════════════════════════════════════════════════════════════════
# Panel C: Error Distribution
# ═══════════════════════════════════════════════════════════════════════════
ax = axes[2]

# Histogram of errors
n, bins, patches = ax.hist(errors * 100, bins=12, color=BLUE, alpha=0.7, 
                            edgecolor='black', linewidth=1)

# Color bins by error magnitude
for i, (patch, b) in enumerate(zip(patches, bins[:-1])):
    if b > 5:
        patch.set_facecolor(RED)
        patch.set_alpha(0.7)
    else:
        patch.set_facecolor(GREEN)
        patch.set_alpha(0.7)

# Add MAE line
ax.axvline(MAE, color='red', linestyle='--', linewidth=2, label=f'MAE = {MAE:.1f}%')

# Add 5% threshold
ax.axvline(5, color='black', linestyle=':', linewidth=2, label='5% threshold')

# Statistics
ax.text(0.95, 0.95, 
        f'MAE = {MAE:.1f}%\nMedian = {np.median(errors)*100:.1f}%\n{sum(errors < 0.05)/len(errors)*100:.0f}% within 5%', 
        transform=ax.transAxes, fontsize=10, ha='right', va='top',
        bbox=dict(boxstyle='round,pad=0.4', facecolor='lightyellow', edgecolor='gray'))

ax.set_xlabel('Absolute Error (%)')
ax.set_ylabel('Number of Materials')
ax.legend(loc='upper right')
ax.set_xlim(0, 15)
ax.set_title('C. Prediction Error Distribution', fontweight='bold')

# ═══════════════════════════════════════════════════════════════════════════
# Final adjustments
# ═══════════════════════════════════════════════════════════════════════════
plt.tight_layout()

# Save
plt.savefig('figure4_glass.pdf', 
            dpi=300, bbox_inches='tight', facecolor='white')
plt.savefig('figure4_glass.png', 
            dpi=300, bbox_inches='tight', facecolor='white')

print("✅ Figure 4 saved:")
print("   → figure4_glass.pdf (for publication)")
print("   → figure4_glass.png (for preview)")
print()
print("FIGURE SUMMARY:")
print(f"   Panel A: Predicted vs observed T_g/T_m (R = {R:.3f})")
print(f"   Panel B: εc = 2/3 separates strong vs fragile (p = {p_val:.3f})")
print(f"   Panel C: Error distribution (MAE = {MAE:.1f}%)")

plt.show()
