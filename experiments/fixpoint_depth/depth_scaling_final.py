#!/usr/bin/env python3
"""
Depth Scaling Experiment — FINAL
==================================
Uses conf_budget + solve_limited for reliable termination.
Minisat22 and Cadical153 strictly respect conflict budgets.
Glucose3 overshoots but will still terminate.
"""

import json
import time
import sys
import numpy as np
from pysat.formula import CNF
from pysat.solvers import Glucose3, Minisat22, Cadical153


def generate_2epsilon_sat(n, epsilon, alpha=4.26, seed=0):
    rng = np.random.RandomState(seed)
    m = int(alpha * n)
    cnf = CNF()
    for _ in range(m):
        k = 3 if rng.random() < epsilon else 2
        v = rng.choice(n, size=k, replace=False) + 1
        s = rng.choice([1, -1], size=k)
        cnf.append([int(a*b) for a,b in zip(s, v)])
    return cnf


def measure_propagation_depth(solver_class, cnf, model):
    """Propagation fixpoint depth via model-guided BCP."""
    n = cnf.nv
    model_map = {abs(lit): lit for lit in model}
    solver = solver_class()
    solver.append_formula(cnf.clauses)
    
    assumptions = []
    determined = set()
    depth = 0
    
    for var in range(1, n + 1):
        if var in determined:
            continue
        assumptions.append(model_map.get(var, var))
        depth += 1
        determined.add(var)
        ok, propagated = solver.propagate(assumptions=assumptions)
        if not ok:
            break
        for p in propagated:
            determined.add(abs(p))
        if len(determined) >= n:
            break
    
    solver.delete()
    return depth, depth / n


def solve_budgeted(solver_class, cnf, max_conflicts):
    """Solve with conflict budget. Returns result and stats."""
    solver = solver_class()
    solver.append_formula(cnf.clauses)
    solver.conf_budget(max_conflicts)
    
    t0 = time.time()
    result = solver.solve_limited()
    t1 = time.time()
    
    stats = solver.accum_stats()
    model = solver.get_model() if result else None
    solver.delete()
    
    return result, model, stats, t1 - t0


def run():
    sizes = [100, 200, 300]
    epsilons = [0.95, 0.98, 1.00]
    n_instances = 50
    alpha = 4.26
    seed_base = 42
    
    # Scale conflict budget — keep small enough for fast termination
    # Easy SAT instances solve in <1K conflicts; only skip very hard ones
    budgets = {100: 50000, 200: 50000, 300: 50000}
    
    # Use only solvers that strictly respect conf_budget
    solvers = {
        'Minisat22': Minisat22,
        'Cadical153': Cadical153,
    }
    
    all_results = []
    
    print("=" * 70)
    print("DEPTH SCALING EXPERIMENT — FINAL")
    print(f"Sizes: {sizes}, Epsilons: {epsilons}")
    print(f"Instances: {n_instances}")
    print(f"Conflict budgets: {budgets}")
    print(f"Solvers: {list(solvers.keys())}")
    print("=" * 70)
    sys.stdout.flush()
    
    t_global = time.time()
    
    for n in sizes:
        budget = budgets[n]
        for eps in epsilons:
            t_block = time.time()
            ss = {s: {'sat': 0, 'unsat': 0, 'budget_exceeded': 0,
                       'depths': [], 'decisions': []}
                  for s in solvers}
            
            for inst_id in range(n_instances):
                seed = seed_base * 10000 + n * 1000 + int(eps * 100) + inst_id
                cnf = generate_2epsilon_sat(n, eps, alpha=alpha, seed=seed)
                
                for sname, sclass in solvers.items():
                    result, model, stats, dt = solve_budgeted(sclass, cnf, budget)
                    
                    record = {
                        'n': n, 'epsilon': eps, 'instance_id': inst_id,
                        'seed': seed, 'solver': sname,
                        'sat': result,
                        'decisions': stats.get('decisions', 0),
                        'propagations': stats.get('propagations', 0),
                        'conflicts': stats.get('conflicts', 0),
                        'restarts': stats.get('restarts', 0),
                        'solve_time': dt,
                        'budget_exceeded': result is None,
                        'prop_depth': None, 'prop_depth_ratio': None
                    }
                    
                    if result is True and model:
                        depth, ratio = measure_propagation_depth(sclass, cnf, model)
                        record['prop_depth'] = depth
                        record['prop_depth_ratio'] = ratio
                        ss[sname]['sat'] += 1
                        ss[sname]['depths'].append(ratio)
                        ss[sname]['decisions'].append(stats.get('decisions', 0))
                    elif result is None:
                        ss[sname]['budget_exceeded'] += 1
                    else:
                        ss[sname]['unsat'] += 1
                    
                    all_results.append(record)
                
                if (inst_id + 1) % 10 == 0:
                    sys.stdout.write('.')
                    sys.stdout.flush()
            
            dt = time.time() - t_block
            print(f"\n  n={n}, ε={eps:.2f}  ({dt:.1f}s)")
            for sname in solvers:
                s = ss[sname]
                if s['depths']:
                    mr = np.mean(s['depths'])
                    sr_ = np.std(s['depths'])
                    md = np.mean(s['decisions'])
                    print(f"    {sname:12s}: SAT={s['sat']:2d}  "
                          f"UNSAT={s['unsat']:2d}  OVER={s['budget_exceeded']:2d}  "
                          f"depth/n={mr:.4f}±{sr_:.4f}  decisions={md:.0f}")
                else:
                    print(f"    {sname:12s}: SAT={s['sat']:2d}  "
                          f"UNSAT={s['unsat']:2d}  OVER={s['budget_exceeded']:2d}")
            sys.stdout.flush()
    
    total_time = time.time() - t_global
    print(f"\nTotal: {total_time:.1f}s")
    
    # Save
    outfile = '/Users/rchshtr/Work/entelec-paper/papers/sat/figures/depth_scaling_results.json'
    output = {
        'configuration': {
            'sizes': sizes, 'epsilons': epsilons,
            'instances_per_config': n_instances,
            'alpha': alpha, 'seed_base': seed_base,
            'solvers': list(solvers.keys()),
            'conflict_budgets': budgets,
            'metric': 'propagation_fixpoint_depth',
            'description': (
                'Propagation fixpoint depth: number of variables requiring '
                'explicit decisions before BCP determines all remaining. '
                'Variables processed in natural order 1..n, polarity from model.'
            )
        },
        'results': all_results,
        'timestamp': time.strftime('%Y-%m-%d %H:%M:%S')
    }
    with open(outfile, 'w') as f:
        json.dump(output, f, indent=2)
    print(f"\nSaved to {outfile}")
    
    # === SUMMARY ===
    print("\n" + "=" * 70)
    print("DEPTH/n RATIO AT ε=1.0 (KEY RESULT)")
    print("=" * 70)
    for sname in solvers:
        parts = []
        for n in sizes:
            vals = [r['prop_depth_ratio'] for r in all_results
                    if r['n'] == n and r['epsilon'] == 1.0
                    and r['solver'] == sname
                    and r['prop_depth_ratio'] is not None]
            if vals:
                parts.append(f"n={n}: {np.mean(vals):.4f}±{np.std(vals):.4f} ({len(vals)}sat)")
            else:
                parts.append(f"n={n}: N/A")
        print(f"  {sname:12s}: {'  |  '.join(parts)}")
    
    print("\n" + "=" * 70)
    print("FULL DEPTH/n TABLE")
    print("=" * 70)
    for sname in solvers:
        print(f"\n  {sname}:")
        for eps in epsilons:
            parts = []
            for n in sizes:
                vals = [r['prop_depth_ratio'] for r in all_results
                        if r['n'] == n and r['epsilon'] == eps
                        and r['solver'] == sname
                        and r['prop_depth_ratio'] is not None]
                nover = sum(1 for r in all_results
                           if r['n'] == n and r['epsilon'] == eps
                           and r['solver'] == sname and r['budget_exceeded'])
                if vals:
                    parts.append(f"n={n}: {np.mean(vals):.4f}±{np.std(vals):.4f} "
                                 f"({len(vals)}sat,{nover}over)")
                else:
                    parts.append(f"n={n}: N/A ({nover}over)")
            print(f"    ε={eps:.2f}: {'  |  '.join(parts)}")
    
    print("\n" + "=" * 70)
    print("DECISION EXPLOSION at ε=1.0")
    print("=" * 70)
    for sname in solvers:
        for n in sizes:
            v10 = [r['decisions'] for r in all_results
                   if r['n'] == n and r['epsilon'] == 1.0
                   and r['solver'] == sname and r['sat'] is True]
            v95 = [r['decisions'] for r in all_results
                   if r['n'] == n and r['epsilon'] == 0.95
                   and r['solver'] == sname and r['sat'] is True]
            if v10:
                msg = f"ε=1.0: {np.mean(v10):.0f}±{np.std(v10):.0f}"
                if v95:
                    msg += f"  (vs ε=0.95: {np.mean(v95):.0f}, {np.mean(v10)/max(1,np.mean(v95)):.1f}×)"
                print(f"  {sname:12s} n={n:3d}: {msg}")


if __name__ == '__main__':
    run()
