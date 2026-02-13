#!/usr/bin/env python3
"""
Variable Ordering Variance Experiment
Addresses Reviewer Weakness 5: Does the depth decomposition depend on variable ordering?

For each SAT instance, we measure:
1. Fixpoint depth with correct assignment under MULTIPLE random variable orderings
2. Random assignment contradiction depth under MULTIPLE random variable orderings

If variance across orderings is small relative to variance across instances,
the measurement is robust to ordering choice.
"""

import json
import sys
import numpy as np
from pysat.solvers import Cadical153
from pysat.formula import CNF

def random_3sat(n, alpha, seed=42):
    rng = np.random.RandomState(seed)
    m = int(alpha * n)
    clauses = []
    for _ in range(m):
        vars = rng.choice(n, size=3, replace=False) + 1
        signs = rng.choice([-1, 1], size=3)
        clauses.append([int(v * s) for v, s in zip(vars, signs)])
    return clauses

def compute_fixpoint_depth_ordered(clauses, n, assignment, var_order):
    """Compute fixpoint depth with a specific variable ordering."""
    solver = Cadical153()
    for c in clauses:
        solver.add_clause(c)
    
    assumptions = []
    decisions = 0
    
    for idx in var_order:
        v = int(idx) + 1  # 1-indexed
        val = assignment[int(idx)]
        lit = v if val == 1 else -v
        
        # Check if already propagated
        status, propagated = solver.propagate(assumptions=[int(a) for a in assumptions])
        if not status:
            solver.delete()
            return decisions / n, True  # contradiction
        
        propagated_vars = set(abs(p) for p in propagated)
        if v in propagated_vars:
            continue
        
        assumptions.append(lit)
        decisions += 1
    
    solver.delete()
    return decisions / n, False

def compute_random_contradiction_depth_ordered(clauses, n, var_order, rng):
    """Measure contradiction depth for random assignment with specific variable ordering."""
    solver = Cadical153()
    for c in clauses:
        solver.add_clause(c)
    
    # Generate random assignment
    random_assign = rng.choice([-1, 1], size=n)
    
    assumptions = []
    assigned = 0
    
    for idx in var_order:
        v = int(idx) + 1
        val = int(random_assign[int(idx)])
        lit = v if val == 1 else -v
        
        status, propagated = solver.propagate(assumptions=[int(a) for a in assumptions])
        if not status:
            solver.delete()
            return assigned / n
        
        propagated_vars = set(abs(p) for p in propagated)
        if v in propagated_vars:
            continue
        
        assumptions.append(lit)
        assigned += 1
        
        # Check for contradiction after adding
        status2, _ = solver.propagate(assumptions=[int(a) for a in assumptions])
        if not status2:
            solver.delete()
            return assigned / n
    
    solver.delete()
    return assigned / n

print("=" * 70)
print("VARIABLE ORDERING VARIANCE EXPERIMENT")
print("=" * 70)
sys.stdout.flush()

n = 100
alpha = 4.26
n_orderings = 10
n_instances = 50

results = {
    'correct_depth': [],      # list of (instance_seed, [depth_per_ordering])
    'random_contradiction': [] # list of (instance_seed, [depth_per_ordering])
}

rng_main = np.random.RandomState(999)

print(f"\nn={n}, alpha={alpha}, {n_orderings} orderings per instance, {n_instances} seeds")
print()

sat_count = 0
for seed in range(n_instances):
    clauses = random_3sat(n, alpha, seed=seed)
    
    # Solve
    solver = Cadical153()
    for c in clauses:
        solver.add_clause(c)
    solver.conf_budget(50000)
    result = solver.solve_limited()
    
    if result is not True:
        solver.delete()
        continue
    
    model = solver.get_model()
    assignment = [0] * n
    for lit in model:
        v = abs(lit) - 1
        if v < n:
            assignment[v] = 1 if lit > 0 else -1
    solver.delete()
    
    sat_count += 1
    
    # Measure fixpoint depth under multiple orderings
    correct_depths = []
    random_depths = []
    
    for oi in range(n_orderings):
        order = rng_main.permutation(n)
        
        depth, _ = compute_fixpoint_depth_ordered(clauses, n, assignment, order)
        correct_depths.append(depth)
        
        rng_rand = np.random.RandomState(seed * 1000 + oi)
        rdepth = compute_random_contradiction_depth_ordered(clauses, n, order, rng_rand)
        random_depths.append(rdepth)
    
    results['correct_depth'].append({
        'seed': seed,
        'depths': correct_depths,
        'mean': float(np.mean(correct_depths)),
        'std': float(np.std(correct_depths))
    })
    results['random_contradiction'].append({
        'seed': seed,
        'depths': random_depths,
        'mean': float(np.mean(random_depths)),
        'std': float(np.std(random_depths))
    })
    
    if sat_count <= 5 or sat_count % 10 == 0:
        print(f"  seed={seed}: correct depth = {np.mean(correct_depths):.3f} +/- {np.std(correct_depths):.3f} "
              f"(range {np.min(correct_depths):.3f}-{np.max(correct_depths):.3f}), "
              f"random = {np.mean(random_depths):.3f} +/- {np.std(random_depths):.3f}")
        sys.stdout.flush()

print(f"\n{sat_count} SAT instances analyzed")

# Summary statistics
all_correct_means = [r['mean'] for r in results['correct_depth']]
all_correct_stds = [r['std'] for r in results['correct_depth']]
all_random_means = [r['mean'] for r in results['random_contradiction']]
all_random_stds = [r['std'] for r in results['random_contradiction']]

print(f"\n--- CORRECT ASSIGNMENT DEPTH ---")
print(f"  Mean across instances: {np.mean(all_correct_means):.4f}")
print(f"  Std across instances:  {np.std(all_correct_means):.4f}")
print(f"  Mean within-instance std (ordering variance): {np.mean(all_correct_stds):.4f}")
print(f"  Max within-instance std: {np.max(all_correct_stds):.4f}")
print(f"  Ratio (between-instance / within-instance): {np.std(all_correct_means)/np.mean(all_correct_stds):.1f}x")

print(f"\n--- RANDOM ASSIGNMENT CONTRADICTION DEPTH ---")
print(f"  Mean across instances: {np.mean(all_random_means):.4f}")
print(f"  Std across instances:  {np.std(all_random_means):.4f}")
print(f"  Mean within-instance std (ordering variance): {np.mean(all_random_stds):.4f}")
print(f"  Max within-instance std: {np.max(all_random_stds):.4f}")
print(f"  Ratio (between-instance / within-instance): {np.std(all_random_means)/np.mean(all_random_stds):.1f}x" if np.mean(all_random_stds) > 0 else "  Ratio: N/A")

# Save
with open('ordering_variance_results.json', 'w') as f:
    json.dump(results, f, indent=2)

print("\nResults saved to ordering_variance_results.json")
print("DONE")
