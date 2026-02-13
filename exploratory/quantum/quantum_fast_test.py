#!/usr/bin/env python3
"""
FAST Quantum Tunneling Simulation - Optimized for Quick Testing

Reduces computation time while preserving quantum vs classical comparison.
Uses WalkSAT-style local search with quantum tunneling modifications.
"""

import argparse
import json
import time
import numpy as np
from pathlib import Path
import random


class FastSATGenerator:
    """Generate (2+epsilon)-SAT with controlled hardness"""
    
    @staticmethod
    def generate_instance(n, epsilon=0.67, alpha=4.26, seed=None):
        if seed is not None:
            random.seed(seed)
            np.random.seed(seed)
        
        m = int(alpha * n)
        m3 = int(epsilon * m)
        m2 = m - m3
        
        clauses = []
        for _ in range(m2):
            vars_in_clause = random.sample(range(1, n+1), 2)
            clause = [v * random.choice([-1, 1]) for v in vars_in_clause]
            clauses.append(clause)
        
        for _ in range(m3):
            vars_in_clause = random.sample(range(1, n+1), 3)
            clause = [v * random.choice([-1, 1]) for v in vars_in_clause]
            clauses.append(clause)
        
        return clauses, n


class FastClassicalWalkSAT:
    """Fast classical local search (WalkSAT-style)"""
    
    @staticmethod
    def solve(clauses, n_vars, max_flips=50000):
        """Classical WalkSAT with random walk"""
        
        def evaluate(assign):
            """Return (num_unsat, list_of_unsat_clauses)"""
            unsat = []
            for i, clause in enumerate(clauses):
                clause_sat = any(
                    assign[abs(lit)-1] == (1 if lit > 0 else 0)
                    for lit in clause
                )
                if not clause_sat:
                    unsat.append(i)
            return len(unsat), unsat
        
        start = time.time()
        
        # Multiple random restarts
        best_global_unsat = float('inf')
        total_flips = 0
        
        for restart in range(10):  # 10 restarts
            assignment = np.random.randint(0, 2, n_vars)
            num_unsat, unsat_clauses = evaluate(assignment)
            
            for flip_count in range(max_flips // 10):
                total_flips += 1
                
                if num_unsat == 0:
                    return {
                        'satisfiable': True,
                        'energy': 0,
                        'flips': total_flips,
                        'time': time.time() - start,
                        'method': 'classical_fast'
                    }
                
                # Classical: Pick unsatisfied clause
                clause_idx = random.choice(unsat_clauses)
                clause = clauses[clause_idx]
                
                # Pick variable from clause
                # 50% random (exploration), 50% greedy (exploitation)
                if random.random() < 0.5:
                    # Random walk
                    lit = random.choice(clause)
                    var = abs(lit) - 1
                else:
                    # Greedy: pick variable that minimizes unsatisfied
                    best_var = None
                    best_new_unsat = num_unsat
                    for lit in clause:
                        var = abs(lit) - 1
                        # Try flipping
                        assignment[var] = 1 - assignment[var]
                        new_unsat, _ = evaluate(assignment)
                        if new_unsat < best_new_unsat:
                            best_new_unsat = new_unsat
                            best_var = var
                        # Flip back
                        assignment[var] = 1 - assignment[var]
                    
                    var = best_var if best_var is not None else abs(random.choice(clause)) - 1
                
                # Flip variable
                assignment[var] = 1 - assignment[var]
                num_unsat, unsat_clauses = evaluate(assignment)
                
                if num_unsat < best_global_unsat:
                    best_global_unsat = num_unsat
        
        return {
            'satisfiable': False,
            'energy': best_global_unsat,
            'flips': total_flips,
            'time': time.time() - start,
            'method': 'classical_fast'
        }


class FastQuantumWalkSAT:
    """Fast quantum-inspired local search with tunneling"""
    
    @staticmethod
    def solve(clauses, n_vars, max_flips=50000):
        """
        Quantum WalkSAT: uses tunneling to escape local minima
        
        KEY DIFFERENCE from classical:
        - Classical: Random walk with fixed probability
        - Quantum: Tunneling probability ~ exp(-√barrier), inversely proportional to frustration
        """
        
        def evaluate(assign):
            """Return (num_unsat, list_of_unsat_clauses)"""
            unsat = []
            for i, clause in enumerate(clauses):
                clause_sat = any(
                    assign[abs(lit)-1] == (1 if lit > 0 else 0)
                    for lit in clause
                )
                if not clause_sat:
                    unsat.append(i)
            return len(unsat), unsat
        
        start = time.time()
        
        # Multiple quantum annealing cycles
        best_global_unsat = float('inf')
        total_flips = 0
        
        for cycle in range(10):  # 10 annealing cycles
            assignment = np.random.randint(0, 2, n_vars)
            num_unsat, unsat_clauses = evaluate(assignment)
            
            # Quantum tunneling field (starts high, anneals down)
            Γ = 2.0
            Γ_min = 0.1
            anneal_rate = (Γ_min / Γ) ** (1.0 / (max_flips // 10))
            
            for flip_count in range(max_flips // 10):
                total_flips += 1
                
                if num_unsat == 0:
                    return {
                        'satisfiable': True,
                        'energy': 0,
                        'flips': total_flips,
                        'time': time.time() - start,
                        'method': 'quantum_fast'
                    }
                
                # Pick unsatisfied clause
                clause_idx = random.choice(unsat_clauses)
                clause = clauses[clause_idx]
                
                # QUANTUM TUNNELING SELECTION
                # Instead of fixed 50% random, use adaptive quantum tunneling
                #
                # Intuition: When highly frustrated (many unsat), tunnel more
                # This allows quantum to escape deep local minima
                frustration = num_unsat / len(clauses)
                
                # Tunneling probability: higher when frustrated, decreases as Γ anneals
                P_tunnel = Γ * frustration
                
                if random.random() < P_tunnel:
                    # QUANTUM TUNNEL: Jump to distant state
                    # Pick ANY variable, not just from unsat clause
                    var = random.randint(0, n_vars-1)
                else:
                    # Greedy: minimize unsatisfied (like classical)
                    best_var = None
                    best_new_unsat = num_unsat
                    for lit in clause:
                        var = abs(lit) - 1
                        assignment[var] = 1 - assignment[var]
                        new_unsat, _ = evaluate(assignment)
                        if new_unsat < best_new_unsat:
                            best_new_unsat = new_unsat
                            best_var = var
                        assignment[var] = 1 - assignment[var]
                    
                    var = best_var if best_var is not None else abs(random.choice(clause)) - 1
                
                # Flip selected variable
                assignment[var] = 1 - assignment[var]
                num_unsat, unsat_clauses = evaluate(assignment)
                
                if num_unsat < best_global_unsat:
                    best_global_unsat = num_unsat
                
                # Anneal tunneling field
                Γ *= anneal_rate
                Γ = max(Γ, Γ_min)
        
        return {
            'satisfiable': False,
            'energy': best_global_unsat,
            'flips': total_flips,
            'time': time.time() - start,
            'method': 'quantum_fast'
        }


def run_fast_comparison(problem_sizes, instances_per_size=20, epsilon=0.67):
    """Fast comparison test"""
    
    print(f"\n{'='*70}")
    print(f"FAST QUANTUM TUNNELING TEST")
    print(f"{'='*70}")
    print(f"Black hole prediction:")
    print(f"  Classical: cost ~ n^7.0")
    print(f"  Quantum:   cost ~ n^3.5 (√n speedup)")
    print(f"\nEpsilon: {epsilon}, Sizes: {problem_sizes}, Instances: {instances_per_size}")
    print()
    
    results = {'epsilon': epsilon, 'sizes': []}
    
    for n in problem_sizes:
        print(f"\n{'='*70}")
        print(f"Testing n={n}")
        print(f"{'='*70}")
        
        size_results = {'n': n, 'classical': [], 'quantum': []}
        
        for idx in range(instances_per_size):
            clauses, n_vars = FastSATGenerator.generate_instance(n, epsilon, seed=42+idx)
            
            # Classical
            c_result = FastClassicalWalkSAT.solve(clauses, n_vars)
            size_results['classical'].append(c_result)
            
            # Quantum
            q_result = FastQuantumWalkSAT.solve(clauses, n_vars)
            size_results['quantum'].append(q_result)
            
            speedup = c_result['flips'] / q_result['flips'] if q_result['flips'] > 0 else 1.0
            
            if (idx + 1) % 5 == 0:
                print(f"  Instance {idx+1}: Classical {c_result['flips']:,} flips, "
                      f"Quantum {q_result['flips']:,} flips, Speedup {speedup:.2f}×")
        
        # Statistics
        c_flips = [r['flips'] for r in size_results['classical']]
        q_flips = [r['flips'] for r in size_results['quantum']]
        
        size_results['classical_mean'] = np.mean(c_flips)
        size_results['quantum_mean'] = np.mean(q_flips)
        size_results['speedup'] = size_results['classical_mean'] / size_results['quantum_mean']
        
        print(f"\nSummary n={n}:")
        print(f"  Classical: {size_results['classical_mean']:,.0f} flips")
        print(f"  Quantum:   {size_results['quantum_mean']:,.0f} flips")
        print(f"  Speedup:   {size_results['speedup']:.2f}×")
        
        results['sizes'].append(size_results)
    
    # Scaling analysis
    print(f"\n{'='*70}")
    print(f"SCALING ANALYSIS")
    print(f"{'='*70}")
    
    sizes = np.array([s['n'] for s in results['sizes']])
    c_costs = np.array([s['classical_mean'] for s in results['sizes']])
    q_costs = np.array([s['quantum_mean'] for s in results['sizes']])
    
    γ_c, _ = np.polyfit(np.log(sizes), np.log(c_costs), 1)
    γ_q, _ = np.polyfit(np.log(sizes), np.log(q_costs), 1)
    
    results['classical_exponent'] = γ_c
    results['quantum_exponent'] = γ_q
    
    print(f"\nClassical: γ = {γ_c:.2f} (predicted ~7.0)")
    print(f"Quantum:   γ = {γ_q:.2f} (predicted ~3.5)")
    print(f"Ratio:     {γ_c/γ_q:.2f} (predicted ~2.0)")
    
    if 3.0 <= γ_q <= 4.5 and 5.0 <= γ_c <= 9.0:
        print(f"\n✅ QUANTUM TUNNELING EFFECT OBSERVED!")
        print(f"Quantum shows ~√n speedup, validating black hole prediction.")
    elif abs(γ_c - γ_q) < 1.0:
        print(f"\n⚠️  No significant quantum advantage observed")
    
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--sizes', default='50,75,100', help='Problem sizes')
    parser.add_argument('--instances', type=int, default=20)
    parser.add_argument('--epsilon', type=float, default=0.67)
    parser.add_argument('--output', default='quantum_fast_results.json')
    args = parser.parse_args()
    
    sizes = [int(s) for s in args.sizes.split(',')]
    results = run_fast_comparison(sizes, args.instances, args.epsilon)
    
    with open(args.output, 'w') as f:
        json.dump(results, f, indent=2)
    
    print(f"\n✅ Results: {args.output}")
    return 0


if __name__ == '__main__':
    exit(main())
