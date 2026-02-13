"""
Mechanism Test #13: Search Tree Depth Distribution
===================================================

Tests hypothesis: The 135× decision cliff at εc ≈ 0.67 is caused by explosive
growth in search tree depth. Paper mentions "preliminary data shows depth grows
~10× from ε=0.5 to ε=0.9" but data was never shown.

This test measures:
- Maximum search depth reached
- Distribution of depths
- Depth vs decision count correlation

Expected: Exponential depth growth at εc explains decision explosion.

This is the #3/#4 most likely mechanism (tied with backbone).

Usage:
    python search_tree_depth_test.py --instances 100 --variables 100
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
class DepthStatistics:
    """Statistics from search tree depth tracking"""
    max_depth: int  # Maximum depth reached
    depth_at_solution: int  # Depth where solution found (or max if UNSAT)
    avg_depth_at_backtrack: float  # Average depth when backtracking occurs
    depth_distribution: List[int]  # How many decisions at each depth level
    decisions: int  # Total decisions
    backtracks: int  # Total backtracks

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

class DepthTracker:
    """DPLL solver with depth tracking"""
    
    def __init__(self, clauses: List[List[int]], n_vars: int):
        self.clauses = [list(c) for c in clauses]
        self.n_vars = n_vars
        
        # Tracking
        self.max_depth = 0
        self.solution_depth = None
        self.backtrack_depths = []
        self.depth_histogram = {}
        self.decisions = 0
        self.backtracks = 0
    
    def solve(self, max_decisions: int = 50000) -> DepthStatistics:
        """Solve and track depth"""
        clauses = [list(c) for c in self.clauses]
        assignment = {}
        
        solution = self._dpll(clauses, assignment, depth=0, max_decisions=max_decisions)
        
        # Convert histogram to distribution list
        if self.depth_histogram:
            max_d = max(self.depth_histogram.keys())
            distribution = [self.depth_histogram.get(d, 0) for d in range(max_d + 1)]
        else:
            distribution = []
        
        return DepthStatistics(
            max_depth=self.max_depth,
            depth_at_solution=self.solution_depth if self.solution_depth is not None else self.max_depth,
            avg_depth_at_backtrack=float(np.mean(self.backtrack_depths)) if self.backtrack_depths else 0.0,
            depth_distribution=distribution,
            decisions=self.decisions,
            backtracks=self.backtracks
        )
    
    def _dpll(self, clauses: List[List[int]], assignment: Dict[int, bool], depth: int, max_decisions: int):
        """Recursive DPLL with depth tracking"""
        
        # Update depth tracking
        self.max_depth = max(self.max_depth, depth)
        self.depth_histogram[depth] = self.depth_histogram.get(depth, 0) + 1
        
        if self.decisions >= max_decisions:
            return None
        
        # Unit propagation
        changed = True
        while changed:
            changed = False
            
            if [] in clauses:
                return None
            
            if len(clauses) == 0:
                # Found solution!
                if self.solution_depth is None:
                    self.solution_depth = depth
                return assignment
            
            for clause in clauses:
                if len(clause) == 1:
                    lit = clause[0]
                    var = abs(lit)
                    value = (lit > 0)
                    
                    if var in assignment:
                        if assignment[var] != value:
                            return None
                        continue
                    
                    assignment[var] = value
                    clauses = self._propagate(clauses, var, value)
                    changed = True
                    break
        
        # Check after propagation
        if [] in clauses:
            return None
        if len(clauses) == 0:
            if self.solution_depth is None:
                self.solution_depth = depth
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
        
        result = self._dpll(new_clauses, new_assignment, depth + 1, max_decisions)
        if result is not None:
            return result
        
        # Backtrack
        self.backtracks += 1
        self.backtrack_depths.append(depth + 1)
        
        # Try negative
        new_clauses = self._propagate([list(c) for c in clauses], var, False)
        new_assignment = dict(assignment)
        new_assignment[var] = False
        
        result = self._dpll(new_clauses, new_assignment, depth + 1, max_decisions)
        if result is not None:
            return result
        
        # Both failed
        self.backtracks += 1
        self.backtrack_depths.append(depth + 1)
        return None
    
    def _propagate(self, clauses: List[List[int]], var: int, value: bool):
        """Apply assignment"""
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

def test_epsilon_point(n_vars: int, alpha: float, epsilon: float, n_instances: int) -> Dict:
    """Test search depth at single epsilon value"""
    n_clauses = int(alpha * n_vars)
    
    max_depths = []
    avg_backtrack_depths = []
    decisions_list = []
    
    for i in range(n_instances):
        clauses = generate_hybrid_sat(n_vars, n_clauses, 2, epsilon, seed=42 + i)
        
        tracker = DepthTracker(clauses, n_vars)
        stats = tracker.solve(max_decisions=50000)
        
        max_depths.append(stats.max_depth)
        avg_backtrack_depths.append(stats.avg_depth_at_backtrack)
        decisions_list.append(stats.decisions)
    
    return {
        'epsilon': epsilon,
        'max_depth_mean': float(np.mean(max_depths)),
        'max_depth_std': float(np.std(max_depths)),
        'max_depth_median': float(np.median(max_depths)),
        'avg_backtrack_depth_mean': float(np.mean(avg_backtrack_depths)),
        'avg_backtrack_depth_std': float(np.std(avg_backtrack_depths)),
        'decisions_mean': float(np.mean(decisions_list)),
        'decisions_std': float(np.std(decisions_list)),
        'n_instances': n_instances
    }

def run_full_test(n_vars: int = 100, alpha: float = 4.26, n_instances: int = 100) -> Dict:
    """Run full search tree depth test"""
    epsilon_values = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.65, 0.67, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 1.0]
    
    results = []
    
    print(f"Testing search tree depth: n={n_vars}, α={alpha}, {n_instances} instances/point")
    
    for eps in tqdm(epsilon_values, desc="Search depth"):
        result = test_epsilon_point(n_vars, alpha, eps, n_instances)
        results.append(result)
    
    return {
        'n_vars': n_vars,
        'alpha': alpha,
        'n_instances': n_instances,
        'data': results
    }

def plot_results(results: Dict, output_file: str = 'search_depth_test.pdf'):
    """Plot search tree depth vs epsilon"""
    plt.rcParams.update({
        'font.size': 11,
        'axes.labelsize': 12,
        'axes.titlesize': 13,
        'figure.dpi': 300
    })
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    
    data = results['data']
    eps = [d['epsilon'] for d in data]
    max_depth = [d['max_depth_mean'] for d in data]
    max_depth_std = [d['max_depth_std'] for d in data]
    decisions = [d['decisions_mean'] for d in data]
    decisions_std = [d['decisions_std'] for d in data]
    
    # Normalize to show relative growth
    max_depth_norm = np.array(max_depth) / max_depth[0]
    decisions_norm = np.array(decisions) / decisions[0]
    
    # Panel A: Depth growth
    ax1.errorbar(eps, max_depth_norm, yerr=np.array(max_depth_std)/max_depth[0], 
                 fmt='o-', capsize=4, linewidth=2, markersize=8, color='darkblue', label='Max depth')
    ax1.axvline(0.67, color='red', linestyle='--', linewidth=2, alpha=0.7, label='εc = 0.67')
    ax1.set_xlabel('ε (mixing parameter)')
    ax1.set_ylabel('Normalized max depth')
    ax1.set_title('A. Search Tree Depth Growth', fontweight='bold')
    ax1.legend()
    ax1.grid(alpha=0.3)
    
    # Panel B: Depth vs decisions correlation
    ax2.errorbar(eps, max_depth_norm, yerr=np.array(max_depth_std)/max_depth[0],
                 fmt='o-', capsize=4, linewidth=2, markersize=8, color='darkblue', label='Depth', alpha=0.7)
    ax2.errorbar(eps, decisions_norm, yerr=np.array(decisions_std)/decisions[0],
                 fmt='s-', capsize=4, linewidth=2, markersize=8, color='green', label='Decisions', alpha=0.7)
    ax2.axvline(0.67, color='red', linestyle='--', linewidth=2, alpha=0.7, label='εc = 0.67')
    ax2.set_xlabel('ε (mixing parameter)')
    ax2.set_ylabel('Normalized value')
    ax2.set_title('B. Depth vs Decision Complexity', fontweight='bold')
    ax2.legend()
    ax2.grid(alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(output_file, bbox_inches='tight')
    print(f"\nPlot saved: {output_file}")

def main():
    parser = argparse.ArgumentParser(description='Search tree depth test')
    parser.add_argument('--instances', type=int, default=100, help='Instances per epsilon (default: 100)')
    parser.add_argument('--variables', type=int, default=100, help='Number of variables (default: 100)')
    parser.add_argument('--alpha', type=float, default=4.26, help='Clause density (default: 4.26)')
    parser.add_argument('--output', type=str, default='search_depth_results.json', help='Output file')
    
    args = parser.parse_args()
    
    print("="*70)
    print("MECHANISM TEST #13: SEARCH TREE DEPTH DISTRIBUTION")
    print("="*70)
    print(f"Hypothesis: Depth grows exponentially at εc, directly causing")
    print(f"            the 135× decision explosion")
    print(f"Paper claim: 'depth grows ~10× from ε=0.5 to ε=0.9' (never shown)")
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
    
    # Find maximum slope in depth growth
    max_slope = 0
    max_slope_idx = 0
    for i in range(len(data) - 1):
        d_depth = data[i+1]['max_depth_mean'] - data[i]['max_depth_mean']
        d_epsilon = data[i+1]['epsilon'] - data[i]['epsilon']
        slope = abs(d_depth / d_epsilon)
        if slope > max_slope:
            max_slope = slope
            max_slope_idx = i
    
    eps_transition = (data[max_slope_idx]['epsilon'] + data[max_slope_idx + 1]['epsilon']) / 2
    
    baseline = data[0]['max_depth_mean']
    at_05 = data[5]['max_depth_mean']  # ε = 0.5
    at_ec = data[8]['max_depth_mean']  # ε ≈ 0.67
    at_09 = data[13]['max_depth_mean']  # ε = 0.9
    final = data[-1]['max_depth_mean']
    
    print(f"Max depth at ε=0.0:  {baseline:.1f} ± {data[0]['max_depth_std']:.1f}")
    print(f"Max depth at ε=0.5:  {at_05:.1f} ± {data[5]['max_depth_std']:.1f}")
    print(f"Max depth at ε=0.67: {at_ec:.1f} ± {data[8]['max_depth_std']:.1f}")
    print(f"Max depth at ε=0.9:  {at_09:.1f} ± {data[13]['max_depth_std']:.1f}")
    print(f"Max depth at ε=1.0:  {final:.1f} ± {data[-1]['max_depth_std']:.1f}")
    print()
    print(f"Growth ε=0.5 → ε=0.9: {at_09/at_05:.1f}× (paper claimed ~10×)")
    print(f"Growth ε=0 → ε=0.67:  {at_ec/baseline:.1f}×")
    print(f"Growth ε=0 → ε=1:    {final/baseline:.1f}×")
    print()
    print(f"Maximum depth growth rate at ε ≈ {eps_transition:.2f}")
    print(f"Slope: {max_slope:.1f} (Δdepth / Δε)")
    print()
    
    # Compare to decision growth
    baseline_dec = data[0]['decisions_mean']
    final_dec = data[-1]['decisions_mean']
    decision_growth = final_dec / baseline_dec
    depth_growth = final / baseline
    
    print(f"Decision growth (ε=0 → ε=1): {decision_growth:.1f}×")
    print(f"Depth growth (ε=0 → ε=1):    {depth_growth:.1f}×")
    print()
    
    if abs(depth_growth - decision_growth) < decision_growth * 0.3:
        print("✓ STRONG CORRELATION: Depth and decision growth are comparable")
        print("  → Depth explosion likely explains decision explosion")
    else:
        print("⚠ WEAK CORRELATION: Depth grows slower than decisions")
        print("  → Depth may contribute but is not the sole mechanism")
    
    if abs(eps_transition - 0.67) < 0.05:
        print(f"\n✓ POSITIVE RESULT: Maximum depth growth coincides with εc ≈ 0.67")
        print("  → Search tree depth is a strong candidate mechanism")
    else:
        print(f"\n✗ NEGATIVE RESULT: Maximum growth at ε ≈ {eps_transition:.2f}, not εc ≈ 0.67")
        print("  → Depth not the primary mechanism")

if __name__ == '__main__':
    main()
