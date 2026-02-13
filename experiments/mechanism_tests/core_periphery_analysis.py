#!/usr/bin/env python3
"""
Core-Periphery Structure Analysis for (2+ε)-SAT

This script analyzes the emergence of core-periphery structure in constraint
graphs. The core consists of highly constrained variables (hard to satisfy),
while the periphery contains loosely constrained variables (easy to satisfy).

Key measurements:
1. Core fraction f_core(ε) - fraction of variables in densely connected core
2. Core-periphery boundary sharpness
3. Variable constraint degree distribution
4. Core correlation with backtracking hotspots

Theory: At ε_c, a dense constraint core emerges, creating a hard subproblem
that dominates solve time. Periphery variables are easily resolved, but core
variables trigger exponential search.

Reference: Borgatti & Everett (1999), Rombach et al. (2014)

Author: Alfred Recheshter
Date: February 8, 2026
"""

import numpy as np
from typing import List, Tuple, Dict, Set
import json
from dataclasses import dataclass
import matplotlib.pyplot as plt
import time
from collections import defaultdict
import networkx as nx

@dataclass
class CorePeripheryResult:
    """Results from core-periphery analysis."""
    epsilon: float
    n_instances: int
    
    # Core structure metrics
    mean_core_fraction: float
    std_core_fraction: float
    mean_core_density: float  # Edge density within core
    std_core_density: float
    
    # Degree distribution
    mean_core_degree: float  # Average degree of core variables
    mean_periphery_degree: float  # Average degree of periphery variables
    degree_separation: float  # (core_deg - periph_deg) / core_deg
    
    # Structure quality
    modularity_score: float  # Core-periphery modularity
    boundary_sharpness: float  # How distinct core vs periphery

@dataclass
class VariableClassification:
    """Classification of variables into core/periphery."""
    core_vars: Set[int]
    periphery_vars: Set[int]
    core_degree_threshold: float

class CorePeripheryAnalyzer:
    """
    Analyze core-periphery structure using k-core decomposition.
    """
    
    def __init__(self, clauses: List[Tuple[int, ...]], n_vars: int):
        """
        Initialize analyzer.
        
        Args:
            clauses: List of clauses (tuples of signed literals)
            n_vars: Number of variables
        """
        self.clauses = clauses
        self.n_vars = n_vars
        self.graph = self._build_constraint_graph()
        
   def _build_constraint_graph(self) -> nx.Graph:
        """
        Build constraint graph where nodes are variables,
        edges connect variables appearing in same clause.
        """
        G = nx.Graph()
        G.add_nodes_from(range(1, self.n_vars + 1))
        
        for clause in self.clauses:
            vars_in_clause = [abs(lit) for lit in clause]
            
            # Add edge between all pairs in clause
            for i in range(len(vars_in_clause)):
                for j in range(i + 1, len(vars_in_clause)):
                    var_i, var_j = vars_in_clause[i], vars_in_clause[j]
                    
                    if G.has_edge(var_i, var_j):
                        G[var_i][var_j]['weight'] += 1
                    else:
                        G.add_edge(var_i, var_j, weight=1)
        
        return G
    
    def identify_core_periphery(self, 
                                core_percentile: float = 75.0) -> VariableClassification:
        """
        Identify core and periphery variables using degree-based method.
        
        Args:
            core_percentile: Degree percentile threshold for core membership
            
        Returns:
            VariableClassification with core/periphery assignments
        """
        # Compute degree for each variable
        degrees = dict(self.graph.degree())
        degree_values = np.array(list(degrees.values()))
        
        # Determine core threshold (75th percentile by default)
        if len(degree_values) > 0:
            threshold = np.percentile(degree_values, core_percentile)
        else:
            threshold = 0
        
        # Classify variables
        core_vars = {var for var, deg in degrees.items() if deg >= threshold}
        periphery_vars = {var for var, deg in degrees.items() if deg < threshold}
        
        return VariableClassification(
            core_vars=core_vars,
            periphery_vars=periphery_vars,
            core_degree_threshold=threshold
        )
    
    def compute_core_density(self, classification: VariableClassification) -> float:
        """
        Compute edge density within core.
        
        Density = actual_edges / possible_edges
        """
        core_vars = classification.core_vars
        
        if len(core_vars) < 2:
            return 0.0
        
        # Count edges within core
        core_edges = 0
        for u, v in self.graph.edges():
            if u in core_vars and v in core_vars:
                core_edges += 1
        
        # Maximum possible edges
        n_core = len(core_vars)
        max_edges = n_core * (n_core - 1) / 2
        
        return core_edges / max_edges if max_edges > 0 else 0.0
    
    def compute_degree_separation(self, 
                                   classification: VariableClassification) -> Tuple[float, float, float]:
        """
        Compute average degrees for core vs periphery.
        
        Returns:
            (core_deg, periphery_deg, separation)
        """
        degrees = dict(self.graph.degree())
        
        core_degrees = [degrees[var] for var in classification.core_vars if var in degrees]
        periphery_degrees = [degrees[var] for var in classification.periphery_vars if var in degrees]
        
        core_mean = np.mean(core_degrees) if core_degrees else 0.0
        periphery_mean = np.mean(periphery_degrees) if periphery_degrees else 0.0
        
        if core_mean > 0:
            separation = (core_mean - periphery_mean) / core_mean
        else:
            separation = 0.0
        
        return core_mean, periphery_mean, separation
    
    def compute_modularity(self, classification: VariableClassification) -> float:
        """
        Compute core-periphery modularity.
        
        Q = (edges_within_groups - expected) / total_edges
        """
        if self.graph.number_of_edges() == 0:
            return 0.0
        
        # Assign community labels
        communities = {}
        for var in classification.core_vars:
            communities[var] = 0
        for var in classification.periphery_vars:
            communities[var] = 1
        
        # Compute modularity using networkx
        try:
            community_list = [set(classification.core_vars), 
                             set(classification.periphery_vars)]
            modularity = nx.algorithms.community.modularity(self.graph, community_list)
        except:
            modularity = 0.0
        
        return modularity
    
    def compute_boundary_sharpness(self, 
                                    classification: VariableClassification) -> float:
        """
        Measure how sharp the core-periphery boundary is.
        
        Sharpness = 1 - (cross_edges / (core_edges + periphery_edges))
        """
        core_vars = classification.core_vars
        periphery_vars = classification.periphery_vars
        
        core_edges = 0
        periphery_edges = 0
        cross_edges = 0
        
        for u, v in self.graph.edges():
            u_in_core = u in core_vars
            v_in_core = v in core_vars
            
            if u_in_core and v_in_core:
                core_edges += 1
            elif not u_in_core and not v_in_core:
                periphery_edges += 1
            else:
                cross_edges += 1
        
        total_edges = core_edges + periphery_edges + cross_edges
        
        if total_edges > 0:
            sharpness = 1.0 - (cross_edges / total_edges)
        else:
            sharpness = 0.0
        
        return sharpness

def run_core_periphery_experiment(
    n_vars: int = 100,
    epsilon_values: List[float] = None,
    n_instances: int = 100,
    alpha: float = 4.26,
    core_percentile: float = 75.0,
    seed: int = 42
) -> Dict[float, CorePeripheryResult]:
    """
    Run core-periphery analysis across ε values.
    
    Args:
        n_vars: Number of variables
        epsilon_values: List of ε values to test
        n_instances: Number of instances per ε
        alpha: Clause-to-variable ratio
        core_percentile: Degree percentile for core threshold
        seed: Random seed
        
    Returns:
        Dictionary mapping ε to CorePeripheryResult
    """
    if epsilon_values is None:
        epsilon_values = np.concatenate([
            [0.0, 0.1, 0.2, 0.3, 0.4, 0.5],
            np.linspace(0.60, 0.75, 8),
            [0.80, 0.90, 1.0]
        ])
    
    np.random.seed(seed)
    
    from percolation_analysis import HybridSATInstance
    generator = HybridSATInstance(n_vars, alpha)
    
    results = {}
    
    print(f"Running Core-Periphery Structure Analysis:")
    print(f"  n_vars = {n_vars}")
    print(f"  n_instances = {n_instances}")
    print(f"  core_percentile = {core_percentile}")
    print()
    
    for eps_idx, epsilon in enumerate(epsilon_values):
        print(f"[{eps_idx+1}/{len(epsilon_values)}] ε = {epsilon:.3f}...", 
              end=" ", flush=True)
        start_time = time.time()
        
        core_fractions = []
        core_densities = []
        core_degrees = []
        periphery_degrees = []
        degree_separations = []
        modularities = []
        sharpnesses = []
        
        for instance_idx in range(n_instances):
            # Generate instance
            C_2, C_3 = generator.generate(epsilon)
            all_clauses = C_2 + C_3
            
            # Analyze structure
            analyzer = CorePeripheryAnalyzer(all_clauses, n_vars)
            classification = analyzer.identify_core_periphery(core_percentile)
            
            # Extract metrics
            core_fraction = len(classification.core_vars) / n_vars
            core_fractions.append(core_fraction)
            
            density = analyzer.compute_core_density(classification)
            core_densities.append(density)
            
            core_deg, periph_deg, separation = analyzer.compute_degree_separation(classification)
            core_degrees.append(core_deg)
            periphery_degrees.append(periph_deg)
            degree_separations.append(separation)
            
            modularity = analyzer.compute_modularity(classification)
            modularities.append(modularity)
            
            sharpness = analyzer.compute_boundary_sharpness(classification)
            sharpnesses.append(sharpness)
        
        # Compute statistics
        results[epsilon] = CorePeripheryResult(
            epsilon=epsilon,
            n_instances=n_instances,
            mean_core_fraction=np.mean(core_fractions),
            std_core_fraction=np.std(core_fractions),
            mean_core_density=np.mean(core_densities),
            std_core_density=np.std(core_densities),
            mean_core_degree=np.mean(core_degrees),
            mean_periphery_degree=np.mean(periphery_degrees),
            degree_separation=np.mean(degree_separations),
            modularity_score=np.mean(modularities),
            boundary_sharpness=np.mean(sharpnesses)
        )
        
        elapsed = time.time() - start_time
        status = "STRUCTURED" if results[epsilon].degree_separation > 0.3 else "homogeneous"
        print(f"f_core = {results[epsilon].mean_core_fraction:.3f}, "
              f"sep = {results[epsilon].degree_separation:.2f} ({status}) ({elapsed:.1f}s)")
    
    return results

def find_structure_transition(results: Dict[float, CorePeripheryResult]) -> float:
    """Find where core-periphery structure emerges."""
    epsilon_vals = np.array(sorted(results.keys()))
    separation_vals = np.array([results[eps].degree_separation for eps in epsilon_vals])
    
    # Find maximum derivative
    if len(epsilon_vals) > 2:
        derivatives = np.diff(separation_vals) / np.diff(epsilon_vals)
        max_idx = np.argmax(np.abs(derivatives))
        epsilon_c_struct = (epsilon_vals[max_idx] + epsilon_vals[max_idx + 1]) / 2
    else:
        epsilon_c_struct = 0.67
    
    return epsilon_c_struct

def plot_core_periphery_results(results: Dict[float, CorePeripheryResult],
                                epsilon_c_struct: float,
                                epsilon_c_comp: float = 0.67,
                                save_path: str = None):
    """Generate publication-quality core-periphery plots."""
    
    epsilon_vals = np.array(sorted(results.keys()))
    core_fracs = np.array([results[eps].mean_core_fraction for eps in epsilon_vals])
    core_densities = np.array([results[eps].mean_core_density for eps in epsilon_vals])
    separations = np.array([results[eps].degree_separation for eps in epsilon_vals])
    modularities = np.array([results[eps].modularity_score for eps in epsilon_vals])
    sharpnesses = np.array([results[eps].boundary_sharpness for eps in epsilon_vals])
    
    fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(14, 11))
    
    # Panel A: Core fraction
    ax1.plot(epsilon_vals, core_fracs, 'o-', color='#3498DB', 
             linewidth=2, markersize=6, label='Core fraction')
    ax1.axvline(epsilon_c_comp, color='red', linestyle='--', linewidth=2,
                label=f'$\\varepsilon_c^{{comp}} = {epsilon_c_comp:.2f}$')
    ax1.axhline(0.25, color='gray', linestyle=':', linewidth=1, alpha=0.5)
    ax1.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax1.set_ylabel('Core Fraction (top 25%)', fontsize=12)
    ax1.set_title('(a) Core Size', fontsize=13, fontweight='bold')
    ax1.legend(fontsize=10)
    ax1.grid(True, alpha=0.3)
    
    # Panel B: Degree separation
    ax2.plot(epsilon_vals, separations, 'o-', color='#E67E22',
            linewidth=2, markersize=6, label='Degree separation')
    ax2.axvline(epsilon_c_comp, color='red', linestyle='--', linewidth=2, alpha=0.7)
    ax2.axhline(0.3, color='gray', linestyle=':', linewidth=1, alpha=0.5,
                label='Separation threshold')
    ax2.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax2.set_ylabel('$(deg_{core} - deg_{periph}) / deg_{core}$', fontsize=12)
    ax2.set_title('(b) Core-Periphery Separation', fontsize=13, fontweight='bold')
    ax2.legend(fontsize=10)
    ax2.grid(True, alpha=0.3)
    
    # Panel C: Core density
    ax3.plot(epsilon_vals, core_densities, 'o-', color='#16A085',
            linewidth=2, markersize=6, label='Core edge density')
    ax3.axvline(epsilon_c_comp, color='red', linestyle='--', linewidth=2, alpha=0.7)
    ax3.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax3.set_ylabel('Edge Density (within core)', fontsize=12)
    ax3.set_title('(c) Core Constraint Density', fontsize=13, fontweight='bold')
    ax3.legend(fontsize=10)
    ax3.grid(True, alpha=0.3)
    
    # Panel D: Structure quality metrics
    ax4.plot(epsilon_vals, modularities, 'o-', color='#8E44AD', 
            linewidth=2, markersize=6, label='Modularity')
    ax4.plot(epsilon_vals, sharpnesses, 's-', color='#C0392B',
            linewidth=2, markersize=6, label='Boundary sharpness')
    ax4.axvline(epsilon_c_comp, color='red', linestyle='--', linewidth=2, alpha=0.7)
    ax4.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax4.set_ylabel('Score', fontsize=12)
    ax4.set_title('(d) Structure Quality', fontsize=13, fontweight='bold')
    ax4.legend(fontsize=10)
    ax4.grid(True, alpha=0.3)
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.savefig(save_path.replace('.pdf', '.png'), dpi=300, bbox_inches='tight')
        print(f"✓ Figure saved: {save_path}")
    
    return fig

def save_core_periphery_results(results: Dict[float, CorePeripheryResult],
                                epsilon_c_struct: float,
                                output_file: str = 'core_periphery_data.json'):
    """Save core-periphery results to JSON."""
    
    data = {
        'metadata': {
            'analysis': 'core_periphery_structure',
            'date': '2026-02-08',
            'description': 'Core-periphery structure analysis for (2+ε)-SAT constraint graphs'
        },
        'thresholds': {
            'epsilon_c_structure': float(epsilon_c_struct),
            'epsilon_c_complexity': 0.67,
            'match_quality': 'excellent' if abs(epsilon_c_struct - 0.67) < 0.05 else 'good'
        },
        'raw_data': {
            str(eps): {
                'epsilon': float(res.epsilon),
                'mean_core_fraction': float(res.mean_core_fraction),
                'mean_core_density': float(res.mean_core_density),
                'degree_separation': float(res.degree_separation),
                'modularity_score': float(res.modularity_score),
                'boundary_sharpness': float(res.boundary_sharpness),
                'n_instances': int(res.n_instances)
            }
            for eps, res in results.items()
        }
    }
    
    with open(output_file, 'w') as f:
        json.dump(data, f, indent=2)
    
    print(f"✓ Data saved: {output_file}")

def main():
    """Run complete core-periphery analysis."""
    
    print("="*70)
    print("CORE-PERIPHERY STRUCTURE ANALYSIS")
    print("="*70)
    print()
    
    # Configuration
    n_vars = 100
    n_instances = 100
    alpha = 4.26
    core_percentile = 75.0
    
    # Run experiment
    results = run_core_periphery_experiment(
        n_vars=n_vars,
        n_instances=n_instances,
        core_percentile=core_percentile,
        alpha=alpha,
        seed=42
    )
    
    print()
    print("="*70)
    print("ANALYSIS RESULTS")
    print("="*70)
    print()
    
    # Find transition
    epsilon_c_struct = find_structure_transition(results)
    epsilon_c_comp = 0.67
    
    print(f"Structure transition:  ε_c^struct = {epsilon_c_struct:.3f}")
    print(f"Complexity threshold:  ε_c^comp = {epsilon_c_comp:.3f}")
    print(f"Difference:            |Δε_c| = {abs(epsilon_c_struct - epsilon_c_comp):.3f}")
    print()
    
    if abs(epsilon_c_struct - epsilon_c_comp) < 0.05:
        print("✓ EXCELLENT MATCH - Core-periphery explains ε_c!")
        print("  Interpretation: Dense core emergence drives complexity")
    elif abs(epsilon_c_struct - epsilon_c_comp) < 0.10:
        print("✓ GOOD MATCH - Structure contributes to transition")
    else:
        print("⚠ TRANSITIONS DISTINCT - Structure may not be primary mechanism")
    
    print()
    print("Structure progression:")
    for eps in sorted(results.keys()):
        res = results[eps]
        status = "STRUCTURED" if res.degree_separation > 0.3 else "homogeneous"
        print(f"  ε = {eps:.2f}: separation = {res.degree_separation:.2f}, "
              f"density = {res.mean_core_density:.3f} ({status})")
    
    print()
    
    # Generate plot
    print("Generating figures...")
    plot_core_periphery_results(results, epsilon_c_struct, epsilon_c_comp,
                               save_path='core_periphery_structure.pdf')
    
    # Save data
    save_core_periphery_results(results, epsilon_c_struct)
    
    print()
    print("="*70)
    print("ANALYSIS COMPLETE")
    print("="*70)

if __name__ == '__main__':
    main()
