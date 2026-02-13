"""
Mechanism Test #11: Unit Propagation Chain Length Analysis
============================================================

Tests hypothesis: The 135× decision cliff at εc ≈ 0.67 is caused by degradation 
of unit propagation chain length. 2-clauses enable long deterministic chains;
3-clauses fragment propagation, forcing exponential search.

Measurement:
- Track length of unit propagation cascades after each decision
- Measure average chain length vs ε
- Expected: Sharp drop in chain length at εc

This is the #1 most likely mechanism based on 10-test negative results.

Usage:
    python unit_propagation_test.py --instances 100 --variables 100
"""

import argparse
import json
import numpy as np
from typing import List, Dict, Tuple
import random
from dataclasses import dataclass
from tqdm import tqdm
import matplotlib.pyplot as plt

@dataclass
class PropagationStatistics:
    """Statistics from unit propagation tracking"""
    chain_lengths: List[int]  # Length of each propagation cascade
    decisions: int  # Total decisions made
    total_propagations: int  # Total literals propagated
    
    @property
    def mean_chain_length(self) -> float:
        if not self.chain_lengths or self.decisions == 0:
            return 0.0
        return np.mean(self.chain_lengths)
    
    @property
    def propagations_per_decision(self) -> float:
        if self.decisions == 0:
            return 0.0
        return self.total_propagations / self.decisions

def generate_hybrid_sat(n_vars: int, n_clauses: int, k_base: int, epsilon: float, seed: int = None):
    """Generate hybrid (k+ε)-SAT instance"""
    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)
    
    n_base = int(n_clauses * (1 - epsilon))
    n_large = n_clauses - n_base
    
    clauses = []
    
    # k_base-clauses
    for _ in range(n_base):
        vars = random.sample(range(1, n_vars + 1), k_base)
        clause = [v if random.random() < 0.5 else -v for v in vars]
        clauses.append(clause)
    
    # (k_base+1)-clauses
    for _ in range(n_large):
        vars = random.sample(range(1, n_vars + 1), k_base + 1)
        clause = [v if random.random() < 0.5 else -v for v in vars]
        clauses.append(clause)
    
    random.shuffle(clauses)
    return clauses

class PropagationTracker:
    """DPLL solver with unit propagation chain tracking"""
    
    def __init__(self, clauses: List[List[int]], n_vars: int):
        self.clauses = [list(c) for c in clauses]
        self.n_vars = n_vars
        self.chain_lengths = []
        self.decisions = 0
        self.total_propagations = 0
    
    def solve(self, max_decisions: int = 10000) -> PropagationStatistics:
        """Solve and track propagation chains"""
        clauses = [list(c) for c in self.clauses]
        assignment = {}
        
        self._dpll(clauses, assignment, max_decisions)
        
        return PropagationStatistics(
            chain_lengths=self.chain_lengths,
            decisions=self.decisions,
            total_propagations=self.total_propagations
        )
    
    def _track_propagation(self, clauses: List[List[int]], initial_assignment: Dict[int, bool]) -> Tuple[List[List[int]], Dict[int, bool], int]:
        """
        Perform unit propagation and track chain length
        
        Returns:
            (new_clauses, new_assignment, chain_length)
        """
        chain_length = 0
        assignment = dict(initial_assignment)
        
        changed = True
        while changed:
            changed = False
            
            # Check for conflicts
            if [] in clauses:
                return clauses, assignment, chain_length
            
            # Find unit clause
            for clause in clauses:
                if len(clause) == 1:
                    lit = clause[0]
                    var = abs(lit)
                    value = (lit > 0)
                    
                    if var in assignment:
                        if assignment[var] != value:
                            # Conflict
                            return clauses, assignment, chain_length
                        continue
                    
                    # Unit propagation!
                    chain_length += 1
                    self.total_propagations += 1
                    assignment[var] = value
                    clauses = self._propagate(clauses, var, value)
                    changed = True
                    break
        
        return clauses, assignment, chain_length
    
    def _dpll(self, clauses: List[List[int]], assignment: Dict[int, bool], max_decisions: int):
        """DPLL with propagation tracking"""
        
        if self.decisions >= max_decisions:
            return None
        
        # Unit propagation with tracking
        clauses, assignment, chain_length = self._track_propagation(clauses, assignment)
        
        if chain_length > 0:
            self.chain_lengths.append(chain_length)
        
        # Check satisfaction/conflict
        if [] in clauses:
            return None
        if len(clauses) == 0:
            return assignment
        
        # Decision
        self.decisions += 1
        
        unassigned = set(range(1, self.n_vars + 1)) - set(assignment.keys())
        if not unassigned:
            return None
        
        var = min(unassigned)
        
        # Try positive
        new_clauses = self._propagate([list(c) for c in clauses], var, True)
        new_assignment = dict(assignment)
        new_assignment[var] = True
        
        result = self._dpll(new_clauses, new_assignment, max_decisions)
        if result is not None:
            return result
        
        # Try negative
        new_clauses = self._propagate([list(c) for c in clauses], var, False)
        new_assignment = dict(assignment)
        new_assignment[var] = False
        
        result = self._dpll(new_clauses, new_assignment, max_decisions)
        return result
    
    def _propagate(self, clauses: List[List[int]], var: int, value: bool):
        """Apply assignment and simplify"""
        lit = var if value else -var
        neg_lit = -lit
        
        new_clauses = []
        for clause in clauses:
            if lit in clause:
                continue  # Satisfied
            elif neg_lit in clause:
                new_clauses.append([l for l in clause if l != neg_lit])
            else:
                new_clauses.append(clause)
        
        return new_clauses

def test_epsilon_point(n_vars: int, alpha: float, epsilon: float, n_instances: int) -> Dict:
    """Test unit propagation at single epsilon value"""
    n_clauses = int(alpha * n_vars)
    
    mean_chain_lengths = []
    propagations_per_decision_list = []
    
    for i in range(n_instances):
        clauses = generate_hybrid_sat(n_vars, n_clauses, 2, epsilon, seed=42 + i)
        
        tracker = PropagationTracker(clauses, n_vars)
        stats = tracker.solve(max_decisions=50000)
        
        mean_chain_lengths.append(stats.mean_chain_length)
        propagations_per_decision_list.append(stats.propagations_per_decision)
    
    return {
        'epsilon': epsilon,
        'mean_chain_length': float(np.mean(mean_chain_lengths)),
        'mean_chain_length_std': float(np.std(mean_chain_lengths)),
        'propagations_per_decision': float(np.mean(propagations_per_decision_list)),
        'propagations_per_decision_std': float(np.std(propagations_per_decision_list)),
        'n_instances': n_instances
    }

def run_full_test(n_vars: int = 100, alpha: float = 4.26, n_instances: int = 100) -> Dict:
    """Run full unit propagation test"""
    epsilon_values = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.65, 0.67, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 1.0]
    
    results = []
    
    print(f"Testing unit propagation chain length: n={n_vars}, α={alpha}, {n_instances} instances/point")
    
    for eps in tqdm(epsilon_values, desc="Unit propagation"):
        result = test_epsilon_point(n_vars, alpha, eps, n_instances)
        results.append(result)
    
    return {
        'n_vars': n_vars,
        'alpha': alpha,
        'n_instances': n_instances,
        'data': results
    }

def plot_results(results: Dict, output_file: str = 'unit_propagation_test.pdf'):
    """Plot unit propagation chain length vs epsilon"""
    plt.rcParams.update({
        'font.size': 11,
        'axes.labelsize': 12,
        'axes.titlesize': 13,
        'figure.dpi': 300
    })
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    
    data = results['data']
    eps = [d['epsilon'] for d in data]
    chain_length = [d['mean_chain_length'] for d in data]
    chain_std = [d['mean_chain_length_std'] for d in data]
    prop_per_dec = [d['propagations_per_decision'] for d in data]
    prop_std = [d['propagations_per_decision_std'] for d in data]
    
    # Panel A: Chain length
    ax1.errorbar(eps, chain_length, yerr=chain_std, fmt='o-', capsize=4, linewidth=2, markersize=8)
    ax1.axvline(0.67, color='red', linestyle='--', linewidth=2, alpha=0.7, label='εc = 0.67')
    ax1.set_xlabel('ε (mixing parameter)')
    ax1.set_ylabel('Mean propagation chain length')
    ax1.set_title('A. Unit Propagation Chain Length', fontweight='bold')
    ax1.legend()
    ax1.grid(alpha=0.3)
    
    # Panel B: Propagations per decision
    ax2.errorbar(eps, prop_per_dec, yerr=prop_std, fmt='s-', capsize=4, linewidth=2, markersize=8, color='green')
    ax2.axvline(0.67, color='red', linestyle='--', linewidth=2, alpha=0.7, label='εc = 0.67')
    ax2.set_xlabel('ε (mixing parameter)')
    ax2.set_ylabel('Propagations per decision')
    ax2.set_title('B. Propagation Efficiency', fontweight='bold')
    ax2.legend()
    ax2.grid(alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(output_file, bbox_inches='tight')
    print(f"\nPlot saved: {output_file}")

def main():
    parser = argparse.ArgumentParser(description='Unit propagation chain length test')
    parser.add_argument('--instances', type=int, default=100, help='Instances per epsilon (default: 100)')
    parser.add_argument('--variables', type=int, default=100, help='Number of variables (default: 100)')
    parser.add_argument('--alpha', type=float, default=4.26, help='Clause density (default: 4.26)')
    parser.add_argument('--output', type=str, default='unit_propagation_results.json', help='Output file')
    
    args = parser.parse_args()
    
    print("="*70)
    print("MECHANISM TEST #11: UNIT PROPAGATION CHAIN LENGTH")
    print("="*70)
    print(f"Hypothesis: 2-clauses enable long propagation chains;")
    print(f"            3-clauses fragment chains, forcing search explosion")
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
    
    # Find maximum drop
    max_drop_idx = 0
    max_drop = 0
    for i in range(len(data) - 1):
        drop = data[i]['mean_chain_length'] - data[i+1]['mean_chain_length']
        if drop > max_drop:
            max_drop = drop
            max_drop_idx = i
    
    eps_drop = (data[max_drop_idx]['epsilon'] + data[max_drop_idx + 1]['epsilon']) / 2
    
    baseline = data[0]['mean_chain_length']
    at_ec = data[8]['mean_chain_length']  # ε ≈ 0.67
    final = data[-1]['mean_chain_length']
    
    print(f"Chain length at ε=0:    {baseline:.2f} ± {data[0]['mean_chain_length_std']:.2f}")
    print(f"Chain length at ε=0.67: {at_ec:.2f} ± {data[8]['mean_chain_length_std']:.2f}")
    print(f"Chain length at ε=1:    {final:.2f} ± {data[-1]['mean_chain_length_std']:.2f}")
    print()
    print(f"Maximum drop: {max_drop:.2f} at ε ≈ {eps_drop:.2f}")
    print(f"Reduction ratio: {baseline/at_ec:.2f}× (ε=0 → ε=0.67)")
    print()
    
    if abs(eps_drop - 0.67) < 0.05:
        print("✓ POSITIVE RESULT: Maximum chain length drop coincides with εc ≈ 0.67")
        print("  → Unit propagation degradation is a strong candidate mechanism")
    else:
        print("✗ NEGATIVE RESULT: Maximum drop at ε ≈ {:.2f}, not εc ≈ 0.67".format(eps_drop))
        print("  → Unit propagation not the primary mechanism")

if __name__ == '__main__':
    main()
