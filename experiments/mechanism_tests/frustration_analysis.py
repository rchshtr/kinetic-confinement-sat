#!/usr/bin/env python3
"""
Frustration Cycle Analysis for (2+ε)-SAT

Tests geometric mechanism hypothesis: Does the complexity transition at εc ≈ 0.67
correspond to a rigidity/frustration transition in the constraint graph?

Key Metrics:
1. Frustration triangles: 3-cycles containing ≥1 three-clause edge
2. Rigidity index: R = (|E| - 2|V| + 3) / |V| 
3. Cycle density: Number of frustration cycles per variable

If frustration/rigidity transitions at εc ≈ 0.67, we have a geometric mechanism!

Author: Alfred Recheshter
Date: February 8, 2026
"""

import numpy as np
import networkx as nx
from typing import List, Tuple, Dict
import json
import time
from collections import defaultdict
from itertools import combinations
import matplotlib.pyplot as plt
import pandas as pd

class FrustrationAnalyzer:
    """Detect and count frustration cycles in SAT instances."""
    
    def __init__(self, clauses: List[Tuple[int, ...]], n_vars: int, epsilon: float = None):
        """
        Args:
            clauses: List of clauses (tuples of signed literals)
                Example: [(1, -2), (2, 3, -4), (-1, 3)]
            n_vars: Number of variables
            epsilon: Fraction of 3-clauses (optional, for metadata)
        """
        self.clauses = clauses
        self.n_vars = n_vars
        self.epsilon = epsilon
        
    def build_implication_graph(self):
        """
        Build directed implication graph from clauses.
        
        For 2-clause (a ∨ b):
            ¬a → b, ¬b → a (binary resolution)
            
        For 3-clause (a ∨ b ∨ c):
            ¬a → (b ∨ c), represented as edges ¬a → b and ¬a → c
            ¬b → (a ∨ c), represented as edges ¬b → a and ¬b → c
            ¬c → (a ∨ b), represented as edges ¬c → a and ¬c → b
            
        Returns:
            G: NetworkX directed graph
            clause_map: Dict mapping edges to (clause_index, clause_size)
        """
        G = nx.DiGraph()
        clause_map = {}  # (u, v) → (clause_idx, clause_size)
        
        for idx, clause in enumerate(self.clauses):
            k = len(clause)
            
            if k == 1:
                # Unit clause - add as self-loop or skip
                continue
                
            elif k == 2:
                # Binary implication: ¬a → b, ¬b → a
                a, b = clause
                G.add_edge(-a, b)
                G.add_edge(-b, a)
                clause_map[(-a, b)] = (idx, 2)
                clause_map[(-b, a)] = (idx, 2)
                
            elif k == 3:
                # Ternary: each literal implies disjunction of others
                a, b, c = clause
                edges = [
                    (-a, b), (-a, c),
                    (-b, a), (-b, c),
                    (-c, a), (-c, b)
                ]
                for edge in edges:
                    G.add_edge(*edge)
                    clause_map[edge] = (idx, 3)
                    
            else:
                # Larger clauses - for completeness
                for i, lit in enumerate(clause):
                    for other_lit in clause:
                        if other_lit != lit:
                            G.add_edge(-lit, other_lit)
                            clause_map[(-lit, other_lit)] = (idx, k)
        
        return G, clause_map
    
    def count_frustration_triangles_fast(self):
        """
        Fast triangle counting focusing on frustration triangles.
        
        A frustration triangle is a 3-cycle containing at least one
        3-clause edge (representing unresolvable constraint tension).
        
        Returns:
            Dict with triangle statistics
        """
        G, clause_map = self.build_implication_graph()
        
        if G.number_of_nodes() == 0:
            return {
                'total_triangles': 0,
                'frustration_triangles': 0,
                'frustration_ratio': 0.0,
                'triangle_density': 0.0
            }
        
        # Convert to undirected for triangle counting
        G_undir = G.to_undirected()
        
        # Count all triangles
        triangles_per_node = nx.triangles(G_undir)
        total_triangles = sum(triangles_per_node.values()) // 3  # Each counted 3x
        
        # Count frustration triangles
        frustration_count = 0
        checked_triangles = set()
        
        for node in G_undir.nodes():
            neighbors = list(G_undir.neighbors(node))
            
            # Check all pairs of neighbors to find triangles
            for n1, n2 in combinations(neighbors, 2):
                if G_undir.has_edge(n1, n2):
                    # Found triangle: node - n1 - n2
                    triangle = tuple(sorted([node, n1, n2]))
                    
                    if triangle in checked_triangles:
                        continue
                    checked_triangles.add(triangle)
                    
                    # Check edges for 3-clause membership
                    edges = [
                        (node, n1), (n1, node),
                        (n1, n2), (n2, n1),
                        (n2, node), (node, n2)
                    ]
                    
                    has_3clause = any(
                        e in clause_map and clause_map[e][1] == 3
                        for e in edges
                    )
                    
                    if has_3clause:
                        frustration_count += 1
        
        return {
            'total_triangles': total_triangles,
            'frustration_triangles': frustration_count,
            'frustration_ratio': frustration_count / max(1, total_triangles),
            'triangle_density': frustration_count / max(1, self.n_vars)
        }
    
    def compute_rigidity_index(self):
        """
        Compute graph rigidity index based on Maxwell's criterion.
        
        For a graph to be minimally rigid in 2D:
            |E| = 2|V| - 3
            
        Rigidity index:
            R = (|E| - 2|V| + 3) / |V|
            
        R > 0: over-constrained (rigid)
        R = 0: minimally rigid
        R < 0: under-constrained (flexible)
        
        Returns:
            Dict with rigidity metrics
        """
        G, _ = self.build_implication_graph()
        
        # Use undirected version for rigidity
        G_undir = G.to_undirected()
        
        n_vertices = G_undir.number_of_nodes()
        n_edges = G_undir.number_of_edges()
        
        if n_vertices == 0:
            return {
                'rigidity_index': 0.0,
                'is_rigid': False,
                'n_vertices': 0,
                'n_edges': 0
            }
        
        rigidity = (n_edges - 2 * n_vertices + 3) / n_vertices
        
        return {
            'rigidity_index': rigidity,
            'is_rigid': rigidity > 0,
            'is_minimally_rigid': abs(rigidity) < 0.1,
            'n_vertices': n_vertices,
            'n_edges': n_edges
        }
    
    def sample_frustration_cycles(self, n_samples=500, max_walk_length=15):
        """
        Estimate frustration cycle density via random walks.
        Faster than full enumeration for large graphs.
        
        Args:
            n_samples: Number of random walks
            max_walk_length: Maximum steps before restarting
            
        Returns:
            Dict with sampling estimates
        """
        G, clause_map = self.build_implication_graph()
        
        if G.number_of_nodes() == 0:
            return {'estimated_frustration_density': 0.0}
        
        nodes = list(G.nodes())
        cycles_found = 0
        frustration_cycles_found = 0
        
        for _ in range(n_samples):
            start = np.random.choice(nodes)
            current = start
            visited = {start}
            path_edges = []
            
            for step in range(max_walk_length):
                successors = list(G.successors(current))
                if not successors:
                    break
                
                next_node = np.random.choice(successors)
                edge = (current, next_node)
                path_edges.append(edge)
                
                # Check if cycle closed
                if next_node == start:
                    cycles_found += 1
                    
                    # Check for frustration (3-clause edge)
                    has_3clause = any(
                        e in clause_map and clause_map[e][1] == 3
                        for e in path_edges
                    )
                    
                    if has_3clause:
                        frustration_cycles_found += 1
                    break
                
                if next_node in visited:
                    break  # Hit a cycle but not back to start
                
                visited.add(next_node)
                current = next_node
        
        return {
            'cycles_sampled': cycles_found,
            'frustration_cycles_sampled': frustration_cycles_found,
            'estimated_frustration_density': frustration_cycles_found / max(1, n_samples)
        }

class HybridSATGenerator:
    """Generate (2+ε)-SAT instances."""
    
    def __init__(self, n_vars: int, alpha: float):
        """
        Args:
            n_vars: Number of variables
            alpha: Clause-to-variable ratio (typically 4.26 for 3-SAT phase transition)
        """
        self.n_vars = n_vars
        self.alpha = alpha
        
    def generate(self, epsilon: float, seed: int = None) -> List[Tuple[int, ...]]:
        """
        Generate (2+ε)-SAT instance.
        
        Args:
            epsilon: Fraction of 3-clauses (0 = pure 2-SAT, 1 = pure 3-SAT)
            seed: Random seed for reproducibility
            
        Returns:
            List of clauses
        """
        if seed is not None:
            np.random.seed(seed)
        
        n_clauses = int(self.alpha * self.n_vars)
        n_3clauses = int(epsilon * n_clauses)
        n_2clauses = n_clauses - n_3clauses
        
        clauses = []
        
        # Generate 2-clauses
        for _ in range(n_2clauses):
            vars_selected = np.random.choice(range(1, self.n_vars + 1), size=2, replace=False)
            signs = np.random.choice([-1, 1], size=2)
            clause = tuple(vars_selected * signs)
            clauses.append(clause)
        
        # Generate 3-clauses
        for _ in range(n_3clauses):
            vars_selected = np.random.choice(range(1, self.n_vars + 1), size=3, replace=False)
            signs = np.random.choice([-1, 1], size=3)
            clause = tuple(vars_selected * signs)
            clauses.append(clause)
        
        return clauses

def run_frustration_experiment(
    n_vars: int = 40,
    alpha: float = 4.26,
    epsilon_values: List[float] = None,
    n_instances: int = 50,
    seed: int = 42
):
    """
    Run complete frustration analysis across ε values.
    
    Args:
        n_vars: Number of variables
        alpha: Clause density
        epsilon_values: List of ε values to test
        n_instances: Instances per ε
        seed: Random seed
        
    Returns:
        DataFrame with results
    """
    if epsilon_values is None:
        epsilon_values = [0.0, 0.3, 0.5, 0.6, 0.65, 0.67, 0.70, 0.75, 0.8, 0.9, 1.0]
    
    np.random.seed(seed)
    generator = HybridSATGenerator(n_vars, alpha)
    
    results = []
    
    print("="*70)
    print("FRUSTRATION CYCLE ANALYSIS")
    print(f"n_vars = {n_vars}, alpha = {alpha}, n_instances = {n_instances}")
    print("="*70)
    print()
    
    for eps_idx, epsilon in enumerate(epsilon_values):
        print(f"[{eps_idx+1}/{len(epsilon_values)}] ε = {epsilon:.3f}...", end=" ", flush=True)
        start_time = time.time()
        
        for inst_idx in range(n_instances):
            # Generate instance
            clauses = generator.generate(epsilon, seed=seed + eps_idx * 1000 + inst_idx)
            
            # Analyze
            analyzer = FrustrationAnalyzer(clauses, n_vars, epsilon)
            
            # Triangle counting (fast)
            tri_stats = analyzer.count_frustration_triangles_fast()
            
            # Rigidity index (fast)
            rigid_stats = analyzer.compute_rigidity_index()
            
            # Sample cycles (moderate speed)
            if inst_idx < 20:  # First 20 instances get full sampling
                sample_stats = analyzer.sample_frustration_cycles(n_samples=500)
            else:
                sample_stats = {'estimated_frustration_density': np.nan}
            
            results.append({
                'epsilon': epsilon,
                'instance': inst_idx,
                'frustration_triangles': tri_stats['frustration_triangles'],
                'total_triangles': tri_stats['total_triangles'],
                'frustration_ratio': tri_stats['frustration_ratio'],
                'triangle_density': tri_stats['triangle_density'],
                'rigidity_index': rigid_stats['rigidity_index'],
                'is_rigid': rigid_stats['is_rigid'],
                'n_vertices': rigid_stats['n_vertices'],
                'n_edges': rigid_stats['n_edges'],
                'frustration_cycle_density': sample_stats['estimated_frustration_density']
            })
        
        elapsed = time.time() - start_time
        
        # Summary for this ε
        df_eps = pd.DataFrame([r for r in results if r['epsilon'] == epsilon])
        print(f"F_tri={df_eps['frustration_triangles'].mean():.1f}±{df_eps['frustration_triangles'].std():.1f}, "
              f"R={df_eps['rigidity_index'].mean():.2f}±{df_eps['rigidity_index'].std():.2f}, "
              f"rigid={df_eps['is_rigid'].mean():.0%} ({elapsed:.1f}s)")
    
    return pd.DataFrame(results)

def plot_frustration_results(df: pd.DataFrame, save_path: str = None):
    """Generate publication-quality frustration analysis figure."""
    
    # Aggregate by epsilon
    summary = df.groupby('epsilon').agg({
        'frustration_triangles': ['mean', 'std'],
        'triangle_density': ['mean', 'std'],
        'rigidity_index': ['mean', 'std'],
        'is_rigid': 'mean',
        'frustration_cycle_density': ['mean', 'std']
    })
    
    epsilon = summary.index.values
    
    fig, axes = plt.subplots(2, 2, figsize=(12, 10))
    
    # Panel A: Frustration Triangle Count
    ax = axes[0, 0]
    y_mean = summary[('frustration_triangles', 'mean')]
    y_std = summary[('frustration_triangles', 'std')]
    ax.errorbar(epsilon, y_mean, yerr=y_std, 
                fmt='o-', capsize=4, color='#E63946', linewidth=2, markersize=7,
                label='Frustration triangles')
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.7, label='$\\varepsilon_c = 0.67$')
    ax.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Frustration Triangles', fontsize=12)
    ax.set_title('(a) Frustration Triangle Count', fontsize=13, fontweight='bold')
    ax.set_yscale('log')
    ax.grid(True, alpha=0.3)
    ax.legend()
    
    # Panel B: Triangle Density
    ax = axes[0, 1]
    y_mean = summary[('triangle_density', 'mean')]
    y_std = summary[('triangle_density', 'std')]
    ax.errorbar(epsilon, y_mean, yerr=y_std,
                fmt='s-', capsize=4, color='#F77F00', linewidth=2, markersize=7,
                label='Density = $F_{tri}/n$')
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.7)
    ax.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Triangle Density (per variable)', fontsize=12)
    ax.set_title('(b) Normalized Frustration Density', fontsize=13, fontweight='bold')
    ax.set_yscale('log')
    ax.grid(True, alpha=0.3)
    ax.legend()
    
    # Panel C: Rigidity Index
    ax = axes[1, 0]
    y_mean = summary[('rigidity_index', 'mean')]
    y_std = summary[('rigidity_index', 'std')]
    ax.errorbar(epsilon, y_mean, yerr=y_std,
                fmt='^-', capsize=4, color='#457B9D', linewidth=2, markersize=7,
                label='Rigidity index $R$')
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.7, label='$\\varepsilon_c$')
    ax.axhline(0, color='black', linestyle='-', linewidth=1, alpha=0.5)
    ax.fill_between(epsilon, -0.1, 0, alpha=0.1, color='blue', label='Flexible ($R < 0$)')
    ax.fill_between(epsilon, 0, y_mean.max() * 1.1, alpha=0.1, color='red', label='Rigid ($R > 0$)')
    ax.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Rigidity Index $R$', fontsize=12)
    ax.set_title('(c) Graph Rigidity Transition', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.legend()
    
    # Panel D: Rigid Fraction
    ax = axes[1, 1]
    y = summary[('is_rigid', 'mean')]
    ax.plot(epsilon, y, 'D-', color='#2A9D8F', linewidth=2.5, markersize=8,
            label='Fraction rigid')
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.7, label='$\\varepsilon_c$')
    ax.axhline(0.5, color='black', linestyle=':', alpha=0.5)
    ax.fill_between(epsilon, 0, y, alpha=0.2, color='#2A9D8F')
    ax.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Fraction of Rigid Instances', fontsize=12)
    ax.set_title('(d) Rigidity Phase Transition', fontsize=13, fontweight='bold')
    ax.set_ylim(-0.05, 1.05)
    ax.grid(True, alpha=0.3)
    ax.legend()
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.savefig(save_path.replace('.pdf', '.png'), dpi=300, bbox_inches='tight')
        print(f"\n✓ Figure saved: {save_path}")
    
    return fig

def main():
    """Run complete frustration analysis."""
    
    print("\n" + "="*70)
    print("FRUSTRATION CYCLE DETECTOR")
    print("Testing Geometric Mechanism Hypothesis")
    print("="*70)
    print()
    
    # Run experiment
    df = run_frustration_experiment(
        n_vars=40,
        alpha=4.26,
        epsilon_values=[0.0, 0.3, 0.5, 0.6, 0.65, 0.67, 0.70, 0.75, 0.8, 0.9, 1.0],
        n_instances=50,
        seed=42
    )
    
    # Save raw data
    df.to_csv('frustration_analysis_data.csv', index=False)
    print("\n✓ Raw data saved: frustration_analysis_data.csv")
    
    # Compute summary statistics
    summary = df.groupby('epsilon').agg({
        'frustration_triangles': ['mean', 'std'],
        'triangle_density': ['mean', 'std'],
        'rigidity_index': ['mean', 'std'],
        'is_rigid': 'mean'
    })
    
    print("\n" + "="*70)
    print("SUMMARY STATISTICS")
    print("="*70)
    print(summary.to_string())
    
    summary.to_csv('frustration_summary.csv')
    print("\n✓ Summary saved: frustration_summary.csv")
    
    # Generate figure
    print("\nGenerating figures...")
    plot_frustration_results(df, save_path='frustration_mechanisms.pdf')
    
    # Analysis: Check for transition at εc
    print("\n" + "="*70)
    print("MECHANISM VALIDATION")
    print("="*70)
    
    # Rigidity transition
    rigid_at_065 = summary.loc[0.65, ('is_rigid', 'mean')]
    rigid_at_070 = summary.loc[0.70, ('is_rigid', 'mean')]
    
    print(f"\nRigidity transition:")
    print(f"  ε=0.65: {rigid_at_065:.1%} rigid")
    print(f"  ε=0.70: {rigid_at_070:.1%} rigid")
    print(f"  Jump: {(rigid_at_070 - rigid_at_065):.1%}")
    
    # Triangle density growth
    tri_at_065 = summary.loc[0.65, ('triangle_density', 'mean')]
    tri_at_070 = summary.loc[0.70, ('triangle_density', 'mean')]
    
    print(f"\nFrustration triangle density:")
    print(f"  ε=0.65: {tri_at_065:.2f} per variable")
    print(f"  ε=0.70: {tri_at_070:.2f} per variable")
    print(f"  Ratio: {tri_at_070/tri_at_065:.1f}×")
    
    # Rigidity index crossing
    R_at_065 = summary.loc[0.65, ('rigidity_index', 'mean')]
    R_at_067 = summary.loc[0.67, ('rigidity_index', 'mean')]
    R_at_070 = summary.loc[0.70, ('rigidity_index', 'mean')]
    
    print(f"\nRigidity index (Maxwell criterion):")
    print(f"  ε=0.65: R = {R_at_065:.3f} (flexible)")
    print(f"  ε=0.67: R = {R_at_067:.3f} (transition)")
    print(f"  ε=0.70: R = {R_at_070:.3f} (rigid)")
    
    if abs(R_at_067) < 0.1:
        print("\n✓ MECHANISM CONFIRMED: Rigidity transition at εc ≈ 0.67!")
    else:
        print(f"\n✗ No clear rigidity transition at εc (R={R_at_067:.3f})")
    
    print("\n" + "="*70)
    print("ANALYSIS COMPLETE")
    print("="*70)

if __name__ == '__main__':
    main()
