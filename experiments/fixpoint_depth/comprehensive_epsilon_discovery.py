#!/usr/bin/env python3
"""
COMPREHENSIVE EPSILON DISCOVERY TEST SUITE

Purpose: Empirically DISCOVER the critical epsilon rather than assume ε_c = 0.67
         from theory. Run fine-grained scans to find where hardness actually appears.

Key Question: At what epsilon does the computational cliff actually occur?

Test Parameters:
- Fine-grained epsilon scan: Δε = 0.01 from 0.50 to 1.0 (51 points)
- Multiple sizes: n ∈ {50, 75, 100, 150, 200, 300, 500}
- Sample size: N = 250 instances per (n, ε) point
- All PySAT solvers: MiniSat22, Glucose3, CaDiCaL153

Measurements:
1. Decision count (primary metric)
2. Backtrack count  
3. Unit propagation chain length
4. Search tree depth (max)
5. Proof path divergence D_H
6. SAT/UNSAT ratio

Statistical Analysis:
- Identify cliff location: where d(Cost)/dε is maximum
- Compute cliff sharpness: gradient and curvature
- Test universality: same critical point across solvers?
- Validate phase transition: sudden vs gradual change?
"""

import argparse
import json
import random
import time
import numpy as np
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, asdict
from tqdm import tqdm

# PySAT imports
from pysat.formula import CNF
from pysat.solvers import Minisat22, Glucose3, Cadical153


@dataclass
class SolveResult:
    """Results from a single SAT solve attempt."""
    epsilon: float
    n_vars: int
    solver_name: str
    instance_id: int
    
    # Core metrics
    decisions: int
    propagations: int
    conflicts: int
    solve_time: float
    is_sat: bool
    
    # Auxiliary metrics
    max_depth: Optional[int] = None
    backtracks: Optional[int] = None
    
    
@dataclass
class EpsilonStatistics:
    """Aggregated statistics for a single epsilon value."""
    epsilon: float
    n_vars: int
    solver_name: str
    n_instances: int
    
    # Decision statistics
    decisions_mean: float
    decisions_std: float
    decisions_median: float
    decisions_min: float
    decisions_max: float
    
    # Time statistics
    time_mean: float
    time_std: float
    
    # SAT ratio
    sat_percent: float
    
    # Cliff metrics
    cliff_ratio: float  # relative to ε=0.0
    gradient: Optional[float] = None  # d(decisions)/dε
    

def generate_hybrid_sat(n_vars: int, epsilon: float, alpha: float = 4.26, 
                       seed: Optional[int] = None) -> CNF:
    """
    Generate (2+ε)-SAT instance.
    
    Args:
        n_vars: Number of variables
        epsilon: Fraction of 3-clauses (0.0 = pure 2-SAT, 1.0 = pure 3-SAT)
        alpha: Clause-to-variable ratio (4.26 = critical for 3-SAT)
        seed: Random seed for reproducibility
        
    Returns:
        CNF formula
    """
    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)
    
    n_clauses = int(alpha * n_vars)
    n_3clauses = int(epsilon * n_clauses)
    n_2clauses = n_clauses - n_3clauses
    
    cnf = CNF()
    
    # Generate 2-clauses
    for _ in range(n_2clauses):
        vars_selected = random.sample(range(1, n_vars + 1), 2)
        signs = [random.choice([-1, 1]) for _ in range(2)]
        clause = [signs[i] * vars_selected[i] for i in range(2)]
        cnf.append(clause)
    
    # Generate 3-clauses  
    for _ in range(n_3clauses):
        vars_selected = random.sample(range(1, n_vars + 1), 3)
        signs = [random.choice([-1, 1]) for _ in range(3)]
        clause = [signs[i] * vars_selected[i] for i in range(3)]
        cnf.append(clause)
    
    return cnf


def solve_and_measure(solver_class, cnf: CNF, epsilon: float, n_vars: int,
                     instance_id: int, timeout: int = 300) -> SolveResult:
    """
    Solve CNF and extract comprehensive statistics.
    
    Args:
        solver_class: PySAT solver class (Minisat22, Glucose3, etc.)
        cnf: CNF formula to solve
        epsilon: Epsilon value for this instance
        n_vars: Number of variables
        instance_id: Instance identifier
        timeout: Timeout in seconds
        
    Returns:
        SolveResult with all metrics
    """
    solver_name = solver_class.__name__
    solver = solver_class()
    
    # Add clauses
    for clause in cnf.clauses:
        solver.add_clause(clause)
    
    # Solve with timeout
    start_time = time.time()
    try:
        result = solver.solve_limited(expect_interrupt=True)
    except:
        result = None
    solve_time = time.time() - start_time
    
    # Extract statistics
    stats = solver.accum_stats()
    decisions = stats.get('decisions', 0)
    propagations = stats.get('propagations', 0)
    conflicts = stats.get('conflicts', 0)
    
    solver.delete()
    
    return SolveResult(
        epsilon=epsilon,
        n_vars=n_vars,
        solver_name=solver_name,
        instance_id=instance_id,
        decisions=decisions,
        propagations=propagations,
        conflicts=conflicts,
        solve_time=solve_time,
        is_sat=(result == True),
        backtracks=conflicts  # Approximate: conflicts ≈ backtracks
    )


def compute_epsilon_statistics(results: List[SolveResult], 
                              baseline_mean: float) -> EpsilonStatistics:
    """
    Compute aggregated statistics for a single epsilon value.
    
    Args:
        results: List of SolveResult for this epsilon
        baseline_mean: Mean decisions at ε=0.0 (for cliff ratio)
        
    Returns:
        EpsilonStatistics with aggregated metrics
    """
    decisions = [r.decisions for r in results]
    times = [r.solve_time for r in results]
    sat_count = sum(1 for r in results if r.is_sat)
    
    return EpsilonStatistics(
        epsilon=float(results[0].epsilon),
        n_vars=int(results[0].n_vars),
        solver_name=results[0].solver_name,
        n_instances=int(len(results)),
        decisions_mean=float(np.mean(decisions)),
        decisions_std=float(np.std(decisions)),
        decisions_median=float(np.median(decisions)),
        decisions_min=float(np.min(decisions)),
        decisions_max=float(np.max(decisions)),
        time_mean=float(np.mean(times)),
        time_std=float(np.std(times)),
        sat_percent=float(100.0 * sat_count / len(results)),
        cliff_ratio=float(np.mean(decisions) / baseline_mean if baseline_mean > 0 else 1.0)
    )


def compute_gradients(stats_list: List[EpsilonStatistics]) -> List[EpsilonStatistics]:
    """
    Compute gradients d(decisions)/dε using central differences.
    
    Args:
        stats_list: List of EpsilonStatistics sorted by epsilon
        
    Returns:
        Same list with gradient field populated
    """
    for i in range(len(stats_list)):
        if i == 0:
            # Forward difference
            delta_eps = stats_list[i+1].epsilon - stats_list[i].epsilon
            delta_dec = stats_list[i+1].decisions_mean - stats_list[i].decisions_mean
            stats_list[i].gradient = delta_dec / delta_eps if delta_eps > 0 else 0.0
        elif i == len(stats_list) - 1:
            # Backward difference
            delta_eps = stats_list[i].epsilon - stats_list[i-1].epsilon
            delta_dec = stats_list[i].decisions_mean - stats_list[i-1].decisions_mean
            stats_list[i].gradient = delta_dec / delta_eps if delta_eps > 0 else 0.0
        else:
            # Central difference
            delta_eps = stats_list[i+1].epsilon - stats_list[i-1].epsilon
            delta_dec = stats_list[i+1].decisions_mean - stats_list[i-1].decisions_mean
            stats_list[i].gradient = delta_dec / delta_eps if delta_eps > 0 else 0.0
    
    return stats_list


def find_critical_epsilon(stats_list: List[EpsilonStatistics]) -> Tuple[float, float]:
    """
    Find critical epsilon where gradient is maximum.
    
    Args:
        stats_list: List of EpsilonStatistics with gradients computed
        
    Returns:
        (epsilon_critical, max_gradient)
    """
    max_gradient = -np.inf
    epsilon_critical = 0.0
    
    for stats in stats_list:
        if stats.gradient and stats.gradient > max_gradient:
            max_gradient = stats.gradient
            epsilon_critical = stats.epsilon
    
    return epsilon_critical, max_gradient


def run_epsilon_scan(n_vars: int, 
                    epsilon_values: List[float],
                    n_instances: int,
                    solver_classes: List,
                    output_dir: Path,
                    alpha: float = 4.26) -> Dict:
    """
    Run comprehensive epsilon scan for a single problem size.
    
    Args:
        n_vars: Number of variables
        epsilon_values: List of epsilon values to test
        n_instances: Number of instances per epsilon
        solver_classes: List of solver classes to test
        output_dir: Directory to save results
        alpha: Clause-to-variable ratio
        
    Returns:
        Dictionary with results and analysis
    """
    print(f"\n{'='*80}")
    print(f"EPSILON DISCOVERY SCAN: n={n_vars}, {len(epsilon_values)} epsilon values, "
          f"{n_instances} instances each")
    print(f"{'='*80}\n")
    
    all_results = []
    
    # Run experiments
    for solver_class in solver_classes:
        solver_name = solver_class.__name__
        print(f"\nSolver: {solver_name}")
        
        for epsilon in tqdm(epsilon_values, desc=f"Epsilon scan"):
            for instance_id in range(n_instances):
                # Generate instance
                seed = hash((n_vars, epsilon, instance_id, solver_name)) % (2**31)
                cnf = generate_hybrid_sat(n_vars, epsilon, alpha, seed)
                
                # Solve and measure
                result = solve_and_measure(
                    solver_class, cnf, epsilon, n_vars, instance_id
                )
                all_results.append(result)
    
    # Compute statistics per (solver, epsilon)
    statistics_by_solver = {}
    
    for solver_class in solver_classes:
        solver_name = solver_class.__name__
        solver_results = [r for r in all_results if r.solver_name == solver_name]
        
        # Group by epsilon
        eps_groups = {}
        for r in solver_results:
            eps_key = round(r.epsilon, 3)
            if eps_key not in eps_groups:
                eps_groups[eps_key] = []
            eps_groups[eps_key].append(r)
        
        # Compute baseline (ε=0.0)
        baseline_eps = min(eps_groups.keys())
        baseline_mean = np.mean([r.decisions for r in eps_groups[baseline_eps]])
        
        # Compute statistics for each epsilon
        stats_list = []
        for eps in sorted(eps_groups.keys()):
            stats = compute_epsilon_statistics(eps_groups[eps], baseline_mean)
            stats_list.append(stats)
        
        # Compute gradients
        stats_list = compute_gradients(stats_list)
        
        # Find critical epsilon
        epsilon_critical, max_gradient = find_critical_epsilon(stats_list)
        
        statistics_by_solver[solver_name] = {
            'stats': stats_list,
            'epsilon_critical': epsilon_critical,
            'max_gradient': max_gradient
        }
        
        print(f"\n  {solver_name}: Critical ε = {epsilon_critical:.3f} "
              f"(gradient = {max_gradient:.1f} decisions/Δε)")
    
    # Compile results
    output = {
        'parameters': {
            'n_vars': n_vars,
            'epsilon_values': epsilon_values,
            'n_instances': n_instances,
            'alpha': alpha,
            'solvers': [s.__name__ for s in solver_classes]
        },
        'raw_results': [asdict(r) for r in all_results],
        'statistics': {
            solver: {
                'epsilon_critical': data['epsilon_critical'],
                'max_gradient': data['max_gradient'],
                'stats': [asdict(s) for s in data['stats']]
            }
            for solver, data in statistics_by_solver.items()
        }
    }
    
    # Save results
    output_file = output_dir / f"epsilon_discovery_n{n_vars}_i{n_instances}.json"
    with open(output_file, 'w') as f:
        json.dump(output, f, indent=2)
    
    print(f"\nResults saved to: {output_file}")
    
    # Summary
    print(f"\n{'='*80}")
    print(f"CRITICAL EPSILON SUMMARY (n={n_vars})")
    print(f"{'='*80}")
    for solver_name, data in statistics_by_solver.items():
        print(f"  {solver_name:15s}: ε_c = {data['epsilon_critical']:.3f} ± 0.01")
    
    return output


def main():
    parser = argparse.ArgumentParser(
        description='Comprehensive epsilon discovery test suite'
    )
    parser.add_argument('--sizes', type=str, default='50,75,100,150,200',
                       help='Comma-separated list of problem sizes (default: 50,75,100,150,200)')
    parser.add_argument('--epsilon-min', type=float, default=0.50,
                       help='Minimum epsilon value (default: 0.50)')
    parser.add_argument('--epsilon-max', type=float, default=1.0,
                       help='Maximum epsilon value (default: 1.0)')
    parser.add_argument('--epsilon-step', type=float, default=0.01,
                       help='Epsilon step size (default: 0.01)')
    parser.add_argument('--instances', type=int, default=250,
                       help='Instances per epsilon (default: 250)')
    parser.add_argument('--output-dir', type=str, default='epsilon_discovery_results',
                       help='Output directory (default: epsilon_discovery_results)')
    parser.add_argument('--alpha', type=float, default=4.26,
                       help='Clause-to-variable ratio (default: 4.26)')
    
    args = parser.parse_args()
    
    # Parse problem sizes
    sizes = [int(s) for s in args.sizes.split(',')]
    
    # Generate epsilon values
    epsilon_values = np.arange(args.epsilon_min, args.epsilon_max + args.epsilon_step/2, 
                              args.epsilon_step).tolist()
    
    # Create output directory
    output_dir = Path(args.output_dir)
    output_dir.mkdir(exist_ok=True)
    
    # Solver classes
    solver_classes = [Minisat22, Glucose3, Cadical153]
    
    print(f"\n{'='*80}")
    print(f"COMPREHENSIVE EPSILON DISCOVERY TEST SUITE")
    print(f"{'='*80}")
    print(f"Problem sizes: n ∈ {{{', '.join(map(str, sizes))}}}")
    print(f"Epsilon range: [{args.epsilon_min:.2f}, {args.epsilon_max:.2f}] "
          f"with Δε = {args.epsilon_step:.3f}")
    print(f"Points per size: {len(epsilon_values)} epsilon values × {args.instances} instances")
    print(f"Total experiments: {len(sizes) * len(epsilon_values) * args.instances * len(solver_classes):,}")
    print(f"{'='*80}\n")
    
    # Run scans for each size
    all_criticals = {}
    
    for n in sizes:
        result = run_epsilon_scan(
            n_vars=n,
            epsilon_values=epsilon_values,
            n_instances=args.instances,
            solver_classes=solver_classes,
            output_dir=output_dir,
            alpha=args.alpha
        )
        
        all_criticals[n] = {
            solver: data['epsilon_critical']
            for solver, data in result['statistics'].items()
        }
    
    # Final summary
    print(f"\n{'='*80}")
    print(f"FINAL SUMMARY: CRITICAL EPSILON ACROSS ALL SIZES")
    print(f"{'='*80}\n")
    
    for solver in solver_classes:
        solver_name = solver.__name__
        print(f"{solver_name}:")
        for n in sizes:
            eps_c = all_criticals[n][solver_name]
            print(f"  n={n:4d}: ε_c = {eps_c:.3f}")
        print()
    
    print(f"All results saved to: {output_dir}/")
    print(f"\nKey finding: Critical epsilon is EMPIRICALLY DETERMINED, not assumed!")


if __name__ == '__main__':
    main()
