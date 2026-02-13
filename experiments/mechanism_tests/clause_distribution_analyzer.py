#!/usr/bin/env python3
"""
Clause Length Distribution Analyzer
Examines clause statistics across epsilon regimes
"""

import json
import random
import numpy as np
import matplotlib.pyplot as plt
from collections import Counter


def generate_hybrid_sat(n_vars, epsilon, clause_density=4.26, seed=None):
    """Generate (2+ε)-SAT instance and return clauses."""
    if seed is not None:
        random.seed(seed)
    
    m = int(clause_density * n_vars)
    n_3clauses = int(epsilon * m)
    n_2clauses = m - n_3clauses
    
    clauses = []
    
    # Generate 3-clauses
    for _ in range(n_3clauses):
        vars_sample = random.sample(range(1, n_vars + 1), 3)
        clause = [v if random.random() < 0.5 else -v for v in vars_sample]
        clauses.append(clause)
    
    # Generate 2-clauses
    for _ in range(n_2clauses):
        vars_sample = random.sample(range(1, n_vars + 1), 2)
        clause = [v if random.random() < 0.5 else -v for v in vars_sample]
        clauses.append(clause)
    
    return clauses


def analyze_clause_statistics(clauses):
    """
    Analyze clause length distribution and variable frequency.
    """
    # Clause lengths
    lengths = [len(c) for c in clauses]
    length_counts = Counter(lengths)
    
    # Variable frequency (how often each variable appears)
    var_frequency = Counter()
    for clause in clauses:
        for lit in clause:
            var_frequency[abs(lit)] += 1
    
    # Literal polarity balance
    positive_count = sum(1 for clause in clauses for lit in clause if lit > 0)
    negative_count = sum(1 for clause in clauses for lit in clause if lit < 0)
    total_literals = positive_count + negative_count
    
    # Clause overlap (how many clauses share variables)
    overlap_matrix = np.zeros((len(clauses), len(clauses)))
    for i, c1 in enumerate(clauses):
        vars1 = set(abs(lit) for lit in c1)
        for j, c2 in enumerate(clauses):
            if i != j:
                vars2 = set(abs(lit) for lit in c2)
                overlap = len(vars1 & vars2)
                overlap_matrix[i, j] = overlap
    
    mean_overlap = np.mean(overlap_matrix[overlap_matrix > 0]) if overlap_matrix.any() else 0
    
    return {
        'length_distribution': dict(length_counts),
        'mean_length': np.mean(lengths),
        'var_frequency_mean': np.mean(list(var_frequency.values())),
        'var_frequency_std': np.std(list(var_frequency.values())),
        'polarity_balance': positive_count / total_literals if total_literals > 0 else 0.5,
        'mean_clause_overlap': mean_overlap,
        'total_clauses': len(clauses)
    }


def compare_regimes(n_vars=100, instances=50, epsilons=None):
    """
    Compare clause statistics across epsilon values.
    """
    if epsilons is None:
        epsilons = [0.0, 0.2, 0.4, 0.6, 0.67, 0.7, 0.8, 0.9, 1.0]
    
    results = {}
    
    print("\n" + "="*70)
    print("CLAUSE DISTRIBUTION ANALYSIS")
    print("="*70)
    
    for epsilon in epsilons:
        print(f"\nAnalyzing ε={epsilon}...")
        
        stats_list = []
        for seed in range(instances):
            clauses = generate_hybrid_sat(n_vars, epsilon, seed=42 + seed)
            stats = analyze_clause_statistics(clauses)
            stats_list.append(stats)
        
        # Aggregate statistics
        results[epsilon] = {
            'mean_length': np.mean([s['mean_length'] for s in stats_list]),
            'var_frequency_mean': np.mean([s['var_frequency_mean'] for s in stats_list]),
            'var_frequency_std': np.mean([s['var_frequency_std'] for s in stats_list]),
            'polarity_balance': np.mean([s['polarity_balance'] for s in stats_list]),
            'mean_clause_overlap': np.mean([s['mean_clause_overlap'] for s in stats_list]),
            'length_2_fraction': 1 - epsilon,
            'length_3_fraction': epsilon
        }
    
    return results


def print_analysis_report(results):
    """Print detailed analysis report."""
    print("\n" + "="*70)
    print("CLAUSE STATISTICS ACROSS REGIMES")
    print("="*70)
    
    print(f"\n{'ε':<6} {'Len':<6} {'VarFreq':<10} {'Overlap':<10} {'2-cls':<8} {'3-cls':<8}")
    print("-"*70)
    
    for epsilon in sorted(results.keys()):
        stats = results[epsilon]
        print(f"{epsilon:<6.2f} "
              f"{stats['mean_length']:<6.2f} "
              f"{stats['var_frequency_mean']:<10.2f} "
              f"{stats['mean_clause_overlap']:<10.2f} "
              f"{stats['length_2_fraction']:<8.1%} "
              f"{stats['length_3_fraction']:<8.1%}")
    
    print("\n" + "="*70)
    print("KEY OBSERVATIONS")
    print("="*70)
    
    # Find cliff regime
    cliff_epsilon = 0.67
    if cliff_epsilon in results:
        cliff_stats = results[cliff_epsilon]
        baseline_stats = results[0.0]
        
        print(f"\nAt cliff (ε={cliff_epsilon}):")
        print(f"  Mean clause length: {cliff_stats['mean_length']:.2f}")
        print(f"  Variable frequency: {cliff_stats['var_frequency_mean']:.2f} ± {cliff_stats['var_frequency_std']:.2f}")
        print(f"  Clause overlap: {cliff_stats['mean_clause_overlap']:.2f} shared variables")
        print(f"  Mix: {cliff_stats['length_2_fraction']:.0%} 2-clauses, {cliff_stats['length_3_fraction']:.0%} 3-clauses")
        
        print(f"\nComparison to baseline (ε=0.0):")
        print(f"  Length increase: {(cliff_stats['mean_length'] / baseline_stats['mean_length'] - 1)*100:.1f}%")
        print(f"  Var freq increase: {(cliff_stats['var_frequency_mean'] / baseline_stats['var_frequency_mean'] - 1)*100:.1f}%")
        print(f"  Overlap increase: {(cliff_stats['mean_clause_overlap'] / baseline_stats['mean_clause_overlap'] - 1)*100:.1f}%")
    
    print("="*70 + "\n")


def create_distribution_plots(results, output_file='clause_distribution.pdf'):
    """Create visualization of clause statistics."""
    fig, axes = plt.subplots(2, 2, figsize=(12, 10))
    
    epsilons = sorted(results.keys())
    
    # Plot 1: Mean clause length
    ax = axes[0, 0]
    lengths = [results[e]['mean_length'] for e in epsilons]
    ax.plot(epsilons, lengths, 'o-', linewidth=2, markersize=8, color='blue')
    ax.axvspan(0.6, 0.8, alpha=0.2, color='red', label='Ghost funnel region')
    ax.set_xlabel('ε (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Mean Clause Length', fontsize=12)
    ax.set_title('A) Clause Length vs ε', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.legend()
    
    # Plot 2: Variable frequency
    ax = axes[0, 1]
    var_freqs = [results[e]['var_frequency_mean'] for e in epsilons]
    ax.plot(epsilons, var_freqs, 'o-', linewidth=2, markersize=8, color='green')
    ax.axvspan(0.6, 0.8, alpha=0.2, color='red')
    ax.set_xlabel('ε (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Mean Variable Frequency', fontsize=12)
    ax.set_title('B) Variable Frequency vs ε', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    
    # Plot 3: Clause overlap
    ax = axes[1, 0]
    overlaps = [results[e]['mean_clause_overlap'] for e in epsilons]
    ax.plot(epsilons, overlaps, 'o-', linewidth=2, markersize=8, color='purple')
    ax.axvspan(0.6, 0.8, alpha=0.2, color='red')
    ax.set_xlabel('ε (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Mean Clause Overlap (shared vars)', fontsize=12)
    ax.set_title('C) Clause Overlap vs ε', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    
    # Plot 4: Clause mix
    ax = axes[1, 1]
    fractions_2 = [results[e]['length_2_fraction'] * 100 for e in epsilons]
    fractions_3 = [results[e]['length_3_fraction'] * 100 for e in epsilons]
    ax.plot(epsilons, fractions_2, 'o-', linewidth=2, markersize=8, color='blue', label='2-clauses')
    ax.plot(epsilons, fractions_3, 's-', linewidth=2, markersize=8, color='red', label='3-clauses')
    ax.axvspan(0.6, 0.8, alpha=0.2, color='red')
    ax.set_xlabel('ε (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Percentage of Clauses', fontsize=12)
    ax.set_title('D) Clause Type Distribution', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.legend()
    
    plt.tight_layout()
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"\n✓ Distribution plots saved to: {output_file}")


def main():
    # Analyze clause distributions
    results = compare_regimes(n_vars=100, instances=50)
    
    # Print report
    print_analysis_report(results)
    
    # Create plots
    try:
        create_distribution_plots(results)
    except Exception as e:
        print(f"Note: Could not create plots: {e}")


if __name__ == '__main__':
    main()
