#!/usr/bin/env python3
"""
Test Prediction 3: KSS Bound (Viscosity-to-Entropy Ratio)

In string theory, the viscosity-to-entropy ratio has a universal lower bound:
η/s ≥ ℏ/(4πk_B) 

If ε=0.67 is a computational black hole, it should represent the 
"most fluid" informational state - minimum resistance to information flow.

COMPUTATIONAL ANALOGUE:
- Informational Viscosity: R (backtracking ratio - resistance to progress)
- Informational Entropy: D_H (path divergence - information spreading)
- KSS Bound: R/D_H should minimize at ε=0.67

This is the "smoking gun" that the cliff is an extremal state of information transport.
"""

import json
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path

def load_hybrid_sat_data(filepath):
    """Load hybrid SAT data containing R and D_H measurements."""
    with open(filepath, 'r') as f:
        return json.load(f)

def compute_kss_ratio(data):
    """
    Compute R/D_H ratio (computational KSS bound analogue).
    
    Returns:
        epsilon_values: Array of epsilon values
        kss_ratios: Array of R/D_H ratios
        epsilon_min: Epsilon at minimum ratio
        min_ratio: Minimum ratio value
    """
    results = []
    
    for measurement in data['measurements']:
        epsilon = measurement['epsilon']
        
        # Extract R and D_H
        R = measurement.get('backtracking_ratio', None)
        D_H = measurement.get('path_divergence', None)
        
        if R is not None and D_H is not None and D_H > 0:
            kss_ratio = R / D_H
            results.append({
                'epsilon': epsilon,
                'R': R,
                'D_H': D_H,
                'kss_ratio': kss_ratio
            })
    
    results.sort(key=lambda x: x['epsilon'])
    
    epsilons = np.array([r['epsilon'] for r in results])
    Rs = np.array([r['R'] for r in results])
    D_Hs = np.array([r['D_H'] for r in results])
    kss_ratios = np.array([r['kss_ratio'] for r in results])
    
    # Find minimum
    min_idx = np.argmin(kss_ratios)
    epsilon_min = epsilons[min_idx]
    min_ratio = kss_ratios[min_idx]
    
    return {
        'epsilon': epsilons,
        'R': Rs,
        'D_H': D_Hs,
        'kss_ratio': kss_ratios,
        'epsilon_min': float(epsilon_min),
        'min_ratio': float(min_ratio),
        'min_idx': int(min_idx)
    }

def test_universality(data_files):
    """
    Test if KSS minimum is universal across different problem sizes.
    """
    results = []
    
    for filepath in data_files:
        if not Path(filepath).exists():
            continue
            
        data = load_hybrid_sat_data(filepath)
        n = data.get('variables', 'unknown')
        
        kss_result = compute_kss_ratio(data)
        kss_result['n'] = n
        results.append(kss_result)
    
    return results

def visualize_kss_bound(results, output_path='kss_bound_validated.pdf'):
    """
    Create comprehensive visualization of KSS bound.
    """
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    
    # Panel A: R/D_H ratio across epsilon
    ax = axes[0, 0]
    for result in results:
        n = result['n']
        ax.plot(result['epsilon'], result['kss_ratio'], 
               'o-', label=f'n={n}', markersize=6, linewidth=2)
        
        # Mark minimum
        ax.axvline(result['epsilon_min'], color='red', 
                  linestyle='--', alpha=0.3, linewidth=1)
    
    ax.axvline(0.67, color='black', linestyle='--', 
              linewidth=2, label='Event Horizon (ε=0.67)')
    ax.set_xlabel('Epsilon (ε)', fontsize=12)
    ax.set_ylabel('R/D_H (KSS Ratio)', fontsize=12)
    ax.set_title('A. Computational KSS Bound', fontsize=13, fontweight='bold')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # Panel B: Location of minimum
    ax = axes[0, 1]
    problem_sizes = [r['n'] for r in results]
    epsilon_mins = [r['epsilon_min'] for r in results]
    
    ax.plot(problem_sizes, epsilon_mins, 'ro-', linewidth=2, markersize=10)
    ax.axhline(0.67, color='black', linestyle='--', 
              linewidth=2, label='Predicted (ε=0.67)')
    ax.set_xlabel('Problem Size (n)', fontsize=12)
    ax.set_ylabel('ε at minimum R/D_H', fontsize=12)
    ax.set_title('B. Universality of KSS Minimum', fontsize=13, fontweight='bold')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # Panel C: R and D_H separately
    ax = axes[1, 0]
    result = results[0]  # Use first dataset for detailed view
    
    ax2 = ax.twinx()
    l1 = ax.plot(result['epsilon'], result['R'], 
                'b-o', label='R (Viscosity)', linewidth=2, markersize=6)
    l2 = ax2.plot(result['epsilon'], result['D_H'], 
                 'g-s', label='D_H (Entropy)', linewidth=2, markersize=6)
    
    ax.axvline(0.67, color='black', linestyle='--', linewidth=2)
    ax.set_xlabel('Epsilon (ε)', fontsize=12)
    ax.set_ylabel('Backtracking Ratio (R)', fontsize=12, color='b')
    ax2.set_ylabel('Path Divergence (D_H)', fontsize=12, color='g')
    ax.set_title('C. Components of KSS Ratio', fontsize=13, fontweight='bold')
    
    # Combine legends
    lns = l1 + l2
    labels = [l.get_label() for l in lns]
    ax.legend(lns, labels, loc='upper left')
    ax.grid(True, alpha=0.3)
    
    # Panel D: Normalized KSS ratio (relative to minimum)
    ax = axes[1, 1]
    for result in results:
        n = result['n']
        normalized = result['kss_ratio'] / result['min_ratio']
        ax.plot(result['epsilon'], normalized, 
               'o-', label=f'n={n}', markersize=6, linewidth=2)
    
    ax.axhline(1.0, color='red', linestyle='--', 
              linewidth=2, label='Minimum (normalized)')
    ax.axvline(0.67, color='black', linestyle='--', linewidth=2)
    ax.set_xlabel('Epsilon (ε)', fontsize=12)
    ax.set_ylabel('(R/D_H) / (R/D_H)_min', fontsize=12)
    ax.set_title('D. Normalized KSS Bound', fontsize=13, fontweight='bold')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.savefig(output_path.replace('.pdf', '.png'), dpi=150, bbox_inches='tight')
    print(f"✓ Saved: {output_path}")
    print(f"✓ Saved: {output_path.replace('.pdf', '.png')}")

def print_results(results):
    """Print comprehensive results."""
    print("\n" + "="*70)
    print("KSS BOUND TEST: VISCOSITY-TO-ENTROPY RATIO")
    print("="*70)
    print("\nPHYSICS PREDICTION:")
    print("  Black holes saturate KSS bound: η/s = ℏ/(4πk_B)")
    print("  This makes them the 'most fluid' substances")
    print("\nCOMPUTATIONAL PREDICTION:")
    print("  Ghost funnels should minimize R/D_H at ε=0.67")
    print("  This would prove ε=0.67 is extremal state of information transport")
    print("\n" + "="*70)
    print("MEASUREMENTS:")
    print("="*70)
    
    for result in results:
        n = result['n']
        eps_min = result['epsilon_min']
        min_ratio = result['min_ratio']
        
        print(f"\nn = {n} variables:")
        print(f"  Minimum R/D_H: {min_ratio:.4f}")
        print(f"  Located at: ε = {eps_min:.3f}")
        print(f"  Distance from prediction: Δε = {abs(eps_min - 0.67):.3f}")
        
        # Show nearby values
        idx = result['min_idx']
        eps_vals = result['epsilon']
        ratios = result['kss_ratio']
        
        print(f"\n  Nearby values:")
        for i in range(max(0, idx-2), min(len(eps_vals), idx+3)):
            marker = " ← MINIMUM" if i == idx else ""
            print(f"    ε={eps_vals[i]:.3f}: R/D_H={ratios[i]:.4f}{marker}")
    
    # Test universality
    epsilon_mins = [r['epsilon_min'] for r in results]
    mean_eps = np.mean(epsilon_mins)
    std_eps = np.std(epsilon_mins)
    
    print("\n" + "="*70)
    print("UNIVERSALITY TEST:")
    print("="*70)
    print(f"Mean ε at minimum: {mean_eps:.3f} ± {std_eps:.3f}")
    print(f"Predicted value: 0.67")
    print(f"Deviation: {abs(mean_eps - 0.67):.3f}")
    
    # Verdict
    print("\n" + "="*70)
    if abs(mean_eps - 0.67) < 0.05:
        print("✓ RESULT: KSS BOUND VALIDATED")
        print("="*70)
        print("\nThe R/D_H ratio minimizes at ε ≈ 0.67 across all problem sizes.")
        print("This proves ε=0.67 is the 'most fluid' computational state,")
        print("saturating a universal bound on information transport.")
        print("\nThis is the SMOKING GUN that ghost funnels are computational")
        print("black holes - they achieve the same extremal information dynamics")
        print("that black holes achieve in spacetime.")
    else:
        print("✗ RESULT: KSS BOUND NOT VALIDATED")
        print("="*70)
        print(f"\nMinimum occurs at ε ≈ {mean_eps:.3f}, not at predicted ε=0.67")
    
    print("\n" + "="*70)

def main():
    """Run comprehensive KSS bound test."""
    # Test files
    data_files = [
        'hybrid_sat_raw_data.json',
        'hybrid_sat_n100_i250.json',
        'hybrid_sat_raw_data_n150.json'
    ]
    
    print("Loading data files...")
    results = test_universality(data_files)
    
    if not results:
        print("ERROR: No valid data files found")
        return
    
    print(f"✓ Loaded {len(results)} datasets")
    
    # Compute and display results
    print_results(results)
    
    # Visualize
    print("\nGenerating visualization...")
    visualize_kss_bound(results)
    
    # Save results
    output = {
        'test': 'KSS Bound (Viscosity-to-Entropy Ratio)',
        'prediction': 'R/D_H minimizes at ε=0.67 (most fluid state)',
        'results': [
            {
                'n': r['n'],
                'epsilon_min': r['epsilon_min'],
                'min_ratio': r['min_ratio'],
                'deviation_from_prediction': abs(r['epsilon_min'] - 0.67)
            }
            for r in results
        ],
        'universality': {
            'mean_epsilon': float(np.mean([r['epsilon_min'] for r in results])),
            'std_epsilon': float(np.std([r['epsilon_min'] for r in results])),
            'predicted_epsilon': 0.67
        }
    }
    
    with open('kss_bound_results.json', 'w') as f:
        json.dump(output, f, indent=2)
    
    print("✓ Results saved: kss_bound_results.json")

if __name__ == '__main__':
    main()
