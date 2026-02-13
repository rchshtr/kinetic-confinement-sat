#!/usr/bin/env python3
"""
Experiments 2-5 for reviewer response:

2. Depth conditioned on instance hardness (reviewer Q2)
   - Measure fixpoint depth per instance, group by hardness (decisions)
   - Does d/n vary with instance difficulty?

3. Backtrack depth proxy: decisions/restarts ratio
   - Average search depth between restarts from accum_stats()
   - Compare to fixpoint depth

4. UNSAT fixpoint depth using random assignment as target
   - For UNSAT instances, use random assignment and measure BCP reach
   - before hitting contradiction
   - Also: measure "propagation reach" = how many vars BCP determines
     from empty assumptions

5. Survivorship bias analysis
   - At n=300, report full depth distribution for CaDiCaL (16/50 solved)
   - vs MiniSat (6/50 solved)
   - Does depth systematically differ between easy and hard instances?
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

def mixed_sat(n, alpha, epsilon, seed=None):
    rng = np.random.RandomState(seed)
    m = int(alpha * n)
    clauses = []
    for _ in range(m):
        if rng.random() < epsilon:
            k = 3
        else:
            k = 2
        vs = rng.choice(n, k, replace=False) + 1
        signs = rng.choice([-1, 1], k)
        clauses.append((vs * signs).tolist())
    return clauses

def compute_fixpoint_depth(clauses, n, assignment):
    """Compute propagation fixpoint depth for a given assignment."""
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
            # Contradiction reached
            solver.delete()
            return decisions_needed / n, i / n  # depth at contradiction
        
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
    return decisions_needed / n, None  # no contradiction

def measure_propagation_reach(clauses, n):
    """Measure how many variables BCP determines from empty assumptions."""
    solver = Cadical153()
    for c in clauses:
        solver.add_clause(c)
    
    status, propagated = solver.propagate(assumptions=[])
    solver.delete()
    
    if not status:
        return len(propagated) / n, True  # contradiction from empty
    return len(propagated) / n, False

all_results = {}

# =====================================================================
# EXPERIMENT 2: Depth conditioned on instance hardness
# =====================================================================
print("=" * 70)
print("EXPERIMENT 2: DEPTH CONDITIONED ON INSTANCE HARDNESS")
print("=" * 70)

exp2_results = []
for n in [100, 200]:
    for seed in range(50):
        clauses = random_3sat(n, 4.26, seed=seed)
        
        # Solve and get stats
        solver = Cadical153()
        for c in clauses:
            solver.add_clause(c)
        solver.conf_budget(50000)
        result = solver.solve_limited()
        stats = solver.accum_stats()
        
        if result is True:
            model = solver.get_model()
            assignment = [0] * n
            for lit in model:
                v = abs(lit) - 1
                if v < n:
                    assignment[v] = 1 if lit > 0 else -1
            solver.delete()
            
            depth, _ = compute_fixpoint_depth(clauses, n, assignment)
            decisions = stats.get('decisions', 0)
            conflicts = stats.get('conflicts', 0)
            restarts = stats.get('restarts', 0)
            
            exp2_results.append({
                'n': n, 'seed': seed,
                'depth': depth, 'decisions': decisions,
                'conflicts': conflicts, 'restarts': restarts
            })
        else:
            solver.delete()

# Analyze by hardness quartile
for n_val in [100, 200]:
    subset = [r for r in exp2_results if r['n'] == n_val]
    if len(subset) < 4:
        continue
    
    subset.sort(key=lambda x: x['decisions'])
    q1 = subset[:len(subset)//4]
    q4 = subset[3*len(subset)//4:]
    mid = subset[len(subset)//4:3*len(subset)//4]
    
    print(f"\nn={n_val}: {len(subset)} SAT instances")
    print(f"  Easiest quartile (Q1): decisions={np.mean([r['decisions'] for r in q1]):.0f}  "
          f"depth={np.mean([r['depth'] for r in q1]):.3f}+/-{np.std([r['depth'] for r in q1]):.3f}")
    print(f"  Middle half:           decisions={np.mean([r['decisions'] for r in mid]):.0f}  "
          f"depth={np.mean([r['depth'] for r in mid]):.3f}+/-{np.std([r['depth'] for r in mid]):.3f}")
    print(f"  Hardest quartile (Q4): decisions={np.mean([r['decisions'] for r in q4]):.0f}  "
          f"depth={np.mean([r['depth'] for r in q4]):.3f}+/-{np.std([r['depth'] for r in q4]):.3f}")
    
    # Correlation
    depths = [r['depth'] for r in subset]
    decs = [r['decisions'] for r in subset]
    corr = np.corrcoef(depths, np.log10(np.array(decs) + 1))[0, 1]
    print(f"  Correlation(depth, log10(decisions)): r={corr:.3f}")
    sys.stdout.flush()

all_results['exp2_hardness'] = exp2_results

# =====================================================================
# EXPERIMENT 3: Backtrack depth proxy (decisions/restarts)
# =====================================================================
print("\n" + "=" * 70)
print("EXPERIMENT 3: BACKTRACK DEPTH PROXY (decisions/restarts)")
print("=" * 70)

exp3_results = []
for n in [100, 200, 300]:
    for alpha in [3.5, 4.26]:
        for seed in range(50):
            clauses = random_3sat(n, alpha, seed=seed)
            
            solver = Cadical153()
            for c in clauses:
                solver.add_clause(c)
            solver.conf_budget(50000)
            result = solver.solve_limited()
            stats = solver.accum_stats()
            solver.delete()
            
            decisions = stats.get('decisions', 0)
            restarts = stats.get('restarts', 0)
            conflicts = stats.get('conflicts', 0)
            propagations = stats.get('propagations', 0)
            
            if result is not None:
                exp3_results.append({
                    'n': n, 'alpha': alpha, 'seed': seed,
                    'result': 'SAT' if result else 'UNSAT',
                    'decisions': decisions, 'restarts': restarts,
                    'conflicts': conflicts, 'propagations': propagations,
                    'dec_per_restart': decisions / max(restarts, 1),
                    'conf_per_restart': conflicts / max(restarts, 1),
                })

for n_val in [100, 200, 300]:
    for alpha in [3.5, 4.26]:
        subset = [r for r in exp3_results if r['n'] == n_val and r['alpha'] == alpha]
        if not subset:
            continue
        dpr = [r['dec_per_restart'] for r in subset]
        cpr = [r['conf_per_restart'] for r in subset]
        print(f"  n={n_val} alpha={alpha}: decisions/restart={np.mean(dpr):.1f}+/-{np.std(dpr):.1f}  "
              f"conflicts/restart={np.mean(cpr):.1f}+/-{np.std(cpr):.1f}  "
              f"N={len(subset)} ({sum(1 for r in subset if r['result']=='SAT')} SAT)")
        sys.stdout.flush()

all_results['exp3_backtrack'] = exp3_results

# =====================================================================
# EXPERIMENT 4: UNSAT FIXPOINT DEPTH (random target)
# =====================================================================
print("\n" + "=" * 70)
print("EXPERIMENT 4: UNSAT vs SAT FIXPOINT DEPTH")
print("=" * 70)

exp4_results = []
for n in [100, 200]:
    print(f"\n  n={n}:")
    sat_depths = []
    unsat_random_depths = []
    unsat_reach = []
    sat_reach = []
    
    for seed in range(50):
        clauses = random_3sat(n, 4.26, seed=seed)
        
        # Check SAT/UNSAT
        solver = Cadical153()
        for c in clauses:
            solver.add_clause(c)
        solver.conf_budget(50000)
        result = solver.solve_limited()
        
        # Propagation reach from empty
        reach, contradiction = measure_propagation_reach(clauses, n)
        
        if result is True:
            model = solver.get_model()
            assignment = [0] * n
            for lit in model:
                v = abs(lit) - 1
                if v < n:
                    assignment[v] = 1 if lit > 0 else -1
            solver.delete()
            
            depth, _ = compute_fixpoint_depth(clauses, n, assignment)
            sat_depths.append(depth)
            sat_reach.append(reach)
            
            # Also measure with RANDOM assignment on this SAT instance
            rng = np.random.RandomState(seed + 1000)
            random_assign = rng.choice([-1, 1], n)
            rand_depth, contradiction_at = compute_fixpoint_depth(clauses, n, random_assign.tolist())
            
            exp4_results.append({
                'n': n, 'seed': seed, 'status': 'SAT',
                'fixpoint_depth': depth,
                'random_depth': rand_depth,
                'random_contradiction_at': contradiction_at,
                'propagation_reach': reach,
            })
        elif result is False:
            solver.delete()
            
            # Use random assignment for UNSAT instances
            rng = np.random.RandomState(seed + 1000)
            random_assign = rng.choice([-1, 1], n)
            rand_depth, contradiction_at = compute_fixpoint_depth(clauses, n, random_assign.tolist())
            
            unsat_random_depths.append(rand_depth if contradiction_at is None else contradiction_at)
            unsat_reach.append(reach)
            
            exp4_results.append({
                'n': n, 'seed': seed, 'status': 'UNSAT',
                'random_depth': rand_depth,
                'random_contradiction_at': contradiction_at,
                'propagation_reach': reach,
            })
        else:
            solver.delete()
            exp4_results.append({
                'n': n, 'seed': seed, 'status': 'BUDGET_EXCEEDED',
                'propagation_reach': reach,
            })
    
    if sat_depths:
        print(f"    SAT instances ({len(sat_depths)}): fixpoint_depth={np.mean(sat_depths):.3f}+/-{np.std(sat_depths):.3f}")
        sat_rand = [r['random_depth'] for r in exp4_results 
                    if r['n'] == n and r['status'] == 'SAT' and 'random_depth' in r]
        sat_contra = [r['random_contradiction_at'] for r in exp4_results 
                      if r['n'] == n and r['status'] == 'SAT' and r.get('random_contradiction_at') is not None]
        if sat_rand:
            print(f"    SAT w/random assign: depth={np.mean(sat_rand):.3f}+/-{np.std(sat_rand):.3f}")
        if sat_contra:
            print(f"    SAT w/random assign contradictions at: {np.mean(sat_contra):.3f}+/-{np.std(sat_contra):.3f}")
    if unsat_random_depths:
        print(f"    UNSAT instances ({len(unsat_random_depths)}): random_depth_at_contradiction={np.mean(unsat_random_depths):.3f}+/-{np.std(unsat_random_depths):.3f}")
    if sat_reach:
        print(f"    SAT propagation reach (empty): {np.mean(sat_reach):.3f}")
    if unsat_reach:
        print(f"    UNSAT propagation reach (empty): {np.mean(unsat_reach):.3f}")
    sys.stdout.flush()

all_results['exp4_unsat'] = exp4_results

# =====================================================================
# EXPERIMENT 5: Survivorship bias analysis at n=300
# =====================================================================
print("\n" + "=" * 70)
print("EXPERIMENT 5: SURVIVORSHIP BIAS AT n=300")
print("=" * 70)

exp5_results = []
for budget in [50000, 200000]:
    n = 300
    sat_depths = []
    sat_decisions = []
    
    print(f"\n  Budget={budget}:")
    for seed in range(50):
        clauses = random_3sat(n, 4.26, seed=seed)
        
        solver = Cadical153()
        for c in clauses:
            solver.add_clause(c)
        solver.conf_budget(budget)
        result = solver.solve_limited()
        stats = solver.accum_stats()
        
        if result is True:
            model = solver.get_model()
            assignment = [0] * n
            for lit in model:
                v = abs(lit) - 1
                if v < n:
                    assignment[v] = 1 if lit > 0 else -1
            solver.delete()
            
            depth, _ = compute_fixpoint_depth(clauses, n, assignment)
            decisions = stats.get('decisions', 0)
            sat_depths.append(depth)
            sat_decisions.append(decisions)
            
            exp5_results.append({
                'budget': budget, 'seed': seed, 'depth': depth,
                'decisions': decisions, 'status': 'SAT'
            })
            print(f"    seed={seed}: SAT depth={depth:.3f} decisions={decisions}")
        else:
            solver.delete()
            status = 'UNSAT' if result is False else 'BUDGET'
            exp5_results.append({
                'budget': budget, 'seed': seed, 'status': status,
                'decisions': stats.get('decisions', 0)
            })
        sys.stdout.flush()
    
    if sat_depths:
        print(f"  Budget={budget}: {len(sat_depths)}/50 SAT, "
              f"depth={np.mean(sat_depths):.3f}+/-{np.std(sat_depths):.3f}, "
              f"decisions={np.mean(sat_decisions):.0f}+/-{np.std(sat_decisions):.0f}")
        
        if len(sat_depths) >= 4:
            # Sort by decisions (hardness)
            pairs = sorted(zip(sat_decisions, sat_depths))
            easy_half = [p[1] for p in pairs[:len(pairs)//2]]
            hard_half = [p[1] for p in pairs[len(pairs)//2:]]
            print(f"    Easy half: depth={np.mean(easy_half):.3f}+/-{np.std(easy_half):.3f}")
            print(f"    Hard half: depth={np.mean(hard_half):.3f}+/-{np.std(hard_half):.3f}")

all_results['exp5_survivorship'] = exp5_results

# Save everything
with open('reviewer_experiments_results.json', 'w') as f:
    json.dump(all_results, f, indent=2, default=str)

print("\n\nAll results saved to reviewer_experiments_results.json")
print("DONE")
