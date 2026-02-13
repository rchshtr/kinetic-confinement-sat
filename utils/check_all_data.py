import json
import os

basedir = os.path.dirname(os.path.abspath(__file__))

# 1. search_depth_results
with open(os.path.join(basedir, 'search_depth_results.json')) as f:
    d = json.load(f)
print('=== search_depth_results.json ===')
print('n_vars:', d.get('n_vars'))
print('alpha:', d.get('alpha'))
print('n_instances:', d.get('n_instances'))
data = d.get('data', [])
if isinstance(data, list):
    print('data len:', len(data))
    if data:
        print('first:', str(data[0])[:200])
elif isinstance(data, dict):
    print('data keys:', list(data.keys())[:5])

print()

# 2. kinetic_confinement_data
with open(os.path.join(basedir, 'kinetic_confinement_data.json')) as f:
    d = json.load(f)
print('=== kinetic_confinement_data.json ===')
print('epsilon:', d.get('epsilon'))
print('depth_mean:', d.get('depth_mean'))
print('depth_std:', d.get('depth_std'))
print('decisions_mean:', d.get('decisions_mean'))
print('metadata:', d.get('metadata'))

print()

# 3. scaling_rigorous_results
with open(os.path.join(basedir, 'scaling_rigorous_results.json')) as f:
    d = json.load(f)
print('=== scaling_rigorous_results.json ===')
data = d['data']
if isinstance(data, list):
    print('data len:', len(data))
    for item in data[:3]:
        print(' ', item)
elif isinstance(data, dict):
    print('data keys:', list(data.keys())[:5])
    for k in list(data.keys())[:3]:
        print(f'  {k}: {str(data[k])[:150]}')
print('best_model:', d.get('best_model'))

print()

# 4. Check propagation peak data for depth info
with open(os.path.join(basedir, 'propagation_peak_complete_n200.json')) as f:
    d = json.load(f)
print('=== propagation_peak_complete_n200.json ===')
r = d['raw_results'][0]
print('Fields in raw_results[0]:', list(r.keys()))
# Is there any depth data?
has_depth = any('depth' in k or 'level' in k for k in r.keys())
print('Has depth-related fields:', has_depth)

print()

# 5. Check multi_solver_complete for depth info
with open(os.path.join(basedir, 'multi_solver_complete.json')) as f:
    d = json.load(f)
print('=== multi_solver_complete.json ===')
if isinstance(d, dict):
    print('Keys:', list(d.keys())[:5])
    if 'raw_results' in d:
        r0 = d['raw_results'][0]
        print('Fields:', list(r0.keys()))
        sizes = set(r['n_vars'] for r in d['raw_results'] if 'n_vars' in r)
        print('Sizes:', sorted(sizes))
    elif 'results' in d:
        r0 = d['results'][0] if isinstance(d['results'], list) else None
        if r0:
            print('Fields:', list(r0.keys())[:10])

print()

# 6. Check cdcl_ablation
with open(os.path.join(basedir, 'cdcl_ablation.json')) as f:
    d = json.load(f)
print('=== cdcl_ablation.json ===')
if isinstance(d, dict):
    print('Keys:', list(d.keys())[:5])
    if 'raw_results' in d:
        r0 = d['raw_results'][0]
        print('Fields:', list(r0.keys()))
    elif 'results' in d and isinstance(d['results'], list):
        r0 = d['results'][0]
        print('Fields:', list(r0.keys())[:10])
