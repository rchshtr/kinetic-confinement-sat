#!/usr/bin/env python3
"""
Two experiments:
1. Check if PySAT can extract learned clause / proof data (LBD proxy)
2. Run alpha=3.5 pure 3-SAT control for depth ratio comparison
"""
import random
import numpy as np
import json
import time

def generate_3sat(n, alpha, seed=None):
    """Generate pure 3-SAT at given alpha."""
    if seed is not None:
        random.seed(seed)
    m = int(alpha * n)
    clauses = []
    for _ in range(m):
        vs = random.sample(range(1, n+1), 3)
        clause = [v if random.random() < 0.5 else -v for v in vs]
        clauses.append(clause)
    return clauses

def generate_2eps_sat(n, epsilon, alpha=4.26, seed=None):
    """Generate (2+eps)-SAT."""
    if seed is not None:
        random.seed(seed)
    m = int(alpha * n)
    n3 = int(epsilon * m)
    n2 = m - n3
    clauses = []
    for _ in range(n3):
        vs = random.sample(range(1, n+1), 3)
        clauses.append([v if random.random() < 0.5 else -v for v in vs])
    for _ in range(n2):
        vs = random.sample(range(1, n+1), 2)
        clauses.append([v if random.random() < 0.5 else -v for v in vs])
    return clauses

def measure_fixpoint_depth(clauses, n, solver_cls, conf_budget=50000):
    """Measure propagation fixpoint depth."""
    from pysat.solvers import Solver
    
    # First solve
    s = Solver(name=solver_cls, bootstrap_with=clauses)
    s.conf_budget(conf_budget)
    status = s.solve_limited()
    
    if status is None or status == False:
        s.delete()
        return None, status
    
    model = s.get_model()
    stats = s.accum_stats()
    decisions = stats.get('decisions', 0)
    s.delete()
    
    # Measure fixpoint depth
    s2 = Solver(name=solver_cls, bootstrap_with=clauses)
    assignment = {abs(l): l for l in model}
    
    assumptions = []
    n_decisions = 0
    
    for var in range(1, n+1):
        # Check if already propagated
        lit = assignment[var]
        status, propagated = s2.propagate(assumptions=assumptions)
        
        propagated_vars = set(abs(l) for l in propagated)
        
        if var not in propagated_vars:
            n_decisions += 1
        
        assumptions.append(lit)
    
    s2.delete()
    
    depth_ratio = n_decisions / n
    return depth_ratio, decisions

# ============================================================
# EXPERIMENT 1: Check proof/learned clause extraction
# ============================================================
print("=" * 60)
print("EXPERIMENT 1: Proof / Learned Clause Extraction")
print("=" * 60)

from pysat.solvers import Glucose3, Minisat22

# Generate UNSAT instance
random.seed(42)
clauses_unsat = generate_3sat(30, 5.0, seed=42)  # high alpha = likely UNSAT

print("\nTesting Glucose3 with_proof=True...")
try:
    g = Glucose3(with_proof=True)
    for c in clauses_unsat:
        g.add_clause(c)
    result = g.solve()
    print(f"  SAT: {result}")
    if not result:
        proof = g.get_proof()
        if proof:
            print(f"  Proof lines: {len(proof)}")
            # Parse DRAT proof
            add_lines = [l for l in proof if not l.startswith('d ')]
            del_lines = [l for l in proof if l.startswith('d ')]
            print(f"  Add lines: {len(add_lines)}, Delete lines: {len(del_lines)}")
            
            # Clause widths (subtract trailing 0)
            widths = []
            for line in add_lines:
                lits = line.strip().split()
                w = len([x for x in lits if x != '0'])
                widths.append(w)
            
            if widths:
                print(f"  Learned clause widths:")
                print(f"    Mean: {np.mean(widths):.2f}")
                print(f"    Median: {np.median(widths):.1f}")
                print(f"    Min: {min(widths)}, Max: {max(widths)}")
                print(f"    Distribution: ", end="")
                from collections import Counter
                wc = Counter(widths)
                for w in sorted(wc.keys())[:10]:
                    print(f"w={w}:{wc[w]} ", end="")
                print()
        else:
            print("  No proof returned")
    g.delete()
except Exception as e:
    print(f"  Error: {e}")

# Test with a threshold 3-SAT instance
print("\nTesting at threshold (alpha=4.26, n=50)...")
for alpha_test in [3.5, 4.26]:
    for seed in range(100):
        clauses_test = generate_3sat(50, alpha_test, seed=seed)
        try:
            g = Glucose3(with_proof=True)
            for c in clauses_test:
                g.add_clause(c)
            result = g.solve()
            if not result:
                proof = g.get_proof()
                if proof:
                    add_lines = [l for l in proof if not l.startswith('d ')]
                    widths = []
                    for line in add_lines:
                        lits = line.strip().split()
                        w = len([x for x in lits if x != '0'])
                        widths.append(w)
                    if widths:
                        print(f"  alpha={alpha_test}, seed={seed}: UNSAT, {len(widths)} learned clauses, mean_width={np.mean(widths):.2f}, median={np.median(widths):.0f}")
                        break
                g.delete()
        except:
            pass

# ============================================================
# EXPERIMENT 2: alpha=3.5 pure 3-SAT depth control
# ============================================================
print("\n" + "=" * 60)
print("EXPERIMENT 2: Depth Ratio Control (alpha=3.5 vs 4.26)")
print("=" * 60)

configs = [
    ("3-SAT alpha=3.5 (easy)", 3.5, 1.0),
    ("3-SAT alpha=4.0 (moderate)", 4.0, 1.0),
    ("3-SAT alpha=4.26 (threshold)", 4.26, 1.0),
    ("(2+0.95)-SAT alpha=4.26", 4.26, 0.95),
]

n_sizes = [100, 200]
n_instances = 50
solver_name = 'cd153'  # CaDiCaL — faster and respects budgets

results = {}

for label, alpha, epsilon in configs:
    print(f"\n--- {label} ---")
    for n in n_sizes:
        depths = []
        decisions_list = []
        n_sat = 0
        n_unsat = 0
        n_budget = 0
        
        for i in range(n_instances):
            seed = 1000 + i
            if epsilon < 1.0:
                clauses = generate_2eps_sat(n, epsilon, alpha=alpha, seed=seed)
            else:
                clauses = generate_3sat(n, alpha, seed=seed)
            
            depth, dec_or_status = measure_fixpoint_depth(clauses, n, solver_name, conf_budget=50000)
            
            if depth is not None:
                depths.append(depth)
                decisions_list.append(dec_or_status)
                n_sat += 1
            elif dec_or_status == False:
                n_unsat += 1
            else:
                n_budget += 1
        
        key = f"{label}|n={n}"
        results[key] = {
            'label': label, 'alpha': alpha, 'epsilon': epsilon, 'n': n,
            'n_sat': n_sat, 'n_unsat': n_unsat, 'n_budget': n_budget,
            'depths': depths,
            'decisions': decisions_list
        }
        
        if depths:
            print(f"  n={n}: SAT={n_sat} UNSAT={n_unsat} OVER={n_budget}  depth/n={np.mean(depths):.4f}+/-{np.std(depths):.4f}  decisions={np.mean(decisions_list):.0f}")
        else:
            print(f"  n={n}: SAT={n_sat} UNSAT={n_unsat} OVER={n_budget}  (no SAT instances)")

# Also do n=300 for the key comparisons
print("\n--- n=300 (threshold only, budget-limited) ---")
for label, alpha, epsilon in [("3-SAT alpha=3.5", 3.5, 1.0), ("3-SAT alpha=4.26", 4.26, 1.0)]:
    depths = []
    decisions_list = []
    n_sat = 0
    n_unsat = 0
    n_budget = 0
    
    for i in range(n_instances):
        seed = 1000 + i
        clauses = generate_3sat(300, alpha, seed=seed)
        depth, dec = measure_fixpoint_depth(clauses, 300, solver_name, conf_budget=50000)
        
        if depth is not None:
            depths.append(depth)
            decisions_list.append(dec)
            n_sat += 1
        elif dec == False:
            n_unsat += 1
        else:
            n_budget += 1
    
    key = f"{label}|n=300"
    results[key] = {
        'label': label, 'alpha': alpha, 'epsilon': epsilon, 'n': 300,
        'n_sat': n_sat, 'n_unsat': n_unsat, 'n_budget': n_budget,
        'depths': depths, 'decisions': decisions_list
    }
    
    if depths:
        print(f"  {label}, n=300: SAT={n_sat} UNSAT={n_unsat} OVER={n_budget}  depth/n={np.mean(depths):.4f}+/-{np.std(depths):.4f}  decisions={np.mean(decisions_list):.0f}")
    else:
        print(f"  {label}, n=300: SAT={n_sat} UNSAT={n_unsat} OVER={n_budget}  (no SAT instances)")

# Summary table
print("\n" + "=" * 60)
print("SUMMARY: depth/n comparison")
print("=" * 60)
print(f"{'Config':<35} {'n=100':>12} {'n=200':>12} {'n=300':>12}")
print("-" * 71)
for label, alpha, epsilon in configs + [("3-SAT alpha=3.5", 3.5, 1.0)]:
    row = f"{label:<35}"
    for n in [100, 200, 300]:
        key = f"{label}|n={n}"
        if key in results and results[key]['depths']:
            d = results[key]
            row += f" {np.mean(d['depths']):.4f}+/-{np.std(d['depths']):.3f}"
        else:
            row += f" {'---':>12}"
    print(row)

# Save results
save_data = {}
for k, v in results.items():
    save_data[k] = {kk: vv for kk, vv in v.items() if kk != 'depths' and kk != 'decisions'}
    save_data[k]['mean_depth'] = float(np.mean(v['depths'])) if v['depths'] else None
    save_data[k]['std_depth'] = float(np.std(v['depths'])) if v['depths'] else None
    save_data[k]['mean_decisions'] = float(np.mean(v['decisions'])) if v['decisions'] else None

with open('alpha_control_results.json', 'w') as f:
    json.dump(save_data, f, indent=2)
print("\nSaved to alpha_control_results.json")
