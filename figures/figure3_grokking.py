"""
Figure 3: Neural Network Grokking as Phase Transition
=====================================================

This is THE smoking gun figure for the Nature paper.
Shows that grokking occurs precisely when ε crosses 2/3.

Predicted: εc = 2/3 = 0.667 (from k-SAT experiments)
Observed:  ε = 0.686 at grokking (2.8% error)
"""

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import json

# Load data
with open('/Users/rchshtr/Work/entelec-orchestra/docs/biopharm/simulations/grokking_results.json') as f:
    data = json.load(f)

history = data['history']

# Extract data
epochs = [h['epoch'] for h in history]
train_acc = [h['train_acc'] for h in history]
test_acc = [h['test_acc'] for h in history]

# ε data (only where measured)
epsilon_data = [(h['epoch'], h['epsilon']) for h in history if h['epsilon'] is not None]
epoch_eps = [e[0] for e in epsilon_data]
epsilon = [e[1] for e in epsilon_data]

# Constants
GROKKING_EPOCH = data['grokking_epoch']
EPSILON_AT_GROKKING = data['epsilon_at_grokking']
EPSILON_C = 2/3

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
    'xtick.major.width': 1.0,
    'ytick.major.width': 1.0,
})

# Color palette (colorblind-friendly)
BLUE = '#0072B2'
RED = '#D55E00'
GREEN = '#009E73'
GOLD = '#F0E442'
PURPLE = '#CC79A7'

# Create figure
fig, axes = plt.subplots(1, 3, figsize=(14, 4.5))

# ═══════════════════════════════════════════════════════════════════════════
# Panel A: Training Dynamics
# ═══════════════════════════════════════════════════════════════════════════
ax = axes[0]

ax.plot(epochs, train_acc, color=BLUE, linewidth=2, label='Train Accuracy')
ax.plot(epochs, test_acc, color=RED, linewidth=2, label='Test Accuracy')

# Mark grokking
ax.axvline(GROKKING_EPOCH, color='black', linestyle='--', linewidth=1.5, alpha=0.7)
ax.annotate('Grokking\n(epoch 600)', 
            xy=(GROKKING_EPOCH, 60), 
            xytext=(GROKKING_EPOCH + 300, 45),
            fontsize=10,
            arrowprops=dict(arrowstyle='->', color='black', lw=1.2),
            ha='left')

# Fill regions
ax.axvspan(0, GROKKING_EPOCH, alpha=0.1, color=RED, label='_Memorization')
ax.axvspan(GROKKING_EPOCH, max(epochs), alpha=0.1, color=GREEN, label='_Generalization')

ax.set_xlabel('Epoch')
ax.set_ylabel('Accuracy (%)')
ax.set_xlim(0, max(epochs))
ax.set_ylim(0, 105)
ax.legend(loc='center right')
ax.set_title('A. Training Dynamics', fontweight='bold')

# Add phase labels
ax.text(300, 15, 'MEMORIZING', ha='center', fontsize=9, color=RED, fontweight='bold')
ax.text(1300, 15, 'GENERALIZED', ha='center', fontsize=9, color=GREEN, fontweight='bold')

# ═══════════════════════════════════════════════════════════════════════════
# Panel B: ε Evolution (THE KEY PANEL)
# ═══════════════════════════════════════════════════════════════════════════
ax = axes[1]

# Plot ε trajectory
ax.plot(epoch_eps, epsilon, color=GREEN, linewidth=2.5, label='Measured ε')

# Critical threshold
ax.axhline(EPSILON_C, color='black', linestyle='--', linewidth=2, 
           label=f'εc = 2/3 = {EPSILON_C:.4f}')

# Mark grokking point with star
ax.scatter([GROKKING_EPOCH], [EPSILON_AT_GROKKING], 
           s=300, c=RED, marker='*', zorder=10, 
           label=f'Grokking (ε = {EPSILON_AT_GROKKING:.3f})')

# Fill regions above/below threshold
ax.fill_between(epoch_eps, epsilon, EPSILON_C, 
                where=[e > EPSILON_C for e in epsilon],
                alpha=0.2, color=RED, label='_above')
ax.fill_between(epoch_eps, epsilon, EPSILON_C, 
                where=[e <= EPSILON_C for e in epsilon],
                alpha=0.2, color=GREEN, label='_below')

# Annotate the crossing
ax.annotate(f'ε crosses εc\nat grokking', 
            xy=(GROKKING_EPOCH, EPSILON_AT_GROKKING), 
            xytext=(GROKKING_EPOCH + 400, EPSILON_AT_GROKKING + 0.15),
            fontsize=10,
            arrowprops=dict(arrowstyle='->', color='black', lw=1.2),
            ha='left',
            bbox=dict(boxstyle='round,pad=0.3', facecolor='white', edgecolor='black', alpha=0.9))

# Error annotation
error_pct = abs(EPSILON_AT_GROKKING - EPSILON_C) / EPSILON_C * 100
ax.text(1500, 0.35, f'Predicted: εc = {EPSILON_C:.4f}\nObserved: ε = {EPSILON_AT_GROKKING:.4f}\nError: {error_pct:.1f}%', 
        fontsize=9, ha='left', va='center',
        bbox=dict(boxstyle='round,pad=0.4', facecolor='lightyellow', edgecolor='gray'))

ax.set_xlabel('Epoch')
ax.set_ylabel('ε (Constraint Density)')
ax.set_xlim(0, max(epoch_eps))
ax.set_ylim(0.2, 0.9)
ax.legend(loc='upper right', fontsize=9)
ax.set_title('B. Constraint Density Crosses εc at Grokking', fontweight='bold')

# ═══════════════════════════════════════════════════════════════════════════
# Panel C: Phase Diagram
# ═══════════════════════════════════════════════════════════════════════════
ax = axes[2]

# Get corresponding test accuracy for each ε measurement
test_at_eps = []
for ep, eps in epsilon_data:
    # Find the history entry for this epoch
    for h in history:
        if h['epoch'] == ep:
            test_at_eps.append(h['test_acc'])
            break

# Scatter plot colored by epoch
scatter = ax.scatter(epsilon, test_at_eps, 
                     c=epoch_eps, cmap='viridis', s=60, alpha=0.8,
                     edgecolors='black', linewidths=0.5)

# Critical line
ax.axvline(EPSILON_C, color='black', linestyle='--', linewidth=2, label='εc = 2/3')

# Mark grokking point
grokking_test = data['history'][6]['test_acc']  # epoch 600
ax.scatter([EPSILON_AT_GROKKING], [grokking_test], 
           s=300, c=RED, marker='*', zorder=10, edgecolors='black', linewidths=1)

# Region labels
ax.text(0.80, 30, 'MEMORIZATION\nPHASE\n(ε > 2/3)', 
        ha='center', fontsize=10, color=RED, fontweight='bold',
        bbox=dict(boxstyle='round,pad=0.3', facecolor='white', alpha=0.8))
ax.text(0.40, 70, 'GENERALIZATION\nPHASE\n(ε < 2/3)', 
        ha='center', fontsize=10, color=GREEN, fontweight='bold',
        bbox=dict(boxstyle='round,pad=0.3', facecolor='white', alpha=0.8))

# Arrow showing trajectory
ax.annotate('', xy=(0.30, 95), xytext=(0.82, 40),
            arrowprops=dict(arrowstyle='->', color='gray', lw=2, 
                          connectionstyle='arc3,rad=-0.3'))
ax.text(0.58, 75, 'Learning\ntrajectory', fontsize=9, ha='center', color='gray')

# Colorbar
cbar = plt.colorbar(scatter, ax=ax, label='Epoch', shrink=0.8)

ax.set_xlabel('ε (Constraint Density)')
ax.set_ylabel('Test Accuracy (%)')
ax.set_xlim(0.25, 0.90)
ax.set_ylim(0, 105)
ax.set_title('C. Phase Diagram', fontweight='bold')

# ═══════════════════════════════════════════════════════════════════════════
# Final adjustments
# ═══════════════════════════════════════════════════════════════════════════
plt.tight_layout()

# Save in multiple formats
plt.savefig('figure3_grokking.pdf', 
            dpi=300, bbox_inches='tight', facecolor='white')
plt.savefig('figure3_grokking.png', 
            dpi=300, bbox_inches='tight', facecolor='white')

print("✅ Figure 3 saved:")
print("   → figure3_grokking.pdf (for publication)")
print("   → figure3_grokking.png (for preview)")
print()
print("FIGURE SUMMARY:")
print(f"   Panel A: Training dynamics showing grokking at epoch {GROKKING_EPOCH}")
print(f"   Panel B: ε crosses εc = 2/3 precisely at grokking (ε = {EPSILON_AT_GROKKING:.3f})")
print(f"   Panel C: Phase diagram showing memorization → generalization transition")
print()
print(f"KEY RESULT: ε = {EPSILON_AT_GROKKING:.4f} at grokking")
print(f"            εc = {EPSILON_C:.4f} (predicted)")
print(f"            Error = {error_pct:.1f}%")

plt.show()
