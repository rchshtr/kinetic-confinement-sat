#!/usr/bin/env python3
"""
Focused Depth Scaling Experiment
=================================
Measures propagation fixpoint depth at ε=0.95, 0.98, 1.00 across n=100,200,300.
Uses decision budgets to prevent hangs on hard instances.
"""

import json
import time
import sys
import signal
import numpy as np
from pysat.formula import CNF
from pysat.solvers import Glucose3, Minisat22, Cadical153


def generate_2epsilon_sat(n, epsilon, alpha=4.26, seed=0):
    """Generate (2+ε)-SAT instance."""
    rng = np.random.RandomState(seed)
    m = int(alpha * n)
    cnf = CNF()
    for _ in range(m):
        k = 3 if rng.random() < epsilon else 2
        variables = rng.choice(n, size=k, replace=False) + 1
        signs = rng.choice([1, -1], size=k)
        cnf.append([int(s * v) for s, v in zip(signs, variables)])
    return cnf


def measure_propagation_depth(solver_class, cnf, model):
    """
    Propagation fixpoint depth: number of variables needing explicit decisions
    before BCP determines all remaining variables.
    """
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
        
        lit = model_map.get(var, var)
        assumptions.append(lit)
        depth += 1
        determined.add(var)
        
        ok, propagated = solver.propagate(assumptions=assumptions)
        if not ok:
            solver.delete()
            return depth, depth / n
        
        for p in propagated:
            determined.add(abs(p))
        
        if len(determined) >= n:
            break
    
    solver.delete()
    return depth, depth / n


def solve_with_budget(solver_class, cnf, max_conflicts=500000):
    """Solve with conflict budget to prevent hangs."""
    solver = solver_class()
    solver.append_formula(cnf.clauses)
    solver.conf_budget(max_conflicts)
    
    t0 = time.time()
    result = solver.solve_limited()
    t1 = time.time()
    
    stats = solver.accum_stats()
    model = solver.get_model() if result else None
    solver.delete()
    
    return {
        'sat': result,  # True=SAT, False=UNSAT, None=budget_exhausted
        'solve_time': t1 - t0,
        'decisions': stats.get('decisions', 0),
        'propagations': stats.get('propagations', 0),
        'conflicts': stats.get('conflicts', 0),
        'restarts': stats.get('restarts', 0),
        'model': model
    }


def run_experiment():
    sizes = [100, 200, 300]
    epsilons = [0.95, 0.98, 1.00]
    n_instances = 50
    alpha = 4.26
    seed_base = 42
    
    # Conflict budgets scale with problem size
    budgets = {100: 100000, 200: 500000, 300: 1000000}
    
    solvers = {
        'Glucose3': Glucose3,
        'Minisat22': Minisat22,
        'Cadical153': Cadical153
    }
    
    results = []
    
    print("=" * 70)
    print("DEPTH SCALING EXPERIMENT (focused)")
    print(f"Sizes: {sizes}, Epsilons: {epsilons}, Instances: {n_instances}")
    print(f"Solvers: {list(solvers.keys())}")
    print("=" * 70)
    
    t_start = time.time()
    
    for n in sizes:
        budget = budgets[n]
        for eps in epsilons:
            block_start = time.time()
            sat_counts = {s: 0 for s in solvers}
            unsat_counts = {s: 0 for s in solvers}
            timeout_counts = {s: 0 for s in solvers}
            depth_vals = {s: [] for s in solvers}
            decision_vals = {s: [] for s in solvers}
            
            for inst_id in range(n_instances):
                seed = seed_base * 10000 + n * 1000 + int(eps * 100) + inst_id
                cnf = generate_2epsilon_sat(n, eps, alpha=alpha, seed=seed)
                
                for sname, sclass in solvers.items():
                    sr = solve_with_budget(sclass, cnf, max_conflicts=budget)
                    
                    record = {
                        'n': n, 'epsilon': eps, 'instance_id': inst_id,
                        'seed': seed, 'solver': sname,
                        'sat': sr['sat'],
                        'decisions': sr['decisions'],
                        'propagations': sr['propagations'],
                        'conflicts': sr['conflicts'],
                        'restarts': sr['restarts'],
                        'solve_time': sr['solve_time'],
                        'prop_depth': None,
                        'prop_depth_ratio': None
                    }
                    
                    if sr['sat'] is True and sr['model']:
                        depth, ratio = measure_propagation_depth(
                            sclass, cnf, sr['model']
                        )
                        record['prop_depth'] = depth
                        record['prop_depth_ratio'] = ratio
                        sat_counts[sname] += 1
                        depth_vals[sname].append(ratio)
                        decision_vals[sname].append(sr['decisions'])
                    elif sr['sat'] is False:
                        unsat_counts[sname] += 1
                    else:
                        timeout_counts[sname] += 1
                    
                    results.append(record)
            
            elapsed = time.time() - block_start
            print(f"\n  n={n}, ε={eps:.2f}  ({elapsed:.1f}s)")
            for sname in solvers:
                if depth_vals[sname]:
                    mr = np.mean(depth_vals[sname])
                    sr = np.std(depth_vals[sname])
                    md = np.mean(decision_vals[sname])
                    print(f"    {sname:12s}: SAT={sat_counts[sname]:2d}  "
                          f"UNSAT={unsat_counts[sname]:2d}  "
                          f"timeout={timeout_counts[sname]:2d}  "
                          f"depth/n={mr:.4f}±{sr:.4f}  "
                          f"decisions={md:.0f}")
                else:
                    print(f"    {sname:12s}: SAT={sat_counts[sname]:2d}  "
                          f"UNSAT={unsat_counts[sname]:2d}  "
                          f"timeout={timeout_counts[sname]:2d}")
    
    total_time = time.time() - t_start
    print(f"\nTotal time: {total_time:.1f}s")
    
    # Save results
    output = {
        'configuration': {
            'sizes': sizes, 'epsilons': epsilons,
            'instances_per_config': n_instances,
            'alpha': alpha, 'seed_base': seed_base,
            'solvers': list(solvers.keys()),
            'budgets': budgets,
            'metric': 'propagation_fixpoint_depth',
            'description': (
                'Propagation fixpoint depth: number of variables requiring '
                'explicit decisions before BCP determines all remaining. '
                'Variables processed in natural order 1..n using model polarity.'
            )
        },
        'results': results,
        'timestamp': time.strftime('%Y-%m-%d %H:%M:%S')
    }
    
    outfile = '/Users/rchshtr/Work/entelec-paper/papers/sat/figures/depth_scaling_results.json'
    with open(outfile, 'w') as f:
        json.dump(output, f, indent=2)
    print(f"\nResults saved to {outfile}")
    
    # Summary
    print("\n" + "=" * 70)
    print("KEY RESULT: Propagation depth/n across sizes")
    print("=" * 70)
    
    for sname in solvers:
        print(f"\n  {sname}:")
        print(f"  {'ε':>6s}", end="")
        for n in sizes:
            print(f"  {'n='+str(n):>18s}", end="")
        print()
        
        for eps in epsilons:
            print(f"  {eps:6.2f}", end="")
            for n in sizes:
                vals = [r['prop_depth_ratio'] for r in results
                        if r['n'] == n and r['epsilon'] == eps
                        and r['solver'] == sname and r['prop_depth_ratio'] is not None]
                if vals:
                    print(f"  {np.mean(vals):.4f}±{np.std(vals):.4f}", end="")
                else:
                    print(f"  {'N/A':>18s}", end="")
            print()
    
    # Decision explosion
    print("\n" + "=" * 70)
    print("DECISION COUNTS across sizes (at ε=1.0)")
    print("=" * 70)
    for sname in solvers:
        vals_by_n = {}
        for n in sizes:
            vs = [r['decisions'] for r in results
                  if r['n'] == n and r['epsilon'] == 1.0
                  and r['solver'] == sname and r['sat'] is True]
            if vs:
                vals_by_n[n] = (np.mean(vs), np.std(vs), len(vs))
        if vals_by_n:
            parts = [f"n={n}: {m:.0f}±{s:.0f} ({c} SAT)" 
                     for n, (m, s, c) in sorted(vals_by_n.items())]
            print(f"  {sname:12s}: {'  |  '.join(parts)}")


if __name__ == '__main__':
    run_experiment()
