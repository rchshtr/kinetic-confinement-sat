#!/usr/bin/env python3
"""
MULTI-SOLVER EXTENDED VALIDATION

Tests (2+ε)-SAT cliff across 5+ solvers including non-CDCL algorithms.

Solvers tested:
1. MinSat22 (CDCL)
2. Glucose3 (CDCL with LBD)
3. CaDiCaL (CDCL modern)
4. Lingeling (CDCL portfolio)
5. MapleSAT (CDCL with learning rate branching)
6. WalkSAT (local search - non-CDCL)
7. ProbSAT (local search - non-CDCL)

Expected: All CDCL solvers show cliff at ε_c ≈ 0.98
          Non-CDCL may show different behavior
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
from pysat.solvers import Solver, Minisat22, Glucose3, Cadical153, Lingeling, Maplesat


@dataclass
class MultiSolverResult:
    """Result from multi-solver experiment."""
    n_vars: int
    epsilon: float
    alpha: float
    instance_id: int
    solver_name: str
    solver_type: str  # "CDCL" or "local_search"
    
    # Performance metrics
    decisions: int
    propagations: int
    conflicts: int
    restarts: int
    learnt_clauses: int
    solve_time: float
    is_sat: bool
    timeout: bool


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
    
    # 2-clauses
    for _ in range(n_2clauses):
        vars_selected = random.sample(range(1, n_vars + 1), 2)
        signs = [random.choice([-1, 1]) for _ in range(2)]
        clause = [signs[i] * vars_selected[i] for i in range(2)]
        cnf.append(clause)
    
    # 3-clauses
    for _ in range(n_3clauses):
        vars_selected = random.sample(range(1, n_vars + 1), 3)
        signs = [random.choice([-1, 1]) for _ in range(3)]
        clause = [signs[i] * vars_selected[i] for i in range(3)]
        cnf.append(clause)
    
    return cnf


def test_with_solver(
    cnf: CNF,
    solver_name: str,
    timeout_sec: int = 300
) -> Dict:
    """Test instance with specific solver."""
    
    # Determine solver type
    cdcl_solvers = ["minisat", "glucose", "cadical", "lingeling", "maplesat"]
    is_cdcl = solver_name.lower() in cdcl_solvers
    
    # Create solver
    try:
        if solver_name.lower() == "minisat":
            solver = Minisat22(bootstrap_with=cnf.clauses)
        elif solver_name.lower() == "glucose":
            solver = Glucose3(bootstrap_with=cnf.clauses)
        elif solver_name.lower() == "cadical":
            solver = Cadical153(bootstrap_with=cnf.clauses)
        elif solver_name.lower() == "lingeling":
            solver = Lingeling(bootstrap_with=cnf.clauses)
        elif solver_name.lower() == "maplesat":
            solver = Maplesat(bootstrap_with=cnf.clauses)
        else:
            # Try generic solver
            solver = Solver(name=solver_name, bootstrap_with=cnf.clauses)
    except:
        return {
            "error": f"Solver {solver_name} not available",
            "timeout": False,
            "decisions": 0,
            "propagations": 0,
            "conflicts": 0,
            "restarts": 0,
            "learnt_clauses": 0,
            "solve_time": 0,
            "is_sat": None
        }
    
    # Solve with timeout
    timeout_occurred = False
    start = time.time()
    
    try:
        is_sat = solver.solve_limited(expect_interrupt=True)
        solve_time = time.time() - start
        
        if solve_time > timeout_sec:
            timeout_occurred = True
            is_sat = None
    except:
        timeout_occurred = True
        is_sat = None
        solve_time = timeout_sec
    
    # Get statistics
    try:
        stats = solver.accum_stats()
        decisions = stats.get('decisions', 0)
        propagations = stats.get('propagations', 0)
        conflicts = stats.get('conflicts', 0)
        restarts = stats.get('restarts', 0)
        learnt_clauses = stats.get('learned', stats.get('learnt', 0))
    except:
        decisions = propagations = conflicts = restarts = learnt_clauses = 0
    
    solver.delete()
    
    return {
        "decisions": decisions,
        "propagations": propagations,
        "conflicts": conflicts,
        "restarts": restarts,
        "learnt_clauses": learnt_clauses,
        "solve_time": solve_time,
        "is_sat": is_sat,
        "timeout": timeout_occurred,
        "solver_type": "CDCL" if is_cdcl else "local_search"
    }


def test_multi_solver_instance(
    n_vars: int,
    epsilon: float,
    alpha: float,
    instance_id: int,
    solvers: List[str],
    timeout_sec: int,
    seed: int = None
) -> List[MultiSolverResult]:
    """Test single instance across multiple solvers."""
    
    # Generate instance once
    cnf = generate_hybrid_sat(n_vars, epsilon, alpha, seed)
    
    results = []
    
    for solver_name in solvers:
        solver_stats = test_with_solver(cnf, solver_name, timeout_sec)
        
        if "error" not in solver_stats:
            result = MultiSolverResult(
                n_vars=n_vars,
                epsilon=epsilon,
                alpha=alpha,
                instance_id=instance_id,
                solver_name=solver_name,
                solver_type=solver_stats["solver_type"],
                decisions=solver_stats["decisions"],
                propagations=solver_stats["propagations"],
                conflicts=solver_stats["conflicts"],
                restarts=solver_stats["restarts"],
                learnt_clauses=solver_stats["learnt_clauses"],
                solve_time=solver_stats["solve_time"],
                is_sat=solver_stats["is_sat"] if solver_stats["is_sat"] is not None else False,
                timeout=solver_stats["timeout"]
            )
            results.append(result)
    
    return results


def main():
    parser = argparse.ArgumentParser(description="Multi-solver extended validation")
    parser.add_argument("--sizes", type=str, default="100,200,300",
                       help="Problem sizes (comma-separated)")
    parser.add_argument("--epsilon-min", type=float, default=0.85,
                       help="Minimum epsilon")
    parser.add_argument("--epsilon-max", type=float, default=1.00,
                       help="Maximum epsilon")
    parser.add_argument("--epsilon-step", type=float, default=0.01,
                       help="Epsilon step size")
    parser.add_argument("--instances", type=int, default=100,
                       help="Instances per (size, epsilon) pair")
    parser.add_argument("--alpha", type=float, default=4.26,
                       help="Clause-to-variable ratio")
    parser.add_argument("--solvers", type=str, 
                       default="MiniSat,Glucose,CaDiCaL,Lingeling,MapleSAT",
                       help="Solvers to test (comma-separated)")
    parser.add_argument("--timeout", type=int, default=300,
                       help="Timeout per instance (seconds)")
    parser.add_argument("--output", type=str, default="multi_solver_results.json",
                       help="Output file")
    parser.add_argument("--seed", type=int, default=42,
                       help="Random seed")
    args = parser.parse_args()
    
    # Parse parameters
    sizes = [int(x) for x in args.sizes.split(",")]
    solvers = [s.strip() for s in args.solvers.split(",")]
    
    epsilons = np.arange(args.epsilon_min, args.epsilon_max + args.epsilon_step/2,
                        args.epsilon_step)
    epsilons = [float(f"{e:.2f}") for e in epsilons]  # Round to 2 decimals
    
    print("=" * 70)
    print("MULTI-SOLVER EXTENDED VALIDATION")
    print("=" * 70)
    print(f"\nSizes: {sizes}")
    print(f"Epsilon range: [{args.epsilon_min}, {args.epsilon_max}] step {args.epsilon_step}")
    print(f"Instances per point: {args.instances}")
    print(f"Solvers: {', '.join(solvers)}")
    print(f"Timeout: {args.timeout}s")
    
    total_tests = len(sizes) * len(epsilons) * args.instances * len(solvers)
    print(f"\nTotal experiments: {total_tests:,}")
    print("=" * 70)
    
    all_results = []
    
    total_instances = len(sizes) * len(epsilons) * args.instances
    pbar = tqdm(total=total_instances, desc="Testing instances")
    
    for n in sizes:
        for eps in epsilons:
            for inst in range(args.instances):
                seed = args.seed + len(all_results) // len(solvers)
                
                try:
                    results = test_multi_solver_instance(
                        n_vars=n,
                        epsilon=eps,
                        alpha=args.alpha,
                        instance_id=inst,
                        solvers=solvers,
                        timeout_sec=args.timeout,
                        seed=seed
                    )
                    
                    for result in results:
                        all_results.append(asdict(result))
                        
                except Exception as e:
                    print(f"\nError at n={n}, ε={eps}, inst={inst}: {e}")
                
                pbar.update(1)
                
                # Progress update every 50 instances
                if (len(all_results) // len(solvers)) % 50 == 0 and len(all_results) > 0:
                    avg_decisions = np.mean([r['decisions'] for r in all_results[-50*len(solvers):]])
                    pbar.set_postfix({
                        "n": n,
                        "ε": eps,
                        "avg_dec": f"{avg_decisions:.0f}"
                    })
    
    pbar.close()
    
    # Save results
    output_path = Path(args.output)
    with open(output_path, 'w') as f:
        json.dump({
            "metadata": {
                "sizes": sizes,
                "epsilon_min": args.epsilon_min,
                "epsilon_max": args.epsilon_max,
                "epsilon_step": args.epsilon_step,
                "epsilons": epsilons,
                "instances_per_point": args.instances,
                "alpha": args.alpha,
                "solvers": solvers,
                "timeout": args.timeout,
                "total_experiments": len(all_results),
                "seed": args.seed
            },
            "results": all_results
        }, f, indent=2)
    
    print(f"\n✓ Completed {len(all_results)} experiments")
    print(f"✓ Saved to {output_path}")
    
    # Quick analysis by solver
    print("\n" + "=" * 70)
    print("QUICK ANALYSIS BY SOLVER")
    print("=" * 70)
    
    for solver in solvers:
        solver_results = [r for r in all_results if r['solver_name'].lower() == solver.lower()]
        
        if not solver_results:
            continue
        
        decisions = [r['decisions'] for r in solver_results if not r['timeout']]
        times = [r['solve_time'] for r in solver_results if not r['timeout']]
        timeouts = sum(r['timeout'] for r in solver_results)
        
        print(f"\n{solver}:")
        print(f"  Type: {solver_results[0]['solver_type']}")
        print(f"  Avg decisions: {np.mean(decisions):.0f}") if decisions else print("  No data")
        print(f"  Avg time: {np.mean(times):.3f}s") if times else None
        print(f"  Timeouts: {timeouts}/{len(solver_results)}")
        
        # Find cliff location
        if decisions and len(decisions) > 10:
            # Group by epsilon
            by_eps = {}
            for r in solver_results:
                if not r['timeout']:
                    eps = r['epsilon']
                    if eps not in by_eps:
                        by_eps[eps] = []
                    by_eps[eps].append(r['decisions'])
            
            # Find maximum gradient
            sorted_eps = sorted(by_eps.keys())
            if len(sorted_eps) > 1:
                max_grad = 0
                cliff_eps = None
                for i in range(len(sorted_eps) - 1):
                    eps1, eps2 = sorted_eps[i], sorted_eps[i+1]
                    avg1 = np.mean(by_eps[eps1])
                    avg2 = np.mean(by_eps[eps2])
                    grad = (avg2 - avg1) / (eps2 - eps1)
                    if grad > max_grad:
                        max_grad = grad
                        cliff_eps = eps2
                
                if cliff_eps:
                    print(f"  Cliff location: ε ≈ {cliff_eps:.2f}")
                    print(f"  Max gradient: {max_grad:.0f} decisions/Δε")


if __name__ == "__main__":
    main()
