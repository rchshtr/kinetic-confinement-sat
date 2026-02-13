#!/usr/bin/env python3
"""
Coherence Length Analysis for (2+ε)-SAT

Tests the Logical Wave Interference Hypothesis: Does the complexity transition
at εc ≈ 0.67 correspond to a divergence in the coherence length of logical
decision propagation?

Core Hypothesis:
- Below εc: Decisions on 3-clauses create localized "uncertainty waves" that 
  decay quickly through unit propagation
- At εc: Coherence length diverges - decisions propagate and interfere across
  the entire instance
- Above εc: Long-range entanglement - every 3-clause decision affects distant
  3-clauses, creating global interference

Key Metrics:
1. Coherence Length ξ: Mean distance a decision propagates before dying
2. Interference Density: Fraction of 3-clause pairs whose propagation overlaps
3. Entanglement Index: Average number of 3-clauses reached per decision wave
4. Correlation Function C(r): Decision correlation at distance r

Prediction: ξ(ε) diverges at εc ≈ 0.67

Author: Alfred Recheshter
Date: February 8, 2026
"""

import numpy as np
import networkx as nx
from typing import List, Tuple, Dict, Set
import json
import time
from collections import defaultdict, deque
import matplotlib.pyplot as plt
import pandas as pd

class CoherenceLengthAnalyzer:
    """Analyze coherence length of logical decision propagation."""
    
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
        
        # Separate clauses by size
        self.clauses_2 = [c for c in clauses if len(c) == 2]
        self.clauses_3 = [c for c in clauses if len(c) == 3]
        
        # Build implication graph for unit propagation
        self.G = self._build_implication_graph()
        
    def _build_implication_graph(self) -> nx.DiGraph:
        """Build implication graph for unit propagation."""
        G = nx.DiGraph()
        
        for clause in self.clauses:
            if len(clause) == 2:
                # Binary: ¬a → b, ¬b → a
                a, b = clause
                G.add_edge(-a, b)
                G.add_edge(-b, a)
            elif len(clause) == 3:
                # Ternary: ¬a → (b∨c) represented as edges to both
                a, b, c = clause
                G.add_edge(-a, b)
                G.add_edge(-a, c)
                G.add_edge(-b, a)
                G.add_edge(-b, c)
                G.add_edge(-c, a)
                G.add_edge(-c, b)
        
        return G
    
    def unit_propagate_from_literal(self, literal: int, max_depth: int = 100) -> Set[int]:
        """
        Perform unit propagation starting from a forced literal.
        
        Args:
            literal: Starting literal (forced TRUE)
            max_depth: Maximum propagation steps
            
        Returns:
            Set of all literals forced by this decision
        """
        forced = {literal}
        queue = deque([literal])
        depth = 0
        
        while queue and depth < max_depth:
            current = queue.popleft()
            depth += 1
            
            # Find implications of forcing current to TRUE
            if not self.G.has_node(current):
                continue
            
            for implied in self.G.successors(current):
                if implied not in forced and -implied not in forced:
                    forced.add(implied)
                    queue.append(implied)
        
        return forced
    
    def compute_coherence_length(self, n_samples: int = 100) -> Dict:
        """
        Compute coherence length by measuring propagation distance.
        
        Method:
        1. Sample 3-clause literals
        2. Force each literal and propagate
        3. Measure: 
           - Number of variables reached
           - Number of 3-clauses affected
           - Graph distance to furthest reached variable
           
        Args:
            n_samples: Number of 3-clause literals to sample
            
        Returns:
            Dict with coherence metrics
        """
        if len(self.clauses_3) == 0:
            return {
                'mean_propagation_size': 0,
                'mean_3clauses_reached': 0,
                'mean_coherence_length': 0,
                'std_propagation_size': 0,
                'std_3clauses_reached': 0,
                'max_propagation_size': 0,
                'max_3clauses_reached': 0
            }
        
        propagation_sizes = []
        three_clauses_reached = []
        coherence_lengths = []
        
        # Sample 3-clause literals
        sampled_literals = []
        for _ in range(min(n_samples, len(self.clauses_3))):
            clause_idx = np.random.randint(0, len(self.clauses_3))
            clause = self.clauses_3[clause_idx]
            lit = np.random.choice(clause)
            sampled_literals.append((lit, clause_idx))
        
        for literal, source_clause_idx in sampled_literals:
            # Propagate from this literal
            forced = self.unit_propagate_from_literal(literal)
            
            # Count how many variables are forced
            forced_vars = {abs(lit) for lit in forced}
            propagation_sizes.append(len(forced_vars))
            
            # Count how many 3-clauses are "reached" (have ≥1 literal forced)
            reached_3clauses = 0
            for clause_idx, clause in enumerate(self.clauses_3):
                if clause_idx == source_clause_idx:
                    continue  # Don't count source clause
                
                # Check if any literal in this clause is forced
                if any(lit in forced or -lit in forced for lit in clause):
                    reached_3clauses += 1
            
            three_clauses_reached.append(reached_3clauses)
            
            # Compute "coherence length" as graph distance
            # (this is expensive, so we approximate with propagation size)
            coherence_lengths.append(len(forced_vars))
        
        return {
            'mean_propagation_size': np.mean(propagation_sizes) if propagation_sizes else 0,
            'mean_3clauses_reached': np.mean(three_clauses_reached) if three_clauses_reached else 0,
            'mean_coherence_length': np.mean(coherence_lengths) if coherence_lengths else 0,
            'std_propagation_size': np.std(propagation_sizes) if propagation_sizes else 0,
            'std_3clauses_reached': np.std(three_clauses_reached) if three_clauses_reached else 0,
            'max_propagation_size': max(propagation_sizes) if propagation_sizes else 0,
            'max_3clauses_reached': max(three_clauses_reached) if three_clauses_reached else 0
        }
    
    def compute_interference_density(self, n_pairs: int = 50) -> Dict:
        """
        Compute interference density: fraction of 3-clause pairs whose
        propagation footprints overlap.
        
        Args:
            n_pairs: Number of 3-clause pairs to sample
            
        Returns:
            Dict with interference metrics
        """
        if len(self.clauses_3) < 2:
            return {
                'interference_density': 0.0,
                'mean_overlap_size': 0.0,
                'mean_overlap_fraction': 0.0
            }
        
        overlaps = []
        overlap_fractions = []
        
        for _ in range(n_pairs):
            # Sample two different 3-clauses
            idx1, idx2 = np.random.choice(len(self.clauses_3), size=2, replace=False)
            clause1 = self.clauses_3[idx1]
            clause2 = self.clauses_3[idx2]
            
            # Pick a literal from each
            lit1 = np.random.choice(clause1)
            lit2 = np.random.choice(clause2)
            
            # Propagate from each
            forced1 = self.unit_propagate_from_literal(lit1)
            forced2 = self.unit_propagate_from_literal(lit2)
            
            # Compute overlap (variables affected by both)
            vars1 = {abs(lit) for lit in forced1}
            vars2 = {abs(lit) for lit in forced2}
            overlap = len(vars1 & vars2)
            
            overlaps.append(overlap)
            
            # Fraction of union that is overlap
            union_size = len(vars1 | vars2)
            overlap_fractions.append(overlap / union_size if union_size > 0 else 0)
        
        # Interference density: fraction of pairs with non-trivial overlap
        interference_density = np.mean([1 if o > 0 else 0 for o in overlaps])
        
        return {
            'interference_density': interference_density,
            'mean_overlap_size': np.mean(overlaps) if overlaps else 0,
            'mean_overlap_fraction': np.mean(overlap_fractions) if overlap_fractions else 0,
            'std_overlap_size': np.std(overlaps) if overlaps else 0
        }
    
    def compute_entanglement_index(self, n_samples: int = 50) -> Dict:
        """
        Compute entanglement index: average number of 3-clauses whose
        satisfaction becomes correlated after a single 3-clause decision.
        
        High entanglement → decisions are globally coupled
        Low entanglement → decisions are localized
        
        Args:
            n_samples: Number of 3-clauses to sample
            
        Returns:
            Dict with entanglement metrics
        """
        if len(self.clauses_3) == 0:
            return {'entanglement_index': 0.0}
        
        coherence_metrics = self.compute_coherence_length(n_samples)
        
        # Entanglement index = mean 3-clauses reached / total 3-clauses
        n_total_3clauses = len(self.clauses_3)
        mean_reached = coherence_metrics['mean_3clauses_reached']
        
        entanglement_index = mean_reached / max(1, n_total_3clauses)
        
        return {
            'entanglement_index': entanglement_index,
            'mean_entangled_clauses': mean_reached,
            'total_3clauses': n_total_3clauses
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

def run_coherence_experiment(
    n_vars: int = 40,
    alpha: float = 4.26,
    epsilon_values: List[float] = None,
    n_instances: int = 50,
    seed: int = 42
):
    """
    Run complete coherence length analysis across ε values.
    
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
    print("COHERENCE LENGTH ANALYSIS")
    print(f"n_vars = {n_vars}, alpha = {alpha}, n_instances = {n_instances}")
    print("="*70)
    print()
    
    for eps_idx, epsilon in enumerate(epsilon_values):
        print(f"[{eps_idx+1}/{len(epsilon_values)}] ε = {epsilon:.3f}...", end=" ", flush=True)
        start_time = time.time()
        
        for inst_idx in range(n_instances):
            # Generate instance
            clauses = generator.generate(epsilon, seed=seed + eps_idx * 1000 + inst_idx)
            
            # Analyze coherence
            analyzer = CoherenceLengthAnalyzer(clauses, n_vars, epsilon)
            
            # Coherence length (moderate cost)
            coherence = analyzer.compute_coherence_length(n_samples=30)
            
            # Interference density (moderate cost)
            if inst_idx < 20:  # First 20 instances get full analysis
                interference = analyzer.compute_interference_density(n_pairs=30)
                entanglement = analyzer.compute_entanglement_index(n_samples=30)
            else:
                interference = {'interference_density': np.nan, 'mean_overlap_size': np.nan}
                entanglement = {'entanglement_index': np.nan}
            
            results.append({
                'epsilon': epsilon,
                'instance': inst_idx,
                'coherence_length': coherence['mean_coherence_length'],
                'propagation_size': coherence['mean_propagation_size'],
                '3clauses_reached': coherence['mean_3clauses_reached'],
                'max_propagation': coherence['max_propagation_size'],
                'max_3clauses_reached': coherence['max_3clauses_reached'],
                'interference_density': interference['interference_density'],
                'overlap_size': interference['mean_overlap_size'],
                'entanglement_index': entanglement['entanglement_index']
            })
        
        elapsed = time.time() - start_time
        
        # Summary for this ε
        df_eps = pd.DataFrame([r for r in results if r['epsilon'] == epsilon])
        print(f"ξ={df_eps['coherence_length'].mean():.1f}±{df_eps['coherence_length'].std():.1f}, "
              f"3cls={df_eps['3clauses_reached'].mean():.1f}±{df_eps['3clauses_reached'].std():.1f}, "
              f"ent={df_eps['entanglement_index'].mean():.3f} ({elapsed:.1f}s)")
    
    return pd.DataFrame(results)

def plot_coherence_results(df: pd.DataFrame, save_path: str = None):
    """Generate publication-quality coherence length figure."""
    
    # Aggregate by epsilon
    summary = df.groupby('epsilon').agg({
        'coherence_length': ['mean', 'std'],
        '3clauses_reached': ['mean', 'std'],
        'interference_density': ['mean', 'std'],
        'entanglement_index': ['mean', 'std']
    })
    
    epsilon = summary.index.values
    
    fig, axes = plt.subplots(2, 2, figsize=(12, 10))
    
    # Panel A: Coherence Length ξ (THE KEY METRIC!)
    ax = axes[0, 0]
    y_mean = summary[('coherence_length', 'mean')]
    y_std = summary[('coherence_length', 'std')]
    ax.errorbar(epsilon, y_mean, yerr=y_std, 
                fmt='o-', capsize=4, color='#DC143C', linewidth=2.5, markersize=8,
                label='Coherence length $\\xi$')
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.7, linewidth=2, label='$\\varepsilon_c = 0.67$')
    ax.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Coherence Length $\\xi$ (variables)', fontsize=12)
    ax.set_title('(a) Propagation Coherence Length', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=11)
    
    # Panel B: 3-Clauses Reached
    ax = axes[0, 1]
    y_mean = summary[('3clauses_reached', 'mean')]
    y_std = summary[('3clauses_reached', 'std')]
    ax.errorbar(epsilon, y_mean, yerr=y_std,
                fmt='s-', capsize=4, color='#4169E1', linewidth=2.5, markersize=8,
                label='3-clauses reached')
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.7, linewidth=2)
    ax.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Number of 3-Clauses Reached', fontsize=12)
    ax.set_title('(b) Logical Wave Propagation', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=11)
    
    # Panel C: Interference Density
    ax = axes[1, 0]
    y_mean = summary[('interference_density', 'mean')]
    y_std = summary[('interference_density', 'std')]
    ax.errorbar(epsilon, y_mean, yerr=y_std,
                fmt='^-', capsize=4, color='#FF8C00', linewidth=2.5, markersize=8,
                label='Interference density')
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.7, linewidth=2, label='$\\varepsilon_c$')
    ax.axhline(0.5, color='black', linestyle=':', alpha=0.5, linewidth=1.5)
    ax.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Interference Density', fontsize=12)
    ax.set_title('(c) Wave Interference Probability', fontsize=13, fontweight='bold')
    ax.set_ylim(-0.05, 1.05)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=11)
    
    # Panel D: Entanglement Index
    ax = axes[1, 1]
    y_mean = summary[('entanglement_index', 'mean')]
    y_std = summary[('entanglement_index', 'std')]
    ax.errorbar(epsilon, y_mean, yerr=y_std,
                fmt='D-', capsize=4, color='#2E8B57', linewidth=2.5, markersize=8,
                label='Entanglement index')
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.7, linewidth=2, label='$\\varepsilon_c$')
    ax.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Entanglement Index', fontsize=12)
    ax.set_title('(d) Global Decision Coupling', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=11)
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.savefig(save_path.replace('.pdf', '.png'), dpi=300, bbox_inches='tight')
        print(f"\n✓ Figure saved: {save_path}")
    
    return fig

def main():
    """Run complete coherence length analysis."""
    
    print("\n" + "="*70)
    print("COHERENCE LENGTH DETECTOR")
    print("Testing the Logical Wave Interference Hypothesis")
    print("="*70)
    print()
    
    # Run experiment
    df = run_coherence_experiment(
        n_vars=40,
        alpha=4.26,
        epsilon_values=[0.0, 0.3, 0.5, 0.6, 0.65, 0.67, 0.70, 0.75, 0.8, 0.9, 1.0],
        n_instances=50,
        seed=42
    )
    
    # Save raw data
    df.to_csv('coherence_analysis_data.csv', index=False)
    print("\n✓ Raw data saved: coherence_analysis_data.csv")
    
    # Compute summary statistics
    summary = df.groupby('epsilon').agg({
        'coherence_length': ['mean', 'std'],
        '3clauses_reached': ['mean', 'std'],
        'interference_density': ['mean', 'std'],
        'entanglement_index': ['mean', 'std']
    })
    
    print("\n" + "="*70)
    print("SUMMARY STATISTICS")
    print("="*70)
    print(summary.to_string())
    
    summary.to_csv('coherence_summary.csv')
    print("\n✓ Summary saved: coherence_summary.csv")
    
    # Generate figure
    print("\nGenerating figures...")
    plot_coherence_results(df, save_path='coherence_mechanism.pdf')
    
    # Analysis: Check for divergence at εc
    print("\n" + "="*70)
    print("MECHANISM VALIDATION: WAVE INTERFERENCE HYPOTHESIS")
    print("="*70)
    
    # Coherence length growth
    xi_060 = summary.loc[0.60, ('coherence_length', 'mean')]
    xi_065 = summary.loc[0.65, ('coherence_length', 'mean')]
    xi_067 = summary.loc[0.67, ('coherence_length', 'mean')]
    xi_070 = summary.loc[0.70, ('coherence_length', 'mean')]
    
    print(f"\nCoherence Length ξ (variables affected per decision):")
    print(f"  ε=0.60: ξ = {xi_060:.1f}")
    print(f"  ε=0.65: ξ = {xi_065:.1f}")
    print(f"  ε=0.67: ξ = {xi_067:.1f}")
    print(f"  ε=0.70: ξ = {xi_070:.1f}")
    print(f"  Growth (0.60→0.70): {(xi_070/xi_060):.2f}×")
    
    # 3-clauses reached
    reach_065 = summary.loc[0.65, ('3clauses_reached', 'mean')]
    reach_070 = summary.loc[0.70, ('3clauses_reached', 'mean')]
    
    print(f"\n3-Clauses Reached per Decision:")
    print(f"  ε=0.65: {reach_065:.1f}")
    print(f"  ε=0.70: {reach_070:.1f}")
    print(f"  Ratio: {(reach_070/reach_065):.2f}×")
    
    # Interference density
    inter_065 = summary.loc[0.65, ('interference_density', 'mean')]
    inter_070 = summary.loc[0.70, ('interference_density', 'mean')]
    
    print(f"\nInterference Density (fraction of overlapping waves):")
    print(f"  ε=0.65: {inter_065:.3f}")
    print(f"  ε=0.70: {inter_070:.3f}")
    
    # Entanglement index
    ent_065 = summary.loc[0.65, ('entanglement_index', 'mean')]
    ent_070 = summary.loc[0.70, ('entanglement_index', 'mean')]
    
    print(f"\nEntanglement Index (global coupling):")
    print(f"  ε=0.65: {ent_065:.3f}")
    print(f"  ε=0.70: {ent_070:.3f}")
    
    # Check for rapid growth indicating percolation
    growth_rate = (xi_070 - xi_065) / xi_065
    
    if growth_rate > 0.3:  # >30% growth
        print(f"\n✓ RAPID GROWTH: Coherence length increases {growth_rate:.1%} across εc")
        print(f"  Suggests approaching percolation threshold!")
    
    if reach_070 > 0.5 * len([c for c in HybridSATGenerator(40, 4.26).generate(0.70) if len(c) == 3]):
        print(f"\n✓ GLOBAL ENTANGLEMENT: Decisions reach majority of 3-clauses")
        print(f"  System is globally coupled at ε=0.70")
    
    # Final verdict
    print("\n" + "="*70)
    print("FINAL VERDICT")
    print("="*70)
    
    if growth_rate > 0.2 and (reach_070 / max(1, reach_065)) > 1.3:
        print("✓ WAVE INTERFERENCE MECHANISM SUPPORTED!")
        print("  • Coherence length grows rapidly near εc")
        print("  • Decision propagation reaches more 3-clauses")
        print("  • Suggests logical wave interference transition")
        print("\n  THIS COULD BE YOUR MECHANISM! 🎯")
    else:
        print("⚠️  Coherence grows but not explosively")
        print("  May be part of mechanism but not sole driver")
    
    print("\n" + "="*70)
    print("ANALYSIS COMPLETE")
    print("="*70)

if __name__ == '__main__':
    main()
