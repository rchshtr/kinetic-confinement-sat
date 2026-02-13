#!/usr/bin/env python3
"""Read all final experiment results for paper update."""
import json, numpy as np

# Decomposition results
d = json.load(open('/Users/rchshtr/Work/entelec-paper/papers/sat/figures/decomposition_extended_results.json'))
print("=== DECOMPOSITION ===")
for k in sorted(d.keys()):
    r = d[k]
    c = r.get('mean_correct', 0)
    sc = r.get('std_correct', 0)
    sr = r.get('mean_sat_random', 0)
    ssr = r.get('std_sat_random', 0)
    nav = c - sr
    print(f"{k}: sat={r['solved_sat']}, correct={c:.4f}+/-{sc:.4f}, rand={sr:.4f}+/-{ssr:.4f}, nav={nav:.4f}")

# Additional instances
d2 = json.load(open('/Users/rchshtr/Work/entelec-paper/papers/sat/figures/additional_large_n_results.json'))
print("\n=== ADDITIONAL INSTANCES ===")
for k in sorted(d2.keys()):
    r = d2[k]
    print(f"{k}: solved={r['solved']}, d/n={r['mean_dn']:.4f}+/-{r['std_dn']:.4f}")

# Combined n=400 and n=500
d1 = json.load(open('/Users/rchshtr/Work/entelec-paper/papers/sat/figures/reviewer_q_results.json'))
print("\n=== COMBINED ===")
for n in [400, 500]:
    orig = d1[f'n{n}']['depths']
    extra = d2[f'n{n}_extra']['depths']
    combined = orig + extra
    print(f"n={n}: {len(combined)} total ({len(orig)}+{len(extra)}), mean={np.mean(combined):.4f}+/-{np.std(combined):.4f}")
