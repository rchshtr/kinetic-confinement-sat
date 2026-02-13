#!/usr/bin/env python3
"""
LBD (Literal Block Distance) and learned clause analysis.

Strategy: PySAT Glucose3 exposes accum_stats() with {restarts, conflicts, 
decisions, propagations}. For LBD, we need the DRAT proof (learned clauses).
Glucose3 with_proof=True hangs on hard threshold instances, so we:
1. Try easy instances (alpha=3.5) — should work
2. Try threshold instances with VERY tight budget (1000 conflicts)
3. Try small instances (n=50) at threshold
"""

import json, time, sys, os
import numpy as np
from pysat.solvers import Glucose3, Cadical153, Minisat22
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

def get_glucose_stats(clauses, budget=50000):
    """Run Glucose3 and return stats + proof if available."""
    # Try with proof
    g = Glucose3(with_proof=True)
    for c in clauses:
        g.add_clause(c)
    g.conf_budget(budget)
    
    t0 = time.time()
    result = g.solve_limited()
    elapsed = time.time() - t0
    
    stats = g.accum_stats()
    
    # Try to get proof (learned clauses in DRAT format)
    proof = None
    if result is not None:  # Only if solver finished (not budget exceeded)
        try:
            proof = g.get_proof()
        except:
            pass
    
    g.delete()
    return result, stats, proof, elapsed

def analyze_proof(proof_lines):
    """Analyze DRAT proof lines to extract clause size distribution."""
    if not proof_lines:
        return None
    
    additions = []
    deletions = 0
    
    for line in proof_lines:
        line = line.strip()
        if line.startswith('d '):
            deletions += 1
        elif line and line != '0':
            # Addition line: literals separated by spaces, ending in 0
            lits = line.split()
            if lits and lits[-1] == '0':
                lits = lits[:-1]
            if lits:
                additions.append(len(lits))
    
    if not additions:
        return None
    
    additions = np.array(additions)
    return {
        'num_learned': len(additions),
        'num_deleted': deletions,
        'mean_clause_size': float(np.mean(additions)),
        'median_clause_size': float(np.median(additions)),
        'max_clause_size': int(np.max(additions)),
        'min_clause_size': int(np.min(additions)),
        'std_clause_size': float(np.std(additions)),
        'size_distribution': {int(k): int(v) for k, v in 
                             zip(*np.unique(additions, return_counts=True))},
    }

print("=" * 70)
print("LEARNED CLAUSE ANALYSIS via Glucose3 DRAT proof extraction")
print("=" * 70)

results = {}

# Strategy 1: Easy instances (alpha=3.5, n=100) — should finish fast
print("\n--- Strategy 1: Easy instances (alpha=3.5, n=100) ---")
easy_stats = []
for seed in range(20):
    clauses = random_3sat(100, 3.5, seed=seed)
    result, stats, proof, elapsed = get_glucose_stats(clauses, budget=50000)
    proof_analysis = analyze_proof(proof) if proof else None
    easy_stats.append({
        'seed': seed, 'result': str(result), 'stats': stats,
        'proof_analysis': proof_analysis, 'elapsed': elapsed
    })
    status = "SAT" if result else "UNSAT" if result is not None else "BUDGET"
    n_learned = proof_analysis['num_learned'] if proof_analysis else 0
    mean_sz = f"{proof_analysis['mean_clause_size']:.1f}" if proof_analysis else "N/A"
    print(f"  seed={seed}: {status} conflicts={stats.get('conflicts',0)} "
          f"learned={n_learned} mean_size={mean_sz} time={elapsed:.2f}s")
    sys.stdout.flush()

results['easy_alpha35'] = easy_stats

# Strategy 2: Small threshold instances (n=50, alpha=4.26)
print("\n--- Strategy 2: Small threshold (n=50, alpha=4.26) ---")
small_threshold_stats = []
for seed in range(20):
    clauses = random_3sat(50, 4.26, seed=seed)
    result, stats, proof, elapsed = get_glucose_stats(clauses, budget=50000)
    proof_analysis = analyze_proof(proof) if proof else None
    small_threshold_stats.append({
        'seed': seed, 'result': str(result), 'stats': stats,
        'proof_analysis': proof_analysis, 'elapsed': elapsed
    })
    status = "SAT" if result else "UNSAT" if result is not None else "BUDGET"
    n_learned = proof_analysis['num_learned'] if proof_analysis else 0
    mean_sz = f"{proof_analysis['mean_clause_size']:.1f}" if proof_analysis else "N/A"
    print(f"  seed={seed}: {status} conflicts={stats.get('conflicts',0)} "
          f"learned={n_learned} mean_size={mean_sz} time={elapsed:.2f}s")
    sys.stdout.flush()

results['small_threshold_n50'] = small_threshold_stats

# Strategy 3: n=100 threshold with tight budget (1000 conflicts)
print("\n--- Strategy 3: Threshold (n=100, alpha=4.26) tight budget=1000 ---")
tight_budget_stats = []
for seed in range(20):
    clauses = random_3sat(100, 4.26, seed=seed)
    result, stats, proof, elapsed = get_glucose_stats(clauses, budget=1000)
    proof_analysis = analyze_proof(proof) if proof else None
    tight_budget_stats.append({
        'seed': seed, 'result': str(result), 'stats': stats,
        'proof_analysis': proof_analysis, 'elapsed': elapsed
    })
    status = "SAT" if result else "UNSAT" if result is not None else "BUDGET"
    n_learned = proof_analysis['num_learned'] if proof_analysis else 0
    mean_sz = f"{proof_analysis['mean_clause_size']:.1f}" if proof_analysis else "N/A"
    print(f"  seed={seed}: {status} conflicts={stats.get('conflicts',0)} "
          f"learned={n_learned} mean_size={mean_sz} time={elapsed:.2f}s")
    sys.stdout.flush()

results['threshold_tight_budget'] = tight_budget_stats

# Strategy 4: n=100 threshold, moderate budget (5000)
print("\n--- Strategy 4: Threshold (n=100, alpha=4.26) budget=5000 ---")
moderate_stats = []
for seed in range(20):
    clauses = random_3sat(100, 4.26, seed=seed)
    result, stats, proof, elapsed = get_glucose_stats(clauses, budget=5000)
    proof_analysis = analyze_proof(proof) if proof else None
    moderate_stats.append({
        'seed': seed, 'result': str(result), 'stats': stats,
        'proof_analysis': proof_analysis, 'elapsed': elapsed
    })
    status = "SAT" if result else "UNSAT" if result is not None else "BUDGET"
    n_learned = proof_analysis['num_learned'] if proof_analysis else 0
    mean_sz = f"{proof_analysis['mean_clause_size']:.1f}" if proof_analysis else "N/A"
    print(f"  seed={seed}: {status} conflicts={stats.get('conflicts',0)} "
          f"learned={n_learned} mean_size={mean_sz} time={elapsed:.2f}s")
    sys.stdout.flush()

results['threshold_moderate_budget'] = moderate_stats

# Summary
print("\n" + "=" * 70)
print("SUMMARY")
print("=" * 70)

for label, data in results.items():
    proofs = [d['proof_analysis'] for d in data if d['proof_analysis']]
    if proofs:
        mean_sizes = [p['mean_clause_size'] for p in proofs]
        total_learned = [p['num_learned'] for p in proofs]
        print(f"\n{label}:")
        print(f"  Proof extracted: {len(proofs)}/{len(data)} instances")
        print(f"  Mean learned clause size: {np.mean(mean_sizes):.2f} +/- {np.std(mean_sizes):.2f}")
        print(f"  Total learned clauses: {np.mean(total_learned):.0f} +/- {np.std(total_learned):.0f}")
        
        # Gather all clause size distributions
        all_sizes = {}
        for p in proofs:
            for sz, cnt in p['size_distribution'].items():
                all_sizes[sz] = all_sizes.get(sz, 0) + cnt
        total = sum(all_sizes.values())
        print(f"  Clause size distribution (top 10):")
        for sz in sorted(all_sizes.keys(), key=lambda x: -all_sizes[x])[:10]:
            print(f"    size {sz}: {all_sizes[sz]} ({100*all_sizes[sz]/total:.1f}%)")
    else:
        print(f"\n{label}: No proofs extracted (all budget-exceeded or SAT)")

# Save results
with open('lbd_analysis_results.json', 'w') as f:
    json.dump(results, f, indent=2, default=str)
print("\nResults saved to lbd_analysis_results.json")
