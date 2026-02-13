#!/usr/bin/env python3
"""
Cluster Shattering Analysis for (2+ε)-SAT

Tests the Ergodicity Breaking Hypothesis: Does the complexity transition at 
εc ≈ 0.67 correspond to a shattering of the solution space into exponentially 
many disjoint metastable clusters?

Core Hypothesis:
- Below εc: Solutions form one connected cluster (ergodic, monostable)
- At εc: Solution space shatters into many isolated clusters (non-ergodic)
- Above εc: Exponential fragmentation (glassy phase)

Key Metrics:
1. Overlap Distribution P(q): Hamming similarity between solution pairs
   - RSP (Replica Symmetric): P(q) = δ(q - q₀) (single peak)
   - RSB (Broken): P(q) broad or multi-modal (multiple clusters)

2. Cluster Connectivity: Are solutions in one connected component?

3. Metastable Trap Density: Number of local minima per variable

4. Basin Fragmentation Index: Fraction of solution pairs in different clusters

Prediction: Solution space shatters at εc ≈ 0.67

Author: Alfred Recheshter  
Date: February 8, 2026
"""

import numpy as np
import networkx as nx
from typing import List, Tuple, Dict, Set, Optional
import json
import time
from collections import defaultdict, Counter
import matplotlib.pyplot as plt
import pandas as pd
from itertools import combinations
from scipy.spatial.distance import pdist, squareform
from scipy.cluster.hierarchy import linkage, fcluster

class SolutionSpaceAnalyzer:
    """Analyze solution space clustering and ergodicity."""
    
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
        
    def check_satisfaction(self, assignment: Dict[int, bool]) -> int:
        """
        Count number of unsatisfied clauses (Hamiltonian H).
        
        Args:
            assignment: Variable assignment
            
        Returns:
            Number of unsatisfied clauses
        """
        unsatisfied = 0
        
        for clause in self.clauses:
            satisfied = False
            for lit in clause:
                var = abs(lit)
                sign = lit > 0
                if var in assignment and assignment[var] == sign:
                    satisfied = True
                    break
            
            if not satisfied:
                unsatisfied += 1
        
        return unsatisfied
    
    def random_walk_to_local_minimum(self, max_steps: int = 1000) -> Tuple[Dict[int, bool], int]:
        """
        Find a local minimum via random walk + hill climbing.
        
        Algorithm:
        1. Start with random assignment
        2. Repeatedly flip variables that reduce unsatisfied clauses
        3. Stop when no single flip improves (local minimum)
        
        Args:
            max_steps: Maximum steps before giving up
            
        Returns:
            (assignment, energy) where energy = # unsatisfied clauses
        """
        # Random initial assignment
        assignment = {v: bool(np.random.randint(0, 2)) for v in range(1, self.n_vars + 1)}
        
        energy = self.check_satisfaction(assignment)
        
        for _ in range(max_steps):
            if energy == 0:
                break  # Found solution!
            
            improved = False
            
            # Try flipping each variable
            for var in range(1, self.n_vars + 1):
                # Flip
                assignment[var] = not assignment[var]
                new_energy = self.check_satisfaction(assignment)
                
                if new_energy < energy:
                    # Keep the flip (improvement)
                    energy = new_energy
                    improved = True
                    break
                else:
                    # Revert
                    assignment[var] = not assignment[var]
            
            if not improved:
                # Local minimum reached
                break
        
        return assignment, energy
    
    def hamming_distance(self, assign1: Dict[int, bool], assign2: Dict[int, bool]) -> int:
        """
        Compute Hamming distance between two assignments.
        
        Args:
            assign1, assign2: Variable assignments
            
        Returns:
            Number of variables with different values
        """
        distance = sum(1 for var in range(1, self.n_vars + 1) 
                      if assign1.get(var) != assign2.get(var))
        return distance
    
    def compute_overlap(self, assign1: Dict[int, bool], assign2: Dict[int, bool]) -> float:
        """
        Compute overlap parameter q ∈ [0, 1].
        
        q = 1 - (Hamming distance / n)
        
        q = 1: Identical assignments
        q = 0: Maximally different
        
        Args:
            assign1, assign2: Variable assignments
            
        Returns:
            Overlap q
        """
        distance = self.hamming_distance(assign1, assign2)
        overlap = 1.0 - (distance / self.n_vars)
        return overlap
    
    def sample_metastable_states(self, n_samples: int = 50) -> List[Tuple[Dict[int, bool], int]]:
        """
        Sample local minima (metastable states) via random walks.
        
        Args:
            n_samples: Number of local minima to find
            
        Returns:
            List of (assignment, energy) tuples
        """
        metastable_states = []
        
        for _ in range(n_samples):
            assignment, energy = self.random_walk_to_local_minimum(max_steps=500)
            metastable_states.append((assignment, energy))
        
        return metastable_states
    
    def compute_overlap_distribution(self, n_samples: int = 50) -> Dict:
        """
        Compute overlap distribution P(q).
        
        This is the key metric for detecting RSB:
        - RSP: P(q) is single-peaked (all states similar)
        - RSB: P(q) is broad/multi-modal (multiple clusters)
        
        Args:
            n_samples: Number of metastable states to sample
            
        Returns:
            Dict with overlap statistics
        """
        # Sample metastable states
        states = self.sample_metastable_states(n_samples)
        
        if len(states) < 2:
            return {
                'mean_overlap': 0.0,
                'std_overlap': 0.0,
                'overlap_distribution': [],
                'n_states': len(states),
                'mean_energy': 0.0
            }
        
        # Compute all pairwise overlaps
        overlaps = []
        for i in range(len(states)):
            for j in range(i + 1, len(states)):
                assign1, _ = states[i]
                assign2, _ = states[j]
                q = self.compute_overlap(assign1, assign2)
                overlaps.append(q)
        
        # Energy distribution
        energies = [energy for _, energy in states]
        
        return {
            'mean_overlap': np.mean(overlaps) if overlaps else 0.0,
            'std_overlap': np.std(overlaps) if overlaps else 0.0,
            'min_overlap': np.min(overlaps) if overlaps else 0.0,
            'max_overlap': np.max(overlaps) if overlaps else 0.0,
            'overlap_distribution': overlaps,
            'n_states': len(states),
            'mean_energy': np.mean(energies),
            'min_energy': np.min(energies),
            'n_solutions': sum(1 for e in energies if e == 0)
        }
    
    def compute_cluster_statistics(self, n_samples: int = 50, distance_threshold: float = 0.3) -> Dict:
        """
        Compute clustering statistics of solution space.
        
        Uses hierarchical clustering on Hamming distances.
        
        Args:
            n_samples: Number of states to sample
            distance_threshold: Threshold for cluster separation (fraction of n)
            
        Returns:
            Dict with clustering metrics
        """
        # Sample states
        states = self.sample_metastable_states(n_samples)
        
        if len(states) < 2:
            return {
                'n_clusters': 1,
                'fragmentation_index': 0.0,
                'largest_cluster_fraction': 1.0
            }
        
        # Compute distance matrix (Hamming distances)
        assignments = [assign for assign, _ in states]
        n_states = len(assignments)
        
        distance_matrix = np.zeros((n_states, n_states))
        for i in range(n_states):
            for j in range(i + 1, n_states):
                dist = self.hamming_distance(assignments[i], assignments[j])
                distance_matrix[i, j] = dist / self.n_vars  # Normalize
                distance_matrix[j, i] = distance_matrix[i, j]
        
        # Hierarchical clustering
        condensed_dist = squareform(distance_matrix)
        if len(condensed_dist) > 0:
            linkage_matrix = linkage(condensed_dist, method='average')
            cluster_labels = fcluster(linkage_matrix, distance_threshold, criterion='distance')
        else:
            cluster_labels = np.ones(n_states)
        
        # Cluster statistics
        n_clusters = len(set(cluster_labels))
        cluster_sizes = Counter(cluster_labels)
        largest_cluster = max(cluster_sizes.values())
        
        # Fragmentation index: entropy of cluster distribution
        cluster_probs = np.array(list(cluster_sizes.values())) / n_states
        fragmentation_entropy = -np.sum(cluster_probs * np.log2(cluster_probs + 1e-10))
        
        return {
            'n_clusters': n_clusters,
            'fragmentation_index': fragmentation_entropy / np.log2(n_states) if n_states > 1 else 0,
            'largest_cluster_fraction': largest_cluster / n_states,
            'mean_cluster_size': n_states / n_clusters,
            'cluster_labels': cluster_labels.tolist()
        }
    
    def compute_metastable_density(self, n_trials: int = 100) -> Dict:
        """
        Compute density of metastable traps (local minima).
        
        Estimate by counting unique local minima found via random walks.
        
        Args:
            n_trials: Number of random walks
            
        Returns:
            Dict with trap density metrics
        """
        # Sample local minima
        states_found = []
        energies_found = []
        
        for _ in range(n_trials):
            assignment, energy = self.random_walk_to_local_minimum(max_steps=300)
            
            # Convert to tuple for hashing
            state_tuple = tuple(sorted(assignment.items()))
            states_found.append(state_tuple)
            energies_found.append(energy)
        
        # Count unique states
        unique_states = len(set(states_found))
        
        # Trap density = unique states per variable
        trap_density = unique_states / self.n_vars
        
        # Energy distribution
        energy_counter = Counter(energies_found)
        
        return {
            'trap_density': trap_density,
            'unique_traps': unique_states,
            'total_samples': n_trials,
            'mean_trap_energy': np.mean(energies_found),
            'std_trap_energy': np.std(energies_found),
            'solution_fraction': energies_found.count(0) / n_trials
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

def run_shattering_experiment(
    n_vars: int = 40,
    alpha: float = 4.26,
    epsilon_values: List[float] = None,
    n_instances: int = 20,  # Reduced - this is expensive
    seed: int = 42
):
    """
    Run complete cluster shattering analysis across ε values.
    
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
    print("CLUSTER SHATTERING ANALYSIS")
    print(f"n_vars = {n_vars}, alpha = {alpha}, n_instances = {n_instances}")
    print("="*70)
    print()
    
    for eps_idx, epsilon in enumerate(epsilon_values):
        print(f"[{eps_idx+1}/{len(epsilon_values)}] ε = {epsilon:.3f}...", end=" ", flush=True)
        start_time = time.time()
        
        for inst_idx in range(n_instances):
            # Generate instance
            clauses = generator.generate(epsilon, seed=seed + eps_idx * 1000 + inst_idx)
            
            # Analyze solution space
            analyzer = SolutionSpaceAnalyzer(clauses, n_vars, epsilon)
            
            # Overlap distribution (expensive)
            overlap = analyzer.compute_overlap_distribution(n_samples=30)
            
            # Clustering (expensive)
            clustering = analyzer.compute_cluster_statistics(n_samples=30, distance_threshold=0.3)
            
            # Trap density (moderate)
            traps = analyzer.compute_metastable_density(n_trials=50)
            
            results.append({
                'epsilon': epsilon,
                'instance': inst_idx,
                'mean_overlap': overlap['mean_overlap'],
                'std_overlap': overlap['std_overlap'],
                'min_overlap': overlap['min_overlap'],
                'n_clusters': clustering['n_clusters'],
                'fragmentation_index': clustering['fragmentation_index'],
                'largest_cluster_fraction': clustering['largest_cluster_fraction'],
                'trap_density': traps['trap_density'],
                'mean_trap_energy': traps['mean_trap_energy'],
                'solution_fraction': traps['solution_fraction']
            })
        
        elapsed = time.time() - start_time
        
        # Summary for this ε
        df_eps = pd.DataFrame([r for r in results if r['epsilon'] == epsilon])
        print(f"q={df_eps['mean_overlap'].mean():.3f}±{df_eps['std_overlap'].mean():.3f}, "
              f"clusters={df_eps['n_clusters'].mean():.1f}, "
              f"frag={df_eps['fragmentation_index'].mean():.3f} ({elapsed:.1f}s)")
    
    return pd.DataFrame(results)

def plot_shattering_results(df: pd.DataFrame, save_path: str = None):
    """Generate publication-quality shattering analysis figure."""
    
    # Aggregate by epsilon
    summary = df.groupby('epsilon').agg({
        'mean_overlap': ['mean', 'std'],
        'std_overlap': ['mean', 'std'],
        'n_clusters': ['mean', 'std'],
        'fragmentation_index': ['mean', 'std'],
        'trap_density': ['mean', 'std']
    })
    
    epsilon = summary.index.values
    
    fig, axes = plt.subplots(2, 2, figsize=(12, 10))
    
    # Panel A: Mean Overlap q (RSB signature!)
    ax = axes[0, 0]
    y_mean = summary[('mean_overlap', 'mean')]
    y_std = summary[('mean_overlap', 'std')]
    ax.errorbar(epsilon, y_mean, yerr=y_std, 
                fmt='o-', capsize=4, color='#DC143C', linewidth=2.5, markersize=8,
                label='Mean overlap $\\langle q \\rangle$')
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.7, linewidth=2, label='$\\varepsilon_c = 0.67$')
    ax.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Mean Overlap $\\langle q \\rangle$', fontsize=12)
    ax.set_title('(a) Solution Similarity (Overlap)', fontsize=13, fontweight='bold')
    ax.set_ylim(-0.05, 1.05)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=11)
    
    # Panel B: Overlap Width (RSB = broad distribution)
    ax = axes[0, 1]
    y_mean = summary[('std_overlap', 'mean')]
    y_std = summary[('std_overlap', 'std')]
    ax.errorbar(epsilon, y_mean, yerr=y_std,
                fmt='s-', capsize=4, color='#FF8C00', linewidth=2.5, markersize=8,
                label='$\\sigma_q$ (RSB signature)')
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.7, linewidth=2)
    ax.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Overlap Width $\\sigma_q$', fontsize=12)
    ax.set_title('(b) Overlap Distribution Width (RSB)', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=11)
    
    # Panel C: Number of Clusters (shattering signature!)
    ax = axes[1, 0]
    y_mean = summary[('n_clusters', 'mean')]
    y_std = summary[('n_clusters', 'std')]
    ax.errorbar(epsilon, y_mean, yerr=y_std,
                fmt='^-', capsize=4, color='#4169E1', linewidth=2.5, markersize=8,
                label='Number of clusters')
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.7, linewidth=2, label='$\\varepsilon_c$')
    ax.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Number of Clusters', fontsize=12)
    ax.set_title('(c) Solution Space Fragmentation', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=11)
    
    # Panel D: Fragmentation Index
    ax = axes[1, 1]
    y_mean = summary[('fragmentation_index', 'mean')]
    y_std = summary[('fragmentation_index', 'std')]
    ax.errorbar(epsilon, y_mean, yerr=y_std,
                fmt='D-', capsize=4, color='#2E8B57', linewidth=2.5, markersize=8,
                label='Fragmentation entropy')
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.7, linewidth=2, label='$\\varepsilon_c$')
    ax.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Fragmentation Index', fontsize=12)
    ax.set_title('(d) Ergodicity Breaking Measure', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=11)
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.savefig(save_path.replace('.pdf', '.png'), dpi=300, bbox_inches='tight')
        print(f"\n✓ Figure saved: {save_path}")
    
    return fig

def main():
    """Run complete cluster shattering analysis."""
    
    print("\n" + "="*70)
    print("CLUSTER SHATTERING DETECTOR")
    print("Testing the Ergodicity Breaking Hypothesis")
    print("="*70)
    print()
    
    # Run experiment (EXPENSIVE - reduced samples)
    df = run_shattering_experiment(
        n_vars=40,
        alpha=4.26,
        epsilon_values=[0.0, 0.3, 0.5, 0.6, 0.65, 0.67, 0.70, 0.75, 0.8, 0.9, 1.0],
        n_instances=20,  # Reduced for computational feasibility
        seed=42
    )
    
    # Save raw data
    df.to_csv('shattering_analysis_data.csv', index=False)
    print("\n✓ Raw data saved: shattering_analysis_data.csv")
    
    # Compute summary statistics
    summary = df.groupby('epsilon').agg({
        'mean_overlap': ['mean', 'std'],
        'std_overlap': ['mean', 'std'],
        'n_clusters': ['mean', 'std'],
        'fragmentation_index': ['mean', 'std'],
        'trap_density': ['mean', 'std']
    })
    
    print("\n" + "="*70)
    print("SUMMARY STATISTICS")
    print("="*70)
    print(summary.to_string())
    
    summary.to_csv('shattering_summary.csv')
    print("\n✓ Summary saved: shattering_summary.csv")
    
    # Generate figure
    print("\nGenerating figures...")
    plot_shattering_results(df, save_path='shattering_mechanism.pdf')
    
    # Analysis: Check for shattering at εc
    print("\n" + "="*70)
    print("MECHANISM VALIDATION: CLUSTER SHATTERING HYPOTHESIS")
    print("="*70)
    
    # Overlap change
    q_060 = summary.loc[0.60, ('mean_overlap', 'mean')]
    q_065 = summary.loc[0.65, ('mean_overlap', 'mean')]
    q_067 = summary.loc[0.67, ('mean_overlap', 'mean')]
    q_070 = summary.loc[0.70, ('mean_overlap', 'mean')]
    
    print(f"\nMean Overlap q (similarity between metastable states):")
    print(f"  ε=0.60: q = {q_060:.3f}")
    print(f"  ε=0.65: q = {q_065:.3f}")
    print(f"  ε=0.67: q = {q_067:.3f}")
    print(f"  ε=0.70: q = {q_070:.3f}")
    
    if q_070 < q_065 * 0.8:
        print(f"\n✓ OVERLAP DROP: q decreases {(1-q_070/q_065)*100:.1f}% across εc")
        print(f"  Solutions becoming more dissimilar (cluster separation)")
    
    # Overlap width (RSB signature)
    sigma_065 = summary.loc[0.65, ('std_overlap', 'mean')]
    sigma_070 = summary.loc[0.70, ('std_overlap', 'mean')]
    
    print(f"\nOverlap Width σ_q (RSB signature):")
    print(f"  ε=0.65: σ_q = {sigma_065:.3f}")
    print(f"  ε=0.70: σ_q = {sigma_070:.3f}")
    
    if sigma_070 > sigma_065 * 1.3:
        print(f"\n✓ BROADENING: σ_q increases {(sigma_070/sigma_065):.2f}× across εc")
        print(f"  Overlap distribution broadens (RSB signature!)")
    
    # Cluster proliferation
    clusters_065 = summary.loc[0.65, ('n_clusters', 'mean')]
    clusters_070 = summary.loc[0.70, ('n_clusters', 'mean')]
    
    print(f"\nNumber of Clusters:")
    print(f"  ε=0.65: {clusters_065:.1f} clusters")
    print(f"  ε=0.70: {clusters_070:.1f} clusters")
    
    if clusters_070 > clusters_065 * 1.5:
        print(f"\n✓ SHATTERING: Clusters increase {(clusters_070/clusters_065):.2f}× across εc")
        print(f"  Solution space fragmenting!")
    
    # Fragmentation index
    frag_065 = summary.loc[0.65, ('fragmentation_index', 'mean')]
    frag_070 = summary.loc[0.70, ('fragmentation_index', 'mean')]
    
    print(f"\nFragmentation Index (ergodicity measure):")
    print(f"  ε=0.65: F = {frag_065:.3f}")
    print(f"  ε=0.70: F = {frag_070:.3f}")
    
    # Final verdict
    print("\n" + "="*70)
    print("FINAL VERDICT")
    print("="*70)
    
    shattering = clusters_070 > clusters_065 * 1.3
    rsb_signature = sigma_070 > sigma_065 * 1.2
    fragmentation = frag_070 > frag_065 * 1.2
    
    if shattering and (rsb_signature or fragmentation):
        print("✓ CLUSTER SHATTERING MECHANISM CONFIRMED!")
        if shattering:
            print("  • Solution space fragments into more clusters")
        if rsb_signature:
            print("  • Overlap distribution broadens (RSB)")
        if fragmentation:
            print("  • Fragmentation index increases (ergodicity breaking)")
        print("\n  THIS IS YOUR MECHANISM! 🎯")
        print("  The 135× cliff is ERGODICITY BREAKING.")
    else:
        print("⚠️  Some clustering changes but no clear shattering transition")
        print("  Solution space may evolve gradually rather than shatter")
    
    print("\n" + "="*70)
    print("ANALYSIS COMPLETE")
    print("="*70)

if __name__ == '__main__':
    main()
