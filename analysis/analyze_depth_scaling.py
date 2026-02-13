import json
import os

basedir = os.path.dirname(os.path.abspath(__file__))

# Collect depth/n ratios across all sizes from epsilon_discovery data
all_data = []

dirs_files = [
    ('epsilon_discovery_comprehensive', 'epsilon_discovery_n50_i150.json'),
    ('epsilon_discovery_comprehensive', 'epsilon_discovery_n75_i150.json'),
    ('epsilon_discovery_comprehensive', 'epsilon_discovery_n100_i150.json'),
    ('epsilon_discovery_comprehensive', 'epsilon_discovery_n150_i150.json'),
    ('epsilon_discovery_comprehensive', 'epsilon_discovery_n200_i150.json'),
    ('epsilon_discovery_coherent', 'epsilon_discovery_n300_i200.json'),
]

for dirname, fname in dirs_files:
    fpath = os.path.join(basedir, dirname, fname)
    with open(fpath) as f:
        d = json.load(f)
    
    results = d.get('raw_results', d.get('results', []))
    depth_key = 'max_depth' if 'max_depth' in results[0] else 'max_decision_level'
    
    n = results[0]['n_vars']
    
    # Group by epsilon and solver
    from collections import defaultdict
    by_eps_solver = defaultdict(list)
    by_eps = defaultdict(list)
    
    for r in results:
        eps = round(r['epsilon'], 2)
        depth = r.get(depth_key)
        if depth is not None:
            by_eps[eps].append(depth)
            by_eps_solver[(eps, r['solver_name'])].append(depth)
    
    print(f'\n{"="*60}')
    print(f'n = {n} (from {fname})')
    print(f'{"="*60}')
    
    # Print depth/n ratio for key epsilon values
    for eps in sorted(by_eps.keys()):
        if eps in [0.85, 0.90, 0.92, 0.95, 0.96, 0.97, 0.98, 0.99, 1.00]:
            depths = by_eps[eps]
            avg = sum(depths) / len(depths)
            ratio = avg / n
            none_count = sum(1 for r in results if round(r['epsilon'],2) == eps and r.get(depth_key) is None)
            print(f'  eps={eps:.2f}: avg_depth={avg:7.1f}, depth/n={ratio:.3f}, '
                  f'count={len(depths)}, timeouts={none_count}')
    
    # Print per-solver depth at eps=1.0
    print(f'  --- Per-solver at eps=1.0 ---')
    for solver in sorted(set(r['solver_name'] for r in results)):
        key = (1.0, solver)
        if key in by_eps_solver:
            depths = by_eps_solver[key]
            avg = sum(depths) / len(depths)
            print(f'    {solver}: avg_depth={avg:.1f}, depth/n={avg/n:.3f}, count={len(depths)}')
    
    # Store for summary
    eps10 = by_eps.get(1.0, [])
    if eps10:
        all_data.append({
            'n': n,
            'avg_depth': sum(eps10)/len(eps10),
            'ratio': sum(eps10)/len(eps10)/n,
            'count': len(eps10),
        })

# Summary table
print(f'\n{"="*60}')
print('SUMMARY: Depth/n ratio at eps=1.0 across sizes')
print(f'{"="*60}')
print(f'{"n":>5}  {"avg_depth":>10}  {"depth/n":>8}  {"count":>6}')
print('-' * 35)
for entry in sorted(all_data, key=lambda x: x['n']):
    print(f'{entry["n"]:5d}  {entry["avg_depth"]:10.1f}  {entry["ratio"]:8.3f}  {entry["count"]:6d}')
