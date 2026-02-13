#!/usr/bin/env python3
"""Quick analysis of WalkSAT n=200 results."""
import json
import numpy as np

with open('/Users/rchshtr/Work/entelec-paper/papers/sat/figures/walksat_n200_results.json') as f:
    d = json.load(f)['n200_walksat']

cdcl = np.array(d['cdcl_depths'])
ws = np.array(d['walksat_depths'])
diffs = np.array(d['diffs'])

print(f'n_pairs: {len(cdcl)}')
print(f'CDCL:    {cdcl.mean():.4f} +/- {cdcl.std():.4f}')
print(f'WalkSAT: {ws.mean():.4f} +/- {ws.std():.4f}')
print(f'Diff:    {diffs.mean():.4f} +/- {diffs.std():.4f}')

# Manual paired t-test
se = diffs.std(ddof=1) / np.sqrt(len(diffs))
t_stat = diffs.mean() / se
# Two-tailed p-value approximation
n = len(diffs)
# Use normal approximation for n=30
from math import erfc, sqrt
p_approx = erfc(abs(t_stat) / sqrt(2))
print(f'Paired t-test: t={t_stat:.3f}, p~{p_approx:.3f} (normal approx)')

# Effect size
cohens_d = diffs.mean() / diffs.std(ddof=1)
print(f'Cohens d: {cohens_d:.3f}')

print(f'\nMax |diff|: {np.max(np.abs(diffs)):.4f}')

# Without outlier
mask = np.abs(diffs) < 0.1
print(f'Without largest outlier (|diff|<0.1):')
print(f'  n={mask.sum()}, mean diff={diffs[mask].mean():.4f} +/- {diffs[mask].std():.4f}')
se2 = diffs[mask].std(ddof=1) / np.sqrt(mask.sum())
t2 = diffs[mask].mean() / se2
p2 = erfc(abs(t2) / sqrt(2))
print(f'  t={t2:.3f}, p~{p2:.3f}')

# Compare with n=100 data
print(f'\n--- n=100 data (from prior experiment) ---')
with open('/Users/rchshtr/Work/entelec-paper/papers/sat/figures/reviewer_q_results.json') as f:
    r = json.load(f)
ws100 = r.get('walksat_comparison', {})
print(f"n=100: CDCL={ws100.get('mean_cdcl',0):.4f}, WalkSAT={ws100.get('mean_walksat',0):.4f}, diff={ws100.get('mean_diff',0):.4f}, n_pairs={ws100.get('n_pairs',0)}")
