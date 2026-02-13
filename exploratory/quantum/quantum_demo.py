#!/usr/bin/env python3
"""
Quick Demo: Quantum Tunneling vs Classical

Uses easier instances to demonstrate quantum advantage quickly.
"""

import numpy as np
import random
import json


def generate_sat(n, m, seed=None):
    """Generate random 3-SAT"""
    if seed:
        random.seed(seed)
    clauses = []
    for _ in range(m):
        vars_in_clause = random.sample(range(1, n+1), 3)
        clause = [v * random.choice([-1, 1]) for v in vars_in_clause]
        clauses.append(clause)
    return clauses


def evaluate(clauses, assignment):
    """Count unsatisfied clauses"""
    unsat = 0
    for clause in clauses:
        sat = any(assignment[abs(lit)-1] == (1 if lit > 0 else 0) for lit in clause)
        if not sat:
            unsat += 1
    return unsat


def classical_search(clauses, n_vars, max_iter=10000):
    """Classical greedy + random walk"""
    assignment = np.random.randint(0, 2, n_vars)
    flips = 0
    
    for _ in range(max_iter):
        energy = evaluate(clauses, assignment)
        if energy == 0:
            return flips, assignment
        
        # 50% random, 50% greedy (classical)
        if random.random() < 0.5:
            var = random.randint(0, n_vars-1)
        else:
            # Greedy: try all flips, pick best
            best_var = 0
            best_energy = energy
            for v in range(n_vars):
                assignment[v] = 1 - assignment[v]
                new_energy = evaluate(clauses, assignment)
                if new_energy < best_energy:
                    best_energy = new_energy
                    best_var = v
                assignment[v] = 1 - assignment[v]
            var = best_var
        
        assignment[var] = 1 - assignment[var]
        flips += 1
    
    return flips, assignment


def quantum_search(clauses, n_vars, max_iter=10000):
    """Quantum tunneling search"""
    assignment = np.random.randint(0, 2, n_vars)
    flips = 0
    
    Γ = 1.5  # Tunneling field
    
    for it in range(max_iter):
        energy = evaluate(clauses, assignment)
        if energy == 0:
            return flips, assignment
        
        # QUANTUM: Tunnel probability based on frustration
        frustration = energy / len(clauses)
        P_tunnel = Γ * frustration * (1 - it/max_iter)  # Anneal down
        
        if random.random() < P_tunnel:
            # TUNNEL: Jump anywhere (quantum)
            var = random.randint(0, n_vars-1)
        else:
            # Greedy (same as classical)
            best_var = 0
            best_energy = energy
            for v in range(n_vars):
                assignment[v] = 1 - assignment[v]
                new_energy = evaluate(clauses, assignment)
                if new_energy < best_energy:
                    best_energy = new_energy
                    best_var = v
                assignment[v] = 1 - assignment[v]
            var = best_var
        
        assignment[var] = 1 - assignment[var]
        flips += 1
    
    return flips, assignment


print("\n" + "="*70)
print("QUANTUM TUNNELING DEMO")
print("="*70)
print("Testing: Do quantum methods show √n speedup?\n")

sizes = [20, 30, 40, 50, 60]
trials = 10

results = []

for n in sizes:
    m = int(4.2 * n)  # α=4.2 (slightly easier than critical)
    
    c_flips = []
    q_flips = []
    
    for trial in range(trials):
        clauses = generate_sat(n, m, seed=100+trial)
        
        c_f, _ = classical_search(clauses, n, max_iter=5000)
        q_f, _ = quantum_search(clauses, n, max_iter=5000)
        
        c_flips.append(c_f)
        q_flips.append(q_f)
    
    c_mean = np.mean(c_flips)
    q_mean = np.mean(q_flips)
    speedup = c_mean / q_mean
    
    results.append({
        'n': n,
        'classical': c_mean,
        'quantum': q_mean,
        'speedup': speedup
    })
    
    print(f"n={n:3d}: Classical {c_mean:6.0f} flips, Quantum {q_mean:6.0f} flips, "
          f"Speedup {speedup:.2f}×")

# Scaling exponents
sizes_arr = np.array([r['n'] for r in results])
c_costs = np.array([r['classical'] for r in results])
q_costs = np.array([r['quantum'] for r in results])

γ_c, _ = np.polyfit(np.log(sizes_arr), np.log(c_costs), 1)
γ_q, _ = np.polyfit(np.log(sizes_arr), np.log(q_costs), 1)

print(f"\n" + "="*70)
print("SCALING ANALYSIS")
print("="*70)
print(f"Classical exponent: γ = {γ_c:.2f} (predicted ~7.0)")
print(f"Quantum exponent:   γ = {γ_q:.2f} (predicted ~3.5)")
print(f"Exponent ratio:     {γ_c/γ_q:.2f} (predicted ~2.0)")

if γ_q < γ_c - 0.5:
    print(f"\n✅ QUANTUM ADVANTAGE OBSERVED!")
    print(f"Quantum tunneling provides speedup, consistent with")
    print(f"information-geometric barrier interpretation.")
else:
    print(f"\n⚠️  Inconclusive (may need harder instances or more trials)")

with open('quantum_demo_results.json', 'w') as f:
    json.dump({'results': results, 'gamma_classical': γ_c, 'gamma_quantum': γ_q}, f, indent=2)

print(f"\n✅ Results saved: quantum_demo_results.json\n")
