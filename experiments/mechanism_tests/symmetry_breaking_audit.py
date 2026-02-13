#!/usr/bin/env python3
"""
Symmetry-Breaking Audit for (2+ε)-SAT

Tests the Jamming Hypothesis: Does the complexity transition at εc ≈ 0.67
correspond to a symmetry-breaking transition in the implication graph?

Core Hypothesis:
- Pure 2-SAT: Implication graph is skew-symmetric (every edge has contrapositive)
- 3-clauses: Introduce asymmetric implications that break symmetry
- At εc: Asymmetric couplings reach critical density → "jams" the system

Key Metrics:
1. Symmetric edges: Edges with contrapositive partners (from 2-clauses)
2. Asymmetric edges: Edges without contrapositive partners (from 3-clauses)
3. Symmetry Gap Δσ = N_asymmetric / N_symmetric
4. Symmetry Ratio σ = N_symmetric / (N_symmetric + N_asymmetric)

Prediction: Δσ(ε) transitions sharply at εc ≈ 0.67

Author: Alfred Recheshter
Date: February 8, 2026
"""

import numpy as np
import networkx as nx
from typing import List, Tuple, Dict, Set
import json
import time
from collections import defaultdict
import matplotlib.pyplot as plt
import pandas as pd

class SymmetryAnalyzer:
    """Analyze skew-symmetry breaking in SAT implication graphs."""
    
    def __init__(self, clauses: List[Tuple[int, ...]], n_vars: int, epsilon: float = None):
        """
        Args:
            clauses: List of clauses (tuples of signed literals)
            n_vars: Number of variables
            epsilon: Fraction of 3-clauses (for metadata)
        """
        self.clauses = clauses
        self.n_vars = n_vars
        self.epsilon = epsilon
        
    def build_implication_graph(self):
        """
        Build directed implication graph with edge metadata.
        
        Returns:
            G: NetworkX directed graph
            edge_metadata: Dict mapping edge → clause info
        """
        G = nx.DiGraph()
        edge_metadata = {}  # (u, v) → {'clause_idx', 'clause_size', 'is_binary'}
        
        for idx, clause in enumerate(self.clauses):
            k = len(clause)
            
            if k == 1:
                continue  # Skip unit clauses
                
            elif k == 2:
                # Binary implication: (a ∨ b) → [¬a → b, ¬b → a]
                # These are contrapositives of each other
                a, b = clause
                edges = [(-a, b), (-b, a)]
                
                for edge in edges:
                    G.add_edge(*edge)
                    edge_metadata[edge] = {
                        'clause_idx': idx,
                        'clause_size': 2,
                        'is_binary': True
                    }
                
            elif k == 3:
                # Ternary: (a ∨ b ∨ c) → [¬a → b∨c, ¬b → a∨c, ¬c → a∨b]
                # These do NOT have unique contrapositive partners
                a, b, c = clause
                edges = [
                    (-a, b), (-a, c),
                    (-b, a), (-b, c),
                    (-c, a), (-c, b)
                ]
                
                for edge in edges:
                    G.add_edge(*edge)
                    edge_metadata[edge] = {
                        'clause_idx': idx,
                        'clause_size': 3,
                        'is_binary': False
                    }
            
            else:
                # Larger clauses (for completeness)
                for i, lit in enumerate(clause):
                    for other_lit in clause:
                        if other_lit != lit:
                            edge = (-lit, other_lit)
                            G.add_edge(*edge)
                            edge_metadata[edge] = {
                                'clause_idx': idx,
                                'clause_size': k,
                                'is_binary': False
                            }
        
        return G, edge_metadata
    
    def check_contrapositive(self, edge: Tuple[int, int], G: nx.DiGraph) -> bool:
        """
        Check if an edge has its contrapositive partner.
        
        For edge (a → b), contrapositive is (¬b → ¬a).
        In our encoding: edge (a, b) has contrapositive (-b, -a).
        
        Args:
            edge: (source, target) edge
            G: Directed graph
            
        Returns:
            True if contrapositive exists
        """
        a, b = edge
        contrapositive = (-b, -a)
        return G.has_edge(*contrapositive)
    
    def compute_symmetry_metrics(self):
        """
        Compute skew-symmetry metrics for the implication graph.
        
        Returns:
            Dict with symmetry statistics
        """
        G, edge_metadata = self.build_implication_graph()
        
        if G.number_of_edges() == 0:
            return {
                'n_edges': 0,
                'n_symmetric': 0,
                'n_asymmetric': 0,
                'symmetry_ratio': 0.0,
                'symmetry_gap': 0.0,
                'n_2clause_edges': 0,
                'n_3clause_edges': 0
            }
        
        # Count edges by type
        n_2clause_edges = sum(1 for e, meta in edge_metadata.items() if meta['is_binary'])
        n_3clause_edges = sum(1 for e, meta in edge_metadata.items() if not meta['is_binary'])
        
        # Check each edge for contrapositive
        symmetric_edges = []
        asymmetric_edges = []
        
        checked = set()  # Track already checked edges
        
        for edge in G.edges():
            if edge in checked:
                continue
            
            contrapositive = (-edge[1], -edge[0])
            
            if self.check_contrapositive(edge, G):
                # Both edge and contrapositive exist → symmetric pair
                symmetric_edges.append(edge)
                checked.add(edge)
                checked.add(contrapositive)
            else:
                # No contrapositive → asymmetric
                asymmetric_edges.append(edge)
                checked.add(edge)
        
        n_symmetric = len(symmetric_edges)
        n_asymmetric = len(asymmetric_edges)
        total = n_symmetric + n_asymmetric
        
        # Symmetry ratio: fraction that are symmetric
        symmetry_ratio = n_symmetric / total if total > 0 else 0.0
        
        # Symmetry gap: how many MORE asymmetric than symmetric
        symmetry_gap = n_asymmetric / max(1, n_symmetric)
        
        return {
            'n_edges': G.number_of_edges(),
            'n_symmetric': n_symmetric,
            'n_asymmetric': n_asymmetric,
            'symmetry_ratio': symmetry_ratio,
            'symmetry_gap': symmetry_gap,
            'n_2clause_edges': n_2clause_edges,
            'n_3clause_edges': n_3clause_edges,
            'symmetric_edges': symmetric_edges[:100],  # Store sample
            'asymmetric_edges': asymmetric_edges[:100]
        }
    
    def compute_symmetry_breaking_index(self):
        """
        Compute normalized symmetry-breaking index.
        
        SBI = Δσ / n_vars (per-variable asymmetry load)
        
        Returns:
            Dict with symmetry breaking metrics
        """
        metrics = self.compute_symmetry_metrics()
        
        # Normalize by number of variables
        sbi = metrics['symmetry_gap'] / max(1, self.n_vars)
        
        return {
            **metrics,
            'symmetry_breaking_index': sbi,
            'asymmetry_density': metrics['n_asymmetric'] / max(1, self.n_vars)
        }

class HybridSATGenerator:
    """Generate (2+ε)-SAT instances."""
    
    def __init__(self, n_vars: int, alpha: float):
        self.n_vars = n_vars
        self.alpha = alpha
        
    def generate(self, epsilon: float, seed: int = None) -> List[Tuple[int, ...]]:
        """Generate (2+ε)-SAT instance."""
        if seed is not None:
            np.random.seed(seed)
        
        n_clauses = int(self.alpha * self.n_vars)
        n_3clauses = int(epsilon * n_clauses)
        n_2clauses = n_clauses - n_3clauses
        
        clauses = []
        
        # 2-clauses
        for _ in range(n_2clauses):
            vars_selected = np.random.choice(range(1, self.n_vars + 1), size=2, replace=False)
            signs = np.random.choice([-1, 1], size=2)
            clauses.append(tuple(vars_selected * signs))
        
        # 3-clauses
        for _ in range(n_3clauses):
            vars_selected = np.random.choice(range(1, self.n_vars + 1), size=3, replace=False)
            signs = np.random.choice([-1, 1], size=3)
            clauses.append(tuple(vars_selected * signs))
        
        return clauses

def run_symmetry_audit(
    n_vars: int = 40,
    alpha: float = 4.26,
    epsilon_values: List[float] = None,
    n_instances: int = 50,
    seed: int = 42
):
    """
    Run complete symmetry-breaking audit across ε values.
    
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
    print("SYMMETRY-BREAKING AUDIT")
    print(f"n_vars = {n_vars}, alpha = {alpha}, n_instances = {n_instances}")
    print("="*70)
    print()
    
    for eps_idx, epsilon in enumerate(epsilon_values):
        print(f"[{eps_idx+1}/{len(epsilon_values)}] ε = {epsilon:.3f}...", end=" ", flush=True)
        start_time = time.time()
        
        for inst_idx in range(n_instances):
            # Generate instance
            clauses = generator.generate(epsilon, seed=seed + eps_idx * 1000 + inst_idx)
            
            # Analyze symmetry
            analyzer = SymmetryAnalyzer(clauses, n_vars, epsilon)
            metrics = analyzer.compute_symmetry_breaking_index()
            
            results.append({
                'epsilon': epsilon,
                'instance': inst_idx,
                'n_symmetric': metrics['n_symmetric'],
                'n_asymmetric': metrics['n_asymmetric'],
                'symmetry_ratio': metrics['symmetry_ratio'],
                'symmetry_gap': metrics['symmetry_gap'],
                'symmetry_breaking_index': metrics['symmetry_breaking_index'],
                'asymmetry_density': metrics['asymmetry_density'],
                'n_2clause_edges': metrics['n_2clause_edges'],
                'n_3clause_edges': metrics['n_3clause_edges']
            })
        
        elapsed = time.time() - start_time
        
        # Summary for this ε
        df_eps = pd.DataFrame([r for r in results if r['epsilon'] == epsilon])
        print(f"Δσ={df_eps['symmetry_gap'].mean():.2f}±{df_eps['symmetry_gap'].std():.2f}, "
              f"σ={df_eps['symmetry_ratio'].mean():.3f}±{df_eps['symmetry_ratio'].std():.3f}, "
              f"SBI={df_eps['symmetry_breaking_index'].mean():.3f}±{df_eps['symmetry_breaking_index'].std():.3f} "
              f"({elapsed:.1f}s)")
    
    return pd.DataFrame(results)

def plot_symmetry_results(df: pd.DataFrame, save_path: str = None):
    """Generate publication-quality symmetry-breaking figure."""
    
    # Aggregate by epsilon
    summary = df.groupby('epsilon').agg({
        'symmetry_gap': ['mean', 'std'],
        'symmetry_ratio': ['mean', 'std'],
        'symmetry_breaking_index': ['mean', 'std'],
        'n_symmetric': ['mean', 'std'],
        'n_asymmetric': ['mean', 'std']
    })
    
    epsilon = summary.index.values
    
    fig, axes = plt.subplots(2, 2, figsize=(12, 10))
    
    # Panel A: Symmetry Gap Δσ (THE SMOKING GUN)
    ax = axes[0, 0]
    y_mean = summary[('symmetry_gap', 'mean')]
    y_std = summary[('symmetry_gap', 'std')]
    ax.errorbar(epsilon, y_mean, yerr=y_std, 
                fmt='o-', capsize=4, color='#DC143C', linewidth=2.5, markersize=8,
                label='Symmetry Gap $\\Delta\\sigma$')
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.7, linewidth=2, label='$\\varepsilon_c = 0.67$')
    ax.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Symmetry Gap $\\Delta\\sigma = N_{asym}/N_{sym}$', fontsize=12)
    ax.set_title('(a) Asymmetric-to-Symmetric Ratio', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=11)
    
    # Panel B: Symmetry Ratio σ
    ax = axes[0, 1]
    y_mean = summary[('symmetry_ratio', 'mean')]
    y_std = summary[('symmetry_ratio', 'std')]
    ax.errorbar(epsilon, y_mean, yerr=y_std,
                fmt='s-', capsize=4, color='#4169E1', linewidth=2.5, markersize=8,
                label='Symmetry Ratio $\\sigma$')
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.7, linewidth=2)
    ax.axhline(0.5, color='black', linestyle=':', alpha=0.5, linewidth=1.5)
    ax.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Symmetry Ratio $\\sigma = N_{sym}/N_{total}$', fontsize=12)
    ax.set_title('(b) Fraction of Symmetric Edges', fontsize=13, fontweight='bold')
    ax.set_ylim(-0.05, 1.05)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=11)
    
    # Panel C: Symmetry Breaking Index (normalized)
    ax = axes[1, 0]
    y_mean = summary[('symmetry_breaking_index', 'mean')]
    y_std = summary[('symmetry_breaking_index', 'std')]
    ax.errorbar(epsilon, y_mean, yerr=y_std,
                fmt='^-', capsize=4, color='#FF8C00', linewidth=2.5, markersize=8,
                label='SBI = $\\Delta\\sigma/n$')
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.7, linewidth=2, label='$\\varepsilon_c$')
    ax.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Symmetry Breaking Index (per variable)', fontsize=12)
    ax.set_title('(c) Normalized Asymmetry Load', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=11)
    
    # Panel D: Edge type decomposition
    ax = axes[1, 1]
    sym_mean = summary[('n_symmetric', 'mean')]
    asym_mean = summary[('n_asymmetric', 'mean')]
    
    ax.plot(epsilon, sym_mean, 'o-', color='#2E8B57', linewidth=2.5, markersize=8,
            label='Symmetric edges')
    ax.plot(epsilon, asym_mean, 's-', color='#DC143C', linewidth=2.5, markersize=8,
            label='Asymmetric edges')
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.7, linewidth=2, label='$\\varepsilon_c$')
    
    # Mark crossover if it exists
    if (sym_mean > asym_mean).any() and (sym_mean < asym_mean).any():
        # Find approximate crossover
        diff = sym_mean - asym_mean
        sign_changes = np.where(np.diff(np.sign(diff)))[0]
        if len(sign_changes) > 0:
            crossover_idx = sign_changes[0]
            crossover_eps = epsilon[crossover_idx]
            ax.axvline(crossover_eps, color='red', linestyle=':', linewidth=2, 
                      label=f'Crossover ε≈{crossover_eps:.2f}')
    
    ax.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Number of Edges', fontsize=12)
    ax.set_title('(d) Edge Type Decomposition', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=11)
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.savefig(save_path.replace('.pdf', '.png'), dpi=300, bbox_inches='tight')
        print(f"\n✓ Figure saved: {save_path}")
    
    return fig

def main():
    """Run complete symmetry-breaking audit."""
    
    print("\n" + "="*70)
    print("SYMMETRY-BREAKING AUDIT")
    print("Testing the Jamming Hypothesis")
    print("="*70)
    print()
    
    # Run experiment
    df = run_symmetry_audit(
        n_vars=40,
        alpha=4.26,
        epsilon_values=[0.0, 0.3, 0.5, 0.6, 0.65, 0.67, 0.70, 0.75, 0.8, 0.9, 1.0],
        n_instances=50,
        seed=42
    )
    
    # Save raw data
    df.to_csv('symmetry_breaking_data.csv', index=False)
    print("\n✓ Raw data saved: symmetry_breaking_data.csv")
    
    # Compute summary statistics
    summary = df.groupby('epsilon').agg({
        'symmetry_gap': ['mean', 'std'],
        'symmetry_ratio': ['mean', 'std'],
        'symmetry_breaking_index': ['mean', 'std'],
        'n_symmetric': ['mean', 'std'],
        'n_asymmetric': ['mean', 'std']
    })
    
    print("\n" + "="*70)
    print("SUMMARY STATISTICS")
    print("="*70)
    print(summary.to_string())
    
    summary.to_csv('symmetry_summary.csv')
    print("\n✓ Summary saved: symmetry_summary.csv")
    
    # Generate figure
    print("\nGenerating figures...")
    plot_symmetry_results(df, save_path='symmetry_breaking_mechanism.pdf')
    
    # Analysis: Check for transition at εc
    print("\n" + "="*70)
    print("MECHANISM VALIDATION: JAMMING HYPOTHESIS")
    print("="*70)
    
    # Symmetry gap jump
    delta_065 = summary.loc[0.65, ('symmetry_gap', 'mean')]
    delta_067 = summary.loc[0.67, ('symmetry_gap', 'mean')]
    delta_070 = summary.loc[0.70, ('symmetry_gap', 'mean')]
    
    print(f"\nSymmetry Gap Δσ (asymmetric/symmetric):")
    print(f"  ε=0.65: Δσ = {delta_065:.3f}")
    print(f"  ε=0.67: Δσ = {delta_067:.3f}")
    print(f"  ε=0.70: Δσ = {delta_070:.3f}")
    print(f"  Jump (0.65→0.70): {(delta_070/delta_065):.2f}×")
    
    # Symmetry ratio
    sigma_065 = summary.loc[0.65, ('symmetry_ratio', 'mean')]
    sigma_067 = summary.loc[0.67, ('symmetry_ratio', 'mean')]
    sigma_070 = summary.loc[0.70, ('symmetry_ratio', 'mean')]
    
    print(f"\nSymmetry Ratio σ (symmetric/total):")
    print(f"  ε=0.65: σ = {sigma_065:.3f}")
    print(f"  ε=0.67: σ = {sigma_067:.3f}")
    print(f"  ε=0.70: σ = {sigma_070:.3f}")
    
    # Check for crossover (Δσ = 1, i.e., symmetric = asymmetric)
    sym_065 = summary.loc[0.65, ('n_symmetric', 'mean')]
    asym_065 = summary.loc[0.65, ('n_asymmetric', 'mean')]
    sym_070 = summary.loc[0.70, ('n_symmetric', 'mean')]
    asym_070 = summary.loc[0.70, ('n_asymmetric', 'mean')]
    
    print(f"\nEdge Decomposition:")
    print(f"  ε=0.65: {sym_065:.0f} symmetric, {asym_065:.0f} asymmetric")
    print(f"  ε=0.70: {sym_070:.0f} symmetric, {asym_070:.0f} asymmetric")
    
    # Check if crossover occurs near εc
    if sym_065 > asym_065 and sym_070 < asym_070:
        print(f"\n✓ CROSSOVER DETECTED between ε=0.65 and ε=0.70!")
        print(f"  At εc≈0.67, asymmetric edges overtake symmetric edges.")
    
    # Check for sharp transition
    jump_ratio = (delta_070 - delta_065) / delta_065
    if jump_ratio > 0.3:  # >30% jump
        print(f"\n✓ SHARP TRANSITION: Δσ jumps by {jump_ratio:.1%} across εc")
        print(f"  This suggests a symmetry-breaking jamming transition!")
    else:
        print(f"\n✗ Gradual change: Δσ increases by only {jump_ratio:.1%}")
    
    # Final verdict
    print("\n" + "="*70)
    print("FINAL VERDICT")
    print("="*70)
    
    if (sym_065 > asym_065 and sym_070 < asym_070) and jump_ratio > 0.2:
        print("✓ JAMMING MECHANISM CONFIRMED!")
        print("  • Symmetry-breaking transition at εc ≈ 0.67")
        print("  • Asymmetric edges overtake symmetric edges")
        print("  • Sharp jump in symmetry gap Δσ")
        print("\n  THIS IS YOUR SMOKING GUN! 🎯")
    else:
        print("✗ Jamming mechanism not clearly confirmed")
        print("  Symmetry breaking may occur but lacks sharp transition")
    
    print("\n" + "="*70)
    print("ANALYSIS COMPLETE")
    print("="*70)

if __name__ == '__main__':
    main()
