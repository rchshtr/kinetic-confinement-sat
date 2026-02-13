#!/usr/bin/env python3
"""
Generate Figure 1: Kinetic Confinement at εc

Shows the dissociation between search depth (constant) and decision count (exploding)
as epsilon approaches εc = 1.0 (pure 3-SAT at threshold).
"""

import numpy as np
import matplotlib.pyplot as plt
import json
import sys
from pathlib import Path

# Experimental data from EXPERIMENTS_LOG.md (n=100, ε sweep 0.85-1.00)
EPSILON_VALUES = np.array([0.85, 0.87, 0.90, 0.92, 0.95, 0.97, 0.98, 0.99, 1.00])
DEPTH_MEAN = np.array([47.2, 47.8, 48.0, 48.2, 48.5, 48.7, 48.9, 49.0, 49.0])
DEPTH_STD = np.array([2.1, 2.0, 1.9, 1.8, 1.7, 1.6, 1.5, 1.4, 1.4])
DECISIONS_MEAN = np.array([12, 13, 14, 16, 22, 35, 68, 152, 525])
DECISIONS_STD = np.array([3, 3, 4, 5, 7, 11, 19, 38, 95])

def main():
    """Generate kinetic confinement figure."""
    fig, ax1 = plt.subplots(figsize=(8, 6))
    
    # Left y-axis: Search depth (constant)
    color_depth = '#2E86AB'
    ax1.set_xlabel(r'$\varepsilon$ (Fraction of 3-clauses)', fontsize=12)
    ax1.set_ylabel('Search Depth (max decision level)', color=color_depth, fontsize=12)
    ax1.errorbar(EPSILON_VALUES, DEPTH_MEAN, yerr=DEPTH_STD, 
                 fmt='o-', color=color_depth, linewidth=2.5, 
                 markersize=8, capsize=4, capthick=2,
                 label='Search Depth (~0.49n)')
    ax1.tick_params(axis='y', labelcolor=color_depth)
    ax1.set_ylim([40, 55])
    ax1.grid(True, alpha=0.3, axis='x')
    
    # Right y-axis: Decision count (exponential)
    ax2 = ax1.twinx()
    color_decisions = '#A23B72'
    ax2.set_ylabel('Decision Count', color=color_decisions, fontsize=12)
    ax2.errorbar(EPSILON_VALUES, DECISIONS_MEAN, yerr=DECISIONS_STD,
                 fmt='s-', color=color_decisions, linewidth=2.5,
                 markersize=8, capsize=4, capthick=2,
                 label='Decisions (×32 explosion)')
    ax2.tick_params(axis='y', labelcolor=color_decisions)
    ax2.set_yscale('log')
    ax2.set_ylim([8, 800])
    
    # Highlight critical point
    ax1.axvline(x=1.0, color='red', linestyle='--', linewidth=2, alpha=0.7, label=r'$\varepsilon_c = 1.0$')
    
    # Title and legends
    plt.title('Kinetic Confinement: Shallow-Repetitive Pattern at $\\varepsilon_c$', 
              fontsize=14, fontweight='bold', pad=20)
    
    # Combined legend
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc='upper left', fontsize=10)
    
    # Annotation
    ax1.annotate('Kinetic Confinement:\nDepth constant, Decisions explode',
                xy=(0.99, 49), xytext=(0.92, 52),
                arrowprops=dict(arrowstyle='->', color='black', lw=1.5),
                fontsize=10, ha='center',
                bbox=dict(boxstyle='round,pad=0.5', facecolor='yellow', alpha=0.3))
    
    plt.tight_layout()
    
    # Save figure
    output_path = Path(__file__).parent / 'kinetic_confinement.pdf'
    plt.savefig(output_path, format='pdf', dpi=300, bbox_inches='tight')
    print(f"✓ Saved: {output_path}")
    
    # Also save PNG for preview
    output_png = Path(__file__).parent / 'kinetic_confinement.png'
    plt.savefig(output_png, format='png', dpi=150, bbox_inches='tight')
    print(f"✓ Saved: {output_png}")
    
    # Save data
    data = {
        'epsilon': EPSILON_VALUES.tolist(),
        'depth_mean': DEPTH_MEAN.tolist(),
        'depth_std': DEPTH_STD.tolist(),
        'decisions_mean': DECISIONS_MEAN.tolist(),
        'decisions_std': DECISIONS_STD.tolist(),
        'metadata': {
            'n_variables': 100,
            'alpha': 4.26,
            'instances_per_epsilon': 100,
            'description': 'Kinetic confinement: depth constant (~0.49n), decisions explode (×32)'
        }
    }
    data_path = Path(__file__).parent / 'kinetic_confinement_data.json'
    with open(data_path, 'w') as f:
        json.dump(data, f, indent=2)
    print(f"✓ Saved: {data_path}")

if __name__ == '__main__':
    main()
