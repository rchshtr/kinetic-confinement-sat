#!/usr/bin/env python3
"""
Efficiency Paradox Validation

Tests if backtracking ratio R = conflicts/decisions reaches MINIMUM at critical epsilon,
despite this being where total cost is maximum (the "efficiency paradox").

Expected: R(ε_c) < R(ε < ε_c) and R(ε_c) < R(ε > ε_c)
"""

import argparse
import json
import random
import numpy as np
from pathlib import Path
from typing import List
from dataclasses import dataclass, asdict
from tqdm import tqdm

from pysat.formula import CNF
from pysat.solvers import Minisat22, Glucose3, Cadical153


@dataclass
class EfficiencyResult:
    epsilon: float
    n_vars: int
    solver_name: str
    instance_id: int
    
    decisions: int
    conflicts: int
    propagations: int
    backtrack_ratio: float  # R = conflicts/decisions


def generate_hybrid_sat(n_vars: int, epsilon: float, alpha: float = 4.26,
                       seed: int = None) -> CNF:
    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)
    
    n_clauses = int(alpha * n_vars)
    n_3clauses = int(epsilon * n_clauses)
    n_2clauses = n_clauses - n_3clauses
    
    cnf = CNF()
    
    for _ in range(n_2clauses):
        vars_selected = random.sample(range(1, n_vars + 1), 2)
        signs = [random.choice([-1, 1]) for _ in range(2)]
        clause = [signs[i] * vars_selected[i] for i in range(2)]
        cnf.append(clause)
    
    for _ in range(n_3clauses):
        vars_selected = random.sample(range(1, n_vars + 1), 3)
        signs = [random.choice([-1, 1]) for _ in range(3)]
        clause = [signs[i] * vars_selected[i] for i in range(3)]
        cnf.append(clause)
    
    return cnf


def test_efficiency_paradox(n_vars: int,
                           epsilon_values: List[float],
                           n_instances: int,
                           solver_classes: List,
                           output_file: Path) -> dict:
    
    print(f"\n{'='*80}")
    print(f"EFFICIENCY PARADOX TEST: n={n_vars}")
    print(f"Testing {len(epsilon_values)} epsilon values, {n_instances} instances")
    print(f"Measuring backtracking ratio R = conflicts/decisions")
    print(f"{'='*80}\n")
    
    all_results = []
    
    for solver_class in solver_classes:
        solver_name = solver_class.__name__
        print(f"\nSolver: {solver_name}")
        
        for epsilon in tqdm(epsilon_values, desc="Epsilon scan"):
            for instance_id in range(n_instances):
                seed = hash((n_vars, epsilon, instance_id, solver_name)) % (2**31)
                cnf = generate_hybrid_sat(n_vars, epsilon, 4.26, seed)
                
                solver = solver_class()
                for clause in cnf.clauses:
                    solver.add_clause(clause)
                
                solver.solve()
                stats = solver.accum_stats()
                
                decisions = stats.get('decisions', 0)
                conflicts = stats.get('conflicts', 0)
                propagations = stats.get('propagations', 0)
                
                backtrack_ratio = conflicts / decisions if decisions > 0 else 0.0
                
                solver.delete()
                
                result = EfficiencyResult(
                    epsilon=float(epsilon),
                    n_vars=int(n_vars),
                    solver_name=solver_name,
                    instance_id=int(instance_id),
                    decisions=int(decisions),
                    conflicts=int(conflicts),
                    propagations=int(propagations),
                    backtrack_ratio=float(backtrack_ratio)
                )
                
                all_results.append(result)
    
    # Analyze per solver
    summary = {}
    for solver_class in solver_classes:
        solver_name = solver_class.__name__
        solver_results = [r for r in all_results if r.solver_name == solver_name]
        
        eps_stats = {}
        for eps in epsilon_values:
            eps_results = [r for r in solver_results if abs(r.epsilon - eps) < 0.001]
            
            if eps_results:
                R_values = [r.backtrack_ratio for r in eps_results]
                dec_values = [r.decisions for r in eps_results]
                
                eps_stats[f"{eps:.3f}"] = {
                    'R_mean': float(np.mean(R_values)),
                    'R_std': float(np.std(R_values)),
                    'decisions_mean': float(np.mean(dec_values)),
                    'n_samples': len(eps_results)
                }
        
        # Find minimum R
        min_R = min(stats['R_mean'] for stats in eps_stats.values())
        eps_at_min_R = min(float(eps) for eps, stats in eps_stats.items()
                          if abs(stats['R_mean'] - min_R) < 1e-6)
        
        # Find maximum decisions (should be near eps_at_min_R for paradox)
        max_decisions = max(stats['decisions_mean'] for stats in eps_stats.values())
        eps_at_max_dec = min(float(eps) for eps, stats in eps_stats.items()
                            if abs(stats['decisions_mean'] - max_decisions) < 1e-6)
        
        summary[solver_name] = {
            'epsilon_stats': eps_stats,
            'min_R': min_R,
            'epsilon_at_min_R': eps_at_min_R,
            'max_decisions': max_decisions,
            'epsilon_at_max_decisions': eps_at_max_dec,
            'paradox_confirmed': abs(eps_at_min_R - eps_at_max_dec) < 0.05
        }
        
        print(f"\n  {solver_name}:")
        print(f"    Min R = {min_R:.4f} at ε = {eps_at_min_R:.3f}")
        print(f"    Max decisions at ε = {eps_at_max_dec:.3f}")
        print(f"    Paradox confirmed: {summary[solver_name]['paradox_confirmed']}")
    
    output = {
        'parameters': {
            'n_vars': n_vars,
            'epsilon_values': [float(e) for e in epsilon_values],
            'n_instances': n_instances,
            'solvers': [s.__name__ for s in solver_classes]
        },
        'raw_results': [asdict(r) for r in all_results],
        'summary': summary
    }
    
    with open(output_file, 'w') as f:
        json.dump(output, f, indent=2)
    
    print(f"\nResults saved to: {output_file}")
    return output


def main():
    parser = argparse.ArgumentParser(description='Efficiency paradox validation')
    parser.add_argument('--sizes', type=str, default='100,200,300,500',
                       help='Comma-separated problem sizes')
    parser.add_argument('--epsilon-min', type=float, default=0.85)
    parser.add_argument('--epsilon-max', type=float, default=1.0)
    parser.add_argument('--epsilon-step', type=float, default=0.01)
    parser.add_argument('--instances', type=int, default=150)
    parser.add_argument('--output', type=str, default='efficiency_paradox.json')
    
    args = parser.parse_args()
    
    sizes = [int(s) for s in args.sizes.split(',')]
    epsilon_values = np.arange(args.epsilon_min, args.epsilon_max + args.epsilon_step/2,
                              args.epsilon_step).tolist()
    solver_classes = [Minisat22, Glucose3, Cadical153]
    
    for n in sizes:
        output_file = Path(args.output.replace('.json', f'_n{n}.json'))
        test_efficiency_paradox(n, epsilon_values, args.instances, solver_classes, output_file)


if __name__ == '__main__':
    main()
