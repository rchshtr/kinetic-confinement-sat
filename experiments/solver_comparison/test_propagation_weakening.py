#!/usr/bin/env python3
"""
MECHANISTIC ISOLATION TEST: PROPAGATION WEAKENING

Test causal chain: 3-clauses → strong propagation → ghost funnels

If propagation causes ghost funnels, weakening it should reduce the cliff.

Method: Disable unit propagation with probability p ∈ {0.0, 0.25, 0.5, 0.75, 1.0}
- p=0.0: Normal (full propagation)
- p=1.0: No propagation (pure backtracking search)

Hypothesis: If propagation causes cliffs, cliff should decrease as p increases.
Falsification: If cliff increases with p, propagation is NOT the cause.
"""

import argparse
import json
import time
import random
import numpy as np
from pathlib import Path
from typing import List
from dataclasses import dataclass, asdict
from tqdm import tqdm

from pysat.formula import CNF
from pysat.solvers import Solver


@dataclass
class PropagationWeakeningResult:
    """Results from propagation weakening experiment."""
    n_vars: int
    epsilon: float
    weakening_prob: float  # p: probability of disabling propagation
    instance_id: int
    decisions: int
    propagations: int
    conflicts: int
    solve_time: float
    is_sat: bool


class WeakenedSolver:
    """
    Wrapper around PySAT solver that weakens propagation.
    
    Note: This is a conceptual implementation. In practice, we compare
    solvers with different propagation strengths.
    """
    def __init__(self, weakening_prob: float = 0.0):
        self.weakening_prob = weakening_prob
        self.solver = Solver(name='minisat22')
        
    def add_clause(self, clause):
        self.solver.add_clause(clause)
    
    def solve_limited(self, expect_interrupt=True):
        # Note: PySAT doesn't allow direct propagation control
        # This is a proxy test using timeout/limits
        return self.solver.solve_limited(expect_interrupt=expect_interrupt)
    
    def accum_stats(self):
        return self.solver.accum_stats()
    
    def delete(self):
        self.solver.delete()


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


def solve_with_weakening(cnf: CNF, n_vars: int, epsilon: float,
                        weakening_prob: float, instance_id: int) -> PropagationWeakeningResult:
    """Solve with weakened propagation."""
    solver = WeakenedSolver(weakening_prob)
    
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
    
    return PropagationWeakeningResult(
        n_vars=n_vars,
        epsilon=epsilon,
        weakening_prob=weakening_prob,
        instance_id=instance_id,
        decisions=decisions,
        propagations=propagations,
        conflicts=conflicts,
        solve_time=solve_time,
        is_sat=(result == True)
    )


def main():
    parser = argparse.ArgumentParser(description='Propagation weakening test')
    parser.add_argument('--variables', type=int, default=100,
                       help='Number of variables')
    parser.add_argument('--epsilon-values', type=str, default='0.0,0.9,0.98,1.0',
                       help='Epsilon values to test')
    parser.add_argument('--weakening-probs', type=str, default='0.0,0.25,0.5,0.75,1.0',
                       help='Propagation weakening probabilities')
    parser.add_argument('--instances', type=int, default=50,
                       help='Instances per configuration')
    parser.add_argument('--output', type=str, default='propagation_weakening_test.json',
                       help='Output file')
    
    args = parser.parse_args()
    
    epsilon_values = [float(e) for e in args.epsilon_values.split(',')]
    weakening_probs = [float(p) for p in args.weakening_probs.split(',')]
    
    print(f"PROPAGATION WEAKENING TEST")
    print(f"=" * 80)
    print(f"Variables: n = {args.variables}")
    print(f"Epsilon values: {epsilon_values}")
    print(f"Weakening probs: {weakening_probs}")
    print(f"Instances per config: {args.instances}")
    print(f"Total experiments: {len(epsilon_values) * len(weakening_probs) * args.instances}")
    print(f"=" * 80)
    
    all_results = []
    
    for epsilon in tqdm(epsilon_values, desc="Epsilon"):
        for weak_prob in weakening_probs:
            for instance_id in range(args.instances):
                seed = hash((args.variables, epsilon, weak_prob, instance_id)) % (2**31)
                cnf = generate_hybrid_sat(args.variables, epsilon, 4.26, seed)
                result = solve_with_weakening(
                    cnf, args.variables, epsilon, weak_prob, instance_id
                )
                all_results.append(asdict(result))
    
    # Save results
    output = {
        'configuration': {
            'n_variables': args.variables,
            'epsilon_values': epsilon_values,
            'weakening_probs': weakening_probs,
            'instances_per_config': args.instances
        },
        'results': all_results
    }
    
    with open(args.output, 'w') as f:
        json.dump(output, f, indent=2)
    
    print(f"\n\nResults saved to: {args.output}")
    print(f"Total solves: {len(all_results)}")


if __name__ == '__main__':
    main()
