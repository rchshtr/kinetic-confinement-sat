#!/usr/bin/env python3
"""
NO-HAIR THEOREM VALIDATION

Test if ghost funnels are invariant to initial variable ordering.

Black hole no-hair theorem: Final state depends only on mass, charge, angular momentum
(not on how you got there).

Computational analog: Ghost funnel strength should be independent of:
- Variable ordering
- Initial decision heuristic
- Search tree initialization

Test 5 orderings across multiple problem sizes.
"""

import argparse
import json
import time
import random
import numpy as np
from pathlib import Path
from typing import List, Dict
from dataclasses import dataclass, asdict
from tqdm import tqdm

from pysat.formula import CNF
from pysat.solvers import Minisat22, Glucose3, Cadical153


@dataclass
class NoHairResult:
    """Results from no-hair theorem test."""
    n_vars: int
    epsilon: float
    solver_name: str
    ordering: str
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


def reorder_cnf(cnf: CNF, n_vars: int, ordering: str, seed: int) -> CNF:
    """
    Apply variable reordering to CNF.
    
    Orderings:
    - 'sequential': 1, 2, 3, ... (natural)
    - 'reverse': n, n-1, ... , 1
    - 'random': random permutation
    - 'interleaved': 1, n, 2, n-1, 3, n-2, ...
    - 'frequency': Order by clause frequency (most used first)
    """
    if ordering == 'sequential':
        perm = list(range(1, n_vars + 1))
    elif ordering == 'reverse':
        perm = list(reversed(range(1, n_vars + 1)))
    elif ordering == 'random':
        rng = random.Random(seed)
        perm = list(range(1, n_vars + 1))
        rng.shuffle(perm)
    elif ordering == 'interleaved':
        perm = []
        for i in range((n_vars + 1) // 2):
            perm.append(i + 1)
            if n_vars - i >= 1:
                perm.append(n_vars - i)
        perm = perm[:n_vars]
    elif ordering == 'frequency':
        # Count variable frequencies
        freq = [0] * (n_vars + 1)
        for clause in cnf.clauses:
            for lit in clause:
                freq[abs(lit)] += 1
        # Sort by frequency (descending)
        perm = sorted(range(1, n_vars + 1), key=lambda v: -freq[v])
    else:
        perm = list(range(1, n_vars + 1))
    
    # Create mapping old_var -> new_var
    mapping = {old: new for new, old in enumerate(perm, 1)}
    
    # Remap CNF
    new_cnf = CNF()
    for clause in cnf.clauses:
        new_clause = []
        for lit in clause:
            sign = 1 if lit > 0 else -1
            old_var = abs(lit)
            new_var = mapping.get(old_var, old_var)
            new_clause.append(sign * new_var)
        new_cnf.append(new_clause)
    
    return new_cnf


def solve_with_ordering(solver_class, cnf: CNF, n_vars: int, epsilon: float,
                       ordering: str, instance_id: int, seed: int) -> NoHairResult:
    """Solve with specific variable ordering."""
    # Reorder CNF
    cnf_ordered = reorder_cnf(cnf, n_vars, ordering, seed)
    
    solver_name = solver_class.__name__
    solver = solver_class()
    
    for clause in cnf_ordered.clauses:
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
    
    return NoHairResult(
        n_vars=n_vars,
        epsilon=epsilon,
        solver_name=solver_name,
        ordering=ordering,
        instance_id=instance_id,
        decisions=decisions,
        propagations=propagations,
        conflicts=conflicts,
        solve_time=solve_time,
        is_sat=(result == True)
    )


def main():
    parser = argparse.ArgumentParser(description='No-hair theorem validation')
    parser.add_argument('--sizes', type=str, default='50,75,100,150',
                       help='Comma-separated problem sizes')
    parser.add_argument('--epsilon', type=float, default=0.98,
                       help='Epsilon value (use empirical critical point)')
    parser.add_argument('--instances', type=int, default=50,
                       help='Instances per configuration')
    parser.add_argument('--output', type=str, default='no_hair_theorem_test.json',
                       help='Output file')
    
    args = parser.parse_args()
    
    sizes = [int(s) for s in args.sizes.split(',')]
    orderings = ['sequential', 'reverse', 'random', 'interleaved', 'frequency']
    solver_classes = [Minisat22, Glucose3, Cadical153]
    
    print(f"NO-HAIR THEOREM VALIDATION")
    print(f"=" * 80)
    print(f"Problem sizes: {sizes}")
    print(f"Epsilon: {args.epsilon}")
    print(f"Orderings: {orderings}")
    print(f"Instances per config: {args.instances}")
    print(f"Total experiments: {len(sizes) * len(orderings) * args.instances * len(solver_classes)}")
    print(f"=" * 80)
    
    all_results = []
    
    for n_vars in sizes:
        print(f"\nTesting n = {n_vars}")
        
        for ordering in tqdm(orderings, desc="Orderings"):
            for solver_class in solver_classes:
                for instance_id in range(args.instances):
                    seed = hash((n_vars, args.epsilon, instance_id, ordering)) % (2**31)
                    cnf = generate_hybrid_sat(n_vars, args.epsilon, 4.26, seed)
                    result = solve_with_ordering(
                        solver_class, cnf, n_vars, args.epsilon,
                        ordering, instance_id, seed
                    )
                    all_results.append(asdict(result))
    
    # Save results
    output = {
        'configuration': {
            'sizes': sizes,
            'epsilon': args.epsilon,
            'orderings': orderings,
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
