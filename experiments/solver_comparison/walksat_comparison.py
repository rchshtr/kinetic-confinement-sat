#!/usr/bin/env python3
"""
WalkSAT Comparison: CDCL Specificity Test
========================================

Tests whether ghost funnels are CDCL-specific or universal across solver paradigms.

QUESTION: Are ghost funnels artifacts of CDCL search strategy, or inherent to SAT landscape?

HYPOTHESIS: If ghost funnels are fundamental landscape features (like black hole event horizons),
they should appear in ANY solver, including local search methods like WalkSAT.

PREDICTION:
- If CDCL-specific: WalkSAT shows different scaling pattern
- If universal: WalkSAT also exhibits cliff at ε_c ≈ 0.67

WalkSAT vs CDCL:
- WalkSAT: Local search, no backtracking, random walk with greedy selection
- CDCL: Systematic search, backtracking, clause learning

Runtime: ~6 hours (3 problem sizes × 5 epsilon values × 50 instances)
"""

import numpy as np
import matplotlib.pyplot as plt
import json
import time
from pathlib import Path
import sys
from dataclasses import dataclass
from typing import List, Tuple, Optional

sys.path.append(str(Path(__file__).parent))

@dataclass
class WalkSATResult:
    """Result from WalkSAT execution"""
    epsilon: float
    n: int
    flips: int  # Total variable flips (analog of decisions)
    restarts: int  # Number of restarts
    solved: bool
    time_seconds: float

def generate_instance(n, epsilon, alpha=4.26):
    """Generate (2+eps)-SAT instance"""
    m = int(alpha * n)
    num_3clauses = int(epsilon * m)
    num_2clauses = m - num_3clauses
    
    clauses = []
    
    for _ in range(num_3clauses):
        vars = np.random.choice(range(1, n+1), size=3, replace=False).tolist()
        signs = np.random.choice([1, -1], size=3).tolist()
        clauses.append([signs[i] * vars[i] for i in range(3)])
    
    for _ in range(num_2clauses):
        vars = np.random.choice(range(1, n+1), size=2, replace=False).tolist()
        signs = np.random.choice([1, -1], size=2).tolist()
        clauses.append([signs[i] * vars[i] for i in range(2)])
    
    return clauses

class WalkSATSolver:
    """
    WalkSAT local search SAT solver
    
    Algorithm:
    1. Start with random assignment
    2. While unsatisfied clauses exist:
       a. Pick random unsatisfied clause
       b. With probability p: flip random variable in clause
       c. With probability (1-p): flip variable that minimizes breaks
    3. Restart if max flips reached
    """
    
    def __init__(self, clauses: List[List[int]], n: int, 
                 p: float = 0.5, max_flips: int = 10000, max_restarts: int = 100):
        self.clauses = clauses
        self.n = n
        self.p = p  # Random walk probability
        self.max_flips = max_flips
        self.max_restarts = max_restarts
        
        # Initialize clause structures
        self.clause_array = [np.array(c) for c in clauses]
        
    def random_assignment(self) -> np.ndarray:
        """Generate random truth assignment"""
        return np.random.choice([True, False], size=self.n+1)
    
    def evaluate_clause(self, clause: np.ndarray, assignment: np.ndarray) -> bool:
        """Check if clause is satisfied under assignment"""
        for lit in clause:
            var = abs(lit)
            sign = lit > 0
            if assignment[var] == sign:
                return True
        return False
    
    def unsatisfied_clauses(self, assignment: np.ndarray) -> List[int]:
        """Return indices of unsatisfied clauses"""
        unsat = []
        for i, clause in enumerate(self.clause_array):
            if not self.evaluate_clause(clause, assignment):
                unsat.append(i)
        return unsat
    
    def count_breaks(self, var: int, assignment: np.ndarray) -> int:
        """Count how many clauses become unsatisfied if we flip var"""
        breaks = 0
        for clause in self.clause_array:
            # Skip if clause already unsatisfied
            if not self.evaluate_clause(clause, assignment):
                continue
            
            # Check if flipping var breaks this clause
            # Clause is broken if var is the only satisfied literal
            var_lit = var if assignment[var] else -var
            if var_lit in clause or -var_lit in clause:
                # Check if removing var satisfaction breaks clause
                other_satisfied = False
                for lit in clause:
                    if abs(lit) == var:
                        continue
                    lit_var = abs(lit)
                    lit_sign = lit > 0
                    if assignment[lit_var] == lit_sign:
                        other_satisfied = True
                        break
                
                if not other_satisfied:
                    breaks += 1
        
        return breaks
    
    def solve(self, timeout: int = 300) -> WalkSATResult:
        """
        Run WalkSAT algorithm
        
        Returns:
            WalkSATResult with flip count and solve status
        """
        start_time = time.time()
        total_flips = 0
        
        for restart in range(self.max_restarts):
            # Check timeout
            if time.time() - start_time > timeout:
                return WalkSATResult(
                    epsilon=0, n=self.n,
                    flips=total_flips, restarts=restart,
                    solved=False, time_seconds=time.time() - start_time
                )
            
            # Random initial assignment
            assignment = self.random_assignment()
            
            # Walk
            for flip in range(self.max_flips):
                # Check if satisfied
                unsat = self.unsatisfied_clauses(assignment)
                
                if len(unsat) == 0:
                    # SOLVED
                    total_flips += flip
                    return WalkSATResult(
                        epsilon=0, n=self.n,
                        flips=total_flips, restarts=restart+1,
                        solved=True, time_seconds=time.time() - start_time
                    )
                
                # Pick random unsatisfied clause
                clause_idx = np.random.choice(unsat)
                clause = self.clause_array[clause_idx]
                
                # Get variables in clause
                vars_in_clause = [abs(lit) for lit in clause]
                
                # Random walk vs greedy
                if np.random.random() < self.p:
                    # Random walk: flip random variable
                    var_to_flip = np.random.choice(vars_in_clause)
                else:
                    # Greedy: flip variable that minimizes breaks
                    min_breaks = float('inf')
                    best_var = vars_in_clause[0]
                    
                    for var in vars_in_clause:
                        breaks = self.count_breaks(var, assignment)
                        if breaks < min_breaks:
                            min_breaks = breaks
                            best_var = var
                    
                    var_to_flip = best_var
                
                # Flip variable
                assignment[var_to_flip] = not assignment[var_to_flip]
            
            total_flips += self.max_flips
        
        # Max restarts reached
        return WalkSATResult(
            epsilon=0, n=self.n,
            flips=total_flips, restarts=self.max_restarts,
            solved=False, time_seconds=time.time() - start_time
        )

def run_walksat_experiment(n, epsilon, instances=50, 
                           p=0.5, max_flips=10000, 
                           max_restarts=100, timeout=300):
    """
    Run WalkSAT on multiple instances at given (n, epsilon)
    
    Returns:
        List of WalkSATResult objects
    """
    results = []
    
    print(f"  Testing n={n}, ε={epsilon:.2f} ({instances} instances)...", end='', flush=True)
    start = time.time()
    
    for i in range(instances):
        try:
            clauses = generate_instance(n, epsilon)
            solver = WalkSATSolver(clauses, n, p, max_flips, max_restarts)
            result = solver.solve(timeout)
            result.epsilon = epsilon
            result.n = n
            results.append(result)
            
            if (i+1) % 10 == 0:
                solved_count = sum(1 for r in results if r.solved)
                print(f" {i+1}({solved_count}✓)", end='', flush=True)
                
        except Exception as e:
            print(f"\n    Warning: Instance {i} failed: {e}")
            continue
    
    elapsed = time.time() - start
    solved_count = sum(1 for r in results if r.solved)
    mean_flips = np.mean([r.flips for r in results if r.solved])
    
    print(f" ✓ {elapsed:.1f}s ({solved_count}/{len(results)} solved, mean flips={mean_flips:.0f})")
    
    return results

def main():
    """Main validation routine"""
    
    print("="*70)
    print("WALKSAT COMPARISON")
    print("CDCL Specificity Test")
    print("="*70)
    
    # Configuration
    problem_sizes = [100, 200, 300]
    epsilon_values = [0.0, 0.5, 0.67, 0.8, 1.0]
    instances_per_config = 50
    
    # WalkSAT parameters
    p = 0.5  # Random walk probability
    max_flips = 10000  # Max flips per restart
    max_restarts = 100  # Max restarts
    timeout = 300  # Seconds per instance
    
    print(f"\nCONFIGURATION:")
    print(f"  Problem sizes: {problem_sizes}")
    print(f"  Epsilon values: {epsilon_values}")
    print(f"  Instances per config: {instances_per_config}")
    print(f"  WalkSAT parameters:")
    print(f"    Random walk probability: {p}")
    print(f"    Max flips per restart: {max_flips}")
    print(f"    Max restarts: {max_restarts}")
    print(f"    Timeout: {timeout}s")
    print(f"  Total configs: {len(problem_sizes) * len(epsilon_values)}")
    print(f"  Expected runtime: ~6 hours")
    
    print("\n" + "="*70)
    print("RUNNING WALKSAT EXPERIMENTS")
    print("="*70 + "\n")
    
    # Run WalkSAT experiments
    walksat_results = []
    
    for n in problem_sizes:
        for epsilon in epsilon_values:
            results = run_walksat_experiment(n, epsilon, instances_per_config,
                                            p, max_flips, max_restarts, timeout)
            walksat_results.extend(results)
    
    # Load CDCL results for comparison
    print("\n" + "="*70)
    print("LOADING CDCL RESULTS FOR COMPARISON")
    print("="*70 + "\n")
    
    try:
        cdcl_data = {}
        for n in problem_sizes:
            with open(f'scaling_results/scaling_n{n}_i100.json', 'r') as f:
                data = json.load(f)
                cdcl_data[n] = {}
                for result in data['results']:
                    if result['solver'] == 'MiniSat22':
                        eps = result['epsilon']
                        cdcl_data[n][eps] = result['mean_decisions']
        
        print("✓ Loaded CDCL scaling data\n")
        have_cdcl_data = True
        
    except FileNotFoundError:
        print("⚠ CDCL scaling data not found, comparison limited\n")
        have_cdcl_data = False
        cdcl_data = {}
    
    # Calculate WalkSAT statistics
    print("="*70)
    print("WALKSAT STATISTICS")
    print("="*70 + "\n")
    
    walksat_stats = {}
    for n in problem_sizes:
        walksat_stats[n] = {}
        for epsilon in epsilon_values:
            results = [r for r in walksat_results if r.n == n and r.epsilon == epsilon]
            if len(results) == 0:
                continue
            
            solved = [r for r in results if r.solved]
            if len(solved) > 0:
                mean_flips = np.mean([r.flips for r in solved])
                std_flips = np.std([r.flips for r in solved])
                success_rate = len(solved) / len(results)
            else:
                mean_flips = np.nan
                std_flips = np.nan
                success_rate = 0
            
            walksat_stats[n][epsilon] = {
                'mean_flips': mean_flips,
                'std_flips': std_flips,
                'success_rate': success_rate
            }
            
            print(f"n={n:3d}, ε={epsilon:.2f}: {mean_flips:8.0f} ± {std_flips:6.0f} flips, "
                  f"success={success_rate:.2%}")
    
    # Calculate WalkSAT cliffs (relative to ε=0)
    print("\n" + "="*70)
    print("WALKSAT CLIFF MAGNITUDES")
    print("="*70 + "\n")
    
    walksat_cliffs = {}
    for n in problem_sizes:
        if 0.0 not in walksat_stats[n]:
            continue
        baseline = walksat_stats[n][0.0]['mean_flips']
        
        print(f"n = {n} (baseline ε=0: {baseline:.0f} flips)")
        walksat_cliffs[n] = {}
        
        for epsilon in epsilon_values:
            if epsilon not in walksat_stats[n]:
                continue
            
            mean_flips = walksat_stats[n][epsilon]['mean_flips']
            if not np.isnan(mean_flips):
                cliff = mean_flips / baseline
                walksat_cliffs[n][epsilon] = cliff
                print(f"  ε = {epsilon:.2f}: {cliff:8.1f}× baseline")
        
        print()
    
    # Generate comparison figure
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle('WalkSAT vs CDCL: Universal Ghost Funnel Test',
                 fontsize=14, fontweight='bold')
    
    colors = {100: '#3498db', 200: '#e74c3c', 300: '#2ecc71'}
    
    # Panel 1: WalkSAT cliff magnitude
    ax = axes[0, 0]
    for n in problem_sizes:
        if n not in walksat_cliffs:
            continue
        eps_vals = sorted(walksat_cliffs[n].keys())
        cliffs = [walksat_cliffs[n][e] for e in eps_vals]
        
        ax.semilogy(eps_vals, cliffs, 'o-', label=f'n={n}',
                   linewidth=2, markersize=8, color=colors[n])
    
    ax.axvline(0.67, color='red', linestyle='--', alpha=0.5, label='ε_c = 0.67')
    ax.set_xlabel('Epsilon (ε)', fontsize=11)
    ax.set_ylabel('Cliff Magnitude (×baseline)', fontsize=11)
    ax.set_title('WalkSAT: Computational Cliffs', fontweight='bold')
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)
    
    # Panel 2: CDCL cliff magnitude (for comparison)
    ax = axes[0, 1]
    if have_cdcl_data:
        for n in problem_sizes:
            if n not in cdcl_data:
                continue
            eps_vals = sorted(cdcl_data[n].keys())
            baseline = cdcl_data[n][0.0] if 0.0 in cdcl_data[n] else cdcl_data[n][eps_vals[0]]
            cliffs = [cdcl_data[n][e] / baseline for e in eps_vals]
            
            ax.semilogy(eps_vals, cliffs, '^-', label=f'n={n}',
                       linewidth=2, markersize=8, color=colors[n])
        
        ax.axvline(0.67, color='red', linestyle='--', alpha=0.5, label='ε_c = 0.67')
        ax.set_xlabel('Epsilon (ε)', fontsize=11)
        ax.set_ylabel('Cliff Magnitude (×baseline)', fontsize=11)
        ax.set_title('CDCL (MiniSat): Computational Cliffs', fontweight='bold')
        ax.legend(fontsize=9)
        ax.grid(True, alpha=0.3)
    else:
        ax.text(0.5, 0.5, 'CDCL data not available', 
               ha='center', va='center', transform=ax.transAxes)
    
    # Panel 3: Direct comparison (n=200)
    ax = axes[1, 0]
    n_compare = 200
    
    if n_compare in walksat_cliffs and have_cdcl_data and n_compare in cdcl_data:
        eps_vals = sorted(set(walksat_cliffs[n_compare].keys()) & set(cdcl_data[n_compare].keys()))
        
        walksat_cliffs_compare = [walksat_cliffs[n_compare][e] for e in eps_vals]
        cdcl_baseline = cdcl_data[n_compare][0.0] if 0.0 in cdcl_data[n_compare] else cdcl_data[n_compare][eps_vals[0]]
        cdcl_cliffs_compare = [cdcl_data[n_compare][e] / cdcl_baseline for e in eps_vals]
        
        width = 0.03
        x = np.array(eps_vals)
        
        ax.bar(x - width/2, walksat_cliffs_compare, width, label='WalkSAT',
               color='#3498db', alpha=0.7)
        ax.bar(x + width/2, cdcl_cliffs_compare, width, label='CDCL',
               color='#e74c3c', alpha=0.7)
        
        ax.axvline(0.67, color='red', linestyle='--', alpha=0.5)
        ax.set_xlabel('Epsilon (ε)', fontsize=11)
        ax.set_ylabel('Cliff Magnitude (×baseline)', fontsize=11)
        ax.set_title(f'Direct Comparison (n={n_compare})', fontweight='bold')
        ax.set_yscale('log')
        ax.legend(fontsize=9)
        ax.grid(True, alpha=0.3)
    else:
        ax.text(0.5, 0.5, f'Insufficient data for n={n_compare}',
               ha='center', va='center', transform=ax.transAxes)
    
    # Panel 4: Success rate
    ax = axes[1, 1]
    for n in problem_sizes:
        if n not in walksat_stats:
            continue
        eps_vals = sorted(walksat_stats[n].keys())
        success_rates = [walksat_stats[n][e]['success_rate'] for e in eps_vals]
        
        ax.plot(eps_vals, success_rates, 'o-', label=f'n={n}',
               linewidth=2, markersize=8, color=colors[n])
    
    ax.axvline(0.67, color='red', linestyle='--', alpha=0.5)
    ax.axhline(0.5, color='gray', linestyle='--', alpha=0.3, label='50% success')
    ax.set_xlabel('Epsilon (ε)', fontsize=11)
    ax.set_ylabel('Success Rate', fontsize=11)
    ax.set_title('WalkSAT Success Rate', fontweight='bold')
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig('walksat_comparison.pdf', dpi=300, bbox_inches='tight')
    print("\n✓ Saved: walksat_comparison.pdf")
    
    # Save results
    output = {
        'configuration': {
            'problem_sizes': problem_sizes,
            'epsilon_values': epsilon_values,
            'instances_per_config': instances_per_config,
            'walksat_parameters': {
                'p': p,
                'max_flips': max_flips,
                'max_restarts': max_restarts
            }
        },
        'walksat_statistics': {int(k): v for k, v in walksat_stats.items()},
        'walksat_cliffs': {int(k): v for k, v in walksat_cliffs.items()}
    }
    
    with open('walksat_comparison_results.json', 'w') as f:
        json.dump(output, f, indent=2)
    
    print("✓ Saved: walksat_comparison_results.json")
    
    # Final verdict
    print("\n" + "="*70)
    print("UNIVERSALITY TEST: Are Ghost Funnels CDCL-Specific?")
    print("="*70)
    
    # Check if WalkSAT shows cliff at ε ≈ 0.67
    shows_cliff = False
    for n in problem_sizes:
        if n not in walksat_cliffs:
            continue
        if 0.67 in walksat_cliffs[n] and 0.5 in walksat_cliffs[n]:
            cliff_067 = walksat_cliffs[n][0.67]
            cliff_050 = walksat_cliffs[n][0.5]
            if cliff_067 > 2 * cliff_050:  # Significant jump
                shows_cliff = True
                break
    
    if shows_cliff:
        print("\n✅ GHOST FUNNELS ARE UNIVERSAL:")
        print("   WalkSAT (local search) ALSO shows computational cliff at ε ≈ 0.67")
        print("   Ghost funnels are inherent landscape features, NOT CDCL artifacts")
        print("\n   Like black holes: Event horizon exists regardless of probe method")
    else:
        print("\n⚠ GHOST FUNNELS MAY BE CDCL-SPECIFIC:")
        print("   WalkSAT does not show clear cliff at ε ≈ 0.67")
        print("   Ghost funnels may be artifacts of systematic search with backtracking")
        print("\n   Alternative: WalkSAT's random walk avoids funnels (like wormhole?)")
    
    print(f"\n{'='*70}\n")
    
    return output

if __name__ == '__main__':
    main()
