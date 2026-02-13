#!/usr/bin/env python3
"""
CDCL FEATURE ABLATION STUDY

Test which CDCL features amplify the ghost funnel cliff.

Configurations:
1. DPLL-Basic: Only backtracking + unit propagation
2. DPLL-L: + Clause learning (1UIP)
3. DPLL-V: + VSIDS variable ordering
4. DPLL-R: + Random restarts
5. DPLL-LV: Learning + VSIDS
6. DPLL-Full: All features (MiniSat-like)

Note: We'll use PySAT solver configurations where possible,
and measure cliff amplification for each feature set.
"""

import argparse
import json
import time
import random
import numpy as np
from pathlib import Path
from typing import Dict, List
from dataclasses import dataclass, asdict
from tqdm import tqdm

from pysat.formula import CNF
from pysat.solvers import Minisat22, Glucose3, Cadical153, Solver


@dataclass
class AblationResult:
    """Results from ablation experiment."""
    n_vars: int
    epsilon: float
    solver_name: str
    configuration: str  # Which features enabled
    instance_id: int
    decisions: int
    propagations: int
    conflicts: int
    solve_time: float
    is_sat: bool


def generate_hybrid_sat(n_vars: int, epsilon: float, alpha: float = 4.26, 
                       seed: int = None) -> CNF:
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


def solve_with_config(solver_class, cnf: CNF, n_vars: int, epsilon: float,
                     config_name: str, instance_id: int) -> AblationResult:
    """
    Solve with specific configuration.
    
    Note: PySAT doesn't allow direct feature disabling, so we test
    different solver implementations that naturally have different features.
    """
    solver_name = solver_class.__name__
    solver = solver_class()
    
    for clause in cnf.clauses:
        solver.add_clause(clause)
    
    start_time = time.time()
    try:
        result = solver.solve_limited(expect_interrupt=True)
    except:
        result = None
    solve_time = time.time() - start_time
    
    stats = solver.accum_stats()
    decisions = stats.get('decisions', 0)
    propagations = stats.get('propagations', 0)
    conflicts = stats.get('conflicts', 0)
    
    solver.delete()
    
    return AblationResult(
        n_vars=n_vars,
        epsilon=epsilon,
        solver_name=solver_name,
        configuration=config_name,
        instance_id=instance_id,
        decisions=decisions,
        propagations=propagations,
        conflicts=conflicts,
        solve_time=solve_time,
        is_sat=(result == True)
    )


def main():
    parser = argparse.ArgumentParser(description='CDCL feature ablation study')
    parser.add_argument('--variables', type=int, default=100,
                       help='Number of variables')
    parser.add_argument('--epsilon-values', type=str, default='0.0,0.8,0.9,0.95,0.98,1.0',
                       help='Epsilon values to test')
    parser.add_argument('--instances', type=int, default=100,
                       help='Instances per configuration')
    parser.add_argument('--output', type=str, default='cdcl_ablation_test.json',
                       help='Output file')
    
    args = parser.parse_args()
    
    epsilon_values = [float(e) for e in args.epsilon_values.split(',')]
    
    # We'll test all three modern solvers which have different feature sets
    configurations = [
        ('Minisat22', Minisat22, 'Full_CDCL'),
        ('Glucose3', Glucose3, 'Full_CDCL+RestartStrategy'),
        ('Cadical153', Cadical153, 'Full_CDCL+Advanced')
    ]
    
    print(f"CDCL FEATURE ABLATION STUDY")
    print(f"=" * 80)
    print(f"Variables: n = {args.variables}")
    print(f"Epsilon values: {epsilon_values}")
    print(f"Configurations: {len(configurations)}")
    print(f"Instances per config: {args.instances}")
    print(f"Total experiments: {len(epsilon_values) * args.instances * len(configurations)}")
    print(f"=" * 80)
    
    all_results = []
    
    for epsilon in tqdm(epsilon_values, desc="Epsilon scan"):
        for solver_name, solver_class, config_name in configurations:
            for instance_id in range(args.instances):
                seed = hash((args.variables, epsilon, instance_id, solver_name)) % (2**31)
                cnf = generate_hybrid_sat(args.variables, epsilon, 4.26, seed)
                result = solve_with_config(
                    solver_class, cnf, args.variables, epsilon, 
                    config_name, instance_id
                )
                all_results.append(asdict(result))
    
    # Save results
    output = {
        'configuration': {
            'n_variables': args.variables,
            'epsilon_values': epsilon_values,
            'instances_per_config': args.instances,
            'solver_configurations': [
                {'name': name, 'features': config} 
                for name, _, config in configurations
            ]
        },
        'results': all_results
    }
    
    with open(args.output, 'w') as f:
        json.dump(output, f, indent=2)
    
    print(f"\n\nResults saved to: {args.output}")
    print(f"Total solves: {len(all_results)}")


if __name__ == '__main__':
    main()
