#!/usr/bin/env python3
"""
Generate all 4 key figures for the Ghost Funnel paper.
"""

import json
import matplotlib.pyplot as plt
import numpy as np

# Set style
plt.style.use('seaborn-v0_8-paper')
plt.rcParams['font.size'] = 10
plt.rcParams['axes.labelsize'] = 11
plt.rcParams['axes.titlesize'] = 12

def load_json(filename):
    """Load JSON data file."""
    with open(filename, 'r') as f:
        return json.load(f)

def figure1_computational_cliff():
    """Figure 1: Decision count vs epsilon - the computational cliff."""
    print("Generating Figure 1: Computational Cliff...")
    
    data = load_json('hybrid_sat_raw_data.json')
    exp_data = data['experiments']['(2+ε)-SAT']['data']
    
    epsilons = [point['epsilon'] for point in exp_data]
    decisions = [point['decisions_mean'] for point in exp_data]
    decisions_std = [point.get('decisions_std', 0) for point in exp_data]
    
    fig, ax = plt.subplots(figsize=(6, 4))
    
    # Plot with error bars
    ax.errorbar(epsilons, decisions, yerr=decisions_std, 
                marker='o', linewidth=2, markersize=6,
                capsize=4, capthick=1.5, color='#1f77b4',
                label='Mean decisions')
    
    # Highlight the peak
    peak_idx = np.argmax(decisions)
    ax.plot(epsilons[peak_idx], decisions[peak_idx], 
            'r*', markersize=15, label=f'Peak: {decisions[peak_idx]:.1f}× at ε={epsilons[peak_idx]:.1f}')
    
    ax.set_xlabel('ε (clause interpolation parameter)')
    ax.set_ylabel('Mean decision count (normalized to ε=0)')
    ax.set_title('The Computational Cliff: Decision Cost vs. ε')
    ax.grid(True, alpha=0.3)
    ax.legend()
    
    # Log scale for y-axis since we have 135x growth
    ax.set_yscale('log')
    ax.set_ylim([0.8, 200])
    
    plt.tight_layout()
    plt.savefig('figure1_cliff.pdf', dpi=300, bbox_inches='tight')
    plt.savefig('figure1_cliff.png', dpi=150, bbox_inches='tight')
    print(f"  Saved figure1_cliff.pdf and .png (peak: {decisions[peak_idx]:.1f}× at ε={epsilons[peak_idx]:.1f})")
    plt.close()

def figure2_propagation():
    """Figure 2: Unit propagation chain length vs epsilon."""
    print("Generating Figure 2: Propagation Chains...")
    
    data = load_json('unit_propagation_results.json')
    
    # Extract data - key is 'data' not 'results'
    epsilons = [point['epsilon'] for point in data['data']]
    prop_mean = [point['mean_chain_length'] for point in data['data']]
    prop_std = [point.get('mean_chain_length_std', 0) for point in data['data']]
    
    fig, ax = plt.subplots(figsize=(6, 4))
    
    ax.errorbar(epsilons, prop_mean, yerr=prop_std,
                marker='s', linewidth=2, markersize=6,
                capsize=4, capthick=1.5, color='#ff7f0e',
                label='Propagation chain length')
    
    # Highlight peak
    peak_idx = np.argmax(prop_mean)
    ax.plot(epsilons[peak_idx], prop_mean[peak_idx],
            'r*', markersize=15, label=f'Peak: {prop_mean[peak_idx]:.1f} steps at ε={epsilons[peak_idx]:.2f}')
    
    ax.set_xlabel('ε (clause interpolation parameter)')
    ax.set_ylabel('Mean propagation chain length (steps)')
    ax.set_title('Unit Propagation: Strong Local Pull')
    ax.grid(True, alpha=0.3)
    ax.legend()
    
    plt.tight_layout()
    plt.savefig('figure2_propagation.pdf', dpi=300, bbox_inches='tight')
    plt.savefig('figure2_propagation.png', dpi=150, bbox_inches='tight')
    print(f"  Saved figure2_propagation.pdf and .png (peak: {prop_mean[peak_idx]:.1f} at ε={epsilons[peak_idx]:.2f})")
    plt.close()

def figure3_depth():
    """Figure 3: Search tree depth vs epsilon."""
    print("Generating Figure 3: Search Depth...")
    
    data = load_json('search_depth_results.json')
    
    epsilons = [point['epsilon'] for point in data['data']]
    depth_mean = [point['max_depth_mean'] for point in data['data']]
    depth_std = [point.get('max_depth_std', 0) for point in data['data']]
    
    fig, ax = plt.subplots(figsize=(6, 4))
    
    ax.errorbar(epsilons, depth_mean, yerr=depth_std,
                marker='^', linewidth=2, markersize=6,
                capsize=4, capthick=1.5, color='#2ca02c',
                label='Search tree depth')
    
    # Find the cliff region (around epsilon where depth is shallow but cost is high)
    # Based on the paper, this should be around epsilon=0.67
    cliff_indices = [i for i, e in enumerate(epsilons) if 0.6 <= e <= 0.8]
    if cliff_indices:
        cliff_idx = cliff_indices[len(cliff_indices)//2]
        ax.plot(epsilons[cliff_idx], depth_mean[cliff_idx],
                'r*', markersize=15, label=f'Cliff: {depth_mean[cliff_idx]:.1f} depth at ε={epsilons[cliff_idx]:.2f}')
    
    ax.set_xlabel('ε (clause interpolation parameter)')
    ax.set_ylabel('Mean search tree depth')
    ax.set_title('Search Depth: Shallow Despite High Cost')
    ax.grid(True, alpha=0.3)
    ax.legend()
    
    plt.tight_layout()
    plt.savefig('figure3_depth.pdf', dpi=300, bbox_inches='tight')
    plt.savefig('figure3_depth.png', dpi=150, bbox_inches='tight')
    if cliff_indices:
        print(f"  Saved figure3_depth.pdf and .png (cliff depth: {depth_mean[cliff_idx]:.1f} at ε={epsilons[cliff_idx]:.2f})")
    else:
        print(f"  Saved figure3_depth.pdf and .png")
    plt.close()

def figure4_divergence():
    """Figure 4: Proof path divergence vs epsilon."""
    print("Generating Figure 4: Proof Divergence...")
    
    data = load_json('proof_divergence_results.json')
    
    epsilons = [point['epsilon'] for point in data['data']]
    # Extract hamming distances - they are stored as lists, so compute mean
    div_mean = []
    div_std = []
    for point in data['data']:
        if 'hamming_distances' in point:
            distances = point['hamming_distances']
            div_mean.append(np.mean(distances))
            div_std.append(np.std(distances))
        else:
            # Fallback - look for pre-computed fields
            div_mean.append(point.get('mean_hamming_distance', 0))
            div_std.append(point.get('std_hamming_distance', 0))
    
    fig, ax = plt.subplots(figsize=(6, 4))
    
    ax.errorbar(epsilons, div_mean, yerr=div_std,
                marker='D', linewidth=2, markersize=6,
                capsize=4, capthick=1.5, color='#d62728',
                label='Proof path divergence')
    
    # Highlight maximum divergence
    peak_idx = np.argmax(div_mean)
    ax.plot(epsilons[peak_idx], div_mean[peak_idx],
            'r*', markersize=15, label=f'Max: {div_mean[peak_idx]:.2f} at ε={epsilons[peak_idx]:.2f}')
    
    ax.set_xlabel('ε (clause interpolation parameter)')
    ax.set_ylabel('Mean proof path divergence (D_H)')
    ax.set_title('Proof Divergence: Maximal at Cliff')
    ax.grid(True, alpha=0.3)
    ax.legend()
    ax.set_ylim([0, max(div_mean) * 1.1])
    
    plt.tight_layout()
    plt.savefig('figure4_divergence.pdf', dpi=300, bbox_inches='tight')
    plt.savefig('figure4_divergence.png', dpi=150, bbox_inches='tight')
    print(f"  Saved figure4_divergence.pdf and .png (max: {div_mean[peak_idx]:.2f} at ε={epsilons[peak_idx]:.2f})")
    plt.close()

def main():
    """Generate all figures."""
    print("\n" + "="*60)
    print("GENERATING ALL FIGURES FOR GHOST FUNNEL PAPER")
    print("="*60 + "\n")
    
    try:
        figure1_computational_cliff()
    except Exception as e:
        print(f"  ERROR in Figure 1: {e}")
    
    try:
        figure2_propagation()
    except Exception as e:
        print(f"  ERROR in Figure 2: {e}")
    
    try:
        figure3_depth()
    except Exception as e:
        print(f"  ERROR in Figure 3: {e}")
    
    try:
        figure4_divergence()
    except Exception as e:
        print(f"  ERROR in Figure 4: {e}")
    
    print("\n" + "="*60)
    print("FIGURE GENERATION COMPLETE")
    print("="*60 + "\n")

if __name__ == '__main__':
    main()
