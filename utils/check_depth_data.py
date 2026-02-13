import json
import os

basedir = os.path.dirname(os.path.abspath(__file__))

# Check all epsilon_discovery files for depth data
dirs = ['epsilon_discovery_comprehensive', 'epsilon_discovery_coherent']

for dirname in dirs:
    dirpath = os.path.join(basedir, dirname)
    if not os.path.exists(dirpath):
        continue
    print(f'=== {dirname} ===')
    for fname in sorted(os.listdir(dirpath)):
        if not fname.endswith('.json'):
            continue
        fpath = os.path.join(dirpath, fname)
        with open(fpath) as f:
            d = json.load(f)
        
        results_key = 'raw_results' if 'raw_results' in d else 'results'
        if results_key not in d:
            continue
        results = d[results_key]
        if not isinstance(results, list) or len(results) == 0:
            continue
        
        r0 = results[0]
        has_depth = 'max_depth' in r0 or 'max_decision_level' in r0
        sizes = set(r.get('n_vars', '?') for r in results)
        solvers = set(r.get('solver_name', '?') for r in results)
        
        print(f'  {fname}: {len(results)} results, sizes={sorted(sizes)}, '
              f'solvers={sorted(solvers)}, has_depth={has_depth}')
        if has_depth:
            depth_key = 'max_depth' if 'max_depth' in r0 else 'max_decision_level'
            # compute depth/n ratio at epsilon=1.0
            eps_10 = [r for r in results if abs(r['epsilon'] - 1.0) < 0.01]
            if eps_10:
                depths = [r[depth_key] for r in eps_10 if r[depth_key] is not None]
                n = eps_10[0]['n_vars']
                if depths:
                    avg_depth = sum(depths) / len(depths)
                    print(f'    At eps=1.0: avg_depth={avg_depth:.1f}, n={n}, ratio={avg_depth/n:.3f}, count={len(depths)}/{len(eps_10)}')
            
            # Also check eps=0.85 for comparison
            eps_85 = [r for r in results if abs(r['epsilon'] - 0.85) < 0.01]
            if eps_85:
                depths = [r[depth_key] for r in eps_85 if r[depth_key] is not None]
                n = eps_85[0]['n_vars']
                if depths:
                    avg_depth = sum(depths) / len(depths)
                    print(f'    At eps=0.85: avg_depth={avg_depth:.1f}, n={n}, ratio={avg_depth/n:.3f}, count={len(depths)}/{len(eps_85)}')

# Also check the depth_divergence_results
print()
print('=== depth_divergence_results.json ===')
with open(os.path.join(basedir, 'depth_divergence_results.json')) as f:
    d = json.load(f)
for eps in [0.85, 0.95, 1.0]:
    matches = [r for r in d['results'] if abs(r['epsilon'] - eps) < 0.01]
    if matches:
        depths = [r['max_decision_level'] for r in matches]
        n = matches[0]['n_vars']
        avg = sum(depths)/len(depths)
        print(f'  eps={eps}: avg_max_depth={avg:.1f}, n={n}, ratio={avg/n:.3f}, count={len(matches)}')

# Check search_depth_results more carefully
print()
print('=== search_depth_results.json (detailed) ===')
with open(os.path.join(basedir, 'search_depth_results.json')) as f:
    d = json.load(f)
for entry in d['data']:
    eps = entry['epsilon']
    if eps in [0.0, 0.5, 0.85, 0.9, 0.95, 0.98, 1.0]:
        print(f"  eps={eps}: max_depth_mean={entry['max_depth_mean']:.1f}, "
              f"decisions_mean={entry['decisions_mean']:.1f}")
