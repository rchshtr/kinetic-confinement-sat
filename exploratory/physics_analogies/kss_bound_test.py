#!/usr/bin/env python3
"""
KSS Bound Validation Test

Tests if viscosity/entropy ratio η = R/D_H reaches minimum at critical epsilon,
and whether that minimum matches KSS bound of ~0.08 (1/4π in natural units).

Measures:
- Backtracking ratio R = backtracks/decisions
- Path divergence D_H (Hamming distance between solution paths)
- Ratio η(ε) = R(ε) / D_H(ε)

Expected: min(η) ≈ 0.08 at ε = ε_c
"""

import argparse
import json
import random
import numpy as np
from pathlib import Path
from typing import List, Tuple, Optional
from dataclasses import dataclass, asdict
from tqdm import tqdm

from pysat.formula import CNF
from pysat.solvers import Minisat22, Glucose3, Cadical153


@dataclass
class KSSResult:
    """Results for KSS bound measurement."""
    epsilon: float
    n_vars: int
    solver_name: str
    instance_id: int
    
    decisions: int
    conflicts: int  # ≈ backtracks
    backtrack_ratio: float  # R = conflicts/decisions
    
    # Path divergence computed from multiple runs
    path_divergence: Optional[float] = None


def generate_hybrid_sat(n_vars: int, epsilon: float, alpha: float = 4.26, 
                       seed: Optional[int] = None) -> CNF:
    """Generate (2+ε)-SAT instance."""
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


def solve_with_path(solver_class, cnf: CNF, seed: int) -> Tuple[bool, List[int], int, int]:
    """
    Solve and return solution path.
    
    Returns:
        (satisfiable, solution_path, decisions, conflicts)
    """
    solver = solver_class()
    
    for clause in cnf.clauses:
        solver.add_clause(clause)
    
    result = solver.solve()
    
    stats = solver.accum_stats()
    decisions = stats.get('decisions', 0)
    conflicts = stats.get('conflicts', 0)
    
    if result:
        model = solver.get_model()
    else:
        model = []
    
    solver.delete()
    
    return result, model, decisions, conflicts


def compute_hamming_distance(path1: List[int], path2: List[int]) -> float:
    """
    Compute normalized Hamming distance between two solution paths.
    
    Returns:
        Fraction of variables with different assignments (0.0 to 1.0)
    """
    if len(path1) == 0 or len(path2) == 0:
        return 1.0
    
    # Convert to sets of positive literals
    set1 = set(abs(v) if v > 0 else -abs(v) for v in path1)
    set2 = set(abs(v) if v > 0 else -abs(v) for v in path2)
    
    # Count differences
    n_vars = max(len(set1), len(set2))
    if n_vars == 0:
        return 0.0
    
    differences = 0
    all_vars = set1.union(set2)
    
    for var in all_vars:
        if (var in set1) != (var in set2):
            differences += 1
        elif var in set1 and var in set2:
            # Check if signs differ
            if (var in set(path1)) != (var in set(path2)):
                differences += 1
    
    return differences / n_vars if n_vars > 0 else 0.0


def measure_path_divergence(solver_class, cnf: CNF, n_runs: int = 10) -> float:
    """
    Measure average path divergence by solving same instance with different random seeds.
    
    Returns:
        Average Hamming distance between solution paths
    """
    paths = []
    
    for run in range(n_runs):
        result, path, _, _ = solve_with_path(solver_class, cnf, seed=run)
        if result:  # Only use SAT instances
            paths.append(path)
    
    if len(paths) < 2:
        return 1.0  # Maximum divergence if we can't compare
    
    # Compute pairwise distances
    distances = []
    for i in range(len(paths)):
        for j in range(i+1, len(paths)):
            dist = compute_hamming_distance(paths[i], paths[j])
            distances.append(dist)
    
    return np.mean(distances) if distances else 1.0


def run_kss_test(n_vars: int,
                epsilon_values: List[float],
                n_instances: int,
                solver_classes: List,
                output_file: Path,
                n_divergence_runs: int = 10) -> dict:
    """Run KSS bound validation."""
    
    print(f"\n{'='*80}")
    print(f"KSS BOUND VALIDATION: n={n_vars}")
    print(f"Testing {len(epsilon_values)} epsilon values, {n_instances} instances each")
    print(f"Computing path divergence with {n_divergence_runs} runs per instance")
    print(f"{'='*80}\n")
    
    all_results = []
    
    for solver_class in solver_classes:
        solver_name = solver_class.__name__
        print(f"\nSolver: {solver_name}")
        
        for epsilon in tqdm(epsilon_values, desc="Epsilon scan"):
            for instance_id in range(n_instances):
                # Generate instance
                seed = hash((n_vars, epsilon, instance_id, solver_name)) % (2**31)
                cnf = generate_hybrid_sat(n_vars, epsilon, 4.26, seed)
                
                # Solve once for basic stats
                result, path, decisions, conflicts = solve_with_path(solver_class, cnf, seed)
                
                backtrack_ratio = conflicts / decisions if decisions > 0 else 0.0
                
                # Compute path divergence (expensive - fewer runs)
                path_div = measure_path_divergence(solver_class, cnf, n_divergence_runs)
                
                result_obj = KSSResult(
                    epsilon=float(epsilon),
                    n_vars=int(n_vars),
                    solver_name=solver_name,
                    instance_id=int(instance_id),
                    decisions=int(decisions),
                    conflicts=int(conflicts),
                    backtrack_ratio=float(backtrack_ratio),
                    path_divergence=float(path_div)
                )
                
                all_results.append(result_obj)
    
    # Compute statistics per (solver, epsilon)
    summary = {}
    
    for solver_class in solver_classes:
        solver_name = solver_class.__name__
        solver_results = [r for r in all_results if r.solver_name == solver_name]
        
        eps_stats = {}
        for eps in epsilon_values:
            eps_results = [r for r in solver_results if abs(r.epsilon - eps) < 0.001]
            
            if eps_results:
                R_values = [r.backtrack_ratio for r in eps_results]
                D_values = [r.path_divergence for r in eps_results if r.path_divergence is not None]
                
                R_mean = float(np.mean(R_values))
                D_mean = float(np.mean(D_values)) if D_values else 1.0
                
                eta = R_mean / D_mean if D_mean > 0 else 0.0
                
                eps_stats[f"{eps:.3f}"] = {
                    'R_mean': R_mean,
                    'R_std': float(np.std(R_values)),
                    'D_H_mean': D_mean,
                    'D_H_std': float(np.std(D_values)) if D_values else 0.0,
                    'eta': eta,
                    'n_samples': len(eps_results)
                }
        
        # Find minimum eta
        min_eta = min((stats['eta'] for stats in eps_stats.values()))
        min_eps = min((float(eps) for eps, stats in eps_stats.items() 
                      if abs(stats['eta'] - min_eta) < 0.001))
        
        summary[solver_name] = {
            'epsilon_stats': eps_stats,
            'min_eta': min_eta,
            'epsilon_at_min_eta': min_eps,
            'kss_bound': 0.08,
            'kss_deviation': abs(min_eta - 0.08)
        }
        
        print(f"\n  {solver_name}: min(η) = {min_eta:.4f} at ε = {min_eps:.3f}")
        print(f"    KSS bound = 0.08, deviation = {abs(min_eta - 0.08):.4f}")
    
    # Save results
    output = {
        'parameters': {
            'n_vars': n_vars,
            'epsilon_values': [float(e) for e in epsilon_values],
            'n_instances': n_instances,
            'n_divergence_runs': n_divergence_runs,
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
    parser = argparse.ArgumentParser(description='KSS bound validation test')
    parser.add_argument('--sizes', type=str, default='100,200,300,500',
                       help='Comma-separated problem sizes')
    parser.add_argument('--epsilon-min', type=float, default=0.85)
    parser.add_argument('--epsilon-max', type=float, default=1.0)
    parser.add_argument('--epsilon-step', type=float, default=0.02)
    parser.add_argument('--instances', type=int, default=100,
                       help='Instances per epsilon')
    parser.add_argument('--divergence-runs', type=int, default=10,
                       help='Runs per instance for path divergence')
    parser.add_argument('--output', type=str, default='kss_bound_results.json')
    
    args = parser.parse_args()
    
    sizes = [int(s) for s in args.sizes.split(',')]
    epsilon_values = np.arange(args.epsilon_min, args.epsilon_max + args.epsilon_step/2,
                              args.epsilon_step).tolist()
    
    solver_classes = [Minisat22, Glucose3, Cadical153]
    
    for n in sizes:
        output_file = Path(args.output.replace('.json', f'_n{n}.json'))
        run_kss_test(
            n_vars=n,
            epsilon_values=epsilon_values,
            n_instances=args.instances,
            solver_classes=solver_classes,
            output_file=output_file,
            n_divergence_runs=args.divergence_runs
        )


if __name__ == '__main__':
    main()
