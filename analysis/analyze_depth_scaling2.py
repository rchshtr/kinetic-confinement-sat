import json
import os
from collections import defaultdict

basedir = os.path.dirname(os.path.abspath(__file__))

dirs_files = [
    ('epsilon_discovery_comprehensive', 'epsilon_discovery_n50_i150.json'),
    ('epsilon_discovery_comprehensive', 'epsilon_discovery_n75_i150.json'),
    ('epsilon_discovery_comprehensive', 'epsilon_discovery_n100_i150.json'),
    ('epsilon_discovery_comprehensive', 'epsilon_discovery_n150_i150.json'),
    ('epsilon_discovery_comprehensive', 'epsilon_discovery_n200_i150.json'),
    ('epsilon_discovery_coherent', 'epsilon_discovery_n300_i200.json'),
]

all_summary = []

for dirname, fname in dirs_files:
    fpath = os.path.join(basedir, dirname, fname)
    with open(fpath) as f:
        d = json.load(f)
    
    results = d.get('raw_results', d.get('results', []))
    n = results[0]['n_vars']
    
    # Group by rounded epsilon
    by_eps = defaultdict(list)
    by_eps_solver = defaultdict(list)
    total_by_eps = defaultdict(int)
    
    for r in results:
        eps = round(r['epsilon'], 2)
        total_by_eps[eps] += 1
        depth = r.get('max_depth')
        if depth is not None:
            by_eps[eps].append(depth)
            by_eps_solver[(eps, r['solver_name'])].append(depth)
    
    print(f'\n{"="*70}')
    print(f'n = {n}')
    print(f'{"="*70}')
    
    # Print depth/n ratio for key epsilon values
    target_eps = [0.85, 0.90, 0.95, 0.96, 0.97, 0.98, 0.99, 1.00]
    for eps in target_eps:
        if eps in by_eps and by_eps[eps]:
            depths = by_eps[eps]
            avg = sum(depths) / len(depths)
            ratio = avg / n
            total = total_by_eps[eps]
            nones = total - len(depths)
            print(f'  eps={eps:.2f}: avg_depth={avg:8.1f}, depth/n={ratio:.4f}, '
                  f'valid={len(depths)}/{total} (timeouts={nones})')
    
    # Per-solver at eps=1.0
    print(f'  --- Per-solver at eps=1.0 ---')
    for solver in sorted(set(r['solver_name'] for r in results)):
        key = (1.0, solver)
        if key in by_eps_solver and by_eps_solver[key]:
            depths = by_eps_solver[key]
            avg = sum(depths) / len(depths)
            total_solver = sum(1 for r in results if round(r['epsilon'],2)==1.0 and r['solver_name']==solver)
            nones = total_solver - len(depths)
            print(f'    {solver:12s}: avg_depth={avg:8.1f}, depth/n={avg/n:.4f}, '
                  f'valid={len(depths)}/{total_solver}')
    
    # Store for summary
    if 1.0 in by_eps and by_eps[1.0]:
        depths = by_eps[1.0]
        all_summary.append({
            'n': n,
            'avg_depth': sum(depths)/len(depths),
            'ratio': sum(depths)/len(depths)/n,
            'valid': len(depths),
            'total': total_by_eps[1.0],
        })

# Summary
print(f'\n{"="*70}')
print('SUMMARY: Depth/n ratio at eps=1.0 (critical point) across sizes')
print(f'{"="*70}')
print(f'{"n":>5}  {"avg_depth":>10}  {"depth/n":>8}  {"valid/total":>12}')
print('-' * 42)
for e in sorted(all_summary, key=lambda x: x['n']):
    print(f'{e["n"]:5d}  {e["avg_depth"]:10.1f}  {e["ratio"]:8.4f}  '
          f'{e["valid"]:4d}/{e["total"]:4d}')

print()
print('KEY QUESTION: Does depth/n stay at ~0.49 across sizes?')
ratios = [e['ratio'] for e in all_summary]
if ratios:
    print(f'  Range: {min(ratios):.4f} to {max(ratios):.4f}')
    print(f'  Mean:  {sum(ratios)/len(ratios):.4f}')
