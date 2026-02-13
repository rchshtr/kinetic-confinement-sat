#!/usr/bin/env python3
"""
Analyze propagation peak data across problem sizes to address reviewer's fragility critique.
"""

import json
import numpy as np
from scipy import stats
from collections import defaultdict

def analyze_size(n):
    filename = f'propagation_peak_complete_n{n}.json'
    
    try:
        with open(filename) as f:
            data_list = json.load(f)
    except FileNotFoundError:
        print(f"File not found: {filename}")
        return None
    
    print(f"\n{'='*70}")
    print(f"PROPAGATION PEAK ANALYSIS: n={n}")
    print(f"{'='*70}")
    
    # Group by epsilon
    epsilon_groups = defaultdict(list)
    for entry in data_list:
        eps = round(entry['epsilon'], 2)  # Round to avoid floating point issues
        prop_per_dec = entry['avg_prop_per_decision']
        epsilon_groups[eps].append(prop_per_dec)
    
    # Calculate means and perform ANOVA
    epsilons = sorted(epsilon_groups.keys())
    means = {eps: np.mean(epsilon_groups[eps]) for eps in epsilons}
    stds = {eps: np.std(epsilon_groups[eps]) for eps in epsilons}
    
    # Perform one-way ANOVA
    groups = [epsilon_groups[eps] for eps in epsilons]
    f_stat, p_val = stats.f_oneway(*groups)
    
    print(f"\nANOVA Results:")
    print(f"  F-statistic: {f_stat:.4f}")
    print(f"  p-value: {p_val:.6e}")
    print(f"  Significant at α=0.05: {'YES ✓' if p_val < 0.05 else 'NO ✗'}")
    print(f"  Highly significant (p<0.0001): {'YES ✓✓' if p_val < 0.0001 else 'NO'}")
    
    print(f"\nMean unit propagations per epsilon:")
    for eps in epsilons:
        print(f"  ε={eps:.2f}: {means[eps]:.2f} ± {stds[eps]:.2f} (n={len(epsilon_groups[eps])})")
    
    # Find peak
    peak_eps = max(means.keys(), key=lambda k: means[k])
    peak_val = means[peak_eps]
    
    print(f"\n  ** PEAK at ε={peak_eps:.2f}: {peak_val:.2f} propagations **")
    
    # Check if peak is at critical point
    if peak_eps >= 0.95:
        print(f"  Peak location: CRITICAL POINT (ε_c ≈ 1.0) ✓")
    else:
        print(f"  Peak location: Sub-critical (ε={peak_eps:.2f})")
    
    # Calculate dynamic range
    min_val = min(means.values())
    max_val = max(means.values())
    dynamic_range = (max_val - min_val) / min_val * 100
    print(f"  Dynamic range: {dynamic_range:.1f}% increase from min to max")
    
    # Effect size (eta-squared)
    grand_mean = np.mean([v for group in groups for v in group])
    ss_between = sum(len(group) * (np.mean(group) - grand_mean)**2 for group in groups)
    ss_total = sum((v - grand_mean)**2 for group in groups for v in group)
    eta_squared = ss_between / ss_total
    print(f"  Effect size (η²): {eta_squared:.4f}")
    
    return {
        'n': n,
        'p_value': p_val,
        'f_statistic': f_stat,
        'eta_squared': eta_squared,
        'peak_epsilon': peak_eps,
        'peak_value': peak_val,
        'dynamic_range': dynamic_range,
        'n_samples': sum(len(g) for g in groups)
    }

def main():
    print("\n" + "="*70)
    print("REVIEWER CRITIQUE #3: PROPAGATION PEAK FRAGILITY")
    print("="*70)
    print("\nReviewer's concern: 'If the effect doesn't survive modest scaling,")
    print("it may be a finite-size artifact.'")
    print("\nAnalyzing evidence across n=100, n=200, n=300...")
    
    results = []
    for n in [100, 200, 300]:
        result = analyze_size(n)
        if result:
            results.append(result)
    
    # Summary comparison
    print(f"\n{'='*70}")
    print("COMPARATIVE SUMMARY")
    print(f"{'='*70}")
    
    print(f"\n{'Size':<10} {'F-stat':<12} {'p-value':<15} {'η²':<10} {'Peak ε':<10}")
    print("-" * 70)
    
    for r in results:
        n = r['n']
        f = r['f_statistic']
        p = r['p_value']
        eta = r['eta_squared']
        peak_e = r['peak_epsilon']
        
        f_str = f"{f:.2f}"
        p_str = f"{p:.2e}"
        eta_str = f"{eta:.4f}"
        
        print(f"n={n:<7} {f_str:<12} {p_str:<15} {eta_str:<10} {peak_e:<10.2f}")
    
    # Verdict
    print(f"\n{'='*70}")
    print("VERDICT ON FRAGILITY CRITIQUE")
    print(f"{'='*70}")
    
    # Check n=200 and n=300
    n100_result = [r for r in results if r['n'] == 100][0] if results else None
    n200_result = [r for r in results if r['n'] == 200][0] if len(results) > 1 else None
    n300_result = [r for r in results if r['n'] == 300][0] if len(results) > 2 else None
    
    if n100_result:
        p100 = n100_result['p_value']
        print(f"\nn=100: p={p100:.2e}, η²={n100_result['eta_squared']:.4f}")
        print(f"  Effect: {'HIGHLY SIGNIFICANT ✓✓' if p100 < 0.0001 else 'Significant ✓' if p100 < 0.05 else 'Not significant ✗'}")
    
    if n200_result:
        p200 = n200_result['p_value']
        print(f"\nn=200: p={p200:.2e}, η²={n200_result['eta_squared']:.4f}")
        if p200 < 0.05:
            print(f"  Effect: {'HIGHLY SIGNIFICANT ✓✓' if p200 < 0.0001 else 'Significant ✓'}")
            print("\n✓ REBUTTAL AVAILABLE:")
            print(f"  The propagation peak effect PERSISTS at n=200.")
            print("  This is NOT a finite-size artifact limited to n=100.")
            print(f"  Effect size remains substantial (η²={n200_result['eta_squared']:.4f})")
        else:
            print(f"  Effect: Not significant ✗")
            print("\n✗ MUST CONCEDE:")
            print(f"  The propagation peak loses significance at n=200.")
            print("  Reviewer is correct: this appears to be a finite-size onset marker.")
    
    if n300_result:
        p300 = n300_result['p_value']
        print(f"\nn=300: p={p300:.2e}, η²={n300_result['eta_squared']:.4f}")
        if p300 < 0.05:
            print(f"  Effect: {'HIGHLY SIGNIFICANT ✓✓' if p300 < 0.0001 else 'Significant ✓'}")
            print(f"\n✓✓ EVEN STRONGER: Effect persists at n=300")
        else:
            print(f"  Effect: Not significant ✗")
            print(f"  Peak continues to weaken with scale")
    
    print(f"\n{'='*70}")
    print("RECOMMENDATION")
    print(f"{'='*70}")
    
    if n200_result and n200_result['p_value'] < 0.05:
        print("\n→ KEEP MECHANISTIC CLAIM")
        print("  • Add n=200 (and n=300 if significant) data to Figure 2")
        print("  • Update abstract: 'peak observed across multiple scales'")
        print("  • Rebut fragility critique in response letter")
        print("  • Add scaling panel to propagation peak figure")
    else:
        print("\n→ DOWNGRADE TO ONSET CORRELATE")
        print("  • Revise abstract: 'finite-size onset signature at n=100'")
        print("  • Focus on robust Kinetic Confinement (depth/decision)")
        print("  • Add Discussion subsection: 'Finite-Size Effects'")
        print("  • Admit limitation honestly in response letter")
        print("  • Emphasize: Kinetic Confinement (main result) remains robust")
