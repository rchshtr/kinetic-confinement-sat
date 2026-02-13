#!/usr/bin/env python3
"""
PIGEONHOLE PRINCIPLE (PHP) HARDNESS TEST

Tests hardness as function of "slack" k/n in PHP(n+k, n).

Pigeonhole Principle:
- n+k pigeons into n holes
- At least one hole must contain >1 pigeon
- Encoded as UNSAT CNF formula

Slack parameter: k/n
- k/n = 0: Fully constrained (PHP(n,n) - historically hard)
- k/n → 1: Overconstrained (easy UNSAT)

Hypothesis: Hardness peaks at k/n ≈ ε_c ≈ 0.98

This tests whether (2+ε)-SAT phenomenon extends to combinatorial structures.

PHP Encoding:
- Variables: x_{i,j} = pigeon i in hole j
- Constraints:
  1. Each pigeon in ≥1 hole: ∨_j x_{i,j} for each pigeon i
  2. Each hole has ≤1 pigeon: ¬x_{i,j} ∨ ¬x_{k,j} for i≠k, each hole j

Properties:
- UNSAT for all k ≥ 0 (pigeonhole principle)
- Search space grows with n
- Hardness varies with k/n ratio
"""

import argparse
import json
import time
import numpy as np
from pathlib import Path
from typing import List, Tuple, Dict
from dataclasses import dataclass, asdict
from tqdm import tqdm

from pysat.formula import CNF
from pysat.solvers import Minisat22, Glucose3, Cadical153


@dataclass
class PHPResult:
    """Result from PHP experiment."""
    n_holes: int
    n_pigeons: int
    k_slack: int
    slack_ratio: float  # k/n
    instance_id: int
    solver_name: str
    
    # Formula stats
    n_vars: int  # n_pigeons * n_holes
    n_clauses: int
    
    # Solver stats
    decisions: int
    propagations: int
    conflicts: int
    restarts: int
    solve_time: float
    is_sat: bool  # Should always be False (UNSAT)
    

def generate_php_formula(n_pigeons: int, n_holes: int) -> CNF:
    """
    Generate Pigeonhole Principle CNF formula.
    
    Variables: x_{i,j} where i ∈ [1, n_pigeons], j ∈ [1, n_holes]
    Variable encoding: var_id = (i-1) * n_holes + j
    
    Args:
        n_pigeons: Number of pigeons
        n_holes: Number of holes
    
    Returns:
        CNF formula (always UNSAT when n_pigeons > n_holes)
    """
    cnf = CNF()
    
    def var_id(pigeon: int, hole: int) -> int:
        """Map (pigeon, hole) to variable ID."""
        return (pigeon - 1) * n_holes + hole
    
    # Constraint 1: Each pigeon must go in at least one hole
    # ∨_{j=1}^{n_holes} x_{i,j} for each pigeon i
    for pigeon in range(1, n_pigeons + 1):
        clause = [var_id(pigeon, hole) for hole in range(1, n_holes + 1)]
        cnf.append(clause)
    
    # Constraint 2: Each hole has at most one pigeon
    # ¬x_{i,j} ∨ ¬x_{k,j} for all i ≠ k, for each hole j
    for hole in range(1, n_holes + 1):
        for pigeon1 in range(1, n_pigeons + 1):
            for pigeon2 in range(pigeon1 + 1, n_pigeons + 1):
                clause = [-var_id(pigeon1, hole), -var_id(pigeon2, hole)]
                cnf.append(clause)
    
    return cnf


def test_php_instance(
    n_holes: int,
    k_slack: int,
    instance_id: int,
    solver_name: str,
    timeout: int = 300
) -> PHPResult:
    """
    Test single PHP instance.
    
    Args:
        n_holes: Number of holes (base constraint)
        k_slack: Extra pigeons beyond n_holes
        instance_id: Instance identifier
        solver_name: Solver to use
        timeout: Timeout in seconds (default 300s)
    
    Returns:
        PHPResult object
    """
    n_pigeons = n_holes + k_slack
    slack_ratio = k_slack / n_holes if n_holes > 0 else 0.0
    
    # Generate PHP formula
    cnf = generate_php_formula(n_pigeons, n_holes)
    
    n_vars = n_pigeons * n_holes
    n_clauses = len(cnf.clauses)
    
    # Solve with timeout
    if solver_name.lower() == "minisat":
        solver = Minisat22(bootstrap_with=cnf.clauses)
    elif solver_name.lower() == "glucose":
        solver = Glucose3(bootstrap_with=cnf.clauses)
    elif solver_name.lower() == "cadical":
        solver = Cadical153(bootstrap_with=cnf.clauses)
    else:
        raise ValueError(f"Unknown solver: {solver_name}")
    
    # Set budget for timeout (conflicts as proxy)
    # PHP can be exponentially hard - use generous conflict limit
    solver.conf_budget(1000000)  # 1M conflicts max
    
    start = time.time()
    is_sat = solver.solve_limited(expect_interrupt=True)
    solve_time = time.time() - start
    
    # Check if timed out
    timed_out = solve_time >= timeout or is_sat is None
    
    # Get statistics
    stats = solver.accum_stats()
    decisions = stats.get('decisions', 0)
    propagations = stats.get('propagations', 0)
    conflicts = stats.get('conflicts', 0)
    restarts = stats.get('restarts', 0)
    
    solver.delete()
    
    # Sanity check: Should always be UNSAT (unless timeout)
    if is_sat and not timed_out:
        print(f"⚠ WARNING: PHP({n_pigeons},{n_holes}) returned SAT! This should be impossible.")
    
    return PHPResult(
        n_holes=n_holes,
        n_pigeons=n_pigeons,
        k_slack=k_slack,
        slack_ratio=slack_ratio,
        instance_id=instance_id,
        solver_name=solver_name,
        n_vars=n_vars,
        n_clauses=n_clauses,
        decisions=decisions,
        propagations=propagations,
        conflicts=conflicts,
        restarts=restarts,
        solve_time=solve_time,
        is_sat=is_sat if not timed_out else False
    )


def main():
    parser = argparse.ArgumentParser(description="Pigeonhole Principle hardness test")
    parser.add_argument("--hole-sizes", type=str, default="10,15,20,25",
                       help="Number of holes n (comma-separated)")
    parser.add_argument("--slack-values", type=str, default="0,1,2,3,5,8",
                       help="Slack values k (comma-separated)")
    parser.add_argument("--instances", type=int, default=20,
                       help="Instances per (n,k) pair")
    parser.add_argument("--solvers", type=str, default="Glucose",
                       help="Solvers to test (comma-separated)")
    parser.add_argument("--timeout", type=int, default=300,
                       help="Timeout per instance in seconds")
    parser.add_argument("--output", type=str, default="php_results.json",
                       help="Output file")
    args = parser.parse_args()
    
    # Parse parameters
    hole_sizes = [int(x) for x in args.hole_sizes.split(",")]
    slack_values = [int(x) for x in args.slack_values.split(",")]
    solvers = [s.strip() for s in args.solvers.split(",")]
    
    print("=" * 70)
    print("PIGEONHOLE PRINCIPLE HARDNESS TEST")
    print("=" * 70)
    print(f"\nHole sizes (n): {hole_sizes}")
    print(f"Slack values (k): {slack_values}")
    print(f"Instances per (n,k): {args.instances}")
    print(f"Solvers: {', '.join(solvers)}")
    
    total_tests = len(hole_sizes) * len(slack_values) * args.instances * len(solvers)
    print(f"\nTotal experiments: {total_tests:,}")
    print("=" * 70)
    
    results = []
    
    total_configs = len(hole_sizes) * len(slack_values) * args.instances
    pbar = tqdm(total=total_configs, desc="PHP tests")
    
    for n in hole_sizes:
        for k in slack_values:
            slack_ratio = k / n if n > 0 else 0.0
            
            for inst in range(args.instances):
                for solver in solvers:
                    try:
                        result = test_php_instance(
                            n_holes=n,
                            k_slack=k,
                            instance_id=inst,
                            solver_name=solver,
                            timeout=args.timeout
                        )
                        results.append(asdict(result))
                        
                    except Exception as e:
                        print(f"\nError at n={n}, k={k}, inst={inst}, solver={solver}: {e}")
                        # Continue on error
                        continue
                
                pbar.update(1)
                
                # Progress update every 10 instances
                if len(results) > 0 and (len(results) // len(solvers)) % 10 == 0:
                    recent = results[-10*len(solvers):] if len(results) >= 10*len(solvers) else results
                    avg_decisions = np.mean([r['decisions'] for r in recent])
                    avg_time = np.mean([r['solve_time'] for r in recent])
                    pbar.set_postfix({
                        "n": n,
                        "k/n": f"{slack_ratio:.2f}",
                        "avg_dec": f"{avg_decisions:.0f}",
                        "avg_time": f"{avg_time:.3f}s"
                    })
                    pbar.refresh()
    
    pbar.close()
    
    # Save results
    output_path = Path(args.output)
    with open(output_path, 'w') as f:
        json.dump({
            "metadata": {
                "hole_sizes": hole_sizes,
                "slack_values": slack_values,
                "instances_per_config": args.instances,
                "solvers": solvers,
                "total_experiments": len(results)
            },
            "results": results
        }, f, indent=2)
    
    print(f"\n✓ Completed {len(results)} experiments")
    print(f"✓ Saved to {output_path}")
    
    # Quick analysis
    print("\n" + "=" * 70)
    print("QUICK ANALYSIS")
    print("=" * 70)
    
    # Group by slack ratio
    by_slack = {}
    for r in results:
        slack = r['slack_ratio']
        if slack not in by_slack:
            by_slack[slack] = []
        by_slack[slack].append(r['decisions'])
    
    print("\nHardness vs Slack Ratio (k/n):")
    print(f"{'k/n':<8} {'Avg Decisions':<15} {'Std Dev':<15}")
    print("-" * 40)
    
    for slack in sorted(by_slack.keys()):
        decisions = by_slack[slack]
        avg = np.mean(decisions)
        std = np.std(decisions)
        print(f"{slack:<8.2f} {avg:<15.0f} {std:<15.0f}")
    
    # Find hardness peak
    avg_by_slack = {s: np.mean(by_slack[s]) for s in by_slack}
    max_slack = max(avg_by_slack, key=avg_by_slack.get)
    max_hardness = avg_by_slack[max_slack]
    
    print(f"\n🎯 Hardness peak at k/n ≈ {max_slack:.2f}")
    print(f"   Max decisions: {max_hardness:.0f}")
    
    # Compare to ε_c hypothesis
    epsilon_c = 0.98
    distance = abs(max_slack - epsilon_c)
    print(f"\n📊 Distance to ε_c = 0.98: {distance:.2f}")
    
    if distance < 0.10:
        print("   ✓ CONFIRMS hypothesis: PHP hardness peak near ε_c")
    elif distance < 0.20:
        print("   ~ PARTIAL support: Peak reasonably close to ε_c")
    else:
        print("   ✗ Does NOT support: Peak far from ε_c")
    
    # Check for UNSAT correctness
    sat_count = sum(1 for r in results if r['is_sat'])
    if sat_count > 0:
        print(f"\n⚠ WARNING: {sat_count} instances returned SAT (should be 0)")


if __name__ == "__main__":
    main()
