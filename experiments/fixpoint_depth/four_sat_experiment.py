#!/usr/bin/env python3
"""
4-SAT Fixpoint Depth Experiment
================================
Reviewer request: test Conjecture 4.1 (d/n ~ 1/k for k-SAT) with 4-SAT.

For 3-SAT at threshold: d/n ≈ 0.26 (our main result)
Conjecture predicts for 4-SAT: d/n should be smaller (approximately 1/4 ≈ 0.25
or related to 4-SAT clustering structure).

4-SAT threshold: alpha_c(4) ≈ 9.931 (Mertens et al. 2006)

We test at n=50, 75, 100 (small n due to 4-SAT hardness).
"""

import json, time, sys, os
import numpy as np
from pysat.solvers import Cadical153

RESULTS_FILE = os.path.join(os.path.dirname(__file__), 'four_sat_results.json')
RESULTS = {}

def save():
    with open(RESULTS_FILE, 'w') as f:
        json.dump(RESULTS, f, indent=2)
    print(f"  [Saved to {RESULTS_FILE}]")

def random_ksat(n, k, alpha, seed=None):
    """Generate random k-SAT instance at clause-to-variable ratio alpha."""
    rng = np.random.RandomState(seed)
    m = int(alpha * n)
    clauses = []
    for _ in range(m):
        vs = rng.choice(n, k, replace=False) + 1
        signs = rng.choice([-1, 1], k)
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

def solve_instance(clauses, n, budget=500000):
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


def main():
    print("="*60)
    print("4-SAT Fixpoint Depth Experiment")
    print("Testing Conjecture 4.1: d/n scaling with k")
    print("="*60)
    
    # 4-SAT threshold from Mertens et al. 2006
    alpha_4sat = 9.931
    
    # Also measure 3-SAT at same n for direct comparison
    alpha_3sat = 4.267
    
    configs = [
        (3, alpha_3sat, [50, 75, 100]),   # 3-SAT baseline
        (4, alpha_4sat, [50, 75, 100]),   # 4-SAT test
    ]
    
    all_results = {}
    
    for k, alpha, sizes in configs:
        print(f"\n{'='*60}")
        print(f"{k}-SAT at alpha={alpha}")
        print(f"{'='*60}")
        
        for n in sizes:
            depths = []
            solved = 0
            total = 0
            budget = 200000 if k == 3 else 1000000  # More budget for 4-SAT
            t0 = time.time()
            
            target_solved = 40  # aim for reasonable sample
            max_seeds = 300
            
            print(f"\n  n={n}, k={k}, alpha={alpha}, budget={budget}:")
            
            for seed in range(6000, 6000 + max_seeds):
                if solved >= target_solved:
                    break
                    
                total += 1
                clauses = random_ksat(n, k, alpha, seed=seed)
                
                sat, model, decisions = solve_instance(clauses, n, budget=budget)
                
                if sat:
                    d = compute_fixpoint_depth(clauses, n, model)
                    depths.append(d)
                    solved += 1
                    
                    if solved % 10 == 0:
                        print(f"    {solved}/{target_solved} solved, "
                              f"d/n={np.mean(depths):.4f}±{np.std(depths):.4f}")
                
                if time.time() - t0 > 600:  # 10 min per config
                    print(f"    Time limit after {total} instances")
                    break
            
            elapsed = time.time() - t0
            
            key = f"k{k}_n{n}"
            if depths:
                mean_d = np.mean(depths)
                std_d = np.std(depths)
                print(f"\n    RESULT: {k}-SAT n={n}: d/n = {mean_d:.4f} ± {std_d:.4f} "
                      f"({solved} instances, {elapsed:.1f}s)")
                
                all_results[key] = {
                    'k': k, 'n': n, 'alpha': alpha,
                    'solved': solved, 'total': total,
                    'depths': [float(x) for x in depths],
                    'mean_dn': float(mean_d),
                    'std_dn': float(std_d),
                    'elapsed_s': elapsed
                }
            else:
                print(f"\n    No instances solved for k={k}, n={n}")
                all_results[key] = {
                    'k': k, 'n': n, 'alpha': alpha,
                    'solved': 0, 'total': total,
                    'elapsed_s': elapsed
                }
    
    RESULTS['ksat_comparison'] = all_results
    
    # Summary comparison
    print(f"\n{'='*60}")
    print("SUMMARY: k-SAT Fixpoint Depth Comparison")
    print(f"{'='*60}")
    
    for key in sorted(all_results.keys()):
        r = all_results[key]
        if r['solved'] > 0:
            print(f"  {r['k']}-SAT n={r['n']:3d}: d/n = {r['mean_dn']:.4f} ± {r['std_dn']:.4f} "
                  f"({r['solved']} instances)")
        else:
            print(f"  {r['k']}-SAT n={r['n']:3d}: no solutions found")
    
    # Test conjecture
    print(f"\n  Conjecture 4.1 prediction: d/n decreases with k")
    for n in [50, 75, 100]:
        k3_key = f"k3_n{n}"
        k4_key = f"k4_n{n}"
        if k3_key in all_results and k4_key in all_results:
            r3 = all_results[k3_key]
            r4 = all_results[k4_key]
            if r3['solved'] > 0 and r4['solved'] > 0:
                ratio = r4['mean_dn'] / r3['mean_dn']
                print(f"  n={n}: 3-SAT d/n={r3['mean_dn']:.4f}, 4-SAT d/n={r4['mean_dn']:.4f}, "
                      f"ratio={ratio:.3f}")
    
    save()


if __name__ == '__main__':
    main()
