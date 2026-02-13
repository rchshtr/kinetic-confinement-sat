#!/usr/bin/env python3
"""
Extend depth decomposition (Table 5) to n=300, 400, 500.
Measures:
  (a) Fixpoint depth with correct satisfying assignment
  (b) Random assignment contradiction depth on SAT instances
  (c) Random assignment contradiction depth on UNSAT instances

Uses CaDiCaL 1.5.3 via PySAT, with increased conflict budgets at large n.
Outputs results to stderr (avoids nohup buffering) and saves JSON incrementally.
"""

import json, time, sys, os
import numpy as np
from pysat.solvers import Cadical153
from pysat.formula import CNF

RESULTS_FILE = os.path.join(os.path.dirname(__file__), "decomposition_extended_results.json")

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
    """Compute propagation fixpoint depth for a given assignment.
    Returns (decisions_needed/n, contradiction_frac_or_None)."""
    solver = Cadical153()
    for c in clauses:
        solver.add_clause(c)
    
    assumptions = []
    decisions_needed = 0
    
    for i in range(n):
        var = i + 1
        lit = var if assignment[i] > 0 else -var
        
        status, propagated = solver.propagate(assumptions=assumptions)
        if not status:
            solver.delete()
            return decisions_needed / n, i / n
        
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
    return decisions_needed / n, None

def run_decomposition(n, budget, n_instances=50, seed_base=7000):
    """Run decomposition experiment for a given n."""
    log(f"\n=== Decomposition n={n}, budget={budget}, instances={n_instances} ===")
    alpha = 4.26
    
    sat_correct_depths = []
    sat_random_depths = []  # contradiction depth with random assignment on SAT instances
    unsat_random_depths = []  # contradiction depth with random assignment on UNSAT instances
    
    solved_sat = 0
    solved_unsat = 0
    budget_exceeded = 0
    
    t0 = time.time()
    
    for i in range(n_instances):
        seed = seed_base + i
        clauses = random_3sat(n, alpha, seed)
        
        # Solve with budget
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
            
            # (a) Correct assignment depth
            depth, _ = compute_fixpoint_depth(clauses, n, assignment)
            sat_correct_depths.append(depth)
            
            # (b) Random assignment contradiction depth on SAT instance
            rng = np.random.RandomState(seed + 10000)
            random_assign = rng.choice([-1, 1], n).tolist()
            _, contra_frac = compute_fixpoint_depth(clauses, n, random_assign)
            if contra_frac is not None:
                sat_random_depths.append(contra_frac)
            
            solved_sat += 1
            
        elif result is False:
            solver.delete()
            
            # (c) Random assignment contradiction depth on UNSAT instance
            rng = np.random.RandomState(seed + 10000)
            random_assign = rng.choice([-1, 1], n).tolist()
            _, contra_frac = compute_fixpoint_depth(clauses, n, random_assign)
            if contra_frac is not None:
                unsat_random_depths.append(contra_frac)
            
            solved_unsat += 1
        else:
            solver.delete()
            budget_exceeded += 1
            
            # Still measure random contradiction depth (budget doesn't affect this)
            rng = np.random.RandomState(seed + 10000)
            random_assign = rng.choice([-1, 1], n).tolist()
            _, contra_frac = compute_fixpoint_depth(clauses, n, random_assign)
            # We count these with UNSAT since we can't get correct assignment
            # Actually, keep separate - these are unknown-status instances
        
        if (i + 1) % 10 == 0:
            elapsed = time.time() - t0
            log(f"  n={n}: {i+1}/{n_instances} done, SAT={solved_sat}, UNSAT={solved_unsat}, exceeded={budget_exceeded}, {elapsed:.0f}s")
    
    elapsed = time.time() - t0
    
    result = {
        'n': n,
        'budget': budget,
        'n_instances': n_instances,
        'solved_sat': solved_sat,
        'solved_unsat': solved_unsat,
        'budget_exceeded': budget_exceeded,
        'sat_correct_depths': sat_correct_depths,
        'sat_random_depths': sat_random_depths,
        'unsat_random_depths': unsat_random_depths,
        'elapsed_s': elapsed,
    }
    
    if sat_correct_depths:
        result['mean_correct'] = float(np.mean(sat_correct_depths))
        result['std_correct'] = float(np.std(sat_correct_depths))
    if sat_random_depths:
        result['mean_sat_random'] = float(np.mean(sat_random_depths))
        result['std_sat_random'] = float(np.std(sat_random_depths))
    if unsat_random_depths:
        result['mean_unsat_random'] = float(np.mean(unsat_random_depths))
        result['std_unsat_random'] = float(np.std(unsat_random_depths))
    
    log(f"\n--- Results for n={n} ---")
    if sat_correct_depths:
        log(f"  SAT correct depth:     {result['mean_correct']:.4f} ± {result['std_correct']:.4f} ({len(sat_correct_depths)} instances)")
    if sat_random_depths:
        log(f"  SAT random contra:     {result['mean_sat_random']:.4f} ± {result['std_sat_random']:.4f} ({len(sat_random_depths)} instances)")
    if unsat_random_depths:
        log(f"  UNSAT random contra:   {result['mean_unsat_random']:.4f} ± {result['std_unsat_random']:.4f} ({len(unsat_random_depths)} instances)")
    if sat_correct_depths and sat_random_depths:
        nav = result['mean_correct'] - result['mean_sat_random']
        log(f"  Navigation component:  {nav:.4f}")
        log(f"  Structural baseline:   ~{result['mean_sat_random']:.3f}")
    
    return result


def main():
    all_results = {}
    
    # Load existing results if any
    if os.path.exists(RESULTS_FILE):
        with open(RESULTS_FILE) as f:
            all_results = json.load(f)
    
    configs = [
        # (n, budget, n_instances, seed_base)
        (300, 200_000, 80, 7000),   # more instances than original 50 to get decent SAT count
        (400, 300_000, 100, 8000),  # need more attempts since fewer solve
        (500, 400_000, 100, 9000),  # even more budget
    ]
    
    for n, budget, n_inst, seed_base in configs:
        key = f"n{n}"
        if key in all_results:
            log(f"Skipping n={n} (already in results)")
            continue
        
        result = run_decomposition(n, budget, n_inst, seed_base)
        all_results[key] = result
        
        # Save incrementally
        with open(RESULTS_FILE, 'w') as f:
            json.dump(all_results, f, indent=2)
        log(f"Saved results for n={n}")
    
    log("\n=== ALL DONE ===")
    for key in sorted(all_results.keys()):
        r = all_results[key]
        log(f"n={r['n']}: correct={r.get('mean_correct','N/A')}, sat_random={r.get('mean_sat_random','N/A')}, unsat_random={r.get('mean_unsat_random','N/A')}")


if __name__ == '__main__':
    main()
