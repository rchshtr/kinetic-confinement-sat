#!/usr/bin/env python3
"""
Generate additional instances at n=400 and n=500 to improve sample sizes.
Uses different seed ranges than the original reviewer_q_fast.py experiments.
Measures fixpoint depth only (no decomposition - that's in decomposition_extended.py).
"""

import json, time, sys, os
import numpy as np
from pysat.solvers import Cadical153

RESULTS_FILE = os.path.join(os.path.dirname(__file__), "additional_large_n_results.json")

def log(msg):
    print(msg, file=sys.stderr, flush=True)

def random_3sat(n, alpha, seed):
    rng = np.random.RandomState(seed)
    m = int(alpha * n)
    clauses = []
    for _ in range(m):
        vs = rng.choice(n, 3, replace=False) + 1
        signs = rng.choice([-1, 1], 3)
        clauses.append((vs * signs).tolist())
    return clauses

def compute_fixpoint_depth(clauses, n, assignment):
    solver = Cadical153()
    for c in clauses:
        solver.add_clause(c)
    assumptions = []
    decisions = 0
    for i in range(n):
        var = i + 1
        lit = var if assignment[i] > 0 else -var
        status, propagated = solver.propagate(assumptions=assumptions)
        if not status:
            solver.delete()
            return decisions / n
        prop_vars = set(abs(p) for p in propagated)
        if var in prop_vars:
            for p in propagated:
                if abs(p) == var:
                    assumptions.append(p)
                    break
        else:
            decisions += 1
            assumptions.append(lit)
    solver.delete()
    return decisions / n

def run_extra(n, budget, n_instances, seed_base):
    log(f"\n=== Extra instances n={n}, budget={budget}, target={n_instances} ===")
    alpha = 4.26
    depths = []
    solved = 0
    t0 = time.time()
    
    for i in range(n_instances):
        seed = seed_base + i
        clauses = random_3sat(n, alpha, seed)
        
        solver = Cadical153()
        for c in clauses:
            solver.add_clause(c)
        solver.conf_budget(budget)
        result = solver.solve_limited()
        
        if result is True:
            model = solver.get_model()
            assignment = [0] * n
            for lit in model:
                v = abs(lit) - 1
                if v < n:
                    assignment[v] = 1 if lit > 0 else -1
            solver.delete()
            
            d = compute_fixpoint_depth(clauses, n, assignment)
            depths.append(d)
            solved += 1
            
            if solved % 5 == 0:
                log(f"  n={n}: {solved} solved / {i+1} tried, current mean d/n={np.mean(depths):.4f}")
        else:
            solver.delete()
    
    elapsed = time.time() - t0
    result = {
        'n': n, 'budget': budget,
        'n_instances': n_instances,
        'solved': solved,
        'depths': depths,
        'mean_dn': float(np.mean(depths)) if depths else None,
        'std_dn': float(np.std(depths)) if depths else None,
        'elapsed_s': elapsed,
    }
    log(f"--- n={n}: {solved}/{n_instances} solved, d/n={result['mean_dn']:.4f} ± {result['std_dn']:.4f}, {elapsed:.0f}s ---")
    return result

def main():
    all_results = {}
    if os.path.exists(RESULTS_FILE):
        with open(RESULTS_FILE) as f:
            all_results = json.load(f)
    
    # Additional 150 instances at each size (different seeds from original 1-50)
    configs = [
        (400, 250_000, 150, 40000),  # seed 40000-40149
        (500, 350_000, 150, 50000),  # seed 50000-50149
    ]
    
    for n, budget, n_inst, seed_base in configs:
        key = f"n{n}_extra"
        if key in all_results:
            log(f"Skipping n={n} extra (already done)")
            continue
        result = run_extra(n, budget, n_inst, seed_base)
        all_results[key] = result
        with open(RESULTS_FILE, 'w') as f:
            json.dump(all_results, f, indent=2)
        log(f"Saved extra results for n={n}")
    
    log("\n=== ALL DONE ===")

if __name__ == '__main__':
    main()
