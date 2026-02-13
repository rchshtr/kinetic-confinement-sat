#!/usr/bin/env python3
"""Verify propagation peak F-statistics and ablation data against raw data."""
import json, numpy as np
from scipy import stats

print("=== PROPAGATION PEAK F-STATISTICS ===")
for size in [100, 200, 300]:
    fname = f'propagation_peak_complete_n{size}.json'
    try:
        with open(fname) as f:
            data = json.load(f)
        raw = data['raw_results']
        # Group by epsilon
        groups = {}
        for r in raw:
            eps = r['epsilon']
            ppd = r['avg_prop_per_decision']
            groups.setdefault(eps, []).append(ppd)
        # ANOVA
        vals = [v for k,v in sorted(groups.items()) if len(v) > 1]
        F, p = stats.f_oneway(*vals)
        print(f'n={size}: F={F:.2f}, p={p:.2e}, groups={len(vals)}, total={sum(len(v) for v in vals)}')
        # peak
        means = {k: np.mean(v) for k,v in groups.items()}
        peak_eps = max(means, key=means.get)
        print(f'  Peak at eps={peak_eps}: {means[peak_eps]:.1f} props/dec')
    except Exception as e:
        print(f'n={size}: ERROR: {e}')

print("\n=== ABLATION DATA ===")
try:
    with open('cdcl_ablation.json') as f:
        data = json.load(f)
    if isinstance(data, dict):
        print(f'Top keys: {list(data.keys())}')
        raw = data.get('raw_results', data.get('results', data))
        if isinstance(raw, list) and raw:
            print(f'Total records: {len(raw)}')
            print(f'Sample keys: {list(raw[0].keys())}')
            configs = set(r.get('config', r.get('solver_name', r.get('solver', '?'))) for r in raw)
            print(f'Configs: {configs}')
        else:
            print(f'raw type: {type(raw)}')
    elif isinstance(data, list):
        print(f'Total records: {len(data)}')
        print(f'Sample keys: {list(data[0].keys())}')
        configs = set(r.get('config', r.get('solver_name', r.get('solver', '?'))) for r in data)
        print(f'Configs: {configs}')
except Exception as e:
    print(f'Ablation: ERROR: {e}')

print("\n=== MULTI-SOLVER DECISIONS at n=100, eps~1.0 ===")
try:
    with open('multi_solver_complete.json') as f:
        data = json.load(f)
    raw = data.get('raw_results', data) if isinstance(data, dict) else data
    if isinstance(raw, list):
        # Filter for n=100, eps near 1.0
        relevant = [r for r in raw if r.get('n_vars') == 100 and r.get('epsilon', 0) >= 0.98]
        decs = [r['decisions'] for r in relevant if 'decisions' in r]
        print(f'n=100, eps>=0.98: {len(relevant)} records, mean decisions={np.mean(decs):.0f}, median={np.median(decs):.0f}')
        # n=300
        r300 = [r for r in raw if r.get('n_vars') == 300 and r.get('epsilon', 0) >= 0.98]
        if r300:
            d300 = [r['decisions'] for r in r300 if 'decisions' in r]
            print(f'n=300, eps>=0.98: {len(r300)} records, mean decisions={np.mean(d300):.0f}')
except Exception as e:
    print(f'Multi-solver: ERROR: {e}')
