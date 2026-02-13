"""
CRITICAL MECHANISM VALIDATION: Planted-SAT Experiment
======================================================

**THE DEFINITIVE TEST** of whether solution space emergence drives complexity.

Research Question:
If we FORCE all instances to be satisfiable at all ε values by planting
a known solution, does the 135× complexity cliff disappear?

Hypothesis:
- If cliff DISAPPEARS → solution emergence IS the causal mechanism ✓
- If cliff PERSISTS → additional structure matters, hypothesis FALSIFIED ✗

Method:
1. Generate random satisfying assignment σ*
2. Create (2+ε)-SAT clauses guaranteed satisfied by σ*
3. Measure decision complexity as function of ε
4. Compare with original random instances

Expected Outcome (if hypothesis correct):
- Random instances: Sharp cliff at εc ≈ 0.67 (SAT% jumps 0%→70%)
- Planted instances: NO cliff (all SAT, smooth complexity growth)

This experiment validates whether "satisfiability transition" is THE mechanism
or merely correlates with deeper constraint structure.

Usage:
    python planted_sat_test.py --instances 50 --variables 40
    
Runtime: ~60 minutes for n=40, 50 instances per ε point
"""

import argparse
import json
import numpy as np
from typing import List, Dict, Tuple, Optional
import random
from dataclasses import dataclass
from tqdm import tqdm
import matplotlib.pyplot as plt

@dataclass
class SATInstance:
    """SAT instance representation"""
    n_vars: int
    clauses: List[List[int]]  # Positive = var i, negative = NOT var i
    
    def write_dimacs(self, filename: str):
        """Write to DIMACS CNF format"""
        with open(filename, 'w') as f:
            f.write(f"p cnf {self.n_vars} {len(self.clauses)}\n")
            for clause in self.clauses:
                f.write(" ".join(map(str, clause)) + " 0\n")

@dataclass
class ComplexityResult:
    """Solver complexity measurement"""
    decisions: int
    propagations: int
    conflicts: int
    satisfiable: bool
    epsilon: float

def generate_planted_hybrid_sat(
    n_vars: int,
    n_clauses: int,
    k_base: int,
    epsilon: float,
    seed: int = None
) -> Tuple[SATInstance, List[bool]]:
    """
    Generate planted (k+ε)-SAT instance with known satisfying assignment.
    
    Returns:
        instance: SAT instance guaranteed satisfiable
        solution: The planted satisfying assignment
    """
    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)
    
    # Generate random satisfying assignment
    solution = [random.choice([True, False]) for _ in range(n_vars)]
    
    # Calculate clause counts
    n_base = int(n_clauses * (1 - epsilon))
    n_large = n_clauses - n_base
    
    clauses = []
    
    # Generate k-SAT clauses satisfied by solution
    for _ in range(n_base):
        # Sample k distinct variables
        var_indices = random.sample(range(n_vars), k_base)
        
        # At least one literal must be satisfied by solution
        # Force first variable to match solution (guarantees SAT)
        clause = []
        for i, var_idx in enumerate(var_indices):
            if i == 0:
                # Force this literal to be satisfied
                if solution[var_idx]:
                    clause.append(var_idx + 1)  # Positive literal
                else:
                    clause.append(-(var_idx + 1))  # Negative literal
            else:
                # Random polarity for other literals
                if random.random() < 0.5:
                    clause.append(var_idx + 1)
                else:
                    clause.append(-(var_idx + 1))
        
        clauses.append(clause)
    
    # Generate (k+1)-SAT clauses satisfied by solution
    for _ in range(n_large):
        var_indices = random.sample(range(n_vars), k_base + 1)
        
        clause = []
        for i, var_idx in enumerate(var_indices):
            if i == 0:
                # Force this literal to be satisfied
                if solution[var_idx]:
                    clause.append(var_idx + 1)
                else:
                    clause.append(-(var_idx + 1))
            else:
                # Random polarity
                if random.random() < 0.5:
                    clause.append(var_idx + 1)
                else:
                    clause.append(-(var_idx + 1))
        
        clauses.append(clause)
    
    instance = SATInstance(n_vars=n_vars, clauses=clauses)
    return instance, solution

def solve_with_pysat(instance: SATInstance) -> ComplexityResult:
    """
    Solve SAT instance using PySAT and measure complexity.
    """
    from pysat.solvers import Glucose3
    from pysat.formula import CNF
    
    # Create solver
    solver = Glucose3()
    
    # Add clauses
    for clause in instance.clauses:
        solver.add_clause(clause)
    
    # Solve and get statistics
    satisfiable = solver.solve()
    stats = solver.accum_stats()
    
    result = ComplexityResult(
        decisions=stats.get('decisions', 0),
        propagations=stats.get('propagations', 0),
        conflicts=stats.get('conflicts', 0),
        satisfiable=satisfiable,
        epsilon=0.0  # Will be set by caller
    )
    
    solver.delete()
    return result

def verify_solution(instance: SATInstance, solution: List[bool]) -> bool:
    """Verify a solution satisfies all clauses."""
    for clause in instance.clauses:
        satisfied = False
        for literal in clause:
            var_idx = abs(literal) - 1
            var_value = solution[var_idx]
            
            if literal > 0 and var_value:
                satisfied = True
                break
            elif literal < 0 and not var_value:
                satisfied = True
                break
        
        if not satisfied:
            return False
    
    return True

def run_planted_sat_experiment(
    n_vars: int,
    n_instances: int,
    epsilon_values: List[float],
    k_base: int = 2
) -> Dict:
    """
    Run planted-SAT experiment across epsilon values.
    
    Returns dict with epsilon -> statistics mapping
    """
    # Clause density α = 4.26 (matching paper)
    alpha = 4.26
    n_clauses = int(alpha * n_vars)
    
    results = {}
    
    for epsilon in tqdm(epsilon_values, desc="ε sweep (planted)"):
        decisions_list = []
        propagations_list = []
        conflicts_list = []
        sat_count = 0
        verification_passed = 0
        
        for instance_id in tqdm(
            range(n_instances),
            desc=f"ε={epsilon:.2f}",
            leave=False
        ):
            # Generate planted instance
            seed = int(epsilon * 1000) * 10000 + instance_id
            instance, solution = generate_planted_hybrid_sat(
                n_vars=n_vars,
                n_clauses=n_clauses,
                k_base=k_base,
                epsilon=epsilon,
                seed=seed
            )
            
            # Verify planted solution is correct
            if verify_solution(instance, solution):
                verification_passed += 1
            
            # Solve and measure complexity
            result = solve_with_pysat(instance)
            result.epsilon = epsilon
            
            decisions_list.append(result.decisions)
            propagations_list.append(result.propagations)
            conflicts_list.append(result.conflicts)
            
            if result.satisfiable:
                sat_count += 1
        
        # Aggregate statistics
        results[epsilon] = {
            'epsilon': epsilon,
            'mean_decisions': float(np.mean(decisions_list)),
            'std_decisions': float(np.std(decisions_list)),
            'mean_propagations': float(np.mean(propagations_list)),
            'mean_conflicts': float(np.mean(conflicts_list)),
            'sat_percent': 100.0 * sat_count / n_instances,
            'n_instances': n_instances,
            'verification_rate': 100.0 * verification_passed / n_instances
        }
    
    return results

def compare_planted_vs_random(
    planted_results: Dict,
    random_data_file: str
) -> Dict:
    """
    Compare planted-SAT results with random instance data.
    
    Returns comparison statistics showing if cliff persists.
    """
    # Load random instance data
    with open(random_data_file, 'r') as f:
        random_data_full = json.load(f)
    
    # Extract (2+ε)-SAT data array
    random_data_array = random_data_full['experiments']['(2+ε)-SAT']['data']
    
    comparison = {
        'epsilon_values': [],
        'random_decisions': [],
        'planted_decisions': [],
        'random_sat_pct': [],
        'planted_sat_pct': [],
        'complexity_ratio': []
    }
    
    for random_stats in random_data_array:
        epsilon = random_stats['epsilon']
        
        if epsilon in planted_results:
            planted_stats = planted_results[epsilon]
            
            comparison['epsilon_values'].append(epsilon)
            comparison['random_decisions'].append(random_stats['decisions_mean'])
            comparison['planted_decisions'].append(planted_stats['mean_decisions'])
            comparison['random_sat_pct'].append(random_stats.get('sat_percent', 0))
            comparison['planted_sat_pct'].append(planted_stats['sat_percent'])
            
            # Ratio of planted to random complexity
            if random_stats['decisions_mean'] > 0:
                ratio = planted_stats['mean_decisions'] / random_stats['decisions_mean']
                comparison['complexity_ratio'].append(ratio)
            else:
                comparison['complexity_ratio'].append(1.0)
    
    return comparison

def plot_results(planted_results: Dict, comparison: Dict, output_file: str):
    """Create visualization comparing planted vs random instances."""
    fig, axes = plt.subplots(2, 2, figsize=(12, 10))
    
    eps = comparison['epsilon_values']
    
    # Panel A: Decision complexity comparison
    ax = axes[0, 0]
    ax.semilogy(eps, comparison['random_decisions'], 'o-', 
                label='Random instances', color='red', linewidth=2)
    ax.semilogy(eps, comparison['planted_decisions'], 's-',
                label='Planted instances', color='blue', linewidth=2)
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.5, label='εc (random)')
    ax.set_xlabel('ε (fraction 3-SAT)')
    ax.set_ylabel('Mean decisions')
    ax.set_title('A: Complexity Cliff Test (Planted vs Random)')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # Panel B: SAT% comparison
    ax = axes[0, 1]
    ax.plot(eps, comparison['random_sat_pct'], 'o-',
            label='Random', color='red', linewidth=2)
    ax.plot(eps, comparison['planted_sat_pct'], 's-',
            label='Planted', color='blue', linewidth=2)
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.5)
    ax.set_xlabel('ε (fraction 3-SAT)')
    ax.set_ylabel('SAT %')
    ax.set_title('B: Satisfiability Rate')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # Panel C: Complexity ratio
    ax = axes[1, 0]
    ax.plot(eps, comparison['complexity_ratio'], 'o-',
            color='purple', linewidth=2)
    ax.axhline(1.0, color='gray', linestyle='--', alpha=0.5)
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.5)
    ax.set_xlabel('ε (fraction 3-SAT)')
    ax.set_ylabel('Planted / Random complexity')
    ax.set_title('C: Relative Complexity (< 1 = easier when planted)')
    ax.grid(True, alpha=0.3)
    
    # Panel D: Text summary
    ax = axes[1, 1]
    ax.axis('off')
    
    # Calculate key metrics
    cliff_random = max(comparison['random_decisions']) / min(comparison['random_decisions'])
    cliff_planted = max(comparison['planted_decisions']) / min(comparison['planted_decisions'])
    
    ec_idx = np.argmin([abs(e - 0.67) for e in eps])
    sat_jump_random = comparison['random_sat_pct'][ec_idx+1] - comparison['random_sat_pct'][ec_idx-1]
    
    summary = f"""PLANTED-SAT VALIDATION RESULTS
    
Random Instances:
  • Complexity cliff: {cliff_random:.1f}×
  • SAT% jump at εc: {sat_jump_random:.1f}%
  
Planted Instances:
  • Complexity cliff: {cliff_planted:.1f}×
  • SAT% at all ε: 100%
  
INTERPRETATION:
"""
    
    if cliff_planted < 10:  # Cliff disappeared
        summary += "✓ HYPOTHESIS VALIDATED\n  Cliff disappears when SAT% = 100%\n  → Solution emergence IS the mechanism"
    elif cliff_planted > 50:  # Cliff persists
        summary += "✗ HYPOTHESIS FALSIFIED\n  Cliff persists despite SAT% = 100%\n  → Additional structure drives complexity"
    else:
        summary += "? INCONCLUSIVE\n  Partial cliff reduction\n  → Mixed mechanism"
    
    ax.text(0.1, 0.5, summary, fontsize=11, family='monospace',
            verticalalignment='center')
    
    plt.tight_layout()
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"\n✓ Plot saved: {output_file}")

def main():
    parser = argparse.ArgumentParser(
        description='Planted-SAT mechanism validation experiment'
    )
    parser.add_argument('--instances', type=int, default=50,
                       help='Instances per epsilon point')
    parser.add_argument('--variables', type=int, default=40,
                       help='Number of variables')
    parser.add_argument('--random-data', type=str,
                       default='hybrid_sat_raw_data.json',
                       help='Random instance data for comparison')
    parser.add_argument('--output', type=str,
                       default='planted_sat_results.json',
                       help='Output JSON file')
    parser.add_argument('--plot', type=str,
                       default='planted_sat_validation.pdf',
                       help='Output plot file')
    
    args = parser.parse_args()
    
    print("=" * 70)
    print("PLANTED-SAT MECHANISM VALIDATION")
    print("=" * 70)
    print(f"Configuration:")
    print(f"  Variables: n = {args.variables}")
    print(f"  Instances per ε: {args.instances}")
    print(f"  Clause density: α = 4.26")
    print(f"  Random data: {args.random_data}")
    print()
    
    # Epsilon sweep (matching paper)
    epsilon_values = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 1.0]
    
    print("Running planted-SAT experiments...")
    planted_results = run_planted_sat_experiment(
        n_vars=args.variables,
        n_instances=args.instances,
        epsilon_values=epsilon_values
    )
    
    print("\n" + "=" * 70)
    print("RESULTS (Planted-SAT)")
    print("=" * 70)
    for eps in epsilon_values:
        stats = planted_results[eps]
        print(f"ε={eps:.2f}: decisions={stats['mean_decisions']:6.1f} ± {stats['std_decisions']:5.1f}, "
              f"SAT={stats['sat_percent']:5.1f}%, verified={stats['verification_rate']:5.1f}%")
    
    # Save results
    with open(args.output, 'w') as f:
        json.dump(planted_results, f, indent=2)
    print(f"\n✓ Results saved: {args.output}")
    
    # Compare with random instances
    try:
        comparison = compare_planted_vs_random(planted_results, args.random_data)
        
        print("\n" + "=" * 70)
        print("COMPARISON: Planted vs Random")
        print("=" * 70)
        for i, eps in enumerate(comparison['epsilon_values']):
            print(f"ε={eps:.2f}: "
                  f"Random={comparison['random_decisions'][i]:6.1f} decisions, "
                  f"Planted={comparison['planted_decisions'][i]:6.1f} decisions, "
                  f"Ratio={comparison['complexity_ratio'][i]:.2f}")
        
        # Create visualization
        plot_results(planted_results, comparison, args.plot)
        
        # Calculate cliff metrics
        cliff_random = max(comparison['random_decisions']) / min(comparison['random_decisions'])
        cliff_planted = max(comparison['planted_decisions']) / min(comparison['planted_decisions'])
        
        print("\n" + "=" * 70)
        print("MECHANISM VALIDATION VERDICT")
        print("=" * 70)
        print(f"Random instances cliff:  {cliff_random:6.1f}×")
        print(f"Planted instances cliff: {cliff_planted:6.1f}×")
        print(f"Cliff reduction:         {cliff_random/cliff_planted:6.1f}×")
        print()
        
        if cliff_planted < 10:
            print("✓ HYPOTHESIS VALIDATED")
            print("  Complexity cliff DISAPPEARS when instances are planted-SAT")
            print("  → Solution space emergence IS the causal mechanism")
        elif cliff_planted > 50:
            print("✗ HYPOTHESIS FALSIFIED")
            print("  Complexity cliff PERSISTS despite planted solutions")
            print("  → Additional constraint structure drives complexity")
        else:
            print("? INCONCLUSIVE")
            print(f"  Partial cliff reduction ({cliff_random/cliff_planted:.1f}×)")
            print("  → Mechanism may involve multiple factors")
        
    except FileNotFoundError:
        print(f"\n⚠ Warning: Could not load {args.random_data} for comparison")
        print("  Run standard experiment first to generate comparison data")

if __name__ == '__main__':
    main()
