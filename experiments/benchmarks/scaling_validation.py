#!/usr/bin/env python3
"""
Scaling Validation: Test ghost funnels at n=200, 500, 1000
Critical experiment to validate whether phenomenon persists at larger problem sizes

Focus on essential measurements:
1. Decision count cliff across ε (most critical)
2. Reduced instance count (N=100 per ε for speed)
3. Strategic ε sampling (7 points covering critical region)
"""

import json
import numpy as np
from pysat.solvers import Minisat22, Glucose3, Cadical153
from pysat.formula import CNF
import random
import time
from tqdm import tqdm
from typing import Dict, List, Tuple
import argparse
from datetime import datetime

# Set random seed for reproducibility
random.seed(42)
np.random.seed(42)


def generate_hybrid_sat(n_vars: int, epsilon: float, alpha: float = 4.26) -> CNF:
    """Generate (2+ε)-SAT instance."""
    n_clauses = int(alpha * n_vars)
    n_3clauses = int(epsilon * n_clauses)
    n_2clauses = n_clauses - n_3clauses
    
    cnf = CNF()
    
    # Generate 2-clauses
    for _ in range(n_2clauses):
        v1, v2 = random.sample(range(1, n_vars + 1), 2)
        s1, s2 = random.choice([-1, 1]), random.choice([-1, 1])
        cnf.append([s1 * v1, s2 * v2])
    
    # Generate 3-clauses
    for _ in range(n_3clauses):
        v1, v2, v3 = random.sample(range(1, n_vars + 1), 3)
        s1, s2, s3 = random.choice([-1, 1]), random.choice([-1, 1]), random.choice([-1, 1])
        cnf.append([s1 * v1, s2 * v2, s3 * v3])
    
    return cnf


def count_decisions_pysat(solver_class, cnf: CNF, timeout: int = 60) -> Tuple[int, bool, float]:
    """Solve using PySAT solver and count decisions."""
    solver = solver_class()
    start_time = time.time()
    
    try:
        # Add clauses to solver
        for clause in cnf.clauses:
            solver.add_clause(clause)
        
        # Solve with timeout
        result = solver.solve_limited(expect_interrupt=True)
        solve_time = time.time() - start_time
        
        # Get statistics
        stats = solver.accum_stats()
        decisions = stats.get('decisions', 0)
        
        solver.delete()
        return decisions, result, solve_time
    
    except Exception as e:
        solver.delete()
        return -1, False, -1


def run_scaling_experiment(n_vars: int, instances_per_epsilon: int = 100,
                          output_file: str = None) -> Dict:
    """
    Run scaling experiment for given problem size.
    
    Args:
        n_vars: Number of variables (200, 500, or 1000)
        instances_per_epsilon: Number of instances per ε value (default: 100)
        output_file: JSON output file path
    
    Returns:
        Dictionary with results for all solvers
    """
    
    # Strategic ε values: baseline, approach, cliff, after cliff, SAT transition
    epsilon_values = [0.0, 0.6, 0.67, 0.7, 0.8, 0.9, 1.0]
    
    # Adaptive timeout based on problem size
    if n_vars <= 200:
        timeout = 60  # 1 minute
    elif n_vars <= 500:
        timeout = 180  # 3 minutes
    else:
        timeout = 300  # 5 minutes
    
    solvers = {
        'MiniSat22': Minisat22,
        'Glucose3': Glucose3,
        'CaDiCaL153': Cadical153
    }
    
    results = {
        'metadata': {
            'n_vars': n_vars,
            'instances_per_epsilon': instances_per_epsilon,
            'epsilon_values': epsilon_values,
            'alpha': 4.26,
            'timeout': timeout,
            'timestamp': datetime.now().isoformat(),
            'seed': 42
        },
        'solvers': {}
    }
    
    print(f"\n{'='*70}")
    print(f"SCALING VALIDATION: n={n_vars} variables")
    print(f"{'='*70}")
    print(f"Instances per ε: {instances_per_epsilon}")
    print(f"Epsilon values: {epsilon_values}")
    print(f"Timeout per instance: {timeout}s")
    print(f"{'='*70}\n")
    
    for solver_name, solver_class in solvers.items():
        print(f"\n--- Testing {solver_name} ---")
        
        solver_results = []
        
        for epsilon in tqdm(epsilon_values, desc=f"{solver_name}"):
            decision_counts = []
            sat_counts = 0
            timeout_counts = 0
            solve_times = []
            
            for instance_idx in range(instances_per_epsilon):
                # Generate instance
                cnf = generate_hybrid_sat(n_vars, epsilon)
                
                # Solve and count decisions
                decisions, is_sat, solve_time = count_decisions_pysat(
                    solver_class, cnf, timeout
                )
                
                if decisions >= 0:  # Valid result
                    decision_counts.append(decisions)
                    if is_sat:
                        sat_counts += 1
                    solve_times.append(solve_time)
                else:  # Timeout or error
                    timeout_counts += 1
            
            # Calculate statistics
            if decision_counts:
                epsilon_result = {
                    'epsilon': epsilon,
                    'decisions_mean': float(np.mean(decision_counts)),
                    'decisions_std': float(np.std(decision_counts)),
                    'decisions_median': float(np.median(decision_counts)),
                    'decisions_min': int(np.min(decision_counts)),
                    'decisions_max': int(np.max(decision_counts)),
                    'sat_percentage': 100.0 * sat_counts / len(decision_counts),
                    'timeout_count': timeout_counts,
                    'avg_solve_time': float(np.mean(solve_times)) if solve_times else 0,
                    'instances_completed': len(decision_counts)
                }
            else:
                epsilon_result = {
                    'epsilon': epsilon,
                    'error': 'All instances timed out or failed',
                    'timeout_count': timeout_counts
                }
            
            solver_results.append(epsilon_result)
            
            # Print progress
            if decision_counts:
                mean_dec = epsilon_result['decisions_mean']
                sat_pct = epsilon_result['sat_percentage']
                print(f"  ε={epsilon:.2f}: {mean_dec:.1f} decisions, {sat_pct:.1f}% SAT")
        
        # Calculate cliff ratio (ε=1.0 vs ε=0.0)
        if solver_results[0].get('decisions_mean') and solver_results[-1].get('decisions_mean'):
            baseline = solver_results[0]['decisions_mean']
            peak = solver_results[-1]['decisions_mean']
            cliff_ratio = peak / baseline if baseline > 0 else 0
            print(f"\n  {solver_name} Cliff Ratio: {cliff_ratio:.1f}×")
        
        results['solvers'][solver_name] = {
            'data': solver_results,
            'cliff_ratio': cliff_ratio if 'cliff_ratio' in locals() else None
        }
    
    # Save results
    if output_file:
        # Create directory if it doesn't exist
        import os
        output_dir = os.path.dirname(output_file)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)
        
        with open(output_file, 'w') as f:
            json.dump(results, f, indent=2)
        print(f"\n✓ Results saved to: {output_file}")
    
    return results


def main():
    parser = argparse.ArgumentParser(
        description='Scaling validation for ghost funnel phenomenon'
    )
    parser.add_argument(
        '--variables', '-n', type=int, required=True,
        help='Number of variables (e.g., 200, 300, 500, 1000)'
    )
    parser.add_argument(
        '--instances', '-i', type=int, default=100,
        help='Instances per epsilon value (default: 100)'
    )
    parser.add_argument(
        '--output', '-o', type=str,
        help='Output JSON file (auto-generated if not specified)'
    )
    
    args = parser.parse_args()
    
    # Auto-generate output filename if not specified
    if not args.output:
        args.output = f'scaling_n{args.variables}_i{args.instances}.json'
    
    print(f"\n{'='*70}")
    print(f"GHOST FUNNEL SCALING VALIDATION")
    print(f"{'='*70}")
    print(f"Problem size: n={args.variables} variables")
    print(f"Instances per ε: {args.instances}")
    print(f"Output file: {args.output}")
    print(f"{'='*70}\n")
    
    # Estimate runtime
    total_instances = args.instances * 7 * 3  # 7 ε values × 3 solvers × instances
    est_time_per = 5 if args.variables == 200 else (20 if args.variables == 500 else 30)
    est_total_hours = (total_instances * est_time_per) / 3600
    
    print(f"Estimated runtime: {est_total_hours:.1f} hours")
    print(f"(Total instances: {total_instances})")
    
    # Run experiment
    start_time = time.time()
    results = run_scaling_experiment(
        args.variables,
        args.instances,
        args.output
    )
    elapsed = time.time() - start_time
    
    print(f"\n{'='*70}")
    print(f"SCALING EXPERIMENT COMPLETE")
    print(f"{'='*70}")
    print(f"Total time: {elapsed/3600:.2f} hours")
    print(f"Results saved to: {args.output}")
    
    # Print summary
    print(f"\n{'='*70}")
    print(f"CLIFF RATIO SUMMARY (n={args.variables})")
    print(f"{'='*70}")
    for solver_name, solver_data in results['solvers'].items():
        ratio = solver_data.get('cliff_ratio', 'N/A')
        if isinstance(ratio, float):
            print(f"{solver_name:15s}: {ratio:.1f}×")
        else:
            print(f"{solver_name:15s}: {ratio}")
    print(f"{'='*70}\n")


if __name__ == '__main__':
    main()
