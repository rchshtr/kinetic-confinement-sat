#!/usr/bin/env python3
"""
PARITY LEARNING: Simple Structured SAT Instances

Alternative to PHP (which is exponentially hard).

Tests parity constraints: x1 ⊕ x2 ⊕ ... ⊕ xk = b

Parity is fundamental in crypto/coding theory and naturally UNSAT/SAT depending on constraints.

Encoding to CNF:
- k-parity requires 2^(k-1) clauses
- Can control hardness by varying k and constraint density

Hypothesis: Hardness peaks when constraint density approaches ε_c ≈ 0.98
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
from pysat.solvers import Glucose3, Minisat22, Cadical153


@dataclass
class ParityResult:
    """Result from parity learning test."""
    n_vars: int
    k_parity: int  # Size of each parity constraint
    n_constraints: int
    constraint_density: float  # n_constraints / n_vars
    instance_id: int
    solver_name: str
    
    # Formula stats
    n_clauses: int  # Each k-parity → 2^(k-1) CNF clauses
    
    # Solver stats
    decisions: int
    propagations: int
    conflicts: int
    solve_time: float
    is_sat: bool


def parity_to_cnf(variables: List[int], parity_bit: int) -> List[List[int]]:
    """
    Convert k-parity constraint to CNF clauses.
    
    x1 ⊕ x2 ⊕ ... ⊕ xk = b
    
    Generates 2^(k-1) clauses.
    For k=3: 4 clauses
    For k=4: 8 clauses
    
    Args:
        variables: Variable indices (can be positive or negative)
        parity_bit: Expected parity (0 or 1)
    
    Returns:
        List of CNF clauses
    """
    k = len(variables)
    if k == 0:
        return []
    
    clauses = []
    
    # Generate all assignments with correct parity
    for mask in range(2**k):
        # Count 1s in mask
        ones = bin(mask).count('1')
        
        # If parity matches, this is a satisfying assignment → negate it
        if ones % 2 == parity_bit:
            clause = []
            for i, var in enumerate(variables):
                if (mask >> i) & 1:
                    clause.append(-var)
                else:
                    clause.append(var)
            clauses.append(clause)
    
    return clauses


def generate_parity_formula(n_vars: int, k_parity: int, n_constraints: int, seed: int = None) -> CNF:
    """
    Generate random parity learning instance.
    
    Args:
        n_vars: Number of variables
        k_parity: Variables per parity constraint
        n_constraints: Number of parity constraints
        seed: Random seed
    
    Returns:
        CNF formula
    """
    if seed is not None:
        random.seed(seed)
    
    cnf = CNF()
    
    for _ in range(n_constraints):
        # Select k random variables
        selected_vars = random.sample(range(1, n_vars + 1), k_parity)
        
        # Random parity target
        parity_bit = random.randint(0, 1)
        
        # Convert to CNF
        clauses = parity_to_cnf(selected_vars, parity_bit)
        for clause in clauses:
            cnf.append(clause)
    
    return cnf


def test_parity_instance(
    n_vars: int,
    k_parity: int,
    n_constraints: int,
    instance_id: int,
    solver_name: str,
    seed: int = None
) -> ParityResult:
    """Test single parity instance."""
    # Generate formula
    cnf = generate_parity_formula(n_vars, k_parity, n_constraints, seed)
    
    n_clauses = len(cnf.clauses)
    constraint_density = n_constraints / n_vars if n_vars > 0 else 0.0
    
    # Solve
    if solver_name.lower() == "minisat":
        solver = Minisat22(bootstrap_with=cnf.clauses)
    elif solver_name.lower() == "glucose":
        solver = Glucose3(bootstrap_with=cnf.clauses)
    elif solver_name.lower() == "cadical":
        solver = Cadical153(bootstrap_with=cnf.clauses)
    else:
        raise ValueError(f"Unknown solver: {solver_name}")
    
    start = time.time()
    is_sat = solver.solve()
    solve_time = time.time() - start
    
    stats = solver.accum_stats()
    decisions = stats.get('decisions', 0)
    propagations = stats.get('propagations', 0)
    conflicts = stats.get('conflicts', 0)
    
    solver.delete()
    
    return ParityResult(
        n_vars=n_vars,
        k_parity=k_parity,
        n_constraints=n_constraints,
        constraint_density=constraint_density,
        instance_id=instance_id,
        solver_name=solver_name,
        n_clauses=n_clauses,
        decisions=decisions,
        propagations=propagations,
        conflicts=conflicts,
        solve_time=solve_time,
        is_sat=is_sat
    )


def main():
    parser = argparse.ArgumentParser(description="Parity learning hardness test")
    parser.add_argument("--variables", type=str, default="50,100,150",
                       help="Number of variables (comma-separated)")
    parser.add_argument("--k-parity", type=int, default=3,
                       help="Variables per parity constraint")
    parser.add_argument("--densities", type=str, default="0.5,1.0,1.5,2.0,2.5,3.0",
                       help="Constraint densities (n_constraints/n_vars)")
    parser.add_argument("--instances", type=int, default=50,
                       help="Instances per configuration")
    parser.add_argument("--solvers", type=str, default="Glucose,MiniSat,CaDiCaL",
                       help="Solvers to test")
    parser.add_argument("--output", type=str, default="parity_learning_results.json",
                       help="Output file")
    parser.add_argument("--seed", type=int, default=42,
                       help="Random seed")
    args = parser.parse_args()
    
    # Parse parameters
    var_sizes = [int(x) for x in args.variables.split(",")]
    densities = [float(x) for x in args.densities.split(",")]
    solvers = [s.strip() for s in args.solvers.split(",")]
    
    print("=" * 70)
    print("PARITY LEARNING HARDNESS TEST")
    print("=" * 70)
    print(f"\nVariable sizes: {var_sizes}")
    print(f"k-parity: {args.k_parity}")
    print(f"Constraint densities: {densities}")
    print(f"Instances per config: {args.instances}")
    print(f"Solvers: {', '.join(solvers)}")
    
    total_tests = len(var_sizes) * len(densities) * args.instances * len(solvers)
    print(f"\nTotal experiments: {total_tests:,}")
    print("=" * 70)
    
    results = []
    
    pbar = tqdm(total=total_tests, desc="Parity tests")
    
    for n_vars in var_sizes:
        for density in densities:
            n_constraints = int(density * n_vars)
            
            for inst in range(args.instances):
                for solver in solvers:
                    seed = args.seed + inst
                    
                    try:
                        result = test_parity_instance(
                            n_vars=n_vars,
                            k_parity=args.k_parity,
                            n_constraints=n_constraints,
                            instance_id=inst,
                            solver_name=solver,
                            seed=seed
                        )
                        results.append(asdict(result))
                        
                    except Exception as e:
                        print(f"\nError at n={n_vars}, density={density}, inst={inst}: {e}")
                        continue
                    
                    pbar.update(1)
                    
                    # Progress update
                    if len(results) > 0 and len(results) % (50 * len(solvers)) == 0:
                        recent = results[-50*len(solvers):]
                        avg_decisions = np.mean([r['decisions'] for r in recent])
                        avg_time = np.mean([r['solve_time'] for r in recent])
                        sat_ratio = np.mean([r['is_sat'] for r in recent])
                        pbar.set_postfix({
                            "n": n_vars,
                            "ρ": f"{density:.1f}",
                            "avg_dec": f"{avg_decisions:.0f}",
                            "SAT%": f"{sat_ratio*100:.0f}"
                        })
    
    pbar.close()
    
    # Save results
    output_path = Path(args.output)
    with open(output_path, 'w') as f:
        json.dump({
            "metadata": {
                "variable_sizes": var_sizes,
                "k_parity": args.k_parity,
                "densities": densities,
                "instances_per_config": args.instances,
                "solvers": solvers,
                "total_experiments": len(results),
                "seed": args.seed
            },
            "results": results
        }, f, indent=2)
    
    print(f"\n✓ Completed {len(results)} experiments")
    print(f"✓ Saved to {output_path}")
    
    # Quick analysis
    print("\n" + "=" * 70)
    print("QUICK ANALYSIS")
    print("=" * 70)
    
    # Group by constraint density
    by_density = {}
    for r in results:
        density = r['constraint_density']
        if density not in by_density:
            by_density[density] = []
        by_density[density].append(r['decisions'])
    
    print("\nHardness vs Constraint Density (ρ = n_constraints/n_vars):")
    print(f"{'ρ':<8} {'Avg Decisions':<15} {'Std Dev':<15}")
    print("-" * 40)
    
    for density in sorted(by_density.keys()):
        decisions = by_density[density]
        avg = np.mean(decisions)
        std = np.std(decisions)
        print(f"{density:<8.2f} {avg:<15.0f} {std:<15.0f}")
    
    # Find hardness peak
    avg_by_density = {d: np.mean(by_density[d]) for d in by_density}
    max_density = max(avg_by_density, key=avg_by_density.get)
    max_hardness = avg_by_density[max_density]
    
    print(f"\n🎯 Hardness peak at ρ ≈ {max_density:.2f}")
    print(f"   Max decisions: {max_hardness:.0f}")


if __name__ == "__main__":
    main()
