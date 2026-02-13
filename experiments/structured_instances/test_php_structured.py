#!/usr/bin/env python3
"""
STRUCTURED INSTANCES: PIGEONHOLE PRINCIPLE SAT

Test if ghost funnel phenomena appear in structured (non-random) instances.

Pigeonhole Principle: PHP(n) = n pigeons into n-1 holes
Mix with 2-clauses to create (2+ε)-PHP hybrid instances.
"""

import argparse
import json
import random
import time
import numpy as np
from pathlib import Path
from typing import List, Tuple
from dataclasses import dataclass, asdict
from tqdm import tqdm

from pysat.formula import CNF
from pysat.solvers import Minisat22, Glucose3, Cadical153


@dataclass
class PHPResult:
    """Results from PHP instance solve."""
    n_pigeons: int
    epsilon: float  # Fraction of additional random 2-clauses
    solver_name: str
    instance_id: int
    decisions: int
    propagations: int
    conflicts: int
    solve_time: float
    is_sat: bool


def generate_php(n_pigeons: int, epsilon: float = 0.0, seed: int = None) -> CNF:
    """
    Generate Pigeonhole Principle SAT instance with optional random 2-clauses.
    
    PHP encoding:
    - Variable x_{i,j} = pigeon i in hole j (i=1..n, j=1..n-1)
    - Clauses: Each pigeon in some hole, No two pigeons in same hole
    
    Args:
        n_pigeons: Number of pigeons (n holes = n-1)
        epsilon: Fraction of additional random 2-clauses (0.0 = pure PHP)
        seed: Random seed
        
    Returns:
        CNF formula
    """
    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)
    
    n_holes = n_pigeons - 1
    cnf = CNF()
    
    # Variable mapping: x_{i,j} -> var_id
    def var_id(pigeon, hole):
        return pigeon * n_holes + hole + 1
    
    # Core PHP clauses
    # 1. Each pigeon must be in some hole
    for i in range(n_pigeons):
        clause = [var_id(i, j) for j in range(n_holes)]
        cnf.append(clause)
    
    # 2. No two pigeons in the same hole
    for j in range(n_holes):
        for i1 in range(n_pigeons):
            for i2 in range(i1 + 1, n_pigeons):
                cnf.append([-var_id(i1, j), -var_id(i2, j)])
    
    # Add random 2-clauses (ε fraction of total)
    n_total_vars = n_pigeons * n_holes
    n_php_clauses = len(cnf.clauses)
    n_random_clauses = int(epsilon * n_php_clauses)
    
    for _ in range(n_random_clauses):
        v1, v2 = random.sample(range(1, n_total_vars + 1), 2)
        s1, s2 = random.choice([-1, 1]), random.choice([-1, 1])
        cnf.append([s1 * v1, s2 * v2])
    
    return cnf


def solve_php(solver_class, cnf: CNF, n_pigeons: int, epsilon: float, 
             instance_id: int) -> PHPResult:
    """Solve PHP instance and measure statistics."""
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
    
    return PHPResult(
        n_pigeons=n_pigeons,
        epsilon=epsilon,
        solver_name=solver_name,
        instance_id=instance_id,
        decisions=decisions,
        propagations=propagations,
        conflicts=conflicts,
        solve_time=solve_time,
        is_sat=(result == True)
    )


def main():
    parser = argparse.ArgumentParser(description='Pigeonhole SAT ghost funnel test')
    parser.add_argument('--pigeons', type=str, default='10,15,20,25,30',
                       help='Comma-separated list of pigeon counts')
    parser.add_argument('--epsilon-values', type=str, default='0.0,0.2,0.4,0.6,0.8,1.0',
                       help='Epsilon values for random clause mixing')
    parser.add_argument('--instances', type=int, default=100,
                       help='Instances per configuration')
    parser.add_argument('--output', type=str, default='php_ghost_funnel_test.json',
                       help='Output file')
    
    args = parser.parse_args()
    
    pigeon_counts = [int(p) for p in args.pigeons.split(',')]
    epsilon_values = [float(e) for e in args.epsilon_values.split(',')]
    solver_classes = [Minisat22, Glucose3, Cadical153]
    
    print(f"PIGEONHOLE SAT GHOST FUNNEL TEST")
    print(f"=" * 80)
    print(f"Pigeon counts: {pigeon_counts}")
    print(f"Epsilon values: {epsilon_values}")
    print(f"Instances per config: {args.instances}")
    print(f"Total experiments: {len(pigeon_counts) * len(epsilon_values) * args.instances * len(solver_classes)}")
    print(f"=" * 80)
    
    all_results = []
    
    for n_pigeons in pigeon_counts:
        print(f"\nTesting PHP({n_pigeons})")
        
        for epsilon in tqdm(epsilon_values, desc=f"Epsilon scan"):
            for solver_class in solver_classes:
                for instance_id in range(args.instances):
                    seed = hash((n_pigeons, epsilon, instance_id, solver_class.__name__)) % (2**31)
                    cnf = generate_php(n_pigeons, epsilon, seed)
                    result = solve_php(solver_class, cnf, n_pigeons, epsilon, instance_id)
                    all_results.append(asdict(result))
    
    # Save results
    output = {
        'configuration': {
            'pigeon_counts': pigeon_counts,
            'epsilon_values': epsilon_values,
            'instances_per_config': args.instances,
            'solvers': [s.__name__ for s in solver_classes]
        },
        'results': all_results
    }
    
    with open(args.output, 'w') as f:
        json.dump(output, f, indent=2)
    
    print(f"\n\nResults saved to: {args.output}")
    print(f"Total solves: {len(all_results)}")


if __name__ == '__main__':
    main()
