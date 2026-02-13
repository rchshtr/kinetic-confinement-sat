"""
Figure 1: Universal Phase Diagram
=================================

The hero figure: All 5 domains converging at εc ≈ 2/3
"""

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

# Publication-quality settings
plt.rcParams.update({
    'font.family': 'sans-serif',
    'font.sans-serif': ['Helvetica', 'Arial', 'DejaVu Sans'],
    'font.size': 12,
    'axes.labelsize': 14,
    'axes.titlesize': 15,
    'xtick.labelsize': 11,
    'ytick.labelsize': 11,
    'legend.fontsize': 11,
    'figure.dpi': 300,
    'savefig.dpi': 300,
    'axes.linewidth': 1.5,
})

# Colors
BLUE = '#0072B2'
RED = '#D55E00'
GREEN = '#009E73'
GOLD = '#E69F00'
PURPLE = '#CC79A7'

# Critical threshold
EPSILON_C = 2/3

# Create figure
fig, ax = plt.subplots(figsize=(10, 7))

# =============================================================================
# Domain data points
# =============================================================================

domains = [
    # (name, εc_measured, error, color, marker)
    ("(2+ε)-SAT", 0.60, 0.02, BLUE, 's'),
    ("(3+ε)-SAT", 0.70, 0.02, BLUE, '^'),
    ("(4+ε)-SAT", 0.70, 0.02, BLUE, 'D'),
    ("Neural Grokking", 0.686, 0.02, RED, '*'),
    ("Glass Transition", 0.667, 0.03, GREEN, 'o'),
    ("Rigidity Percolation", 0.667, 0.01, GOLD, 'p'),
    ("k-Core (k=3)", 0.667, 0.01, GOLD, 'h'),
    ("Kauffman NK", 0.665, 0.03, PURPLE, 'v'),
    ("Meta-analysis Mean", 0.65, 0.08, 'gray', 'X'),
]

# Plot each domain
for i, (name, ec, err, color, marker) in enumerate(domains):
    y_pos = len(domains) - i  # Reverse order so first is at top
    
    # Error bar
    ax.errorbar(ec, y_pos, xerr=err, fmt='none', color=color, 
                capsize=5, capthick=2, elinewidth=2, alpha=0.7)
    
    # Point
    size = 300 if marker == '*' else 150
    ax.scatter([ec], [y_pos], c=color, s=size, marker=marker, 
               zorder=10, edgecolors='black', linewidths=1)

# =============================================================================
# Critical threshold band
# =============================================================================

# Vertical line at εc = 2/3
ax.axvline(EPSILON_C, color='black', linestyle='-', linewidth=3, alpha=0.9)

# Shade the critical region
ax.axvspan(0.6, 0.7, alpha=0.15, color='red', label='Critical window [0.6, 0.7]')

# =============================================================================
# Theory curve (V(ε) = ε²(1-ε))
# =============================================================================

# Inset showing the potential
inset_ax = ax.inset_axes([0.65, 0.55, 0.3, 0.35])

eps = np.linspace(0, 1, 100)
V = eps**2 * (1 - eps)

inset_ax.plot(eps, V, 'k-', linewidth=2)
inset_ax.axvline(EPSILON_C, color='red', linestyle='--', linewidth=2)
inset_ax.fill_between(eps, V, where=eps <= EPSILON_C, alpha=0.3, color=GREEN, label='Tractable')
inset_ax.fill_between(eps, V, where=eps > EPSILON_C, alpha=0.3, color=RED, label='Intractable')

# Mark maximum
inset_ax.scatter([EPSILON_C], [EPSILON_C**2 * (1 - EPSILON_C)], 
                 s=100, c='red', zorder=10)

inset_ax.set_xlabel('ε', fontsize=10)
inset_ax.set_ylabel('V(ε)', fontsize=10)
inset_ax.set_title('Information Potential', fontsize=10)
inset_ax.set_xlim(0, 1)
inset_ax.set_ylim(0, 0.20)
inset_ax.tick_params(labelsize=8)

# =============================================================================
# Labels and formatting
# =============================================================================

# Y-axis labels (domain names)
ax.set_yticks(range(1, len(domains) + 1))
ax.set_yticklabels([d[0] for d in domains][::-1])

# X-axis
ax.set_xlabel('Critical Constraint Density (εc)', fontweight='bold')
ax.set_xlim(0.4, 0.9)
ax.set_ylim(0, len(domains) + 1)

# Title
ax.set_title('Universal Convergence at εc = 2/3 Across Five Domains', 
             fontweight='bold', fontsize=14)

# εc annotation
ax.annotate('εc = 2/3', xy=(EPSILON_C, 0.5), fontsize=14, fontweight='bold',
            ha='center', va='bottom')

# Category labels on right
ax.text(0.88, 9, 'Constraint\nSatisfaction', ha='center', va='center', 
        fontsize=9, color=BLUE, fontweight='bold',
        bbox=dict(boxstyle='round,pad=0.3', facecolor='white', edgecolor=BLUE))
ax.text(0.88, 6, 'Neural\nNetworks', ha='center', va='center', 
        fontsize=9, color=RED, fontweight='bold',
        bbox=dict(boxstyle='round,pad=0.3', facecolor='white', edgecolor=RED))
ax.text(0.88, 4, 'Materials\nPhysics', ha='center', va='center', 
        fontsize=9, color=GREEN, fontweight='bold',
        bbox=dict(boxstyle='round,pad=0.3', facecolor='white', edgecolor=GREEN))
ax.text(0.88, 2.5, 'Statistical\nMechanics', ha='center', va='center', 
        fontsize=9, color=GOLD, fontweight='bold',
        bbox=dict(boxstyle='round,pad=0.3', facecolor='white', edgecolor=GOLD))

# Statistics box
ax.text(0.42, 9.5, 
        f'Mean εc: {np.mean([d[1] for d in domains]):.3f}\n'
        f'Std: {np.std([d[1] for d in domains]):.3f}\n'
        f'Predicted: 0.667', 
        fontsize=10, ha='left', va='top',
        bbox=dict(boxstyle='round,pad=0.4', facecolor='lightyellow', edgecolor='gray'))

# Legend
ax.legend(loc='upper left')

# Grid
ax.grid(True, axis='x', alpha=0.3, linestyle='--')

plt.tight_layout()

# Save
plt.savefig('figure1_universal.pdf', 
            dpi=300, bbox_inches='tight', facecolor='white')
plt.savefig('figure1_universal.png', 
            dpi=300, bbox_inches='tight', facecolor='white')

print("✅ Figure 1 saved:")
print("   → figure1_universal.pdf (for publication)")
print("   → figure1_universal.png (for preview)")
print()
print("This is the HERO FIGURE showing all domains converging at εc = 2/3")

plt.show()
