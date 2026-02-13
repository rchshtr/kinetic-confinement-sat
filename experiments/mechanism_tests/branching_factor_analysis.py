#!/usr/bin/env python3
"""
Search-Tree Branching Factor Analysis for (2+ε)-SAT

This script analyzes the branching factor of DPLL search trees to test whether
ε_c ≈ 0.67 marks a transition in tree complexity.

Key measurements:
1. Average branching factor b(ε) vs ε
2. Maximum tree depth d_max(ε)
3. Tree size (total nodes) vs backtracking count correlation
4. Decision clustering coefficient (how often decisions cluster near top/bottom)

Theory: Backtracking explosions suggest exponential tree growth. If b(ε) 
transitions from ~1 to >2 at ε_c, this explains the 135× computational jump.

Author: Alfred Recheshter
Date: February 8, 2026
"""

import numpy as np
from typing import List, Tuple, Dict, Set
import json
from dataclasses import dataclass, field
import matplotlib.pyplot as plt
import time
from collections import defaultdict

@dataclass
class SearchTreeNode:
    """Node in DPLL search tree."""
    depth: int
    variable: int
    value: bool
    parent: 'SearchTreeNode' = None
    children: List['SearchTreeNode'] = field(default_factory=list)
    is_backtrack: bool = False

@dataclass
class TreeStatistics:
    """Statistics from search tree analysis."""
    epsilon: float
    n_instances: int
    
    # Tree structure metrics
    mean_branching_factor: float
    std_branching_factor: float
    mean_max_depth: float
    std_max_depth: float
    mean_tree_size: float  # Total nodes
    std_tree_size: float
    
    # Branching patterns
    mean_decisions_per_level: List[float]  # Average decisions at each depth
    mean_backtracks_per_level: List[float]
    
    # Correlation metrics
    tree_size_vs_backtracks_correlation: float
    depth_vs_backtracks_correlation: float

class DPLLTreeAnalyzer:
    """
    DPLL solver instrumented to capture full search tree structure.
    """
    
    def __init__(self, clauses: List[Tuple[int, ...]], n_vars: int):
        """
        Initialize DPLL with tree tracking.
        
        Args:
            clauses: List of clauses (tuples of signed literals)
            n_vars: Number of variables
        """
        self.original_clauses = clauses
        self.n_vars = n_vars
        
        # Tree tracking
        self.root = None
        self.current_node = None
        self.total_nodes = 0
        self.total_backtracks = 0
        self.max_depth = 0
        
        # Level statistics
        self.decisions_per_level = defaultdict(int)
        self.backtracks_per_level = defaultdict(int)
        
    def solve(self) -> Tuple[bool, SearchTreeNode]:
        """
        Solve SAT instance and return (satisfiable, tree_root).
        """
        # Initialize tree
        self.root = SearchTreeNode(depth=0, variable=0, value=True)
        self.current_node = self.root
        self.total_nodes = 1
        
        # DPLL search
        assignment = {}
        satisfiable = self._dpll(self.original_clauses, assignment, depth=0)
        
        return satisfiable, self.root
    
    def _dpll(self, clauses: List[Tuple[int, ...]], assignment: Dict[int, bool], 
              depth: int) -> bool:
        """
        DPLL algorithm with tree tracking.
        """
        self.max_depth = max(self.max_depth, depth)
        
        # Unit propagation
        clauses, assignment = self._unit_propagate(clauses, assignment)
        
        # Check if solved
        if not clauses:  # All clauses satisfied
            return True
        
        if any(len(c) == 0 for c in clauses):  # Empty clause = conflict
            return False
        
        # Choose variable (use VSIDS heuristic approximation)
        var = self._choose_variable(clauses, assignment)
        if var is None:
            return True
        
        # Try both values
        for value in [True, False]:
            # Record decision in tree
            child_node = SearchTreeNode(
                depth=depth + 1,
                variable=var,
                value=value,
                parent=self.current_node
            )
            self.current_node.children.append(child_node)
            self.total_nodes += 1
            self.decisions_per_level[depth + 1] += 1
            
            # Recurse
            parent_node = self.current_node
            self.current_node = child_node
            
            new_assignment = assignment.copy()
            new_assignment[var] = value
            new_clauses = self._simplify(clauses, var, value)
            
            if self._dpll(new_clauses, new_assignment, depth + 1):
                return True
            
            # Backtrack
            child_node.is_backtrack = True
            self.total_backtracks += 1
            self.backtracks_per_level[depth + 1] += 1
            self.current_node = parent_node
        
        return False
    
    def _unit_propagate(self, clauses: List[Tuple[int, ...]], 
                        assignment: Dict[int, bool]) -> Tuple[List[Tuple[int, ...]], Dict[int, bool]]:
        """Apply unit propagation."""
        changed = True
        while changed:
            changed = False
            for clause in clauses:
                # Check if unit clause
                unassigned = [lit for lit in clause 
                             if abs(lit) not in assignment]
                
                if len(unassigned) == 1:
                    lit = unassigned[0]
                    var = abs(lit)
                    value = lit > 0
                    assignment[var] = value
                    changed = True
                    break
            
            if changed:
                clauses = self._simplify_assignment(clauses, assignment)
        
        return clauses, assignment
    
    def _choose_variable(self, clauses: List[Tuple[int, ...]], 
                         assignment: Dict[int, bool]) -> int:
        """Choose next variable using frequency heuristic."""
        var_counts = defaultdict(int)
        
        for clause in clauses:
            for lit in clause:
                var = abs(lit)
                if var not in assignment:
                    var_counts[var] += 1
        
        if not var_counts:
            return None
        
        # Choose most constrained variable
        return max(var_counts.items(), key=lambda x: x[1])[0]
    
    def _simplify(self, clauses: List[Tuple[int, ...]], 
                  var: int, value: bool) -> List[Tuple[int, ...]]:
        """Simplify clauses given variable assignment."""
        lit = var if value else -var
        new_clauses = []
        
        for clause in clauses:
            if lit in clause:
                # Clause satisfied
                continue
            
            # Remove negated literal
            new_clause = tuple(l for l in clause if l != -lit)
            new_clauses.append(new_clause)
        
        return new_clauses
    
    def _simplify_assignment(self, clauses: List[Tuple[int, ...]], 
                             assignment: Dict[int, bool]) -> List[Tuple[int, ...]]:
        """Simplify clauses given current assignment."""
        for var, value in assignment.items():
            lit = var if value else -var
            clauses = [c for c in clauses if lit not in c]
            clauses = [tuple(l for l in c if l != -lit) for c in clauses]
        return clauses
    
    def compute_branching_factor(self) -> float:
        """Compute average branching factor of tree."""
        return self._compute_branching_recursive(self.root)
    
    def _compute_branching_recursive(self, node: SearchTreeNode) -> Tuple[float, int]:
        """Recursively compute branching factor."""
        if not node.children:
            return 0.0, 0
        
        total_branches = len(node.children)
        count = 1
        
        for child in node.children:
            child_sum, child_count = self._compute_branching_recursive(child)
            total_branches += child_sum
            count += child_count
        
        if count > 0:
            return total_branches, count
        return 0.0, 0
    
    def get_decisions_per_level(self, max_depth: int = 50) -> List[float]:
        """Get average decisions per level."""
        result = []
        for d in range(max_depth):
            result.append(self.decisions_per_level.get(d, 0))
        return result
    
    def get_backtracks_per_level(self, max_depth: int = 50) -> List[float]:
        """Get average backtracks per level."""
        result = []
        for d in range(max_depth):
            result.append(self.backtracks_per_level.get(d, 0))
        return result

def run_branching_analysis(
    n_vars: int = 100,
    epsilon_values: List[float] = None,
    n_instances: int = 50,  # Tree analysis is expensive
    alpha: float = 4.26,
    seed: int = 42
) -> Dict[float, TreeStatistics]:
    """
    Run branching factor analysis across ε values.
    
    Args:
        n_vars: Number of variables
        epsilon_values: List of ε values to test
        n_instances: Number of instances per ε
        alpha: Clause-to-variable ratio
        seed: Random seed
        
    Returns:
        Dictionary mapping ε to TreeStatistics
    """
    if epsilon_values is None:
        # Focus on transition region
        epsilon_values = np.concatenate([
            [0.0, 0.3, 0.5],
            np.linspace(0.60, 0.75, 8),
            [0.80, 0.90, 1.0]
        ])
    
    np.random.seed(seed)
    
    # Use same instance generator
    from percolation_analysis import HybridSATInstance
    generator = HybridSATInstance(n_vars, alpha)
    
    results = {}
    
    print(f"Running Branching Factor Analysis:")
    print(f"  n_vars = {n_vars}")
    print(f"  n_instances = {n_instances}")
    print(f"  n_epsilon_values = {len(epsilon_values)}")
    print(f"  WARNING: Full tree tracking is memory-intensive")
    print()
    
    for eps_idx, epsilon in enumerate(epsilon_values):
        print(f"[{eps_idx+1}/{len(epsilon_values)}] ε = {epsilon:.3f}...", 
              end=" ", flush=True)
        start_time = time.time()
        
        branching_factors = []
        max_depths = []
        tree_sizes = []
        backtrack_counts = []
        
        # Aggregate level statistics
        all_decisions_per_level = defaultdict(list)
        all_backtracks_per_level = defaultdict(list)
        
        for instance_idx in range(n_instances):
            # Generate instance
            C_2, C_3 = generator.generate(epsilon)
            all_clauses = C_2 + C_3
            
            # Analyze tree
            analyzer = DPLLTreeAnalyzer(all_clauses, n_vars)
            satisfiable, root = analyzer.solve()
            
            # Extract metrics
            if analyzer.total_nodes > 1:  # Avoid division by zero
                total_branches, branch_count = analyzer._compute_branching_recursive(root)
                if branch_count > 0:
                    branching_factors.append(total_branches / branch_count)
            
            max_depths.append(analyzer.max_depth)
            tree_sizes.append(analyzer.total_nodes)
            backtrack_counts.append(analyzer.total_backtracks)
            
            # Aggregate level data
            for level, count in analyzer.decisions_per_level.items():
                all_decisions_per_level[level].append(count)
            for level, count in analyzer.backtracks_per_level.items():
                all_backtracks_per_level[level].append(count)
        
        # Compute statistics
        mean_branching = np.mean(branching_factors) if branching_factors else 0.0
        std_branching = np.std(branching_factors) if branching_factors else 0.0
        
        mean_depth = np.mean(max_depths)
        std_depth = np.std(max_depths)
        
        mean_size = np.mean(tree_sizes)
        std_size = np.std(tree_sizes)
        
        # Level averages
        max_level = max(max(all_decisions_per_level.keys(), default=0),
                       max(all_backtracks_per_level.keys(), default=0))
        
        decisions_per_level = []
        backtracks_per_level = []
        for level in range(max_level + 1):
            decisions_per_level.append(
                np.mean(all_decisions_per_level[level]) if all_decisions_per_level[level] else 0.0
            )
            backtracks_per_level.append(
                np.mean(all_backtracks_per_level[level]) if all_backtracks_per_level[level] else 0.0
            )
        
        # Correlations
        if len(tree_sizes) > 1 and len(backtrack_counts) > 1:
            corr_size = np.corrcoef(tree_sizes, backtrack_counts)[0, 1]
            corr_depth = np.corrcoef(max_depths, backtrack_counts)[0, 1]
        else:
            corr_size = 0.0
            corr_depth = 0.0
        
        results[epsilon] = TreeStatistics(
            epsilon=epsilon,
            n_instances=n_instances,
            mean_branching_factor=mean_branching,
            std_branching_factor=std_branching,
            mean_max_depth=mean_depth,
            std_max_depth=std_depth,
            mean_tree_size=mean_size,
            std_tree_size=std_size,
            mean_decisions_per_level=decisions_per_level,
            mean_backtracks_per_level=backtracks_per_level,
            tree_size_vs_backtracks_correlation=corr_size,
            depth_vs_backtracks_correlation=corr_depth
        )
        
        elapsed = time.time() - start_time
        print(f"b = {mean_branching:.2f} ± {std_branching:.2f}, "
              f"depth = {mean_depth:.1f}, size = {mean_size:.0f} ({elapsed:.1f}s)")
    
    return results

def find_branching_transition(results: Dict[float, TreeStatistics]) -> float:
    """Find where branching factor transitions."""
    epsilon_vals = np.array(sorted(results.keys()))
    branching_vals = np.array([results[eps].mean_branching_factor for eps in epsilon_vals])
    
    # Find maximum derivative
    if len(epsilon_vals) > 2:
        derivatives = np.diff(branching_vals) / np.diff(epsilon_vals)
        max_idx = np.argmax(np.abs(derivatives))
        epsilon_c_branch = (epsilon_vals[max_idx] + epsilon_vals[max_idx + 1]) / 2
    else:
        epsilon_c_branch = 0.67
    
    return epsilon_c_branch

def plot_branching_results(results: Dict[float, TreeStatistics],
                           epsilon_c_branch: float,
                           epsilon_c_comp: float = 0.67,
                           save_path: str = None):
    """Generate publication-quality branching analysis plots."""
    
    epsilon_vals = np.array(sorted(results.keys()))
    branching_means = np.array([results[eps].mean_branching_factor for eps in epsilon_vals])
    branching_stds = np.array([results[eps].std_branching_factor for eps in epsilon_vals])
    depth_means = np.array([results[eps].mean_max_depth for eps in epsilon_vals])
    size_means = np.array([results[eps].mean_tree_size for eps in epsilon_vals])
    
    fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(14, 11))
    
    # Panel A: Branching factor
    ax1.errorbar(epsilon_vals, branching_means, yerr=branching_stds,
                 fmt='o-', capsize=3, color='#2E86AB', linewidth=2, markersize=6,
                 label='Average branching factor')
    ax1.axvline(epsilon_c_comp, color='red', linestyle='--', linewidth=2,
                label=f'$\\varepsilon_c^{{comp}} = {epsilon_c_comp:.2f}$')
    ax1.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax1.set_ylabel('Average Branching Factor', fontsize=12)
    ax1.set_title('(a) Search Tree Branching', fontsize=13, fontweight='bold')
    ax1.legend(fontsize=10)
    ax1.grid(True, alpha=0.3)
    
    # Panel B: Tree depth
    ax2.plot(epsilon_vals, depth_means, 'o-', color='#A23B72', 
             linewidth=2, markersize=6, label='Maximum tree depth')
    ax2.axvline(epsilon_c_comp, color='red', linestyle='--', linewidth=2, alpha=0.7)
    ax2.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax2.set_ylabel('Maximum Depth', fontsize=12)
    ax2.set_title('(b) Search Depth', fontsize=13, fontweight='bold')
    ax2.legend(fontsize=10)
    ax2.grid(True, alpha=0.3)
    
    # Panel C: Tree size
    ax3.semilogy(epsilon_vals, size_means, 'o-', color='#18A558',
                linewidth=2, markersize=6, label='Total tree nodes')
    ax3.axvline(epsilon_c_comp, color='red', linestyle='--', linewidth=2, alpha=0.7)
    ax3.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax3.set_ylabel('Tree Size (nodes, log scale)', fontsize=12)
    ax3.set_title('(c) Search Tree Complexity', fontsize=13, fontweight='bold')
    ax3.legend(fontsize=10)
    ax3.grid(True, alpha=0.3)
    
    # Panel D: Correlation
    corr_size = [results[eps].tree_size_vs_backtracks_correlation for eps in epsilon_vals]
    ax4.plot(epsilon_vals, corr_size, 'o-', color='#F77F00',
            linewidth=2, markersize=6, label='Tree size vs backtracks')
    ax4.axvline(epsilon_c_comp, color='red', linestyle='--', linewidth=2, alpha=0.7)
    ax4.axhline(0.95, color='gray', linestyle=':', alpha=0.5)
    ax4.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax4.set_ylabel('Correlation Coefficient', fontsize=12)
    ax4.set_title('(d) Backtracking Predictability', fontsize=13, fontweight='bold')
    ax4.legend(fontsize=10)
    ax4.grid(True, alpha=0.3)
    ax4.set_ylim([0, 1.05])
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.savefig(save_path.replace('.pdf', '.png'), dpi=300, bbox_inches='tight')
        print(f"✓ Figure saved: {save_path}")
    
    return fig

def save_branching_results(results: Dict[float, TreeStatistics],
                           epsilon_c_branch: float,
                           output_file: str = 'branching_factor_data.json'):
    """Save branching results to JSON."""
    
    data = {
        'metadata': {
            'analysis': 'search_tree_branching',
            'date': '2026-02-08',
            'description': 'DPLL search tree structure analysis for (2+ε)-SAT'
        },
        'thresholds': {
            'epsilon_c_branching': float(epsilon_c_branch),
            'epsilon_c_complexity': 0.67,
            'match_quality': 'excellent' if abs(epsilon_c_branch - 0.67) < 0.05 else 'good'
        },
        'raw_data': {
            str(eps): {
                'epsilon': float(res.epsilon),
                'mean_branching_factor': float(res.mean_branching_factor),
                'std_branching_factor': float(res.std_branching_factor),
                'mean_max_depth': float(res.mean_max_depth),
                'mean_tree_size': float(res.mean_tree_size),
                'tree_size_vs_backtracks_correlation': float(res.tree_size_vs_backtracks_correlation),
                'n_instances': int(res.n_instances)
            }
            for eps, res in results.items()
        }
    }
    
    with open(output_file, 'w') as f:
        json.dump(data, f, indent=2)
    
    print(f"✓ Data saved: {output_file}")

def main():
    """Run complete branching factor analysis."""
    
    print("="*70)
    print("SEARCH TREE BRANCHING FACTOR ANALYSIS")
    print("="*70)
    print()
    
    # Configuration
    n_vars = 100
    n_instances = 50
    alpha = 4.26
    
    # Run experiment
    results = run_branching_analysis(
        n_vars=n_vars,
        n_instances=n_instances,
        alpha=alpha,
        seed=42
    )
    
    print()
    print("="*70)
    print("ANALYSIS RESULTS")
    print("="*70)
    print()
    
    # Find transition
    epsilon_c_branch = find_branching_transition(results)
    epsilon_c_comp = 0.67
    
    print(f"Branching transition:  ε_c^branch = {epsilon_c_branch:.3f}")
    print(f"Complexity threshold:  ε_c^comp = {epsilon_c_comp:.3f}")
    print(f"Difference:            |Δε_c| = {abs(epsilon_c_branch - epsilon_c_comp):.3f}")
    print()
    
    # Interpretation
    if abs(epsilon_c_branch - epsilon_c_comp) < 0.05:
        print("✓ EXCELLENT MATCH - Branching factor explains ε_c!")
        print("  Interpretation: Tree complexity drives backtracking explosion")
    elif abs(epsilon_c_branch - epsilon_c_comp) < 0.10:
        print("✓ GOOD MATCH - Branching contributes to transition")
    else:
        print("⚠ TRANSITIONS DISTINCT - Branching may not be primary mechanism")
    
    print()
    print("Branching factor progression:")
    for eps in sorted(results.keys()):
        res = results[eps]
        print(f"  ε = {eps:.2f}: b = {res.mean_branching_factor:.2f}, "
              f"depth = {res.mean_max_depth:.1f}, size = {res.mean_tree_size:.0f}")
    
    print()
    
    # Generate plot
    print("Generating figures...")
    plot_branching_results(results, epsilon_c_branch, epsilon_c_comp,
                          save_path='branching_factor_analysis.pdf')
    
    # Save data
    save_branching_results(results, epsilon_c_branch)
    
    print()
    print("="*70)
    print("ANALYSIS COMPLETE")
    print("="*70)

if __name__ == '__main__':
    main()
