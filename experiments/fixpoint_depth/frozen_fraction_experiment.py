#!/usr/bin/env python3
"""
Experiment 1: Frozen Fraction vs Propagation Fixpoint Depth

The frozen fraction (from statistical physics) = fraction of variables that take 
the same value in ALL solutions within a cluster. We approximate this by:
1. Finding multiple satisfying assignments via blocking clause enumeration
2. Computing the fraction of variables that are identical across all found solutions
3. Comparing to propagation fixpoint depth (fraction needing explicit decisions)

If frozen_fraction ≈ 1 - fixpoint_depth, they're measuring the same thing.
If they diverge, fixpoint depth is a genuinely distinct measurement.

Also computes: "backbone fraction" = variables fixed across ALL solutions found
(not just within a cluster).
"""

import json, time, sys
import numpy as np
from pysat.solvers import Cadical153, Minisat22
from pysat.formula import CNF

def random_3sat(n, alpha, seed=None):
    rng = np.random.RandomState(seed)
    m = int(alpha * n)
    clauses = []
    for _ in range(m):
        vs = rng.choice(n, 3, replace=False) + 1
        signs = rng.choice([-1, 1], 3)
        clauses.append((vs * signs).tolist())
    return clauses

def find_multiple_solutions(clauses, n, max_solutions=50, budget=50000):
    """Find multiple satisfying assignments via blocking clauses."""
    solutions = []
    cnf = CNF()
    for c in clauses:
        cnf.append(c)
    
    solver = Cadical153()
    for c in cnf.clauses:
        solver.add_clause(c)
    solver.conf_budget(budget)
    
    for _ in range(max_solutions):
        result = solver.solve_limited()
        if result is True:
            model = solver.get_model()
            solutions.append(model)
            # Add blocking clause: at least one variable must differ
            blocking = [-lit for lit in model]
            solver.add_clause(blocking)
        else:
            break
    
    solver.delete()
    return solutions

def compute_frozen_fraction(solutions, n):
    """
    Compute frozen fraction = fraction of variables with same value across ALL solutions.
    This approximates the backbone (variables fixed in all solutions).
    """
    if len(solutions) < 2:
        return None, None, None
    
    # Convert to numpy array: rows = solutions, cols = variables
    # solutions[i] is a list of literals like [1, -2, 3, ...]
    # Convert to +1/-1 assignments indexed by variable
    arr = np.zeros((len(solutions), n), dtype=int)
    for i, sol in enumerate(solutions):
        for lit in sol:
            var = abs(lit) - 1
            if var < n:
                arr[i, var] = 1 if lit > 0 else -1
    
    # A variable is "frozen" if all solutions agree on its value
    frozen = np.all(arr == arr[0:1, :], axis=0)
    frozen_fraction = np.mean(frozen)
    
    # Also compute per-variable agreement rate
    # For each variable, what fraction of solution pairs agree?
    agreement = np.mean(arr == arr[0:1, :], axis=0)  # agreement with first solution
    mean_agreement = np.mean(agreement)
    
    # Pairwise Hamming distances between solutions
    n_sols = len(solutions)
    distances = []
    for i in range(min(n_sols, 20)):
        for j in range(i+1, min(n_sols, 20)):
            dist = np.mean(arr[i] != arr[j])
            distances.append(dist)
    mean_hamming = np.mean(distances) if distances else None
    
    return frozen_fraction, mean_agreement, mean_hamming

def compute_fixpoint_depth(clauses, n, solution, solver_class=Cadical153):
    """Compute propagation fixpoint depth for a given instance and solution."""
    solver = solver_class()
    for c in clauses:
        solver.add_clause(c)
    
    assumptions = []
    decisions_needed = 0
    
    for i in range(n):
        var = i + 1
        lit = var if solution[i] > 0 else -var
        
        # Check if BCP already determines this variable
        status, propagated = solver.propagate(assumptions=assumptions)
        propagated_vars = set(abs(p) for p in propagated)
        
        if var in propagated_vars:
            # BCP already determined this variable
            # Find the correct literal from propagated
            for p in propagated:
                if abs(p) == var:
                    assumptions.append(p)
                    break
        else:
            # Need an explicit decision
            decisions_needed += 1
            assumptions.append(lit)
    
    solver.delete()
    return decisions_needed / n

print("=" * 70)
print("FROZEN FRACTION vs PROPAGATION FIXPOINT DEPTH")
print("=" * 70)

results = {}

for n in [50, 100, 200]:
    for alpha in [3.5, 4.26]:
        label = f"n={n}_alpha={alpha}"
        print(f"\n--- {label} ---")
        sys.stdout.flush()
        
        instance_results = []
        for seed in range(30):
            clauses = random_3sat(n, alpha, seed=seed)
            
            # Find multiple solutions
            solutions = find_multiple_solutions(clauses, n, max_solutions=100, budget=100000)
            n_solutions = len(solutions)
            
            if n_solutions == 0:
                continue
            
            # Compute fixpoint depth using first solution
            first_sol_arr = [0] * n
            for lit in solutions[0]:
                var = abs(lit) - 1
                if var < n:
                    first_sol_arr[var] = 1 if lit > 0 else -1
            
            fixpoint_depth = compute_fixpoint_depth(clauses, n, first_sol_arr)
            
            # Compute frozen fraction
            frozen_frac, mean_agree, mean_hamming = compute_frozen_fraction(solutions, n)
            
            instance_results.append({
                'seed': seed,
                'n_solutions': n_solutions,
                'fixpoint_depth': fixpoint_depth,
                'frozen_fraction': frozen_frac,
                'mean_agreement': mean_agree,
                'mean_hamming': mean_hamming,
            })
            
            frozen_str = f"{frozen_frac:.3f}" if frozen_frac is not None else "N/A"
            hamming_str = f"{mean_hamming:.3f}" if mean_hamming is not None else "N/A"
            print(f"  seed={seed}: sols={n_solutions} fixpoint_d={fixpoint_depth:.3f} "
                  f"frozen={frozen_str} hamming={hamming_str}")
            sys.stdout.flush()
        
        if instance_results:
            fp_depths = [r['fixpoint_depth'] for r in instance_results]
            frozen_fracs = [r['frozen_fraction'] for r in instance_results if r['frozen_fraction'] is not None]
            n_sols_list = [r['n_solutions'] for r in instance_results]
            hamming_list = [r['mean_hamming'] for r in instance_results if r['mean_hamming'] is not None]
            
            print(f"  SUMMARY: fixpoint_depth={np.mean(fp_depths):.3f}+/-{np.std(fp_depths):.3f}")
            if frozen_fracs:
                print(f"           frozen_fraction={np.mean(frozen_fracs):.3f}+/-{np.std(frozen_fracs):.3f}")
                print(f"           1-frozen (unfrozen)={1-np.mean(frozen_fracs):.3f}")
                print(f"           fixpoint - (1-frozen) = {np.mean(fp_depths)-(1-np.mean(frozen_fracs)):.3f}")
            if hamming_list:
                print(f"           mean_hamming={np.mean(hamming_list):.3f}+/-{np.std(hamming_list):.3f}")
            print(f"           solutions_found={np.mean(n_sols_list):.0f}+/-{np.std(n_sols_list):.0f}")
        
        results[label] = instance_results

# Save
with open('frozen_fraction_results.json', 'w') as f:
    json.dump(results, f, indent=2, default=str)

print("\n" + "=" * 70)
print("KEY COMPARISON")
print("=" * 70)
print("\nIf fixpoint_depth ≈ 1 - frozen_fraction, they measure the same thing.")
print("If they diverge, fixpoint depth captures something distinct.\n")

for key in sorted(results.keys()):
    data = results[key]
    if not data:
        continue
    fp = np.mean([r['fixpoint_depth'] for r in data])
    frozen_vals = [r['frozen_fraction'] for r in data if r['frozen_fraction'] is not None]
    if frozen_vals:
        fr = np.mean(frozen_vals)
        unfrozen = 1 - fr
        diff = fp - unfrozen
        print(f"  {key}: fixpoint_d={fp:.3f}  unfrozen={unfrozen:.3f}  diff={diff:+.3f}")
    else:
        print(f"  {key}: fixpoint_d={fp:.3f}  (no frozen data)")

print("\nResults saved to frozen_fraction_results.json")
