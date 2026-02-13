#!/usr/bin/env python3
"""
Search-Tree Branching Factor Analysis (ITERATIVE VERSION - NO RECURSION)

Fixed version that uses iterative DPLL to avoid Python recursion limit crashes.

Author: Alfred Recheshter
Date: February 10, 2026
"""

import numpy as np
from typing import List, Tuple, Dict, Set
import json
from dataclasses import dataclass, field
import matplotlib.pyplot as plt
import time
from collections import defaultdict, deque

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
    mean_decisions_per_level: List[float]
    mean_backtracks_per_level: List[float]
    
    # Correlation metrics
    tree_size_vs_backtracks_correlation: float
    depth_vs_backtracks_correlation: float

@dataclass
class DPLLState:
    """State for iterative DPLL."""
    clauses: List[Tuple[int, ...]]
    assignment: Dict[int, bool]
    depth: int
    node: SearchTreeNode
    tried_values: Set[bool] = field(default_factory=set)

class DPLLTreeAnalyzer:
    """
    DPLL solver with ITERATIVE implementation (no recursion).
    """
    
    def __init__(self, clauses: List[Tuple[int, ...]], n_vars: int, max_depth: int = 100):
        """
        Initialize DPLL with tree tracking.
        
        Args:
            clauses: List of clauses (tuples of signed literals)
            n_vars: Number of variables
            max_depth: Maximum search depth (prevents runaway)
        """
        self.original_clauses = clauses
        self.n_vars = n_vars
        self.max_depth_limit = max_depth
        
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
        Solve SAT instance using ITERATIVE DPLL (no recursion).
        """
        # Initialize tree
        self.root = SearchTreeNode(depth=0, variable=0, value=True)
        self.current_node = self.root
        self.total_nodes = 1
        
        # Stack for iterative DPLL
        stack = []
        
        # Initial state
        initial_clauses = list(self.original_clauses)
        initial_assignment = {}
        initial_state = DPLLState(
            clauses=initial_clauses,
            assignment=initial_assignment,
            depth=0,
            node=self.root
        )
        stack.append(initial_state)
        
        # Iterative search
        while stack:
            state = stack[-1]
            
            # Depth limit check
            if state.depth > self.max_depth_limit:
                stack.pop()
                continue
            
            self.max_depth = max(self.max_depth, state.depth)
            
            # Unit propagation
            clauses, assignment = self._unit_propagate(state.clauses, state.assignment.copy())
            
            # Check if solved
            if not clauses:  # All clauses satisfied
                return True, self.root
            
            if any(len(c) == 0 for c in clauses):  # Conflict
                # Backtrack
                stack.pop()
                if state.node != self.root:
                    state.node.is_backtrack = True
                    self.total_backtracks += 1
                    self.backtracks_per_level[state.depth] += 1
                continue
            
            # Choose variable
            var = self._choose_variable(clauses, assignment)
            if var is None:  # All assigned
                return True, self.root
            
            # Try next value
            if True not in state.tried_values:
                # Try True
                state.tried_values.add(True)
                value = True
            elif False not in state.tried_values:
                # Try False
                state.tried_values.add(False)
                value = False
            else:
                # Both tried, backtrack
                stack.pop()
                if state.node != self.root:
                    state.node.is_backtrack = True
                    self.total_backtracks += 1
                    self.backtracks_per_level[state.depth] += 1
                continue
            
            # Create child node
            child_node = SearchTreeNode(
                depth=state.depth + 1,
                variable=var,
                value=value,
                parent=state.node
            )
            state.node.children.append(child_node)
            self.total_nodes += 1
            self.decisions_per_level[state.depth + 1] += 1
            
            # Create new state
            new_assignment = assignment.copy()
            new_assignment[var] = value
            new_clauses = self._simplify(clauses, var, value)
            
            new_state = DPLLState(
                clauses=new_clauses,
                assignment=new_assignment,
                depth=state.depth + 1,
                node=child_node
            )
            
            stack.append(new_state)
        
        return False, self.root
    
    def _unit_propagate(self, clauses: List[Tuple[int, ...]], 
                        assignment: Dict[int, bool]) -> Tuple[List[Tuple[int, ...]], Dict[int, bool]]:
        """Apply unit propagation (iterative)."""
        changed = True
        iterations = 0
        max_iterations = self.n_vars  # Prevent infinite loops
        
        while changed and iterations < max_iterations:
            changed = False
            iterations += 1
            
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
                continue  # Clause satisfied
            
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
        total_branches, count = self._compute_branching_iterative(self.root)
        return total_branches / count if count > 0 else 0.0
    
    def _compute_branching_iterative(self, root: SearchTreeNode) -> Tuple[float, int]:
        """Iteratively compute branching factor using BFS."""
        if not root:
            return 0.0, 0
        
        total_branches = 0
        count = 0
        
        queue = deque([root])
        
        while queue:
            node = queue.popleft()
            
            if node.children:
                total_branches += len(node.children)
                count += 1
                
                for child in node.children:
                    queue.append(child)
        
        return total_branches, count
    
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
    n_instances: int = 30,  # Reduced for faster iteration
    alpha: float = 4.26,
    seed: int = 42
) -> Dict[float, TreeStatistics]:
    """
    Run branching factor analysis across ε values.
    """
    if epsilon_values is None:
        # Focus on actual critical region (0.85-1.00)
        epsilon_values = np.linspace(0.85, 1.00, 8)
    
    np.random.seed(seed)
    
    # Use same instance generator
    from percolation_analysis import HybridSATInstance
    generator = HybridSATInstance(n_vars, alpha)
    
    results = {}
    
    print(f"="*70)
    print(f"BRANCHING FACTOR ANALYSIS (ITERATIVE - NO RECURSION)")
    print(f"="*70)
    print(f"  n_vars = {n_vars}")
    print(f"  n_instances = {n_instances}")
    print(f"  epsilon_range = [{min(epsilon_values):.2f}, {max(epsilon_values):.2f}]")
    print(f"  n_points = {len(epsilon_values)}")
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
        
        successful_instances = 0
        
        for instance_idx in range(n_instances):
            try:
                # Generate instance
                C_2, C_3 = generator.generate(epsilon)
                all_clauses = C_2 + C_3
                
                # Analyze tree (with depth limit)
                analyzer = DPLLTreeAnalyzer(all_clauses, n_vars, max_depth=100)
                satisfiable, root = analyzer.solve()
                
                # Extract metrics
                if analyzer.total_nodes > 1:
                    total_branches, branch_count = analyzer._compute_branching_iterative(root)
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
                
                successful_instances += 1
                
            except Exception as e:
                print(f"\n  ⚠ Instance {instance_idx} failed: {e}", flush=True)
                continue
        
        # Compute statistics
        mean_branching = np.mean(branching_factors) if branching_factors else 0.0
        std_branching = np.std(branching_factors) if branching_factors else 0.0
        
        mean_depth = np.mean(max_depths) if max_depths else 0.0
        std_depth = np.std(max_depths) if max_depths else 0.0
        
        mean_size = np.mean(tree_sizes) if tree_sizes else 0.0
        std_size = np.std(tree_sizes) if tree_sizes else 0.0
        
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
            n_instances=successful_instances,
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
        print(f"✓ b={mean_branching:.2f}±{std_branching:.2f}, "
              f"depth={mean_depth:.1f}, size={mean_size:.0f}, "
              f"n_ok={successful_instances} ({elapsed:.1f}s)", flush=True)
    
    return results

def save_branching_results(results: Dict[float, TreeStatistics],
                           epsilon_c_branch: float,
                           output_file: str = 'branching_factor_iterative_data.json'):
    """Save branching results to JSON."""
    
    data = {
        'metadata': {
            'analysis': 'search_tree_branching_iterative',
            'date': '2026-02-10',
            'description': 'DPLL search tree structure analysis (iterative, no recursion)',
            'actual_epsilon_c': '0.98-1.00',
            'original_assumption': '0.67'
        },
        'thresholds': {
            'epsilon_c_branching': float(epsilon_c_branch),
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
    print("BRANCHING FACTOR ANALYSIS - ITERATIVE (RE-VALIDATION)")
    print("="*70)
    print()
    
    # Configuration
    n_vars = 100
    n_instances = 30
    alpha = 4.26
    epsilon_values = np.linspace(0.85, 1.00, 8)
    
    # Run experiment
    results = run_branching_analysis(
        n_vars=n_vars,
        n_instances=n_instances,
        alpha=alpha,
        epsilon_values=epsilon_values,
        seed=42
    )
    
    print()
    print("="*70)
    print("RESULTS SUMMARY")
    print("="*70)
    print()
    
    for eps in sorted(results.keys()):
        res = results[eps]
        print(f"  ε={eps:.2f}: b={res.mean_branching_factor:.2f}±{res.std_branching_factor:.2f}, "
              f"depth={res.mean_max_depth:.1f}, size={res.mean_tree_size:.0f}")
    
    print()
    
    # Find transition
    epsilon_vals = np.array(sorted(results.keys()))
    branching_vals = np.array([results[eps].mean_branching_factor for eps in epsilon_vals])
    
    if len(epsilon_vals) > 2:
        derivatives = np.diff(branching_vals) / np.diff(epsilon_vals)
        max_idx = np.argmax(np.abs(derivatives))
        epsilon_c_branch = (epsilon_vals[max_idx] + epsilon_vals[max_idx + 1]) / 2
    else:
        epsilon_c_branch = 0.98
    
    print(f"Branching transition detected at: ε_c ≈ {epsilon_c_branch:.3f}")
    print()
    
    # Save data
    save_branching_results(results, epsilon_c_branch)
    
    print()
    print("="*70)
    print("ANALYSIS COMPLETE - ITERATIVE VERSION SUCCESS")
    print("="*70)

if __name__ == '__main__':
    main()
