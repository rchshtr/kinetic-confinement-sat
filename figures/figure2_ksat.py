"""
Figure 2: k-SAT Phase Transitions
==================================

Shows (2+ε)-SAT, (3+ε)-SAT, (4+ε)-SAT transitions from experimental data
"""

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import json
import os

# Load raw experimental data
data_file = os.path.join(os.path.dirname(__file__), 'hybrid_sat_raw_data.json')
with open(data_file, 'r') as f:
    raw_data = json.load(f)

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

# Colors
BLUE = '#0072B2'
RED = '#D55E00'
GREEN = '#009E73'

# Create figure
fig, axes = plt.subplots(1, 3, figsize=(14, 4.5))

# =============================================================================
# Panel A: (2+ε)-SAT
# =============================================================================
ax = axes[0]
exp_data = raw_data['experiments']['(2+ε)-SAT']
epsilon_c = exp_data['epsilon_c']

# Extract experimental data
eps = np.array([p['epsilon'] for p in exp_data['data']])
complexity = np.array([p['decisions_mean'] for p in exp_data['data']])
errors = np.array([p['decisions_std'] for p in exp_data['data']])

# Normalize to show relative growth
complexity_norm = complexity / complexity[0]

# Scatter with error bars
ax.errorbar(eps, complexity_norm, yerr=errors/complexity[0], fmt='o', color=BLUE, 
            capsize=3, markersize=6, alpha=0.7)

# Fit sigmoid
from scipy.optimize import curve_fit

def sigmoid(x, a, b, c, d):
    return a + b / (1 + np.exp(-c * (x - d)))

try:
    popt, _ = curve_fit(sigmoid, eps, complexity_norm, p0=[1, 5, 20, epsilon_c], maxfev=10000)
    x_fit = np.linspace(0, 1, 100)
    ax.plot(x_fit, sigmoid(x_fit, *popt), 'k-', linewidth=2, label='Sigmoid fit')
except:
    pass

# Critical point
ax.axvline(epsilon_c, color='red', linestyle='--', linewidth=2, 
           label=f'εc = {epsilon_c:.2f}')

# Regions
ax.axvspan(0, epsilon_c, alpha=0.1, color=GREEN)
ax.axvspan(epsilon_c, 1, alpha=0.1, color=RED)

# Labels
ax.set_xlabel('ε (mixing parameter)')
ax.set_ylabel('Normalized Decision Count')
ax.set_title(f'A. (2+ε)-SAT: εc = {epsilon_c:.2f}', fontweight='bold')
ax.set_xlim(0, 1)
ax.set_ylim(0, max(complexity_norm)*1.1)

ax.text(0.25, max(complexity_norm)*0.9, 'P-like\n(polynomial)', ha='center', fontsize=9, color=GREEN, fontweight='bold')
ax.text(0.80, max(complexity_norm)*0.9, 'NP-like\n(exponential)', ha='center', fontsize=9, color=RED, fontweight='bold')
ax.legend(loc='upper left')

# =============================================================================
# Panel B: (3+ε)-SAT
# =============================================================================
ax = axes[1]
exp_data = raw_data['experiments']['(3+ε)-SAT']
epsilon_c = exp_data['epsilon_c']

eps = np.array([p['epsilon'] for p in exp_data['data']])
complexity = np.array([p['decisions_mean'] for p in exp_data['data']])
errors = np.array([p['decisions_std'] for p in exp_data['data']])
complexity_norm = complexity / complexity[0]

ax.errorbar(eps, complexity_norm, yerr=errors/complexity[0], fmt='s', color=BLUE, 
            capsize=3, markersize=6, alpha=0.7)

try:
    popt, _ = curve_fit(sigmoid, eps, complexity_norm, p0=[1, 5, 20, epsilon_c], maxfev=10000)
    x_fit = np.linspace(0, 1, 100)
    ax.plot(x_fit, sigmoid(x_fit, *popt), 'k-', linewidth=2)
except:
    pass

ax.axvline(epsilon_c, color='red', linestyle='--', linewidth=2, 
           label=f'εc = {epsilon_c:.2f}')
ax.axvspan(0, epsilon_c, alpha=0.1, color=GREEN)
ax.axvspan(epsilon_c, 1, alpha=0.1, color=RED)

ax.set_xlabel('ε (mixing parameter)')
ax.set_ylabel('Normalized Decision Count')
ax.set_title(f'B. (3+ε)-SAT: εc = {epsilon_c:.2f}', fontweight='bold')
ax.set_xlim(0, 1)
ax.set_ylim(0, max(complexity_norm)*1.1)
ax.legend(loc='upper left')

# =============================================================================
# Panel C: (4+ε)-SAT
# =============================================================================
ax = axes[2]
exp_data = raw_data['experiments']['(4+ε)-SAT']
epsilon_c = exp_data['epsilon_c']

eps = np.array([p['epsilon'] for p in exp_data['data']])
complexity = np.array([p['decisions_mean'] for p in exp_data['data']])
errors = np.array([p['decisions_std'] for p in exp_data['data']])
complexity_norm = complexity / complexity[0]

ax.errorbar(eps, complexity_norm, yerr=errors/complexity[0], fmt='^', color=BLUE, 
            capsize=3, markersize=6, alpha=0.7)

try:
    popt, _ = curve_fit(sigmoid, eps, complexity_norm, p0=[1, 5, 20, epsilon_c], maxfev=10000)
    x_fit = np.linspace(0, 1, 100)
    ax.plot(x_fit, sigmoid(x_fit, *popt), 'k-', linewidth=2)
except:
    pass

ax.axvline(epsilon_c, color='red', linestyle='--', linewidth=2, 
           label=f'εc = {epsilon_c:.2f}')
ax.axvspan(0, epsilon_c, alpha=0.1, color=GREEN)
ax.axvspan(epsilon_c, 1, alpha=0.1, color=RED)

ax.set_xlabel('ε (mixing parameter)')
ax.set_ylabel('Normalized Decision Count')
ax.set_title(f'C. (4+ε)-SAT: εc = {epsilon_c:.2f}', fontweight='bold')
ax.set_xlim(0, 1)
ax.set_ylim(0, max(complexity_norm)*1.1)
ax.legend(loc='upper left')

# =============================================================================
# Summary annotation
# =============================================================================

fig.text(0.5, 0.02, 
         'Sharp phase transitions from polynomial to exponential complexity occur at εc ≈ 0.60-0.70 across all k-SAT variants',
         ha='center', fontsize=11, style='italic')

plt.tight_layout(rect=[0, 0.05, 1, 1])

# Save
plt.savefig('figure2_ksat.pdf', 
            dpi=300, bbox_inches='tight', facecolor='white')
plt.savefig('figure2_ksat.png', 
            dpi=300, bbox_inches='tight', facecolor='white')

print("✅ Figure 2 saved:")
print("   → figure2_ksat.pdf (for publication)")
print("   → figure2_ksat.png (for preview)")
print()
print("SUMMARY (from experimental data):")
print(f"   (2+ε)-SAT: εc = {raw_data['experiments']['(2+ε)-SAT']['epsilon_c']:.2f}, ratio = {raw_data['experiments']['(2+ε)-SAT']['decision_ratio']:.0f}×")
print(f"   (3+ε)-SAT: εc = {raw_data['experiments']['(3+ε)-SAT']['epsilon_c']:.2f}, ratio = {raw_data['experiments']['(3+ε)-SAT']['decision_ratio']:.0f}×")
print(f"   (4+ε)-SAT: εc = {raw_data['experiments']['(4+ε)-SAT']['epsilon_c']:.2f}, ratio = {raw_data['experiments']['(4+ε)-SAT']['decision_ratio']:.0f}×")

plt.show()

ax.set_ylabel('Normalized Decision Count')
ax.set_title(f'C. (4+ε)-SAT: εc = {epsilon_c}', fontweight='bold')
ax.set_xlim(0, 1)
ax.set_ylim(0, 8)
ax.legend(loc='center left')

# =============================================================================
# Summary annotation
# =============================================================================

fig.text(0.5, 0.02, 
         'Sharp phase transitions from polynomial to exponential complexity occur at εc ≈ 0.60-0.70 across all k-SAT variants',
         ha='center', fontsize=11, style='italic')

plt.tight_layout(rect=[0, 0.05, 1, 1])

# Save
plt.savefig('figure2_ksat.pdf', 
            dpi=300, bbox_inches='tight', facecolor='white')
plt.savefig('figure2_ksat.png', 
            dpi=300, bbox_inches='tight', facecolor='white')

print("✅ Figure 2 saved:")
print("   → figure2_ksat.pdf (for publication)")
print("   → figure2_ksat.png (for preview)")
print()
print("SUMMARY:")
print("   (2+ε)-SAT: εc = 0.60")
print("   (3+ε)-SAT: εc = 0.70")
print("   (4+ε)-SAT: εc = 0.70")

plt.show()
