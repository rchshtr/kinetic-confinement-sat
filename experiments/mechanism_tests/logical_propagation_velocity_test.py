#!/usr/bin/env python3
"""
Mechanism Test #14: Logical Propagation Velocity
==================================================

Tests hypothesis: The 135× decision cliff is caused by a transition from 
"Logic Superconductor" (P-regime) to "Logic Resistor" (NP-regime).

In the P-regime (ε < 0.67): 2-SAT wires enable high propagation velocity.
A single decision "infects" the entire formula through long UP chains.

In the NP-regime (ε > 0.67): 3-SAT insulators block propagation.
Decisions remain local, allowing exponential branching.

Metric:
    v_L = N_propagated / N_total
    
where N_propagated is the size of the unit propagation chain triggered
by a single decision, and N_total is the total number of variables.

Prediction: Sharp drop in v_L at εc ≈ 0.67

Usage:
    python logical_propagation_velocity_test.py --instances 250 --variables 100
"""

import argparse
import json
import numpy as np
from typing import List, Dict, Tuple, Set
import random
from dataclasses import dataclass, asdict
from tqdm import tqdm
from pysat.solvers import Solver
from pysat.formula import CNF
import matplotlib.pyplot as plt

@dataclass
class PropagationVelocityResult:
    """Results from propagation velocity measurement"""
    epsilon: float
    n_instances: int
    velocities: List[float]  # v_L for each instance
    mean_velocity: float
    std_velocity: float
    mean_propagated: float  # Average chain length
    mean_total_vars: int
    
def generate_hybrid_sat(n_vars: int, n_clauses: int, k_base: int, epsilon: float, seed: int = None):
    """Generate hybrid (k+ε)-SAT instance"""
    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)
    
    clauses_2 = []
    clauses_3 = []
    
    # Generate clauses with ε mixing
    for _ in range(n_clauses):
        if random.random() < epsilon:
            # Generate 3-clause
            vars_selected = random.sample(range(1, n_vars + 1), 3)
            clause = [v * (1 if random.random() < 0.5 else -1) for v in vars_selected]
            clauses_3.append(clause)
        else:
            # Generate 2-clause
            vars_selected = random.sample(range(1, n_vars + 1), 2)
            clause = [v * (1 if random.random() < 0.5 else -1) for v in vars_selected]
            clauses_2.append(clause)
    
    return clauses_2, clauses_3


def measure_propagation_velocity(clauses_all: List[List[int]], n_vars: int, n_trials: int = 10) -> float:
    """
    Measure logical propagation velocity v_L
    
    Pick random variables, assign them, measure UP chain size.
    Average over multiple trials.
    
    Returns:
        v_L: Average propagation velocity (fraction of variables affected)
    """
    velocities = []
    
    for trial in range(n_trials):
        # Pick a random unassigned variable
        seed_var = random.randint(1, n_vars)
        seed_value = random.choice([True, False])
        
        # Create CNF and add initial assignment
        cnf = CNF(from_clauses=clauses_all)
        
        # Create solver and add the seed decision
        solver = Solver(name='minisat22', bootstrap_with=cnf)
        solver.add_clause([seed_var if seed_value else -seed_var])
        
        # Propagate and count assigned variables
        if solver.propagate() is None:  # No conflict
            # Count how many variables got assigned through UP
            solver_state = solver.get_model()
            if solver_state:
                n_propagated = len(solver_state)
                velocity = n_propagated / n_vars
                velocities.append(velocity)
            else:
                # Couldn't determine state
                velocities.append(0.0)
        else:
            # Conflict - propagation reached everything (maximally connected)
            velocities.append(1.0)
        
        solver.delete()
    
    return np.mean(velocities) if velocities else 0.0


def run_propagation_velocity_test(
    n_vars: int = 100,
    epsilon_values: List[float] = None,
    n_instances: int = 250,
    n_trials_per_instance: int = 10,
    alpha: float = 4.26,
    seed: int = 42
) -> Dict[float, PropagationVelocityResult]:
    """
    Run propagation velocity test across epsilon values.
    
    Args:
        n_vars: Number of variables
        epsilon_values: List of ε values to test
        n_instances: Instances per epsilon value
        n_trials_per_instance: Number of propagation trials per instance
        alpha: Clause-to-variable ratio
        seed: Random seed
        
    Returns:
        Dictionary mapping ε to PropagationVelocityResult
    """
    if epsilon_values is None:
        epsilon_values = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.67, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 1.0]
    
    np.random.seed(seed)
    random.seed(seed)
    
    n_clauses = int(alpha * n_vars)
    results = {}
    
    print("="*70)
    print("MECHANISM TEST #14: LOGICAL PROPAGATION VELOCITY")
    print("="*70)
    print("Hypothesis: The cliff marks a transition from 'Logic Superconductor'")
    print("            (ε < 0.67) to 'Logic Resistor' (ε > 0.67)")
    print()
    print(f"Testing propagation velocity: n={n_vars}, α={alpha}, {n_instances} instances/point")
    print()
    
    for eps in tqdm(epsilon_values, desc="Propagation velocity"):
        velocities = []
        propagated_counts = []
        
        for instance_idx in range(n_instances):
            # Generate instance
            c2, c3 = generate_hybrid_sat(n_vars, n_clauses, 2, eps, 
                                         seed=seed + instance_idx + int(eps * 1000))
            clauses_all = c2 + c3
            
            # Measure propagation velocity
            v_L = measure_propagation_velocity(clauses_all, n_vars, n_trials_per_instance)
            velocities.append(v_L)
            propagated_counts.append(v_L * n_vars)
        
        # Compute statistics
        mean_vel = np.mean(velocities)
        std_vel = np.std(velocities)
        mean_prop = np.mean(propagated_counts)
        
        results[eps] = PropagationVelocityResult(
            epsilon=eps,
            n_instances=n_instances,
            velocities=velocities,
            mean_velocity=mean_vel,
            std_velocity=std_vel,
            mean_propagated=mean_prop,
            mean_total_vars=n_vars
        )
    
    return results


def plot_results(results: Dict[float, PropagationVelocityResult], save_path: str = None):
    """Generate publication-quality plot"""
    epsilon_vals = np.array(sorted(results.keys()))
    mean_vels = np.array([results[eps].mean_velocity for eps in epsilon_vals])
    std_vels = np.array([results[eps].std_velocity for eps in epsilon_vals])
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    
    # Panel A: Propagation velocity vs ε
    ax1.errorbar(epsilon_vals, mean_vels, yerr=std_vels, 
                 fmt='o-', capsize=3, linewidth=2, markersize=6,
                 color='#2E86AB', label='$v_L = N_{\\text{prop}} / N_{\\text{total}}$')
    
    ax1.axvline(0.67, color='red', linestyle='--', linewidth=2, 
                label='$\\varepsilon_c = 0.67$', alpha=0.7)
    
    ax1.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax1.set_ylabel('Propagation Velocity $v_L$', fontsize=12)
    ax1.set_title('(a) Logical Propagation Velocity', fontsize=13, fontweight='bold')
    ax1.legend(fontsize=10)
    ax1.grid(True, alpha=0.3)
    ax1.set_ylim([0, 1.05])
    
    # Panel B: Relative change
    if len(epsilon_vals) > 1:
        v_baseline = mean_vels[0]
        relative_change = mean_vels / v_baseline
        
        ax2.plot(epsilon_vals, relative_change, 'o-', linewidth=2, 
                markersize=6, color='#A23B72', label='$v_L(\\varepsilon) / v_L(0)$')
        ax2.axvline(0.67, color='red', linestyle='--', linewidth=2, alpha=0.7)
        ax2.axhline(1.0, color='gray', linestyle=':', linewidth=1)
        
        ax2.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
        ax2.set_ylabel('Relative Velocity', fontsize=12)
        ax2.set_title('(b) Propagation Slowdown', fontsize=13, fontweight='bold')
        ax2.legend(fontsize=10)
        ax2.grid(True, alpha=0.3)
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.savefig(save_path.replace('.pdf', '.png'), dpi=300, bbox_inches='tight')
        print(f"✓ Figure saved: {save_path}")
    
    return fig


def save_results(results: Dict[float, PropagationVelocityResult], 
                output_file: str = 'propagation_velocity_results.json'):
    """Save results to JSON"""
    data = {
        'metadata': {
            'test': 'Test #14: Logical Propagation Velocity',
            'description': 'Measures how far a single decision propagates (Logic Superconductor vs Resistor)',
            'metric': 'v_L = N_propagated / N_total',
            'prediction': 'Sharp drop at εc ≈ 0.67'
        },
        'parameters': {
            'n_vars': results[list(results.keys())[0]].mean_total_vars,
            'n_instances': results[list(results.keys())[0]].n_instances
        },
        'data': [asdict(results[eps]) for eps in sorted(results.keys())]
    }
    
    with open(output_file, 'w') as f:
        json.dump(data, f, indent=2)
    
    print(f"✓ Results saved: {output_file}")


def main():
    parser = argparse.ArgumentParser(description='Test #14: Logical Propagation Velocity')
    parser.add_argument('--instances', type=int, default=250, 
                       help='Instances per epsilon (default: 250)')
    parser.add_argument('--variables', type=int, default=100,
                       help='Number of variables (default: 100)')
    parser.add_argument('--trials', type=int, default=10,
                       help='Propagation trials per instance (default: 10)')
    parser.add_argument('--output', type=str, default='propagation_velocity_results.json',
                       help='Output JSON file')
    
    args = parser.parse_args()
    
    # Run test
    results = run_propagation_velocity_test(
        n_vars=args.variables,
        n_instances=args.instances,
        n_trials_per_instance=args.trials
    )
    
    # Analysis
    print()
    print("="*70)
    print("RESULTS")
    print("="*70)
    
    epsilon_vals = sorted(results.keys())
    v_low = results[0.0].mean_velocity
    v_high = results[1.0].mean_velocity
    
    # Find transition point (maximum derivative)
    vels = np.array([results[eps].mean_velocity for eps in epsilon_vals])
    dvels = np.diff(vels)
    max_change_idx = np.argmax(np.abs(dvels))
    eps_transition = (epsilon_vals[max_change_idx] + epsilon_vals[max_change_idx + 1]) / 2
    
    print(f"Propagation velocity at ε=0.0:  v_L = {v_low:.3f}")
    print(f"Propagation velocity at ε=1.0:  v_L = {v_high:.3f}")
    print(f"Velocity drop:                   Δv_L = {v_low - v_high:.3f}")
    print(f"Relative slowdown:               {v_low / v_high:.1f}×")
    print()
    print(f"Maximum velocity change at:      ε* ≈ {eps_transition:.2f}")
    print(f"Expected transition:             εc = 0.67")
    print(f"Match quality:                   |ε* - εc| = {abs(eps_transition - 0.67):.2f}")
    
    if abs(eps_transition - 0.67) < 0.10:
        print()
        print("✓ EXCELLENT MATCH - Propagation velocity drops at εc!")
        print("  Interpretation: Transition from 'Logic Superconductor' to 'Logic Resistor'")
    else:
        print()
        print("⚠ Transition location mismatch - velocity drop at different location")
    
    # Save results
    print()
    save_results(results, args.output)
    
    # Generate plot
    print()
    print("Generating figures...")
    plot_results(results, save_path='propagation_velocity.pdf')
    
    print()
    print("="*70)
    print("ANALYSIS COMPLETE")
    print("="*70)


if __name__ == '__main__':
    main()
