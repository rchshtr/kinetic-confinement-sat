#!/usr/bin/env python3
"""Fast targeted experiments for reviewer questions.
Writes results incrementally to avoid buffer issues.
"""
import sys, os, json, time
import numpy as np
from pysat.solvers import Cadical153

RESULTS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reviewer_q_results.json')
RESULTS = {}

def save():
    with open(RESULTS_FILE, 'w') as f:
        json.dump(RESULTS, f, indent=2)
    sys.stderr.write(f"  [saved to {RESULTS_FILE}]\n")
    sys.stderr.flush()

def log(msg):
    sys.stderr.write(msg + "\n")
    sys.stderr.flush()

def random_3sat(n, alpha, seed=None):
    rng = np.random.RandomState(seed)
    m = int(alpha * n)
    clauses = []
    for _ in range(m):
        vs = rng.choice(n, 3, replace=False) + 1
        signs = rng.choice([-1, 1], 3)
        clauses.append((vs * signs).tolist())
    return clauses

def compute_fixpoint_depth(clauses, n, solution):
    solver = Cadical153()
    for c in clauses:
        solver.add_clause(c)
    assumptions = []
    decisions = 0
    for i in range(n):
        var = i + 1
        lit = solution[i]
        status, propagated = solver.propagate(assumptions=assumptions)
        prop_vars = {abs(p) for p in propagated}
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

def solve_instance(clauses, n, budget=200000):
    solver = Cadical153()
    for c in clauses:
        solver.add_clause(c)
    solver.conf_budget(budget)
    result = solver.solve_limited()
    if result is True:
        model = solver.get_model()
        stats = solver.accum_stats()
        decs = stats.get('decisions', 0)
        solver.delete()
        return True, model, decs
    solver.delete()
    return False, None, 0

# ============================================================================
# PART 1: n=400 data (we already have partial; collect clean dataset)
# ============================================================================
def experiment_n400():
    log("="*60)
    log("PART 1: n=400 fixpoint depth (200K budget, 50 instances)")
    log("="*60)
    
    n, alpha, budget = 400, 4.26, 200000
    depths, decisions_list = [], []
    solved, total = 0, 0
    t0 = time.time()
    
    for seed in range(1000, 1050):  # different seeds from previous run
        clauses = random_3sat(n, alpha, seed=seed)
        total += 1
        sat, model, decs = solve_instance(clauses, n, budget=budget)
        if sat:
            solved += 1
            d = compute_fixpoint_depth(clauses, n, model)
            depths.append(d)
            decisions_list.append(decs)
            log(f"  n=400 seed={seed}: d/n={d:.4f}, decs={decs} [{solved}/{total}]")
        
        if time.time() - t0 > 600:  # 10 min limit
            log(f"  Time limit after {total} instances")
            break
    
    elapsed = time.time() - t0
    result = {
        'n': 400, 'solved': solved, 'total': total, 'budget': budget,
        'depths': [float(d) for d in depths],
        'mean_dn': float(np.mean(depths)) if depths else None,
        'std_dn': float(np.std(depths)) if depths else None,
        'elapsed_s': elapsed
    }
    RESULTS['n400'] = result
    log(f"\n  n=400: {solved}/{total} solved, d/n = {np.mean(depths):.4f} ± {np.std(depths):.4f}")
    save()
    return result

# ============================================================================
# PART 2: n=500 data (smaller budget to be feasible)
# ============================================================================
def experiment_n500():
    log("="*60)
    log("PART 2: n=500 fixpoint depth (300K budget, 50 instances)")
    log("="*60)
    
    n, alpha, budget = 500, 4.26, 300000
    depths, decisions_list = [], []
    solved, total = 0, 0
    t0 = time.time()
    
    for seed in range(2000, 2050):
        clauses = random_3sat(n, alpha, seed=seed)
        total += 1
        sat, model, decs = solve_instance(clauses, n, budget=budget)
        if sat:
            solved += 1
            d = compute_fixpoint_depth(clauses, n, model)
            depths.append(d)
            decisions_list.append(decs)
            log(f"  n=500 seed={seed}: d/n={d:.4f}, decs={decs} [{solved}/{total}]")
        
        if time.time() - t0 > 900:  # 15 min limit
            log(f"  Time limit after {total} instances")
            break
    
    elapsed = time.time() - t0
    result = {
        'n': 500, 'solved': solved, 'total': total, 'budget': budget,
        'depths': [float(d) for d in depths],
        'mean_dn': float(np.mean(depths)) if depths else None,
        'std_dn': float(np.std(depths)) if depths else None,
        'elapsed_s': elapsed
    }
    RESULTS['n500'] = result
    if depths:
        log(f"\n  n=500: {solved}/{total} solved, d/n = {np.mean(depths):.4f} ± {np.std(depths):.4f}")
    else:
        log(f"\n  n=500: 0/{total} solved within budget")
    save()
    return result

# ============================================================================
# PART 3: BP frozen fraction (n=100 and n=200, small instances)
# ============================================================================
def bp_marginals(clauses, n, max_iter=100, damping=0.5, tol=1e-4):
    """Simplified belief propagation for frozen fraction estimation."""
    # Factor graph: variables 1..n, factors (clauses)
    # Message from variable i to factor a: probability variable is True
    var_to_factor = {v: [] for v in range(1, n+1)}
    for a, clause in enumerate(clauses):
        for lit in clause:
            var_to_factor[abs(lit)].append(a)
    
    # Initialize messages: variable->factor, uniform
    # msg_v2f[v][a] = prob v=True
    msg_v2f = {}
    for v in range(1, n+1):
        for a in var_to_factor[v]:
            msg_v2f[(v, a)] = 0.5
    
    for iteration in range(max_iter):
        max_delta = 0.0
        
        # Update factor->variable messages
        msg_f2v = {}
        for a, clause in enumerate(clauses):
            for lit_i in clause:
                vi = abs(lit_i)
                # Product over other variables in clause of (prob clause NOT satisfied by them)
                prob_others_fail = 1.0
                for lit_j in clause:
                    vj = abs(lit_j)
                    if vj == vi:
                        continue
                    p_true = msg_v2f.get((vj, a), 0.5)
                    if lit_j > 0:
                        prob_others_fail *= (1.0 - p_true)  # prob vj doesn't satisfy
                    else:
                        prob_others_fail *= p_true  # prob NOT(~vj) = prob vj=True
                
                # Message: how much factor a "wants" vi to take satisfying value
                msg_f2v[(a, vi)] = prob_others_fail
        
        # Update variable->factor messages
        for v in range(1, n+1):
            factors = var_to_factor[v]
            if not factors:
                continue
            for a_target in factors:
                # Product of incoming messages from all OTHER factors
                log_true = 0.0
                log_false = 0.0
                for a_other in factors:
                    if a_other == a_target:
                        continue
                    # Find literal of v in clause a_other
                    clause = clauses[a_other]
                    lit_sign = None
                    for lit in clause:
                        if abs(lit) == v:
                            lit_sign = 1 if lit > 0 else -1
                            break
                    if lit_sign is None:
                        continue
                    
                    warn = msg_f2v.get((a_other, v), 0.0)
                    if lit_sign > 0:
                        # Factor wants v=True with strength warn
                        log_true += np.log(max(1.0 - warn + warn * 1.0, 1e-30))
                        log_false += np.log(max(1.0 - warn, 1e-30))
                    else:
                        log_true += np.log(max(1.0 - warn, 1e-30))
                        log_false += np.log(max(1.0 - warn + warn * 1.0, 1e-30))
                
                # Normalize
                max_log = max(log_true, log_false)
                p_true = np.exp(log_true - max_log)
                p_false = np.exp(log_false - max_log)
                total = p_true + p_false
                new_msg = p_true / total if total > 0 else 0.5
                
                old_msg = msg_v2f.get((v, a_target), 0.5)
                msg_v2f[(v, a_target)] = damping * old_msg + (1 - damping) * new_msg
                max_delta = max(max_delta, abs(msg_v2f[(v, a_target)] - old_msg))
        
        if max_delta < tol:
            break
    
    # Compute marginals
    marginals = {}
    for v in range(1, n+1):
        factors = var_to_factor[v]
        log_true = 0.0
        log_false = 0.0
        for a in factors:
            clause = clauses[a]
            lit_sign = None
            for lit in clause:
                if abs(lit) == v:
                    lit_sign = 1 if lit > 0 else -1
                    break
            if lit_sign is None:
                continue
            warn = msg_f2v.get((a, v), 0.0)
            if lit_sign > 0:
                log_true += np.log(max(1.0 - warn + warn * 1.0, 1e-30))
                log_false += np.log(max(1.0 - warn, 1e-30))
            else:
                log_true += np.log(max(1.0 - warn, 1e-30))
                log_false += np.log(max(1.0 - warn + warn * 1.0, 1e-30))
        
        max_log = max(log_true, log_false)
        p_true = np.exp(log_true - max_log)
        p_false = np.exp(log_false - max_log)
        total = p_true + p_false
        marginals[v] = p_true / total if total > 0 else 0.5
    
    return marginals, iteration + 1

def experiment_bp_frozen():
    log("="*60)
    log("PART 3: BP marginals for frozen fraction estimation")
    log("="*60)
    
    alpha = 4.26
    threshold = 0.05  # marginal within threshold of 0 or 1 = "frozen"
    results = {}
    
    for n in [100, 200]:
        bp_frozen_fracs = []
        fixpoint_depths = []
        bp_iters_list = []
        solved, total = 0, 0
        budget = 50000 if n == 100 else 100000
        t0 = time.time()
        
        log(f"\n  n={n}:")
        for seed in range(3000, 3030):
            clauses = random_3sat(n, alpha, seed=seed)
            total += 1
            sat, model, decs = solve_instance(clauses, n, budget=budget)
            if not sat:
                continue
            solved += 1
            
            # Fixpoint depth
            d = compute_fixpoint_depth(clauses, n, model)
            fixpoint_depths.append(d)
            
            # BP marginals
            marginals, iters = bp_marginals(clauses, n)
            bp_iters_list.append(iters)
            
            # Count "frozen" variables (marginal near 0 or 1)
            frozen = sum(1 for v in range(1, n+1) 
                        if marginals[v] < threshold or marginals[v] > (1 - threshold))
            bp_frozen_frac = frozen / n
            bp_frozen_fracs.append(bp_frozen_frac)
            
            log(f"    seed={seed}: d/n={d:.3f}, BP_frozen={bp_frozen_frac:.3f}, iters={iters}")
        
        elapsed = time.time() - t0
        results[str(n)] = {
            'n': n, 'solved': solved, 'total': total,
            'fixpoint_depths': [float(x) for x in fixpoint_depths],
            'bp_frozen_fracs': [float(x) for x in bp_frozen_fracs],
            'mean_depth': float(np.mean(fixpoint_depths)) if fixpoint_depths else None,
            'mean_bp_frozen': float(np.mean(bp_frozen_fracs)) if bp_frozen_fracs else None,
            'elapsed_s': elapsed
        }
        
        if fixpoint_depths:
            log(f"  n={n}: depth={np.mean(fixpoint_depths):.3f}±{np.std(fixpoint_depths):.3f}, "
                f"BP_frozen={np.mean(bp_frozen_fracs):.3f}±{np.std(bp_frozen_fracs):.3f}")
    
    RESULTS['bp_frozen'] = results
    save()
    return results

# ============================================================================
# PART 4: WalkSAT comparison
# ============================================================================
def walksat_solve(clauses, n, max_flips=100000, noise=0.4, seed=None):
    """Simple WalkSAT implementation."""
    rng = np.random.RandomState(seed)
    assignment = rng.choice([-1, 1], n) 
    
    # Build clause->literal and variable->clause mappings
    var_clauses = {v: [] for v in range(n)}
    
    # Track which clauses are unsatisfied
    def evaluate():
        unsat = []
        for i, clause in enumerate(clauses):
            satisfied = False
            for lit in clause:
                var_idx = abs(lit) - 1
                if (lit > 0 and assignment[var_idx] == 1) or (lit < 0 and assignment[var_idx] == -1):
                    satisfied = True
                    break
            if not satisfied:
                unsat.append(i)
        return unsat
    
    for flip in range(max_flips):
        unsat = evaluate()
        if not unsat:
            # Convert to model format: [lit1, lit2, ...] - use Python ints
            model = [int((i+1) * assignment[i]) for i in range(n)]
            return True, model, flip
        
        # Pick random unsatisfied clause
        clause_idx = rng.choice(unsat)
        clause = clauses[clause_idx]
        
        if rng.random() < noise:
            # Random walk: flip random variable in clause  
            lit = clause[rng.randint(len(clause))]
            var_idx = abs(lit) - 1
        else:
            # Greedy: flip variable that minimizes break count
            best_var = None
            best_break = float('inf')
            for lit in clause:
                var_idx = abs(lit) - 1
                # Count how many currently-satisfied clauses would break
                assignment[var_idx] *= -1
                breaks = len(evaluate())
                assignment[var_idx] *= -1
                if breaks < best_break:
                    best_break = breaks
                    best_var = var_idx
            var_idx = best_var if best_var is not None else abs(clause[0]) - 1
        
        assignment[var_idx] *= -1
    
    return False, None, max_flips

def experiment_walksat():
    log("="*60)
    log("PART 4: WalkSAT vs CDCL fixpoint depth comparison")
    log("="*60)
    
    alpha = 4.26
    results = {}
    
    for n in [100]:  # Start with n=100 for speed
        cdcl_depths = []
        walksat_depths = []
        solved_both = 0
        t0 = time.time()
        
        log(f"\n  n={n}:")
        for seed in range(4000, 4030):
            clauses = random_3sat(n, alpha, seed=seed)
            
            # CDCL solve
            sat_cdcl, model_cdcl, _ = solve_instance(clauses, n, budget=50000)
            if not sat_cdcl:
                continue
            
            # WalkSAT solve (same instance)
            sat_ws, model_ws, flips = walksat_solve(clauses, n, max_flips=200000, seed=seed)
            if not sat_ws:
                log(f"    seed={seed}: CDCL solved but WalkSAT failed")
                continue
            
            solved_both += 1
            
            # Compute fixpoint depth for BOTH solutions
            d_cdcl = compute_fixpoint_depth(clauses, n, model_cdcl)
            d_ws = compute_fixpoint_depth(clauses, n, model_ws)
            
            cdcl_depths.append(d_cdcl)
            walksat_depths.append(d_ws)
            
            log(f"    seed={seed}: CDCL d/n={d_cdcl:.3f}, WalkSAT d/n={d_ws:.3f}, "
                f"diff={abs(d_cdcl-d_ws):.3f}, flips={flips}")
            
            if time.time() - t0 > 300:
                log(f"  Time limit after {seed-4000+1} instances")
                break
        
        elapsed = time.time() - t0
        results[str(n)] = {
            'n': n, 'solved_both': solved_both,
            'cdcl_depths': [float(x) for x in cdcl_depths],
            'walksat_depths': [float(x) for x in walksat_depths],
            'mean_cdcl': float(np.mean(cdcl_depths)) if cdcl_depths else None,
            'mean_walksat': float(np.mean(walksat_depths)) if walksat_depths else None,
            'elapsed_s': elapsed
        }
        
        if cdcl_depths:
            log(f"\n  n={n}: CDCL d/n={np.mean(cdcl_depths):.3f}±{np.std(cdcl_depths):.3f}, "
                f"WalkSAT d/n={np.mean(walksat_depths):.3f}±{np.std(walksat_depths):.3f}")
    
    RESULTS['walksat'] = results
    save()
    return results

# ============================================================================
# MAIN
# ============================================================================
if __name__ == '__main__':
    log("Starting fast reviewer experiments...")
    log(f"Results will be saved to: {RESULTS_FILE}")
    
    # Also include the partial n=400 data from killed run
    RESULTS['n400_partial'] = {
        'note': 'From killed earlier run: 32/74 solved, 16 snapshots',
        'snapshot_dn_values': [0.2150, 0.2125, 0.2300, 0.2450, 0.2750, 0.3200,
                               0.2275, 0.2675, 0.2300, 0.2475, 0.2300, 0.2250,
                               0.2600, 0.2450, 0.2325, 0.2650],
        'mean_dn_approx': 0.2455,
        'n': 400, 'solved': 32, 'total': 74
    }
    save()
    
    # Run experiments in order
    experiment_n400()
    experiment_n500() 
    experiment_bp_frozen()
    experiment_walksat()
    
    # Final summary
    log("\n" + "="*60)
    log("ALL EXPERIMENTS COMPLETE")
    log("="*60)
    save()
