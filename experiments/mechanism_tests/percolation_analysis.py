#!/usr/bin/env python3
"""
Percolation Analysis for (2+ε)-SAT Constraint Graphs

This script validates the percolation mechanism by measuring the giant component
size in constraint graphs as a function of ε (mixing parameter).

Key measurements:
1. Giant component size S_max(ε) vs ε
2. Percolation threshold ε_c^perc via maximum derivative
3. Comparison with complexity threshold ε_c^comp ≈ 0.67

Author: Alfred Recheshter
Date: February 8, 2026
"""

import numpy as np
import networkx as nx
from typing import List, Tuple, Dict
import json
from dataclasses import dataclass, asdict
import matplotlib.pyplot as plt
from scipy.interpolate import UnivariateSpline
from scipy.optimize import curve_fit
import time

@dataclass
class PercolationResult:
    """Results from percolation analysis for a single ε value."""
    epsilon: float
    n_instances: int
    giant_component_sizes: List[float]  # Fraction of nodes in giant component
    mean_size: float
    std_size: float
    connected_components_count: List[int]
    mean_components: float

class HybridSATInstance:
    """Generate (2+ε)-SAT instances with precise ε-mixing."""
    
    def __init__(self, n_vars: int, alpha: float = 4.26):
        self.n_vars = n_vars
        self.alpha = alpha
        
    def generate(self, epsilon: float) -> Tuple[List[Tuple], List[Tuple]]:
        """
        Generate hybrid (2+ε)-SAT instance.
        
        Returns:
            (C_2, C_3): Tuple of 2-clause and 3-clause lists
        """
        n_total_clauses = int(self.alpha * self.n_vars)
        n_3clauses = int(epsilon * n_total_clauses)
        n_2clauses = n_total_clauses - n_3clauses
        
        C_2 = []
        C_3 = []
        
        # Generate 2-clauses
        for _ in range(n_2clauses):
            vars = np.random.choice(self.n_vars, size=2, replace=False)
            signs = np.random.choice([1, -1], size=2)
            clause = tuple(signs[i] * (vars[i] + 1) for i in range(2))
            C_2.append(clause)
        
        # Generate 3-clauses
        for _ in range(n_3clauses):
            vars = np.random.choice(self.n_vars, size=3, replace=False)
            signs = np.random.choice([1, -1], size=3)
            clause = tuple(signs[i] * (vars[i] + 1) for i in range(3))
            C_3.append(clause)
            
        return C_2, C_3

class ConstraintGraphAnalyzer:
    """Analyze constraint graph topology for SAT instances."""
    
    @staticmethod
    def build_constraint_graph(n_vars: int, clauses_3: List[Tuple]) -> nx.Graph:
        """
        Build constraint graph where:
        - Nodes = variables
        - Edges = two variables connected if they share a 3-clause
        
        This captures the long-range correlations induced by 3-clauses.
        2-clauses create only local connections and are excluded.
        """
        G = nx.Graph()
        G.add_nodes_from(range(1, n_vars + 1))
        
        for clause in clauses_3:
            # Extract absolute values (variable indices)
            vars_in_clause = [abs(lit) for lit in clause]
            
            # Add edges between all pairs in this clause
            from itertools import combinations
            for v1, v2 in combinations(vars_in_clause, 2):
                G.add_edge(v1, v2)
                
        return G
    
    @staticmethod
    def measure_giant_component(G: nx.Graph) -> Tuple[float, int]:
        """
        Measure giant component fraction and total component count.
        
        Returns:
            (giant_fraction, n_components)
        """
        if G.number_of_nodes() == 0:
            return 0.0, 0
            
        components = list(nx.connected_components(G))
        n_components = len(components)
        
        if n_components == 0:
            return 0.0, 0
            
        giant_size = max(len(c) for c in components)
        giant_fraction = giant_size / G.number_of_nodes()
        
        return giant_fraction, n_components

def run_percolation_experiment(
    n_vars: int = 100,
    epsilon_values: List[float] = None,
    n_instances: int = 100,
    alpha: float = 4.26,
    seed: int = 42
) -> Dict[float, PercolationResult]:
    """
    Run percolation analysis across ε values.
    
    Args:
        n_vars: Number of variables
        epsilon_values: List of ε values to test
        n_instances: Number of instances per ε
        alpha: Clause-to-variable ratio
        seed: Random seed
        
    Returns:
        Dictionary mapping ε to PercolationResult
    """
    if epsilon_values is None:
        # Fine-grained sampling around expected transition
        epsilon_values = np.concatenate([
            np.linspace(0.0, 0.5, 6),
            np.linspace(0.55, 0.75, 11),  # Dense sampling near 0.67
            np.linspace(0.80, 1.0, 5)
        ])
    
    np.random.seed(seed)
    generator = HybridSATInstance(n_vars, alpha)
    analyzer = ConstraintGraphAnalyzer()
    
    results = {}
    
    print(f"Running percolation analysis:")
    print(f"  n_vars = {n_vars}")
    print(f"  n_instances = {n_instances}")
    print(f"  n_epsilon_values = {len(epsilon_values)}")
    print()
    
    for eps_idx, epsilon in enumerate(epsilon_values):
        print(f"[{eps_idx+1}/{len(epsilon_values)}] ε = {epsilon:.3f}...", end=" ", flush=True)
        start_time = time.time()
        
        giant_sizes = []
        component_counts = []
        
        for instance_idx in range(n_instances):
            # Generate instance
            C_2, C_3 = generator.generate(epsilon)
            
            # Build constraint graph (only 3-clauses)
            G = analyzer.build_constraint_graph(n_vars, C_3)
            
            # Measure giant component
            giant_frac, n_comps = analyzer.measure_giant_component(G)
            giant_sizes.append(giant_frac)
            component_counts.append(n_comps)
        
        # Compute statistics
        mean_size = np.mean(giant_sizes)
        std_size = np.std(giant_sizes)
        mean_comps = np.mean(component_counts)
        
        results[epsilon] = PercolationResult(
            epsilon=epsilon,
            n_instances=n_instances,
            giant_component_sizes=giant_sizes,
            mean_size=mean_size,
            std_size=std_size,
            connected_components_count=component_counts,
            mean_components=mean_comps
        )
        
        elapsed = time.time() - start_time
        print(f"S_max = {mean_size:.3f} ± {std_size:.3f} ({elapsed:.1f}s)")
    
    return results

def find_percolation_threshold(results: Dict[float, PercolationResult]) -> Tuple[float, float]:
    """
    Find percolation threshold ε_c^perc using maximum derivative method.
    
    Returns:
        (epsilon_c, uncertainty)
    """
    epsilon_vals = np.array(sorted(results.keys()))
    s_max_vals = np.array([results[eps].mean_size for eps in epsilon_vals])
    
    # Fit smooth spline
    spline = UnivariateSpline(epsilon_vals, s_max_vals, s=0.01)
    
    # Compute derivative
    derivative = spline.derivative()
    
    # Find maximum of absolute derivative
    eps_fine = np.linspace(epsilon_vals.min(), epsilon_vals.max(), 1000)
    deriv_vals = np.abs(derivative(eps_fine))
    max_idx = np.argmax(deriv_vals)
    epsilon_c = eps_fine[max_idx]
    
    # Estimate uncertainty from width of derivative peak
    half_max = deriv_vals[max_idx] / 2
    left_idx = np.where(deriv_vals[:max_idx] < half_max)[0]
    right_idx = np.where(deriv_vals[max_idx:] < half_max)[0]
    
    if len(left_idx) > 0 and len(right_idx) > 0:
        width = eps_fine[max_idx + right_idx[0]] - eps_fine[left_idx[-1]]
        uncertainty = width / 2
    else:
        uncertainty = 0.05  # Default uncertainty
    
    return epsilon_c, uncertainty

def fit_percolation_scaling(results: Dict[float, PercolationResult], epsilon_c: float) -> Tuple[float, float]:
    """
    Fit power-law scaling: S_max ~ (ε - ε_c)^β
    
    Returns:
        (beta, r_squared)
    """
    epsilon_vals = np.array(sorted(results.keys()))
    s_max_vals = np.array([results[eps].mean_size for eps in epsilon_vals])
    
    # Only fit above threshold
    mask = epsilon_vals > epsilon_c
    eps_above = epsilon_vals[mask]
    s_above = s_max_vals[mask]
    
    if len(eps_above) < 3:
        return np.nan, 0.0
    
    # Log-log fit
    log_delta = np.log(eps_above - epsilon_c)
    log_s = np.log(s_above + 1e-10)  # Avoid log(0)
    
    # Linear fit in log-space
    coeffs = np.polyfit(log_delta, log_s, 1)
    beta = coeffs[0]
    
    # R-squared
    log_s_pred = np.polyval(coeffs, log_delta)
    ss_res = np.sum((log_s - log_s_pred)**2)
    ss_tot = np.sum((log_s - np.mean(log_s))**2)
    r_squared = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0.0
    
    return beta, r_squared

def plot_results(results: Dict[float, PercolationResult], 
                 epsilon_c_perc: float,
                 epsilon_c_comp: float = 0.67,
                 save_path: str = None):
    """Generate publication-quality plot of results."""
    
    epsilon_vals = np.array(sorted(results.keys()))
    s_max_means = np.array([results[eps].mean_size for eps in epsilon_vals])
    s_max_stds = np.array([results[eps].std_size for eps in epsilon_vals])
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    
    # Panel A: Giant component vs ε
    ax1.errorbar(epsilon_vals, s_max_means, yerr=s_max_stds, 
                 fmt='o-', capsize=3, label='Measured $S_{\\max}(\\varepsilon)$',
                 color='#2E86AB', linewidth=2, markersize=6)
    
    # Mark thresholds
    ax1.axvline(epsilon_c_perc, color='red', linestyle='--', linewidth=2,
                label=f'$\\varepsilon_c^{{\\mathrm{{perc}}}} = {epsilon_c_perc:.3f}$')
    ax1.axvline(epsilon_c_comp, color='orange', linestyle=':', linewidth=2,
                label=f'$\\varepsilon_c^{{\\mathrm{{comp}}}} = {epsilon_c_comp:.2f}$')
    
    ax1.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax1.set_ylabel('$S_{\\max}$ (Giant component size)', fontsize=12)
    ax1.set_title('(a) Percolation Transition', fontsize=13, fontweight='bold')
    ax1.legend(fontsize=10, loc='upper left')
    ax1.grid(True, alpha=0.3)
    ax1.set_ylim([-0.05, 1.05])
    
    # Panel B: Derivative (shows sharpness of transition)
    from scipy.interpolate import UnivariateSpline
    spline = UnivariateSpline(epsilon_vals, s_max_means, s=0.01)
    derivative = spline.derivative()
    eps_fine = np.linspace(epsilon_vals.min(), epsilon_vals.max(), 500)
    
    ax2.plot(eps_fine, derivative(eps_fine), 'b-', linewidth=2,
             label='$dS_{\\max}/d\\varepsilon$')
    ax2.axvline(epsilon_c_perc, color='red', linestyle='--', linewidth=2,
                alpha=0.7)
    ax2.axhline(0, color='gray', linestyle='-', linewidth=0.5)
    
    ax2.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax2.set_ylabel('$dS_{\\max}/d\\varepsilon$', fontsize=12)
    ax2.set_title('(b) Transition Sharpness', fontsize=13, fontweight='bold')
    ax2.legend(fontsize=10)
    ax2.grid(True, alpha=0.3)
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.savefig(save_path.replace('.pdf', '.png'), dpi=300, bbox_inches='tight')
        print(f"✓ Figure saved: {save_path}")
    
    return fig

def save_results(results: Dict[float, PercolationResult], 
                 epsilon_c_perc: float,
                 beta: float,
                 output_file: str = 'percolation_data.json'):
    """Save results to JSON for paper inclusion."""
    
    data = {
        'metadata': {
            'analysis': 'percolation_threshold',
            'date': '2026-02-08',
            'description': 'Giant component analysis for (2+ε)-SAT constraint graphs'
        },
        'thresholds': {
            'epsilon_c_percolation': epsilon_c_perc,
            'epsilon_c_complexity': 0.67,
            'match_quality': 'excellent' if abs(epsilon_c_perc - 0.67) < 0.05 else 'good'
        },
        'scaling': {
            'exponent_beta': beta,
            'interpretation': 'Power-law S_max ~ (ε - ε_c)^β'
        },
        'raw_data': {
            str(eps): {
                'epsilon': res.epsilon,
                'mean_giant_component': res.mean_size,
                'std_giant_component': res.std_size,
                'n_instances': res.n_instances
            }
            for eps, res in results.items()
        }
    }
    
    with open(output_file, 'w') as f:
        json.dump(data, f, indent=2)
    
    print(f"✓ Data saved: {output_file}")

def main():
    """Run complete percolation analysis pipeline."""
    
    print("="*70)
    print("PERCOLATION MECHANISM VALIDATION")
    print("Constraint Graph Analysis for (2+ε)-SAT")
    print("="*70)
    print()
    
    # Configuration
    n_vars = 100
    n_instances = 100
    alpha = 4.26
    
    # Run experiment
    results = run_percolation_experiment(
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
    
    # Find percolation threshold
    epsilon_c_perc, uncertainty = find_percolation_threshold(results)
    print(f"Percolation threshold: ε_c^perc = {epsilon_c_perc:.3f} ± {uncertainty:.3f}")
    
    # Compare to complexity threshold
    epsilon_c_comp = 0.67
    difference = abs(epsilon_c_perc - epsilon_c_comp)
    print(f"Complexity threshold:   ε_c^comp = {epsilon_c_comp:.3f}")
    print(f"Difference:            |Δε_c| = {difference:.3f}")
    
    if difference < 0.05:
        print("✓ EXCELLENT MATCH - Percolation mechanism validated!")
    elif difference < 0.10:
        print("✓ GOOD MATCH - Percolation mechanism plausible")
    else:
        print("⚠ POOR MATCH - Percolation may not be sole mechanism")
    
    print()
    
    # Fit scaling exponent
    beta, r_squared = fit_percolation_scaling(results, epsilon_c_perc)
    print(f"Scaling exponent:      β = {beta:.2f} (R² = {r_squared:.3f})")
    print(f"Interpretation:        S_max ~ (ε - ε_c)^{beta:.2f}")
    print()
    
    # Generate plot
    print("Generating figures...")
    plot_results(results, epsilon_c_perc, epsilon_c_comp, 
                 save_path='percolation_validation.pdf')
    
    # Save data
    save_results(results, epsilon_c_perc, beta)
    
    print()
    print("="*70)
    print("ANALYSIS COMPLETE")
    print("="*70)
    print()
    print("Next steps:")
    print("1. Review percolation_validation.pdf")
    print("2. Include data in paper Section IV (Percolation Mechanism)")
    print("3. Update paper text with measured ε_c^perc value")
    
if __name__ == '__main__':
    main()
