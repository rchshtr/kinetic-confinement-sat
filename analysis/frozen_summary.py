#!/usr/bin/env python3
"""Print summary of frozen fraction results."""
import json
import numpy as np

with open('frozen_fraction_results.json') as f:
    results = json.load(f)

print("=" * 70)
print("FROZEN FRACTION vs FIXPOINT DEPTH - SUMMARY")
print("=" * 70)
print(f"\n{'Config':<25} {'fixpoint_d':>12} {'1-frozen':>12} {'diff':>10} {'N_inst':>8}")
print("-" * 70)

for key in sorted(results.keys()):
    data = results[key]
    if not data:
        print(f"{key:<25} no SAT instances")
        continue
    fp = [r['fixpoint_depth'] for r in data]
    frozen_vals = [r['frozen_fraction'] for r in data if r['frozen_fraction'] is not None]
    n_sols = [r['n_solutions'] for r in data]
    
    fp_mean = np.mean(fp)
    fp_std = np.std(fp)
    
    if frozen_vals:
        fr_mean = np.mean(frozen_vals)
        unfrozen = 1 - fr_mean
        diff = fp_mean - unfrozen
        print(f"{key:<25} {fp_mean:.3f}+/-{fp_std:.3f}  {unfrozen:.3f}        {diff:+.3f}    {len(data):>4}")
    else:
        print(f"{key:<25} {fp_mean:.3f}+/-{fp_std:.3f}  N/A            N/A      {len(data):>4}")

print("\n" + "=" * 70)
print("INTERPRETATION")
print("=" * 70)
print("""
If fixpoint_depth ≈ 1 - frozen_fraction (unfrozen fraction), 
they measure the same thing.

Positive diff means: fixpoint_depth > unfrozen_fraction
  → more variables "need decisions" than are unfrozen
  → fixpoint depth captures something BEYOND just frozen variables

Negative diff means: fixpoint_depth < unfrozen_fraction  
  → fewer variables "need decisions" than are unfrozen
  → BCP determines some unfrozen variables too
""")

# Correlation analysis
print("PER-INSTANCE CORRELATION:")
for key in sorted(results.keys()):
    data = results[key]
    pairs = [(r['fixpoint_depth'], r['frozen_fraction']) 
             for r in data if r['frozen_fraction'] is not None]
    if len(pairs) >= 5:
        fp_arr = np.array([p[0] for p in pairs])
        fr_arr = np.array([1 - p[1] for p in pairs])  # unfrozen
        corr = np.corrcoef(fp_arr, fr_arr)[0, 1]
        print(f"  {key}: r={corr:.3f} (fixpoint_depth vs unfrozen_fraction), N={len(pairs)}")
