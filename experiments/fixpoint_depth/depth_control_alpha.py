#!/usr/bin/env python3
"""
Control experiment: depth ratio at alpha=3.5 (easy 3-SAT) vs alpha=4.26 (threshold).
Tests whether depth/n ~ 0.25 is specific to the threshold or a generic 3-SAT property.
"""
import random, numpy as np, json, sys

def generate_3sat(n, alpha, seed):
    random.seed(seed)
    m = int(alpha * n)
    clauses = []
    for _ in range(m):
        vs = random.sample(range(1, n+1), 3)
        clause = [v if random.random() < 0.5 else -v for v in vs]
        clauses.append(clause)
    return clauses

def measure_depth(clauses, n, solver_name, budget=50000):
    from pysat.solvers import Solver
    s = Solver(name=solver_name, bootstrap_with=clauses)
    s.conf_budget(budget)
    status = s.solve_limited()
    if status is None or status == False:
        result = 'BUDGET' if status is None else 'UNSAT'
        s.delete()
        return None, None, result
    model = s.get_model()
    decisions = s.accum_stats().get('decisions', 0)
    s.delete()

    s2 = Solver(name=solver_name, bootstrap_with=clauses)
    assignment = {abs(l): l for l in model}
    assumptions = []
    n_decisions = 0
    for var in range(1, n+1):
        lit = assignment[var]
        _, propagated = s2.propagate(assumptions=assumptions)
        prop_vars = set(abs(l) for l in propagated)
        if var not in prop_vars:
            n_decisions += 1
        assumptions.append(lit)
    s2.delete()
    return n_decisions / n, decisions, 'SAT'

# Flush output after each print
print = lambda *a, **k: (sys.stdout.write(' '.join(str(x) for x in a) + k.get('end', '\n')), sys.stdout.flush())

print("=" * 70)
print("DEPTH RATIO CONTROL: alpha=3.5 vs alpha=4.0 vs alpha=4.26 (pure 3-SAT)")
print("=" * 70)

solver = 'cd153'  # CaDiCaL
N_INST = 50

for n in [100, 200, 300]:
    print(f"\n--- n={n} ---")
    for alpha in [3.5, 4.0, 4.26]:
        depths = []
        decs_list = []
        counts = {'SAT': 0, 'UNSAT': 0, 'BUDGET': 0}
        
        for i in range(N_INST):
            clauses = generate_3sat(n, alpha, seed=1000+i)
            d, dec, status = measure_depth(clauses, n, solver)
            counts[status] += 1
            if d is not None:
                depths.append(d)
                decs_list.append(dec)
        
        if depths:
            print(f"  alpha={alpha:.2f}: depth/n={np.mean(depths):.4f}+/-{np.std(depths):.4f}  "
                  f"SAT={counts['SAT']} UNSAT={counts['UNSAT']} OVER={counts['BUDGET']}  "
                  f"decisions={np.mean(decs_list):.0f}")
        else:
            print(f"  alpha={alpha:.2f}: NO SAT instances  "
                  f"UNSAT={counts['UNSAT']} OVER={counts['BUDGET']}")

print("\n" + "=" * 70)
print("DONE")
