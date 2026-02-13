#!/usr/bin/env python3
"""
WalkSAT at n=200: Extend solver-independence test
==================================================
Reviewer request: extend WalkSAT fixpoint depth comparison from n=100 to n=200.

Methodology:
- Generate random 3-SAT at alpha=4.26
- Solve with CDCL (CaDiCaL) and WalkSAT independently
- Compute fixpoint depth on BOTH solutions for each instance
- Compare paired fixpoint depths

Expected: d/n should be indistinguishable between CDCL and WalkSAT solutions,
confirming structural (not algorithmic) origin.
"""

import json, time, sys, os
import numpy as np
from pysat.solvers import Cadical153

RESULTS_FILE = os.path.join(os.path.dirname(__file__), 'walksat_n200_results.json')
RESULTS = {}

def save():
    with open(RESULTS_FILE, 'w') as f:
        json.dump(RESULTS, f, indent=2)
    print(f"  [Saved to {RESULTS_FILE}]")

def random_3sat(n, alpha, seed=None):
    rng = np.random.RandomState(seed)
    m = int(alpha * n)
    clauses = []
    for _ in range(m):
        vs = rng.choice(n, 3, replace=False) + 1
        signs = rng.choice([-1, 1], 3)
        clauses.append((vs * signs).tolist())
    return clauses

def compute_fixpoint_depth(clauses, n, solution, solver_class=Cadical153):
    """Compute propagation fixpoint depth for a given instance and solution."""
    solver = solver_class()
    for c in clauses:
        solver.add_clause(c)
    
    assumptions = []
    decisions_needed = 0
    
    for i in range(n):
        var = i + 1
        lit = solution[i]
        
        status, propagated = solver.propagate(assumptions=assumptions)
        propagated_vars = set(abs(p) for p in propagated)
        
        if var in propagated_vars:
            for p in propagated:
                if abs(p) == var:
                    assumptions.append(p)
                    break
        else:
            decisions_needed += 1
            assumptions.append(lit)
    
    solver.delete()
    return decisions_needed / n

def solve_instance(clauses, n, budget=200000):
    """Solve and return (sat, solution, decisions)."""
    solver = Cadical153()
    for c in clauses:
        solver.add_clause(c)
    solver.conf_budget(budget)
    result = solver.solve_limited()
    if result is True:
        model = solver.get_model()
        stats = solver.accum_stats()
        decisions = stats.get('decisions', 0)
        solver.delete()
        return True, model, decisions
    solver.delete()
    return False, None, 0

def walksat_solve(clauses, n, max_flips=500000, noise=0.5, seed=42):
    """
    WalkSAT local search solver.
    Returns: (solved, assignment_as_literals, n_flips)
    """
    rng = np.random.RandomState(seed)
    
    # Random initial assignment: +1 or -1 for each variable
    assignment = rng.choice([-1, 1], size=n)
    
    # Build clause data structures
    clause_lits = []
    for clause in clauses:
        lits = []
        for lit in clause:
            v = abs(lit) - 1
            s = 1 if lit > 0 else -1
            lits.append((v, s))
        clause_lits.append(lits)
    
    var_in_clauses = [[] for _ in range(n)]
    for ci, lits in enumerate(clause_lits):
        for v, s in lits:
            var_in_clauses[v].append(ci)
    
    def is_clause_sat(ci):
        for v, s in clause_lits[ci]:
            if assignment[v] == s:
                return True
        return False
    
    def evaluate():
        return [ci for ci in range(len(clauses)) if not is_clause_sat(ci)]
    
    for flip_num in range(max_flips):
        unsat = evaluate()
        if not unsat:
            # Convert assignment to literal list (plain Python ints for PySAT)
            model = [int((i+1) * assignment[i]) for i in range(n)]
            return True, model, flip_num
        
        ci = rng.choice(unsat)
        clause = clause_lits[ci]
        
        if rng.random() < noise:
            v, s = clause[rng.randint(len(clause))]
        else:
            best_var = None
            best_break = float('inf')
            for v, s in clause:
                assignment[v] *= -1
                breaks = len(evaluate())
                assignment[v] *= -1
                if breaks < best_break:
                    best_break = breaks
                    best_var = v
            v = best_var if best_var is not None else abs(clauses[ci][0]) - 1
        
        assignment[v] *= -1
    
    return False, None, max_flips


def main():
    print("="*60)
    print("WalkSAT vs CDCL fixpoint depth at n=200")
    print("="*60)
    
    alpha = 4.26
    n = 200
    
    cdcl_depths = []
    walksat_depths = []
    diffs = []
    solved_both = 0
    cdcl_only = 0
    ws_only = 0
    neither = 0
    
    t0 = time.time()
    target_pairs = 30  # aim for ~30 paired comparisons
    max_seeds = 200    # try up to 200 seeds
    
    print(f"\nTarget: {target_pairs} paired instances at n={n}")
    print(f"CDCL budget: 300,000 conflicts")
    print(f"WalkSAT: 500,000 flips, noise=0.5")
    print()
    
    for seed in range(5000, 5000 + max_seeds):
        if solved_both >= target_pairs:
            break
            
        clauses = random_3sat(n, alpha, seed=seed)
        
        # CDCL solve
        sat_cdcl, model_cdcl, dec_cdcl = solve_instance(clauses, n, budget=300000)
        
        # WalkSAT solve
        sat_ws, model_ws, flips = walksat_solve(clauses, n, max_flips=500000, 
                                                 noise=0.5, seed=seed+10000)
        
        if sat_cdcl and sat_ws:
            solved_both += 1
            
            # Compute fixpoint depth for BOTH solutions
            d_cdcl = compute_fixpoint_depth(clauses, n, model_cdcl)
            d_ws = compute_fixpoint_depth(clauses, n, model_ws)
            
            cdcl_depths.append(d_cdcl)
            walksat_depths.append(d_ws)
            diff = abs(d_cdcl - d_ws)
            diffs.append(diff)
            
            print(f"  seed={seed}: CDCL d/n={d_cdcl:.4f}, WalkSAT d/n={d_ws:.4f}, "
                  f"diff={diff:.4f}, flips={flips} [{solved_both}/{target_pairs}]")
            
        elif sat_cdcl:
            cdcl_only += 1
        elif sat_ws:
            ws_only += 1
        else:
            neither += 1
        
        # Time check
        if time.time() - t0 > 3600:  # 1 hour max
            print(f"\n  Time limit after {seed - 5000 + 1} seeds tried")
            break
    
    elapsed = time.time() - t0
    
    print(f"\n{'='*60}")
    print(f"RESULTS SUMMARY (n={n})")
    print(f"{'='*60}")
    print(f"  Paired instances: {solved_both}")
    print(f"  CDCL only: {cdcl_only}")
    print(f"  WalkSAT only: {ws_only}")
    print(f"  Neither: {neither}")
    print(f"  Time: {elapsed:.1f}s")
    
    if cdcl_depths:
        mean_cdcl = np.mean(cdcl_depths)
        std_cdcl = np.std(cdcl_depths)
        mean_ws = np.mean(walksat_depths)
        std_ws = np.std(walksat_depths)
        mean_diff = np.mean(diffs)
        std_diff = np.std(diffs)
        
        print(f"\n  CDCL:    d/n = {mean_cdcl:.4f} ± {std_cdcl:.4f}")
        print(f"  WalkSAT: d/n = {mean_ws:.4f} ± {std_ws:.4f}")
        print(f"  Mean |diff|: {mean_diff:.4f} ± {std_diff:.4f}")
        
        # Paired t-test
        from scipy import stats as scipy_stats
        if len(cdcl_depths) >= 5:
            t_stat, p_val = scipy_stats.ttest_rel(cdcl_depths, walksat_depths)
            print(f"  Paired t-test: t={t_stat:.3f}, p={p_val:.4f}")
        
        RESULTS['n200_walksat'] = {
            'n': n,
            'solved_both': solved_both,
            'cdcl_depths': [float(x) for x in cdcl_depths],
            'walksat_depths': [float(x) for x in walksat_depths],
            'diffs': [float(x) for x in diffs],
            'mean_cdcl': float(mean_cdcl),
            'std_cdcl': float(std_cdcl),
            'mean_walksat': float(mean_ws),
            'std_walksat': float(std_ws),
            'mean_diff': float(mean_diff),
            'std_diff': float(std_diff),
            'cdcl_only': cdcl_only,
            'neither': neither,
            'elapsed_s': elapsed,
            'seeds_tried': seed - 5000 + 1
        }
        save()
    else:
        print("\n  No paired instances found!")


if __name__ == '__main__':
    main()
