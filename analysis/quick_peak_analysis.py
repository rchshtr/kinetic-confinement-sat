#!/usr/bin/env python3
import json
import numpy as np
from collections import defaultdict

def analyze_size(n):
    """Analyze propagation peak for given problem size."""
    filename = f'propagation_peak_complete_n{n}.json'
    
    try:
        with open(filename) as f:
            data = json.load(f)
            data_list = data['raw_results']  # Extract the raw results list
    except FileNotFoundError:
        print(f"File not found: {filename}")
        return None
    
    print(f"\n{'='*70}")
    print(f"n={n} PROPAGATION PEAK ANALYSIS")
    print(f"{'='*70}")
    
    # Group by epsilon
    epsilon_groups = defaultdict(list)
    for entry in data_list:
        eps = round(entry['epsilon'], 2)
        prop_per_dec = entry['avg_prop_per_decision']
        epsilon_groups[eps].append(prop_per_dec)
    
    # Calculate means
    epsilons = sorted(epsilon_groups.keys())
    means = {eps: np.mean(epsilon_groups[eps]) for eps in epsilons}
    
    # Manual ANOVA
    groups = [epsilon_groups[eps] for eps in epsilons]
    grand_mean = np.mean([v for group in groups for v in group])
    
    ss_between = sum(len(group) * (np.mean(group) - grand_mean)**2 for group in groups)
    ss_within = sum(sum((v - np.mean(group))**2 for v in group) for group in groups)
    
    df_between = len(groups) - 1
    df_within = sum(len(g) for g in groups) - len(groups)
    
    f_stat = (ss_between / df_between) / (ss_within / df_within) if ss_within > 0 else float('inf')
    
    # Very rough p-value approximation (just for ordering)
    # Real p-value would need scipy, but we can tell significance by F-stat size
    is_significant = f_stat > 3.0  # Very conservative threshold
    
    # Find peak
    peak_eps = max(means.keys(), key=lambda k: means[k])
    peak_val = means[peak_eps]
    
    print(f"F-statistic: {f_stat:.2f}")
    print(f"Significant (F>{3.0:.1f}): {'YES ✓' if is_significant else 'NO ✗'}")
    print(f"PEAK: ε={peak_eps:.2f}, value={peak_val:.2f} prop/dec")
    print(f"Samples: {sum(len(g) for g in groups)}")
    
    # Show epsilon means around peak
    print(f"\nPropagation efficiency by ε:")
    for eps in sorted(means.keys()):
        marker = " <-- PEAK" if eps == peak_eps else ""
        print(f"  ε={eps:.2f}: {means[eps]:.2f}{marker}")
    
    return {'n': n, 'f_stat': f_stat, 'peak_eps': peak_eps, 'peak_val': peak_val, 'significant': is_significant}

# Main
print("PROPAGATION PEAK FRAGILITY ANALYSIS")
print("="*70)

results = []
for n in [100, 200, 300]:
    r = analyze_size(n)
    if r:
        results.append(r)

print(f"\n{'='*70}")
print("SUMMARY")
print(f"{'='*70}")

for r in results:
    sig_str = "✓" if r['significant'] else "✗"
    print(f"n={r['n']}: F={r['f_stat']:.2f} {sig_str}, Peak at ε={r['peak_eps']:.2f}")

print(f"\n{'='*70}")
print("VERDICT")
print(f"{'='*70}")

if all(r['significant'] for r in results):
    print("\n✓✓ EFFECT PERSISTS ACROSS ALL SCALES")
    print("→ KEEP mechanistic claim")
    print("→ ADD n=200, n=300 data to manuscript")
elif results[0]['significant'] and not results[1]['significant']:
    print("\n✗ EFFECT FADES AT LARGER SCALES")
    print("→ DOWNGRADE to 'finite-size onset marker'")
    print("→ FOCUS on Kinetic Confinement (robust)")
else:
    print(f"\nMixed results - needs detailed review")
