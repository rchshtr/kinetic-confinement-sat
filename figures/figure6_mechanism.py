"""
Figure 6: Mechanistic Diagram
=============================

Conceptual illustration of the percolation mechanism
"""

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyArrowPatch, Circle
import numpy as np

# Publication-quality settings
plt.rcParams.update({
    'font.family': 'sans-serif',
    'font.sans-serif': ['Helvetica', 'Arial', 'DejaVu Sans'],
    'font.size': 11,
    'axes.labelsize': 12,
    'axes.titlesize': 13,
    'figure.dpi': 300,
    'savefig.dpi': 300,
})

# Colors
BLUE = '#0072B2'
RED = '#D55E00'
GREEN = '#009E73'
GOLD = '#E69F00'
GRAY = '#999999'

# Create figure
fig, axes = plt.subplots(1, 3, figsize=(14, 5))

# =============================================================================
# Panel A: Low ε (Underconstrained, P-like)
# =============================================================================
ax = axes[0]
ax.set_xlim(0, 10)
ax.set_ylim(0, 10)
ax.set_aspect('equal')
ax.axis('off')

# Draw sparse network
np.random.seed(42)
n_nodes = 15
positions = np.random.uniform(1, 9, (n_nodes, 2))

# Nodes
for i, (x, y) in enumerate(positions):
    circle = Circle((x, y), 0.3, facecolor=GREEN, edgecolor='black', linewidth=1.5)
    ax.add_patch(circle)

# Sparse edges (few constraints)
edges = [(0,1), (2,3), (4,5), (6,7), (8,9), (10,11), (12,13)]
for i, j in edges:
    ax.plot([positions[i,0], positions[j,0]], 
            [positions[i,1], positions[j,1]], 
            'k-', linewidth=1.5, alpha=0.5)

ax.set_title('A. ε < 2/3: Underconstrained\n(Local, Tractable)', fontweight='bold', fontsize=12)
ax.text(5, 0.5, '• Local solutions exist\n• No global coupling\n• Polynomial search', 
        ha='center', fontsize=10, va='top')

# =============================================================================
# Panel B: Critical ε (Phase Transition)
# =============================================================================
ax = axes[1]
ax.set_xlim(0, 10)
ax.set_ylim(0, 10)
ax.set_aspect('equal')
ax.axis('off')

# Draw critical network - giant component emerging
np.random.seed(43)
positions = np.random.uniform(1, 9, (n_nodes, 2))

# Nodes - some in giant component
giant_comp = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
for i, (x, y) in enumerate(positions):
    color = GOLD if i in giant_comp else GREEN
    circle = Circle((x, y), 0.3, facecolor=color, edgecolor='black', linewidth=1.5)
    ax.add_patch(circle)

# More edges - critical connectivity
edges = [(0,1), (1,2), (2,3), (3,4), (4,5), (5,6), (6,7), (7,8), (8,9), (9,0),
         (0,5), (2,7), (10,11), (12,13), (13,14)]
for i, j in edges:
    color = GOLD if (i in giant_comp and j in giant_comp) else GRAY
    ax.plot([positions[i,0], positions[j,0]], 
            [positions[i,1], positions[j,1]], 
            '-', color=color, linewidth=2 if color==GOLD else 1, alpha=0.8)

ax.set_title('B. ε = 2/3: Critical Point\n(Giant Component Emerges)', fontweight='bold', fontsize=12)
ax.text(5, 0.5, '• Percolation threshold\n• Long-range correlations\n• Phase transition', 
        ha='center', fontsize=10, va='top')

# Add εc label
ax.text(5, 9.5, 'εc = 2/3', fontsize=14, ha='center', fontweight='bold', color='red',
        bbox=dict(boxstyle='round,pad=0.3', facecolor='yellow', edgecolor='red', linewidth=2))

# =============================================================================
# Panel C: High ε (Overconstrained, NP-like)
# =============================================================================
ax = axes[2]
ax.set_xlim(0, 10)
ax.set_ylim(0, 10)
ax.set_aspect('equal')
ax.axis('off')

# Draw dense network
np.random.seed(44)
positions = np.random.uniform(1, 9, (n_nodes, 2))

# Nodes - all in giant component
for i, (x, y) in enumerate(positions):
    circle = Circle((x, y), 0.3, facecolor=RED, edgecolor='black', linewidth=1.5)
    ax.add_patch(circle)

# Many edges - overconstrained
from itertools import combinations
edges = [(i, j) for i, j in combinations(range(n_nodes), 2) 
         if np.random.random() < 0.4]
for i, j in edges:
    ax.plot([positions[i,0], positions[j,0]], 
            [positions[i,1], positions[j,1]], 
            '-', color=RED, linewidth=1.5, alpha=0.4)

ax.set_title('C. ε > 2/3: Overconstrained\n(Global, Intractable)', fontweight='bold', fontsize=12)
ax.text(5, 0.5, '• Global coupling required\n• Frustration/conflicts\n• Exponential search', 
        ha='center', fontsize=10, va='top')

# =============================================================================
# Central annotation
# =============================================================================
fig.text(0.5, 0.02, 
         'The universal εc = 2/3 threshold marks the percolation transition where local structure gives way to global coupling',
         ha='center', fontsize=11, style='italic')

plt.tight_layout(rect=[0, 0.06, 1, 0.95])

# Save
plt.savefig('figure6_mechanism.pdf', 
            dpi=300, bbox_inches='tight', facecolor='white')
plt.savefig('figure6_mechanism.png', 
            dpi=300, bbox_inches='tight', facecolor='white')

print("✅ Figure 6 saved:")
print("   → figure6_mechanism.pdf (for publication)")
print("   → figure6_mechanism.png (for preview)")

plt.show()
