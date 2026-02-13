#!/usr/bin/env python3
"""
Depth Scaling Experiment for (2+ε)-SAT
=======================================
Measures "propagation fixpoint depth" — the number of variables that require
explicit decisions before BCP (unit propagation) determines all remaining
variables. This is a solver-independent structural property of the formula.

Metric: Given a satisfying assignment, process variables in natural order.
For each unassigned variable, add the model's assignment as an assumption
and run BCP. Count how many explicit assumptions are needed before all
variables are determined. The ratio depth/n characterizes the problem.

If depth/n ≈ 0.49 across sizes (n=100,200,300) and solvers, this validates
that the "shallow confinement" at ~0.49n is a robust structural property.
"""

import json
import time
import sys
import numpy as np
from pysat.formula import CNF
from pysat.solvers import Glucose3, Minisat22, Cadical153


# ─── Instance Generation ───────────────────────────────────────────────

def generate_2epsilon_sat(n: int, epsilon: float, alpha: float = 4.26, seed: int = 0) -> CNF:
    """Generate (2+ε)-SAT instance: fraction ε of clauses are 3-literal, rest 2-literal."""
    rng = np.random.RandomState(seed)
    m = int(alpha * n)
    cnf = CNF()
    for _ in range(m):
        if rng.random() < epsilon:
            k = 3
        else:
            k = 2
        variables = rng.choice(n, size=k, replace=False) + 1
        signs = rng.choice([1, -1], size=k)
        clause = [int(s * v) for s, v in zip(signs, variables)]
        cnf.append(clause)
    return cnf


# ─── Propagation Depth Measurement ─────────────────────────────────────

def measure_propagation_depth(solver_class, cnf, model):
    """
    Measure how many variables need explicit decisions before BCP fixes everything.
    
    Given a satisfying model, iterate variables 1..n in natural order.
    For each variable not yet determined by BCP, add the model's assignment
    as an assumption and re-propagate. The count of explicit assumptions
    = propagation fixpoint depth.
    
    Returns: (depth, depth_ratio, propagation_trace)
    """
    n = cnf.nv
    # Build model lookup: var -> literal (e.g., 3 or -3)
    model_map = {}
    for lit in model:
        model_map[abs(lit)] = lit
    
    solver = solver_class()
    solver.append_formula(cnf.clauses)
    
    assumptions = []
    determined = set()  # variables determined by BCP
    depth = 0
    trace = []  # (variable, was_propagated)
    
    for var in range(1, n + 1):
        if var in determined:
            trace.append((var, True))  # was propagated by BCP
            continue
        
        # This variable needs an explicit decision
        lit = model_map.get(var, var)  # use model polarity
        assumptions.append(lit)
        depth += 1
        determined.add(var)
        trace.append((var, False))  # needed explicit decision
        
        # Run BCP with current assumptions
        ok, propagated = solver.propagate(assumptions=assumptions)
        
        if not ok:
            # Conflict with model assignments — shouldn't happen
            solver.delete()
            return depth, depth / n, None
        
        # Mark all propagated variables as determined
        for p in propagated:
            determined.add(abs(p))
        
        if len(determined) >= n:
            break
    
    solver.delete()
    
    # Count how many were propagated vs decided
    n_propagated = sum(1 for _, was_prop in trace if was_prop)
    
    return depth, depth / n, {
        'n_decided': depth,
        'n_propagated': n_propagated,
        'n_total': n,
        'bcp_fraction': n_propagated / n
    }


# ─── CDCL Stats Collection ─────────────────────────────────────────────

def solve_and_collect_stats(solver_class, cnf):
    """Solve instance with CDCL and collect statistics."""
    solver = solver_class()
    solver.append_formula(cnf.clauses)
    
    t0 = time.time()
    result = solver.solve()
    t1 = time.time()
    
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
        'model': model
    }


# ─── Validation Test ───────────────────────────────────────────────────

def validate_approach():
    """Quick validation that propagate() works correctly."""
    print("=" * 60)
    print("VALIDATION: Testing propagate() on small instance")
    print("=" * 60)
    
    # Use lower density to ensure SAT for validation
    cnf = generate_2epsilon_sat(50, epsilon=0.9, alpha=3.0, seed=42)
    
    any_sat = False
    for name, solver_class in [("Glucose3", Glucose3), ("Minisat22", Minisat22), ("Cadical153", Cadical153)]:
        s = solver_class()
        s.append_formula(cnf.clauses)
        result = s.solve()
        model = s.get_model() if result else None
        stats = s.accum_stats()
        s.delete()
        
        if not result:
            print(f"  {name}: UNSAT (skipping)")
            continue
        
        any_sat = True
        depth, ratio, info = measure_propagation_depth(solver_class, cnf, model)
        print(f"  {name}: SAT, depth={depth}/{50} = {ratio:.3f}, "
              f"BCP determined {info['n_propagated']}/{50} vars, "
              f"CDCL decisions={stats['decisions']}")
    
    if not any_sat:
        print("  WARNING: All UNSAT in validation. Trying easier instance...")
        cnf = generate_2epsilon_sat(50, epsilon=0.5, alpha=2.0, seed=42)
        s = Glucose3()
        s.append_formula(cnf.clauses)
        assert s.solve(), "Still UNSAT — something is wrong"
        model = s.get_model()
        s.delete()
        depth, ratio, info = measure_propagation_depth(Glucose3, cnf, model)
        print(f"  Glucose3 (easy): depth={depth}/50 = {ratio:.3f}")
    
    # Test repeatability: same solver, same model → same depth
    s = Glucose3()
    s.append_formula(cnf.clauses)
    if s.solve():
        model = s.get_model()
        s.delete()
        d1, r1, _ = measure_propagation_depth(Glucose3, cnf, model)
        d2, r2, _ = measure_propagation_depth(Glucose3, cnf, model)
        assert d1 == d2, "Depth measurement not repeatable!"
        print(f"  Repeatability: OK (depth={d1} both times)")
    else:
        s.delete()
        print("  Repeatability: skipped (UNSAT)")
    
    print()
    return True


# ─── Main Experiment ───────────────────────────────────────────────────

def run_experiment():
    """Run the full depth scaling experiment."""
    
    # Parameters
    sizes = [100, 200, 300]
    epsilons = [0.85, 0.90, 0.95, 0.98, 1.00]
    instances_per_config = 50
    alpha = 4.26
    seed_base = 42
    
    solvers = {
        'Glucose3': Glucose3,
        'Minisat22': Minisat22,
        'Cadical153': Cadical153
    }
    
    results = []
    total = len(sizes) * len(epsilons) * instances_per_config
    count = 0
    
    print("=" * 70)
    print("DEPTH SCALING EXPERIMENT")
    print(f"Sizes: {sizes}, Epsilons: {epsilons}")
    print(f"Instances per config: {instances_per_config}")
    print(f"Solvers: {list(solvers.keys())}")
    print(f"Total instances: {total}")
    print("=" * 70)
    
    t_start = time.time()
    
    for n in sizes:
        for eps in epsilons:
            sat_count = {s: 0 for s in solvers}
            depth_sums = {s: [] for s in solvers}
            decision_sums = {s: [] for s in solvers}
            
            for inst_id in range(instances_per_config):
                seed = seed_base * 10000 + n * 1000 + int(eps * 100) + inst_id
                cnf = generate_2epsilon_sat(n, eps, alpha=alpha, seed=seed)
                
                for solver_name, solver_class in solvers.items():
                    # Solve and get stats
                    solve_result = solve_and_collect_stats(solver_class, cnf)
                    
                    record = {
                        'n': n,
                        'epsilon': eps,
                        'instance_id': inst_id,
                        'seed': seed,
                        'solver': solver_name,
                        'sat': solve_result['sat'],
                        'decisions': solve_result['decisions'],
                        'propagations': solve_result['propagations'],
                        'conflicts': solve_result['conflicts'],
                        'restarts': solve_result['restarts'],
                        'solve_time': solve_result['solve_time'],
                        'prop_depth': None,
                        'prop_depth_ratio': None,
                        'bcp_fraction': None
                    }
                    
                    if solve_result['sat'] and solve_result['model']:
                        depth, ratio, info = measure_propagation_depth(
                            solver_class, cnf, solve_result['model']
                        )
                        record['prop_depth'] = depth
                        record['prop_depth_ratio'] = ratio
                        record['bcp_fraction'] = info['bcp_fraction'] if info else None
                        
                        sat_count[solver_name] += 1
                        depth_sums[solver_name].append(ratio)
                        decision_sums[solver_name].append(solve_result['decisions'])
                    
                    results.append(record)
                
                count += 1
            
            # Progress report per (n, epsilon) block
            elapsed = time.time() - t_start
            rate = count / elapsed if elapsed > 0 else 0
            remaining = (total - count) / rate if rate > 0 else 0
            
            print(f"\n  n={n}, ε={eps:.2f}  [{count}/{total}]  "
                  f"({elapsed:.0f}s elapsed, ~{remaining:.0f}s remaining)")
            for sname in solvers:
                if depth_sums[sname]:
                    mean_r = np.mean(depth_sums[sname])
                    std_r = np.std(depth_sums[sname])
                    mean_d = np.mean(decision_sums[sname])
                    print(f"    {sname:12s}: SAT={sat_count[sname]:3d}/{instances_per_config}  "
                          f"depth/n={mean_r:.4f}±{std_r:.4f}  "
                          f"decisions={mean_d:.1f}")
                else:
                    print(f"    {sname:12s}: SAT=  0/{instances_per_config}  (all UNSAT)")
    
    # Save results
    output = {
        'configuration': {
            'sizes': sizes,
            'epsilons': epsilons,
            'instances_per_config': instances_per_config,
            'alpha': alpha,
            'seed_base': seed_base,
            'solvers': list(solvers.keys()),
            'metric': 'propagation_fixpoint_depth',
            'description': (
                'Propagation fixpoint depth: number of variables requiring '
                'explicit decisions before BCP determines all remaining variables. '
                'Uses the satisfying assignment to guide decision polarity, '
                'variables processed in natural order 1..n.'
            )
        },
        'results': results,
        'timestamp': time.strftime('%Y-%m-%d %H:%M:%S')
    }
    
    outfile = '/Users/rchshtr/Work/entelec-paper/papers/sat/figures/depth_scaling_results.json'
    with open(outfile, 'w') as f:
        json.dump(output, f, indent=2)
    print(f"\n\nResults saved to {outfile}")
    
    # Print summary table
    print_summary(results, sizes, epsilons, list(solvers.keys()))
    
    return results


def print_summary(results, sizes, epsilons, solver_names):
    """Print summary table of depth/n ratios."""
    print("\n" + "=" * 70)
    print("SUMMARY: Propagation Depth / n ratio")
    print("=" * 70)
    
    for sname in solver_names:
        print(f"\n  {sname}:")
        print(f"  {'ε':>6s}", end="")
        for n in sizes:
            print(f"  {'n='+str(n):>14s}", end="")
        print()
        print(f"  {'─'*6}", end="")
        for n in sizes:
            print(f"  {'─'*14}", end="")
        print()
        
        for eps in epsilons:
            print(f"  {eps:6.2f}", end="")
            for n in sizes:
                vals = [r['prop_depth_ratio'] for r in results
                        if r['n'] == n and r['epsilon'] == eps 
                        and r['solver'] == sname and r['prop_depth_ratio'] is not None]
                if vals:
                    mean = np.mean(vals)
                    std = np.std(vals)
                    print(f"  {mean:.4f}±{std:.4f}", end="")
                else:
                    print(f"  {'N/A':>14s}", end="")
            print()
    
    # Key result: depth/n at ε=1.0 across sizes
    print("\n" + "=" * 70)
    print("KEY RESULT: depth/n at ε=1.0 (pure 3-SAT at threshold)")
    print("=" * 70)
    for sname in solver_names:
        for n in sizes:
            vals = [r['prop_depth_ratio'] for r in results
                    if r['n'] == n and r['epsilon'] == 1.0
                    and r['solver'] == sname and r['prop_depth_ratio'] is not None]
            if vals:
                mean = np.mean(vals)
                std = np.std(vals)
                n_sat = len(vals)
                print(f"  {sname:12s}  n={n:3d}:  depth/n = {mean:.4f} ± {std:.4f}  "
                      f"(SAT: {n_sat}/50)")
    
    # Decisions comparison
    print("\n" + "=" * 70)
    print("DECISIONS at ε=1.0 (should show explosion)")
    print("=" * 70)
    for sname in solver_names:
        for n in sizes:
            vals_10 = [r['decisions'] for r in results
                       if r['n'] == n and r['epsilon'] == 1.0
                       and r['solver'] == sname and r['sat']]
            vals_85 = [r['decisions'] for r in results
                       if r['n'] == n and r['epsilon'] == 0.85
                       and r['solver'] == sname and r['sat']]
            if vals_10 and vals_85:
                ratio = np.mean(vals_10) / max(1, np.mean(vals_85))
                print(f"  {sname:12s}  n={n:3d}:  "
                      f"ε=0.85: {np.mean(vals_85):.1f}  "
                      f"ε=1.0: {np.mean(vals_10):.1f}  "
                      f"ratio: {ratio:.1f}×")


# ─── Entry Point ───────────────────────────────────────────────────────

if __name__ == '__main__':
    print("Depth Scaling Experiment for (2+ε)-SAT")
    print("Measuring propagation fixpoint depth across sizes and solvers\n")
    
    # Validate first
    if not validate_approach():
        print("VALIDATION FAILED — aborting")
        sys.exit(1)
    
    # Run full experiment
    run_experiment()
