#!/usr/bin/env python3
"""
Reviewer Question Experiments
==============================
Q1: Survey propagation marginals for frozen-fraction estimation
Q2: d/n at n=400, n=500 (even with survivorship bias)
Q3: Heuristic theoretical argument via local BCP tree analysis
Q4: WalkSAT-like local search fixpoint depth analog

We address Q1 with a simplified belief-propagation (BP) approach
(SP requires factor-graph iteration; BP marginals are a reasonable
first step and computationally tractable).

Q2 is straightforward: just run fixpoint depth at larger n.
Q4: We measure "local search fixpoint depth" — the fraction of
variables that a greedy WalkSAT-like procedure must flip before
reaching a solution, as an analog quantity.
"""

import json, time, sys, os
import numpy as np
from pysat.solvers import Cadical153
from pysat.formula import CNF

RESULTS = {}

# ============================================================================
# Utilities
# ============================================================================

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
        lit = solution[i]  # already a literal
        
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

# ============================================================================
# Q2: Fixpoint depth at n=400, n=500
# ============================================================================

def experiment_large_n():
    """Run fixpoint depth at n=400 and n=500 with generous budget."""
    print("\n" + "="*60)
    print("Q2: Fixpoint depth at n=400 and n=500")
    print("="*60)
    
    alpha = 4.26
    results = {}
    
    for n in [400, 500]:
        # Use larger budget for larger n
        budget = 500000 if n == 400 else 1000000
        n_instances = 100  # generate more, solve what we can
        depths = []
        decisions_list = []
        solved = 0
        total = 0
        
        print(f"\n  n={n}, budget={budget}, generating {n_instances} instances...", flush=True)
        t0 = time.time()
        
        for seed in range(42, 42 + n_instances):
            clauses = random_3sat(n, alpha, seed=seed)
            total += 1
            
            sat, model, decisions = solve_instance(clauses, n, budget=budget)
            if sat:
                solved += 1
                depth = compute_fixpoint_depth(clauses, n, model)
                depths.append(depth)
                decisions_list.append(decisions)
                
                if solved % 2 == 0:
                    elapsed = time.time() - t0
                    print(f"    {solved} solved / {total} tried, "
                          f"latest d/n={depth:.4f}, elapsed={elapsed:.1f}s")
            
            # Time limit: 20 minutes per size
            if time.time() - t0 > 1200:
                print(f"    Time limit reached after {total} instances")
                break
        
        elapsed = time.time() - t0
        
        if depths:
            results[n] = {
                'n': n,
                'solved': solved,
                'total': total,
                'budget': budget,
                'mean_depth': float(np.mean(depths)),
                'std_depth': float(np.std(depths)),
                'median_depth': float(np.median(depths)),
                'min_depth': float(np.min(depths)),
                'max_depth': float(np.max(depths)),
                'depths': [float(d) for d in depths],
                'mean_decisions': float(np.mean(decisions_list)),
                'elapsed_s': elapsed
            }
            print(f"\n  n={n}: {solved}/{total} solved, "
                  f"d/n = {np.mean(depths):.4f} ± {np.std(depths):.4f}, "
                  f"median = {np.median(depths):.4f}, "
                  f"mean decisions = {np.mean(decisions_list):.0f}")
        else:
            results[n] = {
                'n': n, 'solved': 0, 'total': total, 'budget': budget,
                'elapsed_s': elapsed
            }
            print(f"\n  n={n}: 0/{total} solved within budget")
    
    RESULTS['large_n'] = results
    return results


# ============================================================================
# Q1: Belief Propagation marginals for frozen-fraction estimation
# ============================================================================

def bp_marginals(clauses, n, max_iter=200, damping=0.5, tol=1e-6):
    """
    Run Belief Propagation on a SAT factor graph to estimate variable marginals.
    
    Returns: marginals array of shape (n,) where marginals[i] ∈ [0,1] is
    the estimated probability that variable i+1 is True.
    Variables with marginals near 0 or 1 are likely frozen.
    
    Uses log-domain messages for numerical stability.
    """
    # Build factor graph
    # For each clause c_a, for each variable x_i in c_a:
    #   message from c_a -> x_i and from x_i -> c_a
    
    # Clause data: list of (var_indices, signs) where signs[j]=1 if positive, 0 if negated
    clause_data = []
    var_to_clauses = [[] for _ in range(n)]  # var_to_clauses[i] = list of (clause_idx, position_in_clause)
    
    for ci, clause in enumerate(clauses):
        vars_in_clause = []
        signs = []
        for lit in clause:
            v = abs(lit) - 1
            s = 1 if lit > 0 else 0
            vars_in_clause.append(v)
            signs.append(s)
            var_to_clauses[v].append((ci, len(vars_in_clause) - 1))
        clause_data.append((vars_in_clause, signs))
    
    m = len(clauses)
    
    # Messages: eta[c][j] = message from clause c to its j-th variable
    # cavity[c][j] = message from variable (c's j-th var) to clause c
    # Both represent log-likelihood ratio: log(P(x=1)/P(x=0))
    
    # Initialize cavity messages to 0 (uniform prior)
    cavity = [[0.0 for _ in clause_data[c][0]] for c in range(m)]
    eta = [[0.0 for _ in clause_data[c][0]] for c in range(m)]
    
    for iteration in range(max_iter):
        max_change = 0.0
        
        # Update clause -> variable messages (eta)
        for ci, (vars_c, signs_c) in enumerate(clause_data):
            k = len(vars_c)
            for j in range(k):
                # Product over other variables: P(clause unsatisfied | x_j = satisfying value)
                # For SAT clause: clause is satisfied if at least one literal is true
                # Message eta[c][j] tells variable j how much clause c wants it to take the satisfying value
                
                # Compute product of (1 - p_sat_k) for all k != j, where p_sat_k is the probability
                # that variable k satisfies clause c (given cavity messages to c from k)
                log_prod_unsat = 0.0
                for jj in range(k):
                    if jj == j:
                        continue
                    # cavity[ci][jj] is log-ratio for vars_c[jj]
                    # If signs_c[jj] == 1: satisfying means x=1, prob = sigmoid(cavity)
                    # If signs_c[jj] == 0: satisfying means x=0, prob = sigmoid(-cavity)
                    h = cavity[ci][jj]
                    if signs_c[jj] == 1:
                        # P(x=1) = sigmoid(h) = 1/(1+exp(-h))
                        # P(x=0) = sigmoid(-h) = 1/(1+exp(h))
                        # P(unsat) = P(x=0) = 1/(1+exp(h))
                        # log P(unsat) = -log(1+exp(h))
                        log_p_unsat = -np.log1p(np.exp(np.clip(h, -500, 500)))
                    else:
                        # satisfying means x=0
                        # P(unsat) = P(x=1) = 1/(1+exp(-h))
                        # log P(unsat) = -log(1+exp(-h)) = h - log(1+exp(h))
                        log_p_unsat = -np.log1p(np.exp(np.clip(-h, -500, 500)))
                    log_prod_unsat += log_p_unsat
                
                # eta = how much clause wants variable j to take satisfying value
                # In log-ratio form for variable j:
                # If signs_c[j] == 1: clause wants x=1, so positive eta
                # If signs_c[j] == 0: clause wants x=0, so negative eta
                # The strength is related to the probability that all others fail
                p_all_others_unsat = np.exp(np.clip(log_prod_unsat, -500, 0))
                
                # Message: log P(clause sat | x_j=satisfying) / P(clause sat | x_j=unsatisfying)
                # = log(1) / log(1 - p_all_others_unsat) when x_j satisfies vs doesn't
                # Actually: P(sat|x=sat) = 1, P(sat|x=unsat) = 1 - p_all_others_unsat
                # log-ratio = log(1 / (1 - p_all_others_unsat)) = -log(1-p)
                if p_all_others_unsat > 0.9999:
                    msg = 20.0  # strong message
                else:
                    msg = -np.log(1.0 - p_all_others_unsat + 1e-300)
                
                if signs_c[j] == 0:
                    msg = -msg  # clause wants x=0
                
                old = eta[ci][j]
                eta[ci][j] = damping * msg + (1 - damping) * old
                max_change = max(max_change, abs(eta[ci][j] - old))
        
        # Update variable -> clause messages (cavity)
        for vi in range(n):
            # Total field on variable vi from all clauses
            total_field = 0.0
            for ci, pos in var_to_clauses[vi]:
                total_field += eta[ci][pos]
            
            # Cavity message to clause ci = total_field - eta[ci][pos]
            for ci, pos in var_to_clauses[vi]:
                new_cavity = total_field - eta[ci][pos]
                old = cavity[ci][pos]
                cavity[ci][pos] = damping * new_cavity + (1 - damping) * old
                max_change = max(max_change, abs(cavity[ci][pos] - old))
        
        if max_change < tol:
            break
    
    # Compute marginals from total field
    marginals = np.zeros(n)
    for vi in range(n):
        total_field = 0.0
        for ci, pos in var_to_clauses[vi]:
            total_field += eta[ci][pos]
        marginals[vi] = 1.0 / (1.0 + np.exp(np.clip(-total_field, -500, 500)))
    
    converged = (max_change < tol)
    return marginals, converged, iteration + 1

def experiment_bp_frozen():
    """Use BP marginals to estimate frozen fraction, compare with blocking-clause method."""
    print("\n" + "="*60)
    print("Q1: BP marginals for frozen-fraction estimation")
    print("="*60)
    
    alpha = 4.26
    results = {}
    
    for n in [100, 200]:
        bp_frozen_list = []
        bc_frozen_list = []
        depth_list = []
        converged_count = 0
        total_sat = 0
        
        print(f"\n  n={n}...")
        
        for seed in range(42, 42 + 50):
            clauses = random_3sat(n, alpha, seed=seed)
            
            # Solve
            sat, model, _ = solve_instance(clauses, n, budget=50000)
            if not sat:
                continue
            total_sat += 1
            
            # Fixpoint depth
            depth = compute_fixpoint_depth(clauses, n, model)
            depth_list.append(depth)
            
            # BP marginals
            marginals, converged, iters = bp_marginals(clauses, n)
            if converged:
                converged_count += 1
            
            # Frozen = marginal very close to 0 or 1
            bp_frozen = np.mean((marginals < 0.01) | (marginals > 0.99))
            bp_frozen_list.append(bp_frozen)
            
            # Blocking clause frozen fraction (reuse existing method)
            solutions = find_multiple_solutions_simple(clauses, n, max_solutions=100, budget=50000)
            if len(solutions) >= 2:
                arr = np.zeros((len(solutions), n), dtype=int)
                for i, sol in enumerate(solutions):
                    for lit in sol:
                        v = abs(lit) - 1
                        if v < n:
                            arr[i, v] = 1 if lit > 0 else -1
                bc_frozen = np.mean(np.all(arr == arr[0:1], axis=0))
            else:
                bc_frozen = None
            bc_frozen_list.append(bc_frozen)
        
        # Filter valid comparisons
        valid_bc = [(bf, bcf, d) for bf, bcf, d in zip(bp_frozen_list, bc_frozen_list, depth_list) if bcf is not None]
        
        results[n] = {
            'n': n,
            'total_sat': total_sat,
            'bp_converged': converged_count,
            'bp_frozen_mean': float(np.mean(bp_frozen_list)),
            'bp_frozen_std': float(np.std(bp_frozen_list)),
            'bp_unfrozen_mean': float(1 - np.mean(bp_frozen_list)),
            'bc_frozen_mean': float(np.mean([x[1] for x in valid_bc])) if valid_bc else None,
            'bc_unfrozen_mean': float(1 - np.mean([x[1] for x in valid_bc])) if valid_bc else None,
            'depth_mean': float(np.mean(depth_list)),
            'depth_std': float(np.std(depth_list)),
            'bp_frozen_values': [float(x) for x in bp_frozen_list],
            'bc_frozen_values': [float(x) if x is not None else None for x in bc_frozen_list],
        }
        
        bp_uf = 1 - np.mean(bp_frozen_list)
        bc_uf = (1 - np.mean([x[1] for x in valid_bc])) if valid_bc else float('nan')
        dm = np.mean(depth_list)
        print(f"  n={n}: BP unfrozen={bp_uf:.4f}, BC unfrozen={bc_uf:.4f}, "
              f"depth={dm:.4f}")
        print(f"         BP converged: {converged_count}/{total_sat}")
        if valid_bc:
            print(f"         Depth/BP_unfrozen ratio: {dm/bp_uf:.2f}×")
            print(f"         Depth/BC_unfrozen ratio: {dm/bc_uf:.2f}×")
    
    RESULTS['bp_frozen'] = results
    return results

def find_multiple_solutions_simple(clauses, n, max_solutions=100, budget=50000):
    """Find multiple satisfying assignments via blocking clauses."""
    solutions = []
    solver = Cadical153()
    for c in clauses:
        solver.add_clause(c)
    solver.conf_budget(budget)
    
    for _ in range(max_solutions):
        result = solver.solve_limited()
        if result is True:
            model = solver.get_model()
            solutions.append(model)
            blocking = [-lit for lit in model]
            solver.add_clause(blocking)
        else:
            break
    
    solver.delete()
    return solutions

# ============================================================================
# Q4: WalkSAT-like local search "fixpoint depth" analog
# ============================================================================

def walksat_solve(clauses, n, max_flips=100000, noise=0.4, seed=42):
    """
    Simple WalkSAT implementation.
    Returns: (solved, assignment, n_flips, flip_history)
    flip_history = list of variables that were flipped
    """
    rng = np.random.RandomState(seed)
    
    # Random initial assignment: +1 or -1 for each variable
    assignment = rng.choice([-1, 1], size=n)
    
    # Build clause satisfaction data
    # Each clause: list of (var_idx, sign) where sign=+1 or -1
    clause_lits = []
    for clause in clauses:
        lits = []
        for lit in clause:
            v = abs(lit) - 1
            s = 1 if lit > 0 else -1
            lits.append((v, s))
        clause_lits.append(lits)
    
    # var_in_clauses[v] = list of clause indices containing variable v
    var_in_clauses = [[] for _ in range(n)]
    for ci, lits in enumerate(clause_lits):
        for v, s in lits:
            var_in_clauses[v].append(ci)
    
    def is_clause_sat(ci):
        for v, s in clause_lits[ci]:
            if assignment[v] == s:
                return True
        return False
    
    def get_unsat_clauses():
        return [ci for ci in range(len(clauses)) if not is_clause_sat(ci)]
    
    flip_history = []
    
    for flip_num in range(max_flips):
        unsat = get_unsat_clauses()
        if not unsat:
            return True, assignment.copy(), flip_num, flip_history
        
        # Pick random unsatisfied clause
        ci = rng.choice(unsat)
        
        if rng.random() < noise:
            # Random walk: flip random variable in clause
            v, s = clause_lits[ci][rng.randint(len(clause_lits[ci]))]
            assignment[v] = -assignment[v]
            flip_history.append(v)
        else:
            # Greedy: flip variable that minimizes break count
            best_var = None
            best_break = float('inf')
            for v, s in clause_lits[ci]:
                # Count clauses that would become unsat if we flip v
                breaks = 0
                assignment[v] = -assignment[v]  # tentatively flip
                for cj in var_in_clauses[v]:
                    if not is_clause_sat(cj):
                        breaks += 1
                assignment[v] = -assignment[v]  # undo
                if breaks < best_break:
                    best_break = breaks
                    best_var = v
            assignment[best_var] = -assignment[best_var]
            flip_history.append(best_var)
    
    return False, assignment, max_flips, flip_history

def compute_walksat_depth_analog(clauses, n, solution_ws, solution_cdcl):
    """
    Compute a WalkSAT analog of fixpoint depth:
    Given the WalkSAT solution and the flip history, compute what fraction
    of variables the WalkSAT solver needed to explicitly 'decide' (flip from
    the initial random assignment) to reach the solution.
    
    Also compute: how many variables differ between the initial random
    assignment and the final solution = fraction of active decisions.
    """
    # Actually, more analogous: use the same fixpoint depth measurement
    # on the WalkSAT's solution (BCP-based fixpoint depth of the solution
    # found by WalkSAT, not the CDCL solution)
    return compute_fixpoint_depth(clauses, n, solution_ws)


def experiment_walksat():
    """Compare WalkSAT behavior with CDCL fixpoint depth."""
    print("\n" + "="*60)
    print("Q4: WalkSAT comparison")
    print("="*60)
    
    alpha = 4.26
    results = {}
    
    for n in [100, 200]:
        ws_depths = []        # fixpoint depth of WalkSAT solutions
        cdcl_depths = []      # fixpoint depth of CDCL solutions
        ws_flips = []
        ws_solved_count = 0
        both_solved = 0
        
        print(f"\n  n={n}...")
        
        for seed in range(42, 42 + 50):
            clauses = random_3sat(n, alpha, seed=seed)
            
            # CDCL solve
            sat_cdcl, model_cdcl, _ = solve_instance(clauses, n, budget=50000)
            if not sat_cdcl:
                continue
            
            cdcl_depth = compute_fixpoint_depth(clauses, n, model_cdcl)
            cdcl_depths.append(cdcl_depth)
            
            # WalkSAT solve (with generous flip budget)
            max_flips = 200000 if n == 100 else 500000
            sat_ws, assignment_ws, flips, flip_hist = walksat_solve(
                clauses, n, max_flips=max_flips, noise=0.4, seed=seed)
            
            if sat_ws:
                ws_solved_count += 1
                both_solved += 1
                ws_flips.append(flips)
                
                # Convert WalkSAT assignment to model format
                ws_model = [(i+1) if assignment_ws[i] == 1 else -(i+1) for i in range(n)]
                ws_depth = compute_fixpoint_depth(clauses, n, ws_model)
                ws_depths.append(ws_depth)
        
        results[n] = {
            'n': n,
            'cdcl_solved': len(cdcl_depths),
            'ws_solved': ws_solved_count,
            'both_solved': both_solved,
            'cdcl_depth_mean': float(np.mean(cdcl_depths)) if cdcl_depths else None,
            'cdcl_depth_std': float(np.std(cdcl_depths)) if cdcl_depths else None,
            'ws_depth_mean': float(np.mean(ws_depths)) if ws_depths else None,
            'ws_depth_std': float(np.std(ws_depths)) if ws_depths else None,
            'ws_flips_mean': float(np.mean(ws_flips)) if ws_flips else None,
            'ws_depths': [float(d) for d in ws_depths],
            'cdcl_depths': [float(d) for d in cdcl_depths],
        }
        
        if ws_depths:
            print(f"  n={n}: CDCL depth={np.mean(cdcl_depths):.4f}±{np.std(cdcl_depths):.4f} "
                  f"({len(cdcl_depths)} instances)")
            print(f"         WalkSAT depth={np.mean(ws_depths):.4f}±{np.std(ws_depths):.4f} "
                  f"({ws_solved_count} solved, mean {np.mean(ws_flips):.0f} flips)")
            print(f"         Same instance depth difference: "
                  f"{np.mean(ws_depths) - np.mean(cdcl_depths[:len(ws_depths)]):+.4f}")
        else:
            print(f"  n={n}: WalkSAT solved 0 instances")
    
    RESULTS['walksat'] = results
    return results

# ============================================================================
# Main
# ============================================================================

if __name__ == '__main__':
    print("="*60)
    print("REVIEWER QUESTION EXPERIMENTS")
    print("="*60)
    
    t_start = time.time()
    
    # Q2 first (most impactful, directly constrains asymptotic behavior)
    experiment_large_n()
    
    # Q1: BP frozen fraction
    experiment_bp_frozen()
    
    # Q4: WalkSAT comparison
    experiment_walksat()
    
    elapsed = time.time() - t_start
    print(f"\n\nTotal elapsed: {elapsed:.1f}s ({elapsed/60:.1f} min)")
    
    # Save results
    outpath = os.path.join(os.path.dirname(__file__), 'reviewer_q_results.json')
    with open(outpath, 'w') as f:
        json.dump(RESULTS, f, indent=2)
    print(f"Results saved to {outpath}")
    
    # Summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    
    if 'large_n' in RESULTS:
        print("\nQ2: Large-n fixpoint depth")
        for n_key, data in RESULTS['large_n'].items():
            if data.get('solved', 0) > 0:
                print(f"  n={data['n']}: d/n = {data['mean_depth']:.4f} ± {data['std_depth']:.4f} "
                      f"({data['solved']}/{data['total']} solved)")
            else:
                print(f"  n={data['n']}: 0 solved")
    
    if 'bp_frozen' in RESULTS:
        print("\nQ1: BP vs Blocking-clause frozen fraction")
        for n_key, data in RESULTS['bp_frozen'].items():
            print(f"  n={data['n']}: BP unfrozen={data['bp_unfrozen_mean']:.4f}, "
                  f"BC unfrozen={data.get('bc_unfrozen_mean', 'N/A')}, "
                  f"depth={data['depth_mean']:.4f}")
    
    if 'walksat' in RESULTS:
        print("\nQ4: WalkSAT fixpoint depth")
        for n_key, data in RESULTS['walksat'].items():
            if data.get('ws_depth_mean'):
                print(f"  n={data['n']}: CDCL={data['cdcl_depth_mean']:.4f}, "
                      f"WalkSAT={data['ws_depth_mean']:.4f}")
