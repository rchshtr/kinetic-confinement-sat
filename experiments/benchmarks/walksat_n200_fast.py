#!/usr/bin/env python3
"""
WalkSAT at n=200: Optimized version with incremental clause tracking.
=====================================================================
"""

import json, time, sys, os
import numpy as np
from pysat.solvers import Cadical153

RESULTS_FILE = os.path.join(os.path.dirname(__file__), 'walksat_n200_results.json')
RESULTS = {}

def save():
    with open(RESULTS_FILE, 'w') as f:
        json.dump(RESULTS, f, indent=2)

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

def solve_cdcl(clauses, n, budget=300000):
    solver = Cadical153()
    for c in clauses:
        solver.add_clause(c)
    solver.conf_budget(budget)
    result = solver.solve_limited()
    if result is True:
        model = solver.get_model()
        solver.delete()
        return True, model
    solver.delete()
    return False, None

def walksat_solve(clauses, n, max_flips=500000, noise=0.5, seed=42):
    """
    Optimized WalkSAT with incremental clause tracking.
    Maintains a set of unsatisfied clauses and sat-count per clause.
    """
    rng = np.random.RandomState(seed)
    m = len(clauses)
    
    # Parse clauses into (var_index, sign) tuples
    clause_lits = []
    for clause in clauses:
        lits = []
        for lit in clause:
            v = abs(lit) - 1
            s = 1 if lit > 0 else -1
            lits.append((v, s))
        clause_lits.append(lits)
    
    # Which clauses contain each variable
    var_in_clauses = [[] for _ in range(n)]
    for ci, lits in enumerate(clause_lits):
        for v, s in lits:
            var_in_clauses[v].append(ci)
    
    # Random initial assignment
    assignment = rng.choice([-1, 1], size=n)
    
    # Compute initial sat-count for each clause
    sat_count = np.zeros(m, dtype=int)
    for ci, lits in enumerate(clause_lits):
        for v, s in lits:
            if assignment[v] == s:
                sat_count[ci] += 1
    
    # Set of unsatisfied clause indices
    unsat_set = set()
    for ci in range(m):
        if sat_count[ci] == 0:
            unsat_set.add(ci)
    
    unsat_list = list(unsat_set)  # for random access
    
    for flip_num in range(max_flips):
        if not unsat_set:
            model = [int((i+1) * assignment[i]) for i in range(n)]
            return True, model, flip_num
        
        # Pick random unsatisfied clause
        # Rebuild list periodically for random access
        if flip_num % 1000 == 0 or len(unsat_list) != len(unsat_set):
            unsat_list = list(unsat_set)
        idx = rng.randint(len(unsat_list))
        ci = unsat_list[idx]
        if ci not in unsat_set:
            # stale entry, just refresh
            unsat_list = list(unsat_set)
            if not unsat_list:
                model = [int((i+1) * assignment[i]) for i in range(n)]
                return True, model, flip_num
            ci = unsat_list[rng.randint(len(unsat_list))]
        
        clause = clause_lits[ci]
        
        if rng.random() < noise:
            # Random walk: pick random variable from clause
            v, s = clause[rng.randint(len(clause))]
        else:
            # Greedy: pick variable that minimizes break count
            best_var = None
            best_break = float('inf')
            for v_cand, s_cand in clause:
                # Count how many currently-satisfied clauses become unsatisfied
                breaks = 0
                for cj in var_in_clauses[v_cand]:
                    if sat_count[cj] == 1:
                        # Check if this variable is the only satisfying literal
                        for vv, ss in clause_lits[cj]:
                            if vv == v_cand and assignment[vv] == ss:
                                breaks += 1
                                break
                if breaks < best_break:
                    best_break = breaks
                    best_var = v_cand
            v = best_var if best_var is not None else clause[0][0]
        
        # Flip variable v: update sat_count incrementally
        old_sign = assignment[v]
        new_sign = -old_sign
        assignment[v] = new_sign
        
        for cj in var_in_clauses[v]:
            # Find what sign this variable has in clause cj
            for vv, ss in clause_lits[cj]:
                if vv == v:
                    if old_sign == ss:
                        # Was satisfying, now not
                        sat_count[cj] -= 1
                        if sat_count[cj] == 0:
                            unsat_set.add(cj)
                    elif new_sign == ss:
                        # Was not satisfying, now is
                        sat_count[cj] += 1
                        if sat_count[cj] == 1 and cj in unsat_set:
                            unsat_set.discard(cj)
                    break
    
    return False, None, max_flips


def main():
    print("="*60)
    print("WalkSAT vs CDCL fixpoint depth at n=200 (optimized)")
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
    target_pairs = 30
    max_seeds = 300
    
    print(f"\nTarget: {target_pairs} paired instances at n={n}")
    print(f"CDCL budget: 300,000 conflicts")
    print(f"WalkSAT: 500,000 flips, noise=0.5\n")
    
    for seed in range(5000, 5000 + max_seeds):
        if solved_both >= target_pairs:
            break
            
        clauses = random_3sat(n, alpha, seed=seed)
        
        sat_cdcl, model_cdcl = solve_cdcl(clauses, n, budget=300000)
        
        if not sat_cdcl:
            cdcl_only_flag = False
            # Try WalkSAT anyway? No point if CDCL can't solve it
            neither += 1
            continue
        
        # WalkSAT: try a few random seeds
        sat_ws = False
        model_ws = None
        ws_flips = 0
        for ws_seed in range(seed*10, seed*10 + 5):
            sat_ws, model_ws, flips = walksat_solve(clauses, n, max_flips=500000, seed=ws_seed)
            ws_flips = flips
            if sat_ws:
                break
        
        if not sat_ws:
            cdcl_only += 1
            continue
        
        # Both solved - compute fixpoint depths
        d_cdcl = compute_fixpoint_depth(clauses, n, model_cdcl)
        d_ws = compute_fixpoint_depth(clauses, n, model_ws)
        
        cdcl_depths.append(d_cdcl)
        walksat_depths.append(d_ws)
        diffs.append(d_cdcl - d_ws)
        solved_both += 1
        
        elapsed = time.time() - t0
        print(f"  seed={seed}: CDCL d/n={d_cdcl:.4f}, WalkSAT d/n={d_ws:.4f}, "
              f"diff={d_cdcl-d_ws:.4f}, flips={ws_flips} [{solved_both}/{target_pairs}] "
              f"({elapsed:.0f}s)")
        sys.stdout.flush()
    
    elapsed = time.time() - t0
    
    if solved_both > 0:
        arr_cdcl = np.array(cdcl_depths)
        arr_ws = np.array(walksat_depths)
        arr_diff = np.array(diffs)
        
        print(f"\n{'='*60}")
        print(f"Results: {solved_both} paired instances at n={n}")
        print(f"CDCL mean d/n:    {arr_cdcl.mean():.4f} ± {arr_cdcl.std():.4f}")
        print(f"WalkSAT mean d/n: {arr_ws.mean():.4f} ± {arr_ws.std():.4f}")
        print(f"Mean diff:        {arr_diff.mean():.4f} ± {arr_diff.std():.4f}")
        print(f"Max |diff|:       {np.max(np.abs(arr_diff)):.4f}")
        print(f"Time: {elapsed:.1f}s")
        print(f"Seeds tried: cdcl_only={cdcl_only}, neither={neither}")
        
        RESULTS['n200_walksat'] = {
            'n': n,
            'alpha': alpha,
            'n_pairs': solved_both,
            'cdcl_depths': cdcl_depths,
            'walksat_depths': walksat_depths,
            'diffs': diffs,
            'mean_cdcl': float(arr_cdcl.mean()),
            'std_cdcl': float(arr_cdcl.std()),
            'mean_walksat': float(arr_ws.mean()),
            'std_walksat': float(arr_ws.std()),
            'mean_diff': float(arr_diff.mean()),
            'std_diff': float(arr_diff.std()),
            'cdcl_only': cdcl_only,
            'neither': neither,
            'time_seconds': elapsed
        }
        save()
    else:
        print(f"\nNo paired instances found in {max_seeds} attempts!")
        print(f"cdcl_only={cdcl_only}, neither={neither}")

if __name__ == '__main__':
    main()
