"""
Mechanism Test #12: Backbone Size Analysis
===========================================

Tests hypothesis: The 135× decision cliff at εc ≈ 0.67 is caused by emergence
of a frozen variable backbone. Below εc, solutions are flexible; above εc,
a large fraction of variables become rigidly constrained.

Backbone = set of variables that must take the same value in ALL solutions.

Measurement:
- Find all solutions or sample solution space
- Identify variables with fixed values across all solutions
- Measure backbone size vs ε
- Expected: Sharp backbone emergence at εc

This is the #2 most likely mechanism based on 10-test negative results.

Usage:
    python backbone_size_test.py --instances 50 --variables 50
    
Note: Uses small n due to exponential solution enumeration cost
"""

import argparse
import json
import numpy as np
from typing import List, Dict, Set, Optional
import random
from dataclasses import dataclass
from tqdm import tqdm
import matplotlib.pyplot as plt
from collections import defaultdict

@dataclass
class BackboneStatistics:
    """Statistics about solution space backbone"""
    backbone_size: int  # Number of frozen variables
    n_solutions: int  # Total solutions found (or sampled)
    n_vars: int  # Total variables
    satisfiable: bool
    
    @property
    def backbone_fraction(self) -> float:
        if self.n_vars == 0:
            return 0.0
        return self.backbone_size / self.n_vars

def generate_hybrid_sat(n_vars: int, n_clauses: int, k_base: int, epsilon: float, seed: int = None):
    """Generate hybrid (k+ε)-SAT instance"""
    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)
    
    n_base = int(n_clauses * (1 - epsilon))
    n_large = n_clauses - n_base
    
    clauses = []
    
    for _ in range(n_base):
        vars = random.sample(range(1, n_vars + 1), k_base)
        clause = [v if random.random() < 0.5 else -v for v in vars]
        clauses.append(clause)
    
    for _ in range(n_large):
        vars = random.sample(range(1, n_vars + 1), k_base + 1)
        clause = [v if random.random() < 0.5 else -v for v in vars]
        clauses.append(clause)
    
    random.shuffle(clauses)
    return clauses

class SolutionEnumerator:
    """Enumerate all solutions to find backbone"""
    
    def __init__(self, clauses: List[List[int]], n_vars: int):
        self.clauses = [list(c) for c in clauses]
        self.n_vars = n_vars
        self.solutions = []
        self.max_solutions = 1000  # Safety limit
    
    def find_all_solutions(self) -> List[Dict[int, bool]]:
        """Find all solutions (up to max_solutions)"""
        self.solutions = []
        assignment = {}
        self._enumerate(self.clauses, assignment)
        return self.solutions
    
    def _enumerate(self, clauses: List[List[int]], assignment: Dict[int, bool]):
        """Recursive solution enumeration"""
        
        if len(self.solutions) >= self.max_solutions:
            return
        
        # Unit propagation
        clauses, assignment = self._propagate_all(clauses, assignment)
        
        # Check state
        if [] in clauses:
            return  # Conflict
        
        if len(clauses) == 0:
            # Found solution!
            self.solutions.append(dict(assignment))
            return
        
        # Branch on unassigned variable
        unassigned = set(range(1, self.n_vars + 1)) - set(assignment.keys())
        if not unassigned:
            return
        
        var = min(unassigned)
        
        # Try both values
        for value in [True, False]:
            new_clauses = [list(c) for c in clauses]
            new_assignment = dict(assignment)
            new_assignment[var] = value
            new_clauses = self._apply_assignment(new_clauses, var, value)
            self._enumerate(new_clauses, new_assignment)
    
    def _propagate_all(self, clauses: List[List[int]], assignment: Dict[int, bool]):
        """Complete unit propagation"""
        changed = True
        while changed:
            changed = False
            
            if [] in clauses:
                return clauses, assignment
            
            for clause in clauses:
                if len(clause) == 1:
                    lit = clause[0]
                    var = abs(lit)
                    value = (lit > 0)
                    
                    if var in assignment:
                        if assignment[var] != value:
                            return [[]], assignment  # Conflict
                        continue
                    
                    assignment[var] = value
                    clauses = self._apply_assignment(clauses, var, value)
                    changed = True
                    break
        
        return clauses, assignment
    
    def _apply_assignment(self, clauses: List[List[int]], var: int, value: bool):
        """Apply assignment to clauses"""
        lit = var if value else -var
        neg_lit = -lit
        
        new_clauses = []
        for clause in clauses:
            if lit in clause:
                continue
            elif neg_lit in clause:
                new_clauses.append([l for l in clause if l != neg_lit])
            else:
                new_clauses.append(clause)
        
        return new_clauses
    
    def compute_backbone(self, solutions: List[Dict[int, bool]]) -> Set[int]:
        """
        Compute backbone from solutions
        
        Returns:
            Set of variables that are frozen (same value in all solutions)
        """
        if not solutions:
            return set()
        
        # Track which variables are always True, always False
        always_true = set()
        always_false = set()
        
        # Initialize with first solution
        first = solutions[0]
        for var in range(1, self.n_vars + 1):
            if var in first:
                if first[var]:
                    always_true.add(var)
                else:
                    always_false.add(var)
        
        # Check remaining solutions
        for sol in solutions[1:]:
            # Remove variables that don't match
            always_true = {v for v in always_true if sol.get(v, None) == True}
            always_false = {v for v in always_false if sol.get(v, None) == False}
        
        # Backbone = union of always True and always False
        backbone = always_true | always_false
        return backbone

def test_epsilon_point(n_vars: int, alpha: float, epsilon: float, n_instances: int) -> Dict:
    """Test backbone size at single epsilon value"""
    n_clauses = int(alpha * n_vars)
    
    backbone_sizes = []
    backbone_fractions = []
    n_solutions_list = []
    
    for i in range(n_instances):
        clauses = generate_hybrid_sat(n_vars, n_clauses, 2, epsilon, seed=42 + i)
        
        enumerator = SolutionEnumerator(clauses, n_vars)
        solutions = enumerator.find_all_solutions()
        
        if not solutions:
            # UNSAT - entire instance is "frozen" in contradictory way
            # Skip these for backbone analysis
            continue
        
        backbone = enumerator.compute_backbone(solutions)
        
        backbone_sizes.append(len(backbone))
        backbone_fractions.append(len(backbone) / n_vars)
        n_solutions_list.append(len(solutions))
    
    if not backbone_sizes:
        # All instances UNSAT at this ε
        return {
            'epsilon': epsilon,
            'backbone_size_mean': float('nan'),
            'backbone_size_std': float('nan'),
            'backbone_fraction_mean': float('nan'),
            'backbone_fraction_std': float('nan'),
            'n_solutions_mean': 0.0,
            'n_instances': n_instances
        }
    
    return {
        'epsilon': epsilon,
        'backbone_size_mean': float(np.mean(backbone_sizes)),
        'backbone_size_std': float(np.std(backbone_sizes)),
        'backbone_fraction_mean': float(np.mean(backbone_fractions)),
        'backbone_fraction_std': float(np.std(backbone_fractions)),
        'n_solutions_mean': float(np.mean(n_solutions_list)),
        'n_instances_sat': len(backbone_sizes),
        'n_instances': n_instances
    }

def run_full_test(n_vars: int = 50, alpha: float = 4.26, n_instances: int = 50) -> Dict:
    """
    Run full backbone test
    
    Note: Uses smaller n (50) due to exponential solution enumeration cost
    """
    epsilon_values = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.65, 0.67, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 1.0]
    
    results = []
    
    print(f"Testing backbone size: n={n_vars}, α={alpha}, {n_instances} instances/point")
    print(f"WARNING: Using small n={n_vars} due to exponential solution enumeration")
    print()
    
    for eps in tqdm(epsilon_values, desc="Backbone size"):
        result = test_epsilon_point(n_vars, alpha, eps, n_instances)
        results.append(result)
    
    return {
        'n_vars': n_vars,
        'alpha': alpha,
        'n_instances': n_instances,
        'note': 'Small n due to solution enumeration cost. May not reflect large-n behavior.',
        'data': results
    }

def plot_results(results: Dict, output_file: str = 'backbone_size_test.pdf'):
    """Plot backbone size vs epsilon"""
    plt.rcParams.update({
        'font.size': 11,
        'axes.labelsize': 12,
        'axes.titlesize': 13,
        'figure.dpi': 300
    })
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    
    data = results['data']
    
    # Filter out NaN values
    valid_data = [d for d in data if not np.isnan(d['backbone_fraction_mean'])]
    
    if not valid_data:
        print("WARNING: No valid data points (all UNSAT)")
        return
    
    eps = [d['epsilon'] for d in valid_data]
    backbone_frac = [d['backbone_fraction_mean'] for d in valid_data]
    backbone_std = [d['backbone_fraction_std'] for d in valid_data]
    n_solutions = [d['n_solutions_mean'] for d in valid_data]
    
    # Panel A: Backbone fraction
    ax1.errorbar(eps, backbone_frac, yerr=backbone_std, fmt='o-', capsize=4, linewidth=2, markersize=8, color='purple')
    ax1.axvline(0.67, color='red', linestyle='--', linewidth=2, alpha=0.7, label='εc = 0.67')
    ax1.set_xlabel('ε (mixing parameter)')
    ax1.set_ylabel('Backbone fraction (frozen variables)')
    ax1.set_title('A. Backbone Size', fontweight='bold')
    ax1.set_ylim(0, 1)
    ax1.legend()
    ax1.grid(alpha=0.3)
    
    # Panel B: Solution count (log scale)
    ax2.semilogy(eps, n_solutions, 'o-', linewidth=2, markersize=8, color='orange')
    ax2.axvline(0.67, color='red', linestyle='--', linewidth=2, alpha=0.7, label='εc = 0.67')
    ax2.set_xlabel('ε (mixing parameter)')
    ax2.set_ylabel('Number of solutions (log scale)')
    ax2.set_title('B. Solution Space Size', fontweight='bold')
    ax2.legend()
    ax2.grid(alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(output_file, bbox_inches='tight')
    print(f"\nPlot saved: {output_file}")

def main():
    parser = argparse.ArgumentParser(description='Backbone size test')
    parser.add_argument('--instances', type=int, default=50, help='Instances per epsilon (default: 50)')
    parser.add_argument('--variables', type=int, default=50, help='Number of variables (default: 50, small due to enumeration cost)')
    parser.add_argument('--alpha', type=float, default=4.26, help='Clause density (default: 4.26)')
    parser.add_argument('--output', type=str, default='backbone_size_results.json', help='Output file')
    
    args = parser.parse_args()
    
    if args.variables > 60:
        print(f"WARNING: n={args.variables} is large. Solution enumeration may be very slow.")
        print("Recommended: n ≤ 60 for reasonable runtime")
        response = input("Continue? (y/n): ")
        if response.lower() != 'y':
            return
    
    print("="*70)
    print("MECHANISM TEST #12: BACKBONE SIZE ANALYSIS")
    print("="*70)
    print(f"Hypothesis: Frozen variable backbone emerges sharply at εc,")
    print(f"            creating global rigidity that forces search explosion")
    print()
    
    results = run_full_test(args.variables, args.alpha, args.instances)
    
    # Save data
    with open(args.output, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nData saved: {args.output}")
    
    # Plot
    plot_results(results, args.output.replace('.json', '.pdf'))
    
    # Analysis
    print("\n" + "="*70)
    print("ANALYSIS")
    print("="*70)
    
    data = results['data']
    valid_data = [d for d in data if not np.isnan(d['backbone_fraction_mean'])]
    
    if not valid_data:
        print("ERROR: No valid data (all instances UNSAT)")
        return
    
    # Find maximum slope
    max_slope = 0
    max_slope_idx = 0
    for i in range(len(valid_data) - 1):
        d_backbone = valid_data[i+1]['backbone_fraction_mean'] - valid_data[i]['backbone_fraction_mean']
        d_epsilon = valid_data[i+1]['epsilon'] - valid_data[i]['epsilon']
        slope = abs(d_backbone / d_epsilon)
        if slope > max_slope:
            max_slope = slope
            max_slope_idx = i
    
    eps_transition = (valid_data[max_slope_idx]['epsilon'] + valid_data[max_slope_idx + 1]['epsilon']) / 2
    
    if len(valid_data) > 0:
        baseline = valid_data[0]['backbone_fraction_mean']
        # Find closest to 0.67
        closest_to_ec = min(valid_data, key=lambda d: abs(d['epsilon'] - 0.67))
        at_ec = closest_to_ec['backbone_fraction_mean']
        
        print(f"Backbone fraction at ε=0:    {baseline:.3f} ± {valid_data[0]['backbone_fraction_std']:.3f}")
        print(f"Backbone fraction at ε≈0.67: {at_ec:.3f} ± {closest_to_ec['backbone_fraction_std']:.3f}")
        print()
        print(f"Maximum backbone growth rate at ε ≈ {eps_transition:.2f}")
        print(f"Slope: {max_slope:.3f} (Δbackbone / Δε)")
        print()
        
        if abs(eps_transition - 0.67) < 0.05:
            print("✓ POSITIVE RESULT: Maximum backbone emergence coincides with εc ≈ 0.67")
            print("  → Backbone formation is a strong candidate mechanism")
        else:
            print(f"✗ NEGATIVE RESULT: Maximum growth at ε ≈ {eps_transition:.2f}, not εc ≈ 0.67")
            print("  → Backbone not the primary mechanism")
    
    print()
    print(f"NOTE: Results based on n={results['n_vars']} variables due to enumeration limits.")
    print(f"      Large-n behavior may differ. Consider WalkSAT sampling for n=100+.")

if __name__ == '__main__':
    main()
