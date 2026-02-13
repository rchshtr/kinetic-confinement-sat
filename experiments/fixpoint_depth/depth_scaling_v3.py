#!/usr/bin/env python3
"""
Depth Scaling Experiment v3 — with per-instance timeouts
=========================================================
"""

import json
import time
import signal
import sys
import numpy as np
from pysat.formula import CNF
from pysat.solvers import Glucose3, Minisat22, Cadical153


class SolveTimeout(Exception):
    pass

def timeout_handler(signum, frame):
    raise SolveTimeout("Solver timed out")


def generate_2epsilon_sat(n, epsilon, alpha=4.26, seed=0):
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


def solve_instance(solver_class, cnf, timeout_sec=30):
    """Solve with wall-clock timeout."""
    old_handler = signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(timeout_sec)
    
    try:
        solver = solver_class()
        solver.append_formula(cnf.clauses)
        t0 = time.time()
        result = solver.solve()
        t1 = time.time()
        signal.alarm(0)  # cancel alarm
        
        stats = solver.accum_stats()
        model = solver.get_model() if result else None
        solver.delete()
        
        return {
            'sat': result,
            'solve_time': t1 - t0,
            'decisions': stats.get('decisions', 0),
            'propagations': stats.get('propagations', 0),
            'conflicts': stats.get('conflicts', 0),
            'restarts': stats.get('restarts', 0),
            'model': model,
            'timed_out': False
        }
    except SolveTimeout:
        signal.alarm(0)
        try:
            solver.delete()
        except:
            pass
        return {
            'sat': None, 'solve_time': timeout_sec,
            'decisions': 0, 'propagations': 0, 'conflicts': 0,
            'restarts': 0, 'model': None, 'timed_out': True
        }
    finally:
        signal.signal(signal.SIGALRM, old_handler)


def run():
    sizes = [100, 200, 300]
    epsilons = [0.95, 0.98, 1.00]
    n_instances = 50
    alpha = 4.26
    seed_base = 42
    
    # Per-instance timeout (seconds)
    timeouts = {100: 10, 200: 30, 300: 60}
    
    solvers = {
        'Glucose3': Glucose3,
        'Minisat22': Minisat22,
        'Cadical153': Cadical153
    }
    
    all_results = []
    
    print("=" * 70)
    print("DEPTH SCALING EXPERIMENT v3")
    print(f"Sizes: {sizes}, Epsilons: {epsilons}")
    print(f"Instances: {n_instances}, Timeouts: {timeouts}")
    print("=" * 70)
    sys.stdout.flush()
    
    t_global = time.time()
    
    for n in sizes:
        timeout = timeouts[n]
        for eps in epsilons:
            t_block = time.time()
            stats_summary = {s: {'sat': 0, 'unsat': 0, 'timeout': 0, 
                                  'depths': [], 'decisions': []} 
                             for s in solvers}
            
            for inst_id in range(n_instances):
                seed = seed_base * 10000 + n * 1000 + int(eps * 100) + inst_id
                cnf = generate_2epsilon_sat(n, eps, alpha=alpha, seed=seed)
                
                for sname, sclass in solvers.items():
                    sr = solve_instance(sclass, cnf, timeout_sec=timeout)
                    
                    record = {
                        'n': n, 'epsilon': eps, 'instance_id': inst_id,
                        'seed': seed, 'solver': sname,
                        'sat': sr['sat'],
                        'decisions': sr['decisions'],
                        'propagations': sr['propagations'],
                        'conflicts': sr['conflicts'],
                        'solve_time': sr['solve_time'],
                        'timed_out': sr['timed_out'],
                        'prop_depth': None,
                        'prop_depth_ratio': None
                    }
                    
                    if sr['sat'] is True and sr['model']:
                        depth, ratio = measure_propagation_depth(
                            sclass, cnf, sr['model']
                        )
                        record['prop_depth'] = depth
                        record['prop_depth_ratio'] = ratio
                        stats_summary[sname]['sat'] += 1
                        stats_summary[sname]['depths'].append(ratio)
                        stats_summary[sname]['decisions'].append(sr['decisions'])
                    elif sr['timed_out']:
                        stats_summary[sname]['timeout'] += 1
                    else:
                        stats_summary[sname]['unsat'] += 1
                    
                    all_results.append(record)
                
                # Per-instance progress dot
                if (inst_id + 1) % 10 == 0:
                    sys.stdout.write('.')
                    sys.stdout.flush()
            
            dt = time.time() - t_block
            print(f"\n  n={n}, ε={eps:.2f}  ({dt:.1f}s)")
            for sname in solvers:
                ss = stats_summary[sname]
                if ss['depths']:
                    mr = np.mean(ss['depths'])
                    sr = np.std(ss['depths'])
                    md = np.mean(ss['decisions'])
                    print(f"    {sname:12s}: SAT={ss['sat']:2d}  "
                          f"UNSAT={ss['unsat']:2d}  "
                          f"T/O={ss['timeout']:2d}  "
                          f"depth/n={mr:.4f}±{sr:.4f}  "
                          f"decisions={md:.0f}")
                else:
                    print(f"    {sname:12s}: SAT={ss['sat']:2d}  "
                          f"UNSAT={ss['unsat']:2d}  "
                          f"T/O={ss['timeout']:2d}")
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
            'timeouts': timeouts,
            'metric': 'propagation_fixpoint_depth'
        },
        'results': all_results,
        'timestamp': time.strftime('%Y-%m-%d %H:%M:%S')
    }
    with open(outfile, 'w') as f:
        json.dump(output, f, indent=2)
    print(f"Saved to {outfile}")
    
    # Final summary
    print("\n" + "=" * 70)
    print("DEPTH/n RATIO SUMMARY")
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
                if vals:
                    parts.append(f"n={n}: {np.mean(vals):.4f}±{np.std(vals):.4f} ({len(vals)})")
                else:
                    parts.append(f"n={n}: N/A")
            print(f"    ε={eps:.2f}:  {'  |  '.join(parts)}")
    
    print("\n" + "=" * 70)
    print("DECISION EXPLOSION at ε=1.0")
    print("=" * 70)
    for sname in solvers:
        parts = []
        for n in sizes:
            vals = [r['decisions'] for r in all_results
                    if r['n'] == n and r['epsilon'] == 1.0
                    and r['solver'] == sname and r['sat'] is True]
            if vals:
                parts.append(f"n={n}: {np.mean(vals):.0f} ({len(vals)}sat)")
            else:
                parts.append(f"n={n}: N/A")
        print(f"  {sname:12s}: {'  |  '.join(parts)}")


if __name__ == '__main__':
    run()
