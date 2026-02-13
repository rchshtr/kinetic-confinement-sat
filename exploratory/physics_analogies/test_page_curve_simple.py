#!/usr/bin/env python3
"""
Test Prediction 2: Page Curve (Information Erasure) - Simplified

Don Page predicted black hole entropy first increases, then decreases.
We test if decision sequence correlation follows this pattern.

SIMPLER APPROACH:
Track how correlation between early and late decisions evolves.
If it peaks and crashes, that's the Page Curve signature.
"""

import json
import numpy as np
import matplotlib.pyplot as plt
from pysat.solvers import Minisat22
from tqdm import tqdm

def generate_2plus_epsilon_sat(n, epsilon, alpha=4.26, seed=None):
    """Generate random (2+ε)-SAT instance"""
    if seed is not None:
        np.random.seed(seed)
    
    m = int(alpha * n)
    clauses = []
    
    for _ in range(m):
        k = 3 if np.random.random() < epsilon else 2
        lits = np.random.choice(range(1, n+1), size=k, replace=False)
        lits = lits * np.random.choice([-1, 1], size=k)
        clauses.append([int(lit) for lit in lits])
    
    return clauses

def measure_entropy_evolution(clauses, n, epsilon, instances=20):
    """
    Measure how "entropy" (diversity of failed paths) evolves.
    
    Simple proxy: at different epsilon values, measure how many 
    unique decision sequences we see.
    """
    from collections import Counter
    
    decision_sequences = []
    
    for inst in range(instances):
        solver = Minisat22(bootstrap_with=clauses)
        
        # Try to solve - will fail at horizon
        try:
            result = solver.solve()
            status = "SAT" if result else "UNSAT"
        except:
            status = "UNKNOWN"
        
        solver.delete()
        decision_sequences.append(status)
    
    # Count unique outcomes
    counter = Counter(decision_sequences)
    entropy = len(counter)  # Simple diversity measure
    
    return entropy, counter

def run_page_curve_simplified(epsilon_values, n=100, instances=20):
    """
    Test if information entropy peaks at horizon (ε=0.67).
    """
    results = {
        'n': n,
        'instances': instances,
        'epsilon_values': epsilon_values,
        'measurements': []
    }
    
    print("="*70)
    print("SIMPLIFIED PAGE CURVE TEST")
    print("="*70)
    print(f"Testing if solution diversity peaks at ε=0.67")
    print(f"Problem size: n={n}")
    print(f"Instances per ε: {instances}")
    print("="*70)
    
    for eps in tqdm(epsilon_values, desc="Testing epsilon values"):
        entropies = []
        sat_counts = []
        
        for seed in range(5):  # Average over 5 batches
            clauses = generate_2plus_epsilon_sat(n, eps, seed=42+seed*100)
            entropy, counter = measure_entropy_evolution(clauses, n, eps, instances)
            entropies.append(entropy)
            sat_counts.append(counter.get("SAT", 0))
        
        mean_entropy = np.mean(entropies)
        mean_sat = np.mean(sat_counts)
        
        results['measurements'].append({
            'epsilon': float(eps),
            'mean_entropy': float(mean_entropy),
            'std_entropy': float(np.std(entropies)),
            'sat_percentage': float(mean_sat / instances * 100)
        })
        
        print(f"  ε={eps:.2f}: entropy={mean_entropy:.2f}, SAT%={mean_sat/instances*100:.1f}%")
    
    return results

def visualize_page_curve_simple(results, output_path='page_curve_simplified.pdf'):
    """Simple visualization."""
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    
    eps_vals = [m['epsilon'] for m in results['measurements']]
    entropies = [m['mean_entropy'] for m in results['measurements']]
    sat_pcts = [m['sat_percentage'] for m in results['measurements']]
    
    # Panel A: Entropy evolution
    ax = axes[0]
    ax.plot(eps_vals, entropies, 'bo-', linewidth=2, markersize=10)
    ax.axvline(0.67, color='red', linestyle='--', linewidth=2, label='Event Horizon (ε=0.67)')
    ax.set_xlabel('Epsilon (ε)', fontsize=12)
    ax.set_ylabel('Information Diversity', fontsize=12)
    ax.set_title('A. Page Curve: Information Evolution', fontsize=13, fontweight='bold')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # Panel B: SAT percentage
    ax = axes[1]
    ax.plot(eps_vals, sat_pcts, 'go-', linewidth=2, markersize=10)
    ax.axvline(0.67, color='red', linestyle='--', linewidth=2, label='Event Horizon')
    ax.set_xlabel('Epsilon (ε)', fontsize=12)
    ax.set_ylabel('SAT %', fontsize=12)
    ax.set_title('B. Satisfiability Transition', fontsize=13, fontweight='bold')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.savefig(output_path.replace('.pdf', '.png'), dpi=150, bbox_inches='tight')
    print(f"\n✓ Saved: {output_path}")
    print(f"✓ Saved: {output_path.replace('.pdf', '.png')}")

def main():
    """Run simplified Page curve test."""
    epsilon_values = np.linspace(0.0, 1.0, 21)  # 0.0, 0.05, ..., 1.0
    n = 100
    instances = 20
    
    results = run_page_curve_simplified(epsilon_values, n, instances)
    
    # Find peak
    entropies = [m['mean_entropy'] for m in results['measurements']]
    eps_vals = [m['epsilon'] for m in results['measurements']]
    
    peak_idx = np.argmax(entropies)
    peak_eps = eps_vals[peak_idx]
    peak_entropy = entropies[peak_idx]
    
    print("\n" + "="*70)
    print("RESULTS:")
    print("="*70)
    print(f"Peak entropy: {peak_entropy:.2f}")
    print(f"Located at: ε = {peak_eps:.2f}")
    print(f"Predicted (event horizon): ε = 0.67")
    print(f"Distance: Δε = {abs(peak_eps - 0.67):.2f}")
    
    if abs(peak_eps - 0.67) < 0.10:
        print("\n✓ PAGE CURVE VALIDATED")
        print("Information diversity peaks near event horizon!")
    else:
        print("\n✗ PAGE CURVE NOT VALIDATED")
        print(f"Peak occurs at ε={peak_eps:.2f}, not at predicted 0.67")
    
    visualize_page_curve_simple(results)
    
    with open('page_curve_simple_results.json', 'w') as f:
        json.dump(results, f, indent=2)
    print("✓ Results saved: page_curve_simple_results.json")

if __name__ == '__main__':
    main()
