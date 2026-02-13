#!/usr/bin/env python3
"""
Decision Back-action Entropy Analysis for (2+ε)-SAT

Tests the Dynamical Instability Hypothesis: Does the complexity transition at 
εc ≈ 0.67 correspond to a phase transition in search tree stability, where 
decisions create MORE entropy (chaos) rather than reducing it?

Core Hypothesis:
- Below εc: Decisions reduce entropy (collapse search space cleanly)
- At εc: Decisions INCREASE entropy (trigger avalanches of conflicts)
- Above εc: System in glassy phase (every decision destabilizes)

Key Metrics:
1. Decision Back-action: Entropy change ΔS after forcing a variable
2. Critical Clause Density: Fraction of clauses with only 1 free literal
3. Contradiction Avalanche: Size of conflict cascade after decision
4. Hamming Distance: Correlation between dead-ends in search tree
5. Lyapunov Exponent: Sensitivity to decision perturbations

Prediction: ΔS(ε) changes sign at εc (decisions start increasing entropy)

Author: Alfred Recheshter
Date: February 8, 2026
"""

import numpy as np
import networkx as nx
from typing import List, Tuple, Dict, Set, Optional
import json
import time
from collections import defaultdict, deque
import matplotlib.pyplot as plt
import pandas as pd
from copy import deepcopy

class SearchStabilityAnalyzer:
    """Analyze decision back-action and search tree stability."""
    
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
        
    def compute_entropy(self, assignment: Dict[int, bool]) -> float:
        """
        Compute Shannon entropy of remaining search space.
        
        H = -Σ p_i log(p_i) where p_i is probability of satisfying clause i
        
        For unsatisfied clauses with k free literals: p ≈ 1 - (1/2)^k
        
        Args:
            assignment: Partial assignment dict {var: bool}
            
        Returns:
            Shannon entropy of remaining clauses
        """
        entropy = 0.0
        
        for clause in self.clauses:
            # Check if clause is satisfied
            satisfied = False
            free_literals = []
            
            for lit in clause:
                var = abs(lit)
                sign = lit > 0
                
                if var in assignment:
                    if assignment[var] == sign:
                        satisfied = True
                        break
                    # else: literal is falsified, skip it
                else:
                    free_literals.append(lit)
            
            if satisfied:
                continue  # Satisfied clause contributes 0 entropy
            
            if len(free_literals) == 0:
                # Conflict! All literals falsified
                return float('inf')  # Infinite entropy (contradictory state)
            
            # Probability this clause will be satisfied by random assignment
            # of free variables: p = 1 - (1/2)^k where k = free literals
            k = len(free_literals)
            p_sat = 1.0 - (0.5 ** k)
            p_unsat = 1.0 - p_sat
            
            # Shannon entropy contribution: -p*log(p) - (1-p)*log(1-p)
            if p_sat > 0 and p_sat < 1:
                entropy += -p_sat * np.log2(p_sat) - p_unsat * np.log2(p_unsat)
        
        return entropy
    
    def count_critical_clauses(self, assignment: Dict[int, bool]) -> int:
        """
        Count clauses with only 1 free literal (critical = about to conflict).
        
        Args:
            assignment: Partial assignment
            
        Returns:
            Number of critical clauses
        """
        critical = 0
        
        for clause in self.clauses:
            satisfied = False
            free_count = 0
            
            for lit in clause:
                var = abs(lit)
                sign = lit > 0
                
                if var in assignment:
                    if assignment[var] == sign:
                        satisfied = True
                        break
                else:
                    free_count += 1
            
            if not satisfied and free_count == 1:
                critical += 1
        
        return critical
    
    def unit_propagate(self, assignment: Dict[int, bool], max_steps: int = 100) -> Dict[int, bool]:
        """
        Perform unit propagation from current assignment.
        
        Args:
            assignment: Starting partial assignment
            max_steps: Maximum propagation iterations
            
        Returns:
            Extended assignment after unit propagation (or None if conflict)
        """
        assignment = deepcopy(assignment)
        changed = True
        steps = 0
        
        while changed and steps < max_steps:
            changed = False
            steps += 1
            
            for clause in self.clauses:
                # Check clause status
                satisfied = False
                free_literals = []
                
                for lit in clause:
                    var = abs(lit)
                    sign = lit > 0
                    
                    if var in assignment:
                        if assignment[var] == sign:
                            satisfied = True
                            break
                    else:
                        free_literals.append(lit)
                
                if satisfied:
                    continue
                
                if len(free_literals) == 0:
                    # Conflict!
                    return None
                
                if len(free_literals) == 1:
                    # Unit clause - force this literal
                    lit = free_literals[0]
                    var = abs(lit)
                    sign = lit > 0
                    
                    if var not in assignment:
                        assignment[var] = sign
                        changed = True
        
        return assignment
    
    def measure_decision_backaction(self, n_samples: int = 30) -> Dict:
        """
        Measure entropy change caused by making a decision.
        
        Protocol:
        1. Start with empty assignment
        2. Pick a random free variable
        3. Force it to True (or False randomly)
        4. Propagate
        5. Measure ΔS = S_after - S_before
        
        If ΔS > 0: Decision INCREASED entropy (bad sign - instability!)
        If ΔS < 0: Decision DECREASED entropy (good - collapsing space)
        
        Args:
            n_samples: Number of decisions to sample
            
        Returns:
            Dict with back-action statistics
        """
        delta_entropies = []
        critical_before = []
        critical_after = []
        propagation_sizes = []
        conflict_count = 0
        
        for _ in range(n_samples):
            # Start with empty assignment
            assignment = {}
            
            # Measure initial entropy
            S_before = self.compute_entropy(assignment)
            crit_before = self.count_critical_clauses(assignment)
            
            # Pick random variable to decide
            free_vars = [v for v in range(1, self.n_vars + 1) if v not in assignment]
            if not free_vars:
                continue
            
            var = np.random.choice(free_vars)
            value = bool(np.random.randint(0, 2))
            
            # Make decision
            assignment[var] = value
            
            # Propagate
            new_assignment = self.unit_propagate(assignment)
            
            if new_assignment is None:
                # Immediate conflict!
                conflict_count += 1
                delta_entropies.append(float('inf'))
                continue
            
            # Measure entropy after decision+propagation
            S_after = self.compute_entropy(new_assignment)
            crit_after = self.count_critical_clauses(new_assignment)
            
            # Record metrics
            if S_after < float('inf') and S_before < float('inf'):
                delta_entropies.append(S_after - S_before)
                critical_before.append(crit_before)
                critical_after.append(crit_after)
                propagation_sizes.append(len(new_assignment) - 1)  # -1 for initial decision
        
        # Filter out infinities
        finite_deltas = [d for d in delta_entropies if d < float('inf')]
        
        return {
            'mean_delta_entropy': np.mean(finite_deltas) if finite_deltas else 0,
            'std_delta_entropy': np.std(finite_deltas) if finite_deltas else 0,
            'median_delta_entropy': np.median(finite_deltas) if finite_deltas else 0,
            'entropy_increases': sum(1 for d in finite_deltas if d > 0),
            'entropy_decreases': sum(1 for d in finite_deltas if d < 0),
            'mean_critical_before': np.mean(critical_before) if critical_before else 0,
            'mean_critical_after': np.mean(critical_after) if critical_after else 0,
            'mean_propagation_size': np.mean(propagation_sizes) if propagation_sizes else 0,
            'conflict_rate': conflict_count / n_samples,
            'instability_index': sum(1 for d in finite_deltas if d > 0) / max(1, len(finite_deltas))
        }
    
    def measure_lyapunov_exponent(self, n_trials: int = 20, depth: int = 5) -> Dict:
        """
        Measure sensitivity to initial decisions (Lyapunov-like exponent).
        
        Protocol:
        1. Make d decisions randomly
        2. Measure "distance" between two nearby decision sequences
        3. λ = log(distance) / depth
        
        If λ > 0: Chaotic (small changes amplify)
        If λ < 0: Stable (small changes decay)
        
        Args:
            n_trials: Number of random decision sequences
            depth: Decision tree depth to explore
            
        Returns:
            Dict with Lyapunov-like metrics
        """
        divergences = []
        
        for _ in range(n_trials):
            # Two slightly different initial decisions
            var1 = np.random.randint(1, self.n_vars + 1)
            var2 = var1  # Same variable
            
            # Different assignments
            assignment1 = {var1: True}
            assignment2 = {var1: False}
            
            # Propagate both
            assignment1 = self.unit_propagate(assignment1)
            assignment2 = self.unit_propagate(assignment2)
            
            if assignment1 is None or assignment2 is None:
                continue  # Skip if immediate conflict
            
            # Make (depth-1) more random decisions on both
            for _ in range(depth - 1):
                # Pick random free variable in assignment1
                free1 = [v for v in range(1, self.n_vars + 1) if v not in assignment1]
                if not free1:
                    break
                var = np.random.choice(free1)
                val = bool(np.random.randint(0, 2))
                
                assignment1[var] = val
                assignment1 = self.unit_propagate(assignment1)
                
                if assignment1 is None:
                    break
                
                # Same decision on assignment2 if var is free
                if var not in assignment2:
                    assignment2[var] = val
                    assignment2 = self.unit_propagate(assignment2)
                    
                    if assignment2 is None:
                        break
            
            # Measure Hamming distance between final assignments
            if assignment1 is not None and assignment2 is not None:
                all_vars = set(assignment1.keys()) | set(assignment2.keys())
                distance = sum(
                    1 for v in all_vars 
                    if assignment1.get(v) != assignment2.get(v)
                )
                divergences.append(distance / self.n_vars)  # Normalized
        
        if not divergences:
            return {'lyapunov_exponent': 0.0, 'mean_divergence': 0.0}
        
        # Lyapunov exponent approximation
        mean_div = np.mean(divergences)
        lyapunov = np.log(1 + mean_div) / depth if mean_div > 0 else 0
        
        return {
            'lyapunov_exponent': lyapunov,
            'mean_divergence': mean_div,
            'std_divergence': np.std(divergences)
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

def run_dynamics_experiment(
    n_vars: int = 40,
    alpha: float = 4.26,
    epsilon_values: List[float] = None,
    n_instances: int = 50,
    seed: int = 42
):
    """
    Run complete search dynamics analysis across ε values.
    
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
    print("SEARCH DYNAMICS ANALYSIS")
    print(f"n_vars = {n_vars}, alpha = {alpha}, n_instances = {n_instances}")
    print("="*70)
    print()
    
    for eps_idx, epsilon in enumerate(epsilon_values):
        print(f"[{eps_idx+1}/{len(epsilon_values)}] ε = {epsilon:.3f}...", end=" ", flush=True)
        start_time = time.time()
        
        for inst_idx in range(n_instances):
            # Generate instance
            clauses = generator.generate(epsilon, seed=seed + eps_idx * 1000 + inst_idx)
            
            # Analyze dynamics
            analyzer = SearchStabilityAnalyzer(clauses, n_vars, epsilon)
            
            # Decision back-action (moderate cost)
            backaction = analyzer.measure_decision_backaction(n_samples=20)
            
            # Lyapunov exponent (expensive - sample subset)
            if inst_idx < 10:  # First 10 instances
                lyapunov = analyzer.measure_lyapunov_exponent(n_trials=10, depth=3)
            else:
                lyapunov = {'lyapunov_exponent': np.nan, 'mean_divergence': np.nan}
            
            results.append({
                'epsilon': epsilon,
                'instance': inst_idx,
                'delta_entropy': backaction['mean_delta_entropy'],
                'instability_index': backaction['instability_index'],
                'critical_after': backaction['mean_critical_after'],
                'conflict_rate': backaction['conflict_rate'],
                'lyapunov_exponent': lyapunov['lyapunov_exponent'],
                'divergence': lyapunov['mean_divergence']
            })
        
        elapsed = time.time() - start_time
        
        # Summary for this ε
        df_eps = pd.DataFrame([r for r in results if r['epsilon'] == epsilon])
        print(f"ΔS={df_eps['delta_entropy'].mean():.2f}±{df_eps['delta_entropy'].std():.2f}, "
              f"unstable={df_eps['instability_index'].mean():.2f}, "
              f"λ={df_eps['lyapunov_exponent'].mean():.3f} ({elapsed:.1f}s)")
    
    return pd.DataFrame(results)

def plot_dynamics_results(df: pd.DataFrame, save_path: str = None):
    """Generate publication-quality dynamics figure."""
    
    # Aggregate by epsilon
    summary = df.groupby('epsilon').agg({
        'delta_entropy': ['mean', 'std'],
        'instability_index': ['mean', 'std'],
        'lyapunov_exponent': ['mean', 'std'],
        'conflict_rate': ['mean', 'std']
    })
    
    epsilon = summary.index.values
    
    fig, axes = plt.subplots(2, 2, figsize=(12, 10))
    
    # Panel A: Entropy Change ΔS (THE SMOKING GUN!)
    ax = axes[0, 0]
    y_mean = summary[('delta_entropy', 'mean')]
    y_std = summary[('delta_entropy', 'std')]
    ax.errorbar(epsilon, y_mean, yerr=y_std, 
                fmt='o-', capsize=4, color='#DC143C', linewidth=2.5, markersize=8,
                label='Entropy change $\\Delta S$')
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.7, linewidth=2, label='$\\varepsilon_c = 0.67$')
    ax.axhline(0, color='black', linestyle='-', linewidth=1, alpha=0.5)
    ax.fill_between(epsilon, -100, 0, alpha=0.1, color='green', label='Stable (ΔS < 0)')
    ax.fill_between(epsilon, 0, 100, alpha=0.1, color='red', label='Unstable (ΔS > 0)')
    ax.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Mean Entropy Change $\\Delta S$', fontsize=12)
    ax.set_title('(a) Decision Back-action Entropy', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=10)
    
    # Panel B: Instability Index
    ax = axes[0, 1]
    y_mean = summary[('instability_index', 'mean')]
    y_std = summary[('instability_index', 'std')]
    ax.errorbar(epsilon, y_mean, yerr=y_std,
                fmt='s-', capsize=4, color='#FF8C00', linewidth=2.5, markersize=8,
                label='Instability index')
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.7, linewidth=2)
    ax.axhline(0.5, color='black', linestyle=':', alpha=0.5, linewidth=1.5)
    ax.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Fraction Decisions Increase Entropy', fontsize=12)
    ax.set_title('(b) Decision Instability Fraction', fontsize=13, fontweight='bold')
    ax.set_ylim(-0.05, 1.05)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=11)
    
    # Panel C: Lyapunov Exponent
    ax = axes[1, 0]
    y_mean = summary[('lyapunov_exponent', 'mean')]
    y_std = summary[('lyapunov_exponent', 'std')]
    ax.errorbar(epsilon, y_mean, yerr=y_std,
                fmt='^-', capsize=4, color='#4169E1', linewidth=2.5, markersize=8,
                label='Lyapunov exponent $\\lambda$')
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.7, linewidth=2, label='$\\varepsilon_c$')
    ax.axhline(0, color='black', linestyle='-', linewidth=1, alpha=0.5)
    ax.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Lyapunov Exponent $\\lambda$', fontsize=12)
    ax.set_title('(c) Search Sensitivity (Chaos Measure)', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=11)
    
    # Panel D: Conflict Rate
    ax = axes[1, 1]
    y_mean = summary[('conflict_rate', 'mean')]
    y_std = summary[('conflict_rate', 'std')]
    ax.errorbar(epsilon, y_mean, yerr=y_std,
                fmt='D-', capsize=4, color='#2E8B57', linewidth=2.5, markersize=8,
                label='Immediate conflict rate')
    ax.axvline(0.67, color='gray', linestyle='--', alpha=0.7, linewidth=2, label='$\\varepsilon_c$')
    ax.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Fraction Decisions → Immediate Conflict', fontsize=12)
    ax.set_title('(d) Decision Fragility', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=11)
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.savefig(save_path.replace('.pdf', '.png'), dpi=300, bbox_inches='tight')
        print(f"\n✓ Figure saved: {save_path}")
    
    return fig

def main():
    """Run complete search dynamics analysis."""
    
    print("\n" + "="*70)
    print("DECISION BACK-ACTION DETECTOR")
    print("Testing the Dynamical Instability Hypothesis")
    print("="*70)
    print()
    
    # Run experiment
    df = run_dynamics_experiment(
        n_vars=40,
        alpha=4.26,
        epsilon_values=[0.0, 0.3, 0.5, 0.6, 0.65, 0.67, 0.70, 0.75, 0.8, 0.9, 1.0],
        n_instances=50,
        seed=42
    )
    
    # Save raw data
    df.to_csv('dynamics_analysis_data.csv', index=False)
    print("\n✓ Raw data saved: dynamics_analysis_data.csv")
    
    # Compute summary statistics
    summary = df.groupby('epsilon').agg({
        'delta_entropy': ['mean', 'std'],
        'instability_index': ['mean', 'std'],
        'lyapunov_exponent': ['mean', 'std'],
        'conflict_rate': ['mean', 'std']
    })
    
    print("\n" + "="*70)
    print("SUMMARY STATISTICS")
    print("="*70)
    print(summary.to_string())
    
    summary.to_csv('dynamics_summary.csv')
    print("\n✓ Summary saved: dynamics_summary.csv")
    
    # Generate figure
    print("\nGenerating figures...")
    plot_dynamics_results(df, save_path='dynamics_mechanism.pdf')
    
    # Analysis: Check for transition at εc
    print("\n" + "="*70)
    print("MECHANISM VALIDATION: DYNAMICAL INSTABILITY HYPOTHESIS")
    print("="*70)
    
    # Entropy sign change?
    dS_060 = summary.loc[0.60, ('delta_entropy', 'mean')]
    dS_065 = summary.loc[0.65, ('delta_entropy', 'mean')]
    dS_067 = summary.loc[0.67, ('delta_entropy', 'mean')]
    dS_070 = summary.loc[0.70, ('delta_entropy', 'mean')]
    
    print(f"\nEntropy Change ΔS (decisions increase/decrease entropy):")
    print(f"  ε=0.60: ΔS = {dS_060:.3f}")
    print(f"  ε=0.65: ΔS = {dS_065:.3f}")
    print(f"  ε=0.67: ΔS = {dS_067:.3f}")
    print(f"  ε=0.70: ΔS = {dS_070:.3f}")
    
    if dS_065 < 0 and dS_070 > 0:
        print(f"\n✓ SIGN CHANGE DETECTED! ΔS crosses zero between ε=0.65 and ε=0.70")
        print(f"  Decisions stabilize below εc, destabilize above εc")
    
    # Instability index
    unstable_065 = summary.loc[0.65, ('instability_index', 'mean')]
    unstable_070 = summary.loc[0.70, ('instability_index', 'mean')]
    
    print(f"\nInstability Index (fraction entropy-increasing decisions):")
    print(f"  ε=0.65: {unstable_065:.3f}")
    print(f"  ε=0.70: {unstable_070:.3f}")
    
    # Lyapunov exponent
    lambda_065 = summary.loc[0.65, ('lyapunov_exponent', 'mean')]
    lambda_070 = summary.loc[0.70, ('lyapunov_exponent', 'mean')]
    
    print(f"\nLyapunov Exponent λ (sensitivity to decisions):")
    print(f"  ε=0.65: λ = {lambda_065:.4f}")
    print(f"  ε=0.70: λ = {lambda_070:.4f}")
    
    if lambda_070 > lambda_065 * 1.5:
        print(f"\n✓ CHAOS TRANSITION: λ increases {lambda_070/lambda_065:.2f}× across εc")
        print(f"  Search becomes more sensitive to initial decisions")
    
    # Final verdict
    print("\n" + "="*70)
    print("FINAL VERDICT")
    print("="*70)
    
    sign_change = (dS_065 < 0 < dS_070)
    instability_jump = (unstable_070 - unstable_065) > 0.1
    chaos_increase = lambda_070 > lambda_065 * 1.2
    
    if sign_change or (instability_jump and chaos_increase):
        print("✓ DYNAMICAL INSTABILITY MECHANISM CONFIRMED!")
        if sign_change:
            print("  • Entropy sign change: decisions DESTABILIZE at εc")
        if instability_jump:
            print("  • Instability jump: more decisions increase entropy")
        if chaos_increase:
            print("  • Chaos onset: Lyapunov exponent grows")
        print("\n  THIS IS YOUR MECHANISM! 🎯")
        print("  The 135× cliff is a DYNAMICAL CHAOS TRANSITION.")
    else:
        print("⚠️  Dynamics change but no clear instability transition")
        print("  May be gradual rather than sharp phase transition")
    
    print("\n" + "="*70)
    print("ANALYSIS COMPLETE")
    print("="*70)

if __name__ == '__main__':
    main()
