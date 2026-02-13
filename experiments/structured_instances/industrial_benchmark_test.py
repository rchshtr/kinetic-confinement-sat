#!/usr/bin/env python3
"""
INDUSTRIAL BENCHMARK ANALYSIS

Tests whether (2+ε)-SAT phenomenon exists in REAL INDUSTRIAL SAT instances
from SAT Competition benchmarks.

Approach:
1. Download/use industrial SAT instances from recent competitions
2. Analyze their structure: clause size distribution, variable usage
3. Measure their "effective epsilon" (ratio of 3+ clauses to total)
4. Correlate hardness with epsilon-like metrics
5. Compare to synthetic (2+ε)-SAT predictions

Instance sources (if available locally or can download):
- SAT Competition 2020-2023: Application track
- Hardware verification, software verification, scheduling
- Planning, cryptography, theorem proving

Expected: Industrial instances cluster near ε ≈ 0.95-1.0 if hard
"""

import argparse
import json
import time
import random
from pathlib import Path
from typing import Dict, List, Tuple
from dataclasses import dataclass, asdict
from tqdm import tqdm
import numpy as np

from pysat.formula import CNF
from pysat.solvers import Minisat22, Glucose3, Cadical153, Lingeling


@dataclass
class IndustrialResult:
    """Result from industrial benchmark instance."""
    instance_name: str
    instance_category: str  # "hardware", "crypto", "planning", etc.
    solver_name: str
    
    # Instance structure
    n_vars: int
    n_clauses: int
    clause_size_dist: Dict[int, int]  # {size: count}
    effective_epsilon: float  # ratio of 3+ clauses / total
    avg_clause_size: float
    alpha_ratio: float  # n_clauses / n_vars
    
    # Solver performance
    decisions: int
    propagations: int
    conflicts: int
    restarts: int
    solve_time: float
    is_sat: bool
    timeout: bool


def analyze_clause_distribution(cnf: CNF) -> Tuple[Dict[int, int], float, float]:
    """
    Analyze clause size distribution.
    
    Returns:
        clause_dist: {size: count}
        effective_epsilon: ratio of clauses with size ≥3
        avg_size: average clause size
    """
    dist = {}
    total_size = 0
    
    for clause in cnf.clauses:
        size = len(clause)
        dist[size] = dist.get(size, 0) + 1
        total_size += size
    
    n_total = len(cnf.clauses)
    n_large = sum(count for size, count in dist.items() if size >= 3)
    
    effective_epsilon = n_large / n_total if n_total > 0 else 0.0
    avg_size = total_size / n_total if n_total > 0 else 0.0
    
    return dist, effective_epsilon, avg_size


def load_cnf_file(filepath: Path) -> CNF:
    """Load CNF from DIMACS file."""
    cnf = CNF(from_file=str(filepath))
    return cnf


def test_industrial_instance(
    cnf_path: Path,
    instance_category: str,
    solver_name: str,
    timeout_sec: int = 300
) -> IndustrialResult:
    """Test a single industrial instance."""
    
    # Load instance
    cnf = load_cnf_file(cnf_path)
    n_vars = cnf.nv
    n_clauses = len(cnf.clauses)
    
    # Analyze structure
    clause_dist, effective_epsilon, avg_size = analyze_clause_distribution(cnf)
    alpha_ratio = n_clauses / n_vars if n_vars > 0 else 0.0
    
    # Solve with chosen solver
    if solver_name.lower() == "minisat":
        solver = Minisat22(bootstrap_with=cnf.clauses)
    elif solver_name.lower() == "glucose":
        solver = Glucose3(bootstrap_with=cnf.clauses)
    elif solver_name.lower() == "cadical":
        solver = Cadical153(bootstrap_with=cnf.clauses)
    elif solver_name.lower() == "lingeling":
        solver = Lingeling(bootstrap_with=cnf.clauses)
    else:
        raise ValueError(f"Unknown solver: {solver_name}")
    
    # Set timeout
    timeout_occurred = False
    start = time.time()
    
    try:
        # PySAT doesn't have direct timeout, so we'll use a simple wrapper
        # For production, use process-level timeout
        is_sat = solver.solve_limited(expect_interrupt=True)
        solve_time = time.time() - start
        
        if solve_time > timeout_sec:
            timeout_occurred = True
            is_sat = None
            
    except Exception as e:
        print(f"Solver exception: {e}")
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
    except:
        decisions = propagations = conflicts = restarts = 0
    
    solver.delete()
    
    return IndustrialResult(
        instance_name=cnf_path.stem,
        instance_category=instance_category,
        solver_name=solver_name,
        n_vars=n_vars,
        n_clauses=n_clauses,
        clause_size_dist=clause_dist,
        effective_epsilon=effective_epsilon,
        avg_clause_size=avg_size,
        alpha_ratio=alpha_ratio,
        decisions=decisions,
        propagations=propagations,
        conflicts=conflicts,
        restarts=restarts,
        solve_time=solve_time,
        is_sat=is_sat if not timeout_occurred else None,
        timeout=timeout_occurred
    )


def generate_synthetic_comparison(
    n_vars_range: List[int],
    epsilon_values: List[float],
    instances_per: int,
    solver_name: str,
    alpha: float = 4.26
) -> List[Dict]:
    """
    Generate synthetic (2+ε)-SAT instances for comparison.
    
    This provides baseline to compare industrial against.
    """
    results = []
    
    for n in n_vars_range:
        for eps in epsilon_values:
            for inst in range(instances_per):
                seed = hash((n, eps, inst)) % (2**31)
                random.seed(seed)
                np.random.seed(seed)
                
                # Generate (2+ε)-SAT
                n_clauses = int(alpha * n)
                n_3clause = int(eps * n_clauses)
                n_2clause = n_clauses - n_3clause
                
                cnf = CNF()
                for _ in range(n_2clause):
                    vars_sel = random.sample(range(1, n + 1), 2)
                    signs = [random.choice([-1, 1]) for _ in range(2)]
                    clause = [signs[i] * vars_sel[i] for i in range(2)]
                    cnf.append(clause)
                
                for _ in range(n_3clause):
                    vars_sel = random.sample(range(1, n + 1), 3)
                    signs = [random.choice([-1, 1]) for _ in range(3)]
                    clause = [signs[i] * vars_sel[i] for i in range(3)]
                    cnf.append(clause)
                
                # Test
                solver = Glucose3(bootstrap_with=cnf.clauses) if solver_name.lower() == "glucose" else Minisat22(bootstrap_with=cnf.clauses)
                start = time.time()
                is_sat = solver.solve()
                solve_time = time.time() - start
                
                stats = solver.accum_stats()
                decisions = stats.get('decisions', 0)
                solver.delete()
                
                results.append({
                    "type": "synthetic",
                    "n_vars": n,
                    "epsilon": eps,
                    "decisions": decisions,
                    "solve_time": solve_time,
                    "is_sat": is_sat
                })
    
    return results


def find_industrial_instances(search_dirs: List[str]) -> Dict[str, List[Path]]:
    """
    Search for industrial SAT instances in given directories.
    
    Returns dictionary: {category: [paths]}
    """
    instances = {}
    
    for dir_path in search_dirs:
        dir_path = Path(dir_path)
        if not dir_path.exists():
            continue
        
        # Look for .cnf files
        for cnf_file in dir_path.rglob("*.cnf"):
            # Try to infer category from path
            path_parts = cnf_file.parts
            category = "unknown"
            
            # Common categories
            if any(x in str(cnf_file).lower() for x in ["hardware", "hw", "circuit"]):
                category = "hardware"
            elif any(x in str(cnf_file).lower() for x in ["crypto", "hash"]):
                category = "cryptography"
            elif any(x in str(cnf_file).lower() for x in ["plan", "schedule"]):
                category = "planning"
            elif any(x in str(cnf_file).lower() for x in ["verif", "proof"]):
                category = "verification"
            elif any(x in str(cnf_file).lower() for x in ["bio", "protein"]):
                category = "bioinformatics"
            
            if category not in instances:
                instances[category] = []
            
            instances[category].append(cnf_file)
    
    return instances


def main():
    parser = argparse.ArgumentParser(description="Industrial benchmark analysis")
    parser.add_argument("--search-dirs", type=str, 
                       default="./industrial_instances,~/SAT_benchmarks,./benchmarks",
                       help="Directories to search for .cnf files (comma-separated)")
    parser.add_argument("--max-instances", type=int, default=50,
                       help="Maximum instances per category")
    parser.add_argument("--solvers", type=str, default="Glucose,MiniSat",
                       help="Solvers to test (comma-separated)")
    parser.add_argument("--timeout", type=int, default=300,
                       help="Timeout per instance (seconds)")
    parser.add_argument("--include-synthetic", action="store_true",
                       help="Generate synthetic comparison data")
    parser.add_argument("--synthetic-sizes", type=str, default="50,100,150",
                       help="Sizes for synthetic comparison")
    parser.add_argument("--output", type=str, default="industrial_analysis.json",
                       help="Output file")
    args = parser.parse_args()
    
    search_dirs = [d.strip() for d in args.search_dirs.split(",")]
    solvers = [s.strip() for s in args.solvers.split(",")]
    
    print("=" * 60)
    print("INDUSTRIAL BENCHMARK ANALYSIS")
    print("=" * 60)
    
    # Find instances
    print("\nSearching for industrial instances...")
    instances_by_category = find_industrial_instances(search_dirs)
    
    if not instances_by_category:
        print("⚠ No industrial instances found!")
        print(f"Searched in: {search_dirs}")
        print("\nTo use this test:")
        print("1. Download SAT Competition benchmarks")
        print("2. Place .cnf files in one of the search directories")
        print("3. Or specify custom directory with --search-dirs")
        
        # Generate example synthetic data instead
        print("\n→ Generating synthetic data as demonstration...")
        args.include_synthetic = True
    else:
        for category, paths in instances_by_category.items():
            print(f"  {category}: {len(paths)} instances")
    
    results = []
    
    # Test industrial instances
    if instances_by_category:
        total_tests = sum(
            min(len(paths), args.max_instances) * len(solvers)
            for paths in instances_by_category.values()
        )
        
        pbar = tqdm(total=total_tests, desc="Testing industrial instances")
        
        for category, paths in instances_by_category.items():
            # Sample if too many
            if len(paths) > args.max_instances:
                paths = random.sample(paths, args.max_instances)
            
            for cnf_path in paths:
                for solver in solvers:
                    try:
                        result = test_industrial_instance(
                            cnf_path=cnf_path,
                            instance_category=category,
                            solver_name=solver,
                            timeout_sec=args.timeout
                        )
                        results.append(asdict(result))
                        
                    except Exception as e:
                        print(f"\nError with {cnf_path.name}: {e}")
                    
                    pbar.update(1)
        
        pbar.close()
    
    # Generate synthetic comparison
    synthetic_results = []
    if args.include_synthetic:
        print("\nGenerating synthetic (2+ε)-SAT comparison...")
        sizes = [int(x) for x in args.synthetic_sizes.split(",")]
        epsilons = [0.70, 0.85, 0.90, 0.95, 0.98, 1.00]
        
        synthetic_results = generate_synthetic_comparison(
            n_vars_range=sizes,
            epsilon_values=epsilons,
            instances_per=10,
            solver_name="Glucose",
            alpha=4.26
        )
        print(f"✓ Generated {len(synthetic_results)} synthetic instances")
    
    # Save results
    output_path = Path(args.output)
    with open(output_path, 'w') as f:
        json.dump({
            "metadata": {
                "search_dirs": search_dirs,
                "solvers": solvers,
                "timeout": args.timeout,
                "max_instances_per_category": args.max_instances,
                "total_industrial": len(results),
                "total_synthetic": len(synthetic_results)
            },
            "industrial_results": results,
            "synthetic_comparison": synthetic_results
        }, f, indent=2)
    
    print(f"\n✓ Completed {len(results)} industrial tests")
    print(f"✓ Saved to {output_path}")
    
    # Analysis
    if results:
        print("\n" + "=" * 60)
        print("QUICK ANALYSIS")
        print("=" * 60)
        
        epsilons = [r['effective_epsilon'] for r in results]
        decisions = [r['decisions'] for r in results if not r['timeout']]
        times = [r['solve_time'] for r in results if not r['timeout']]
        
        print(f"\nIndustrial Instances:")
        print(f"  Avg effective ε: {np.mean(epsilons):.3f} ± {np.std(epsilons):.3f}")
        print(f"  ε range: [{np.min(epsilons):.3f}, {np.max(epsilons):.3f}]")
        print(f"  Avg decisions: {np.mean(decisions):.0f}") if decisions else None
        print(f"  Avg time: {np.mean(times):.2f}s") if times else None
        print(f"  Timeouts: {sum(r['timeout'] for r in results)}/{len(results)}")
        
        # Check if hard instances cluster near ε ≈ 0.95-1.0
        hard_instances = [r for r in results if r['decisions'] > np.median(decisions) if decisions]
        if hard_instances:
            hard_epsilons = [r['effective_epsilon'] for r in hard_instances]
            print(f"\nHard Instances (decisions > median):")
            print(f"  Avg ε: {np.mean(hard_epsilons):.3f}")
            print(f"  Count in [0.95, 1.0]: {sum(0.95 <= e <= 1.0 for e in hard_epsilons)}/{len(hard_instances)}")


if __name__ == "__main__":
    main()
