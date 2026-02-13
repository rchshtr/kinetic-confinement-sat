#!/usr/bin/env python3
"""
Mechanism Test #15: Branching Entropy (Simulation Impedance)
=============================================================

Tests hypothesis: The 135× decision cliff is caused by a discontinuous jump
in "branching entropy" - the number of free variables available for branching
at each search step.

In the P-regime (ε < 0.67): High unit propagation ties down variables.
The search tree is "narrow" - low branching entropy.

In the NP-regime (ε > 0.67): Weak unit propagation leaves variables free.
The search tree "unfolds" - high branching entropy.

Metric:
    S_branch = ln(N_open)
    
where N_open is the number of unassigned variables after unit propagation
at a given search depth.

Prediction: Discontinuous jump in S_branch at εc ≈ 0.67

Usage:
    python branching_entropy_test.py --instances 250 --variables 100
"""

import argparse
import json
import numpy as np
from typing import List, Dict, Tuple
import random
from dataclasses import dataclass, asdict
from tqdm import tqdm
from pysat.solvers import Solver
from pysat.formula import CNF
import matplotlib.pyplot as plt

@dataclass
class BranchingEntropyResult:
    """Results from branching entropy measurement"""
    epsilon: float
    n_instances: int
    entropies: List[float]  # S_branch for each instance (sampling depth=5)
    mean_entropy: float
    std_entropy: float
    mean_open_vars: float
    mean_forced_vars: float
    
def generate_hybrid_sat(n_vars: int, n_clauses: int, k_base: int, epsilon: float, seed: int = None):
    """Generate hybrid (k+ε)-SAT instance"""
    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)
    
    clauses_2 = []
    clauses_3 = []
    
    for _ in range(n_clauses):
        if random.random() < epsilon:
            vars_selected = random.sample(range(1, n_vars + 1), 3)
            clause = [v * (1 if random.random() < 0.5 else -1) for v in vars_selected]
            clauses_3.append(clause)
        else:
            vars_selected = random.sample(range(1, n_vars + 1), 2)
            clause = [v * (1 if random.random() < 0.5 else -1) for v in vars_selected]
            clauses_2.append(clause)
    
    return clauses_2, clauses_3


def measure_branching_entropy(clauses_all: List[List[int]], n_vars: int, 
                              sample_depth: int = 5) -> Tuple[float, float, float]:
    """
    Measure branching entropy at a fixed search depth.
    
    Run DPLL to depth `sample_depth`, then count open vs forced variables.
    
    Returns:
        (entropy, n_open, n_forced)
    """
    cnf = CNF(from_clauses=clauses_all)
    solver = Solver(name='minisat22', bootstrap_with=cnf)
    
    # Make random decisions up to sample_depth
    decisions_made = 0
    forced_vars = set()
    
    for _ in range(sample_depth):
        # Propagate
        conflict = solver.propagate()
        if conflict is not None:
            # Hit conflict early
            solver.delete()
            return 0.0, 0, n_vars
        
        # Get current assignment (forced variables)
        model = solver.get_model()
        if model:
            forced_vars = set(abs(lit) for lit in model)
        
        # Pick a free variable to branch on
        free_vars = set(range(1, n_vars + 1)) - forced_vars
        if not free_vars:
            # All vars assigned
            break
        
        # Make random decision
        branch_var = random.choice(list(free_vars))
        branch_value = random.choice([True, False])
        solver.add_clause([branch_var if branch_value else -branch_var])
        decisions_made += 1
        
        if decisions_made >= sample_depth:
            break
    
    # Count open variables after depth
    conflict = solver.propagate()
    final_model = solver.get_model() if conflict is None else []
    
    if final_model:
        n_forced = len(final_model)
    else:
        n_forced = n_vars  # All forced (conflict state)
    
    n_open = n_vars - n_forced
    
    # Compute entropy
    if n_open > 0:
        entropy = np.log(n_open)
    else:
        entropy = 0.0
    
    solver.delete()
    return entropy, n_open, n_forced


def run_branching_entropy_test(
    n_vars: int = 100,
    epsilon_values: List[float] = None,
    n_instances: int = 250,
    sample_depth: int = 5,
    alpha: float = 4.26,
    seed: int = 42
) -> Dict[float, BranchingEntropyResult]:
    """
    Run branching entropy test across epsilon values.
    
    Args:
        n_vars: Number of variables
        epsilon_values: List of ε values to test
        n_instances: Instances per epsilon value
        sample_depth: Search depth at which to measure entropy
        alpha: Clause-to-variable ratio
        seed: Random seed
        
    Returns:
        Dictionary mapping ε to BranchingEntropyResult
    """
    if epsilon_values is None:
        epsilon_values = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.67, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 1.0]
    
    np.random.seed(seed)
    random.seed(seed)
    
    n_clauses = int(alpha * n_vars)
    results = {}
    
    print("="*70)
    print("MECHANISM TEST #15: BRANCHING ENTROPY (SIMULATION IMPEDANCE)")
    print("="*70)
    print("Hypothesis: The cliff is the NTM tree 'unfolding' when the 2-SAT")
    print("            backbone can no longer 'tie it down'")
    print()
    print(f"Testing branching entropy: n={n_vars}, α={alpha}, {n_instances} instances/point")
    print(f"Sampling at search depth: {sample_depth}")
    print()
    
    for eps in tqdm(epsilon_values, desc="Branching entropy"):
        entropies = []
        open_vars_list = []
        forced_vars_list = []
        
        for instance_idx in range(n_instances):
            c2, c3 = generate_hybrid_sat(n_vars, n_clauses, 2, eps,
                                         seed=seed + instance_idx + int(eps * 1000))
            clauses_all = c2 + c3
            
            # Measure branching entropy
            entropy, n_open, n_forced = measure_branching_entropy(
                clauses_all, n_vars, sample_depth
            )
            
            entropies.append(entropy)
            open_vars_list.append(n_open)
            forced_vars_list.append(n_forced)
        
        # Compute statistics
        mean_entropy = np.mean(entropies)
        std_entropy = np.std(entropies)
        mean_open = np.mean(open_vars_list)
        mean_forced = np.mean(forced_vars_list)
        
        results[eps] = BranchingEntropyResult(
            epsilon=eps,
            n_instances=n_instances,
            entropies=entropies,
            mean_entropy=mean_entropy,
            std_entropy=std_entropy,
            mean_open_vars=mean_open,
            mean_forced_vars=mean_forced
        )
    
    return results


def plot_results(results: Dict[float, BranchingEntropyResult], save_path: str = None):
    """Generate publication-quality plot"""
    epsilon_vals = np.array(sorted(results.keys()))
    mean_entropies = np.array([results[eps].mean_entropy for eps in epsilon_vals])
    std_entropies = np.array([results[eps].std_entropy for eps in epsilon_vals])
    mean_open = np.array([results[eps].mean_open_vars for eps in epsilon_vals])
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    
    # Panel A: Branching entropy vs ε
    ax1.errorbar(epsilon_vals, mean_entropies, yerr=std_entropies,
                 fmt='o-', capsize=3, linewidth=2, markersize=6,
                 color='#2E86AB', label='$S_{\\text{branch}} = \\ln(N_{\\text{open}})$')
    
    ax1.axvline(0.67, color='red', linestyle='--', linewidth=2,
                label='$\\varepsilon_c = 0.67$', alpha=0.7)
    
    ax1.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax1.set_ylabel('Branching Entropy $S_{\\text{branch}}$', fontsize=12)
    ax1.set_title('(a) NTM Tree Unfolding', fontsize=13, fontweight='bold')
    ax1.legend(fontsize=10)
    ax1.grid(True, alpha=0.3)
    
    # Panel B: Open variables (raw count)
    ax2.plot(epsilon_vals, mean_open, 'o-', linewidth=2, markersize=6,
            color='#A23B72', label='$N_{\\text{open}}$ (free variables)')
    ax2.axvline(0.67, color='red', linestyle='--', linewidth=2, alpha=0.7)
    
    ax2.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax2.set_ylabel('Mean Open Variables', fontsize=12)
    ax2.set_title('(b) Search Tree Width', fontsize=13, fontweight='bold')
    ax2.legend(fontsize=10)
    ax2.grid(True, alpha=0.3)
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.savefig(save_path.replace('.pdf', '.png'), dpi=300, bbox_inches='tight')
        print(f"✓ Figure saved: {save_path}")
    
    return fig


def save_results(results: Dict[float, BranchingEntropyResult],
                output_file: str = 'branching_entropy_results.json'):
    """Save results to JSON"""
    data = {
        'metadata': {
            'test': 'Test #15: Branching Entropy (Simulation Impedance)',
            'description': 'Measures NTM tree width via open variable count',
            'metric': 'S_branch = ln(N_open)',
            'prediction': 'Discontinuous jump at εc ≈ 0.67'
        },
        'parameters': {
            'n_vars': 100,  # Assuming default
            'n_instances': results[list(results.keys())[0]].n_instances
        },
        'data': [asdict(results[eps]) for eps in sorted(results.keys())]
    }
    
    with open(output_file, 'w') as f:
        json.dump(data, f, indent=2)
    
    print(f"✓ Results saved: {output_file}")


def main():
    parser = argparse.ArgumentParser(description='Test #15: Branching Entropy')
    parser.add_argument('--instances', type=int, default=250,
                       help='Instances per epsilon (default: 250)')
    parser.add_argument('--variables', type=int, default=100,
                       help='Number of variables (default: 100)')
    parser.add_argument('--depth', type=int, default=5,
                       help='Search depth at which to sample (default: 5)')
    parser.add_argument('--output', type=str, default='branching_entropy_results.json',
                       help='Output JSON file')
    
    args = parser.parse_args()
    
    # Run test
    results = run_branching_entropy_test(
        n_vars=args.variables,
        n_instances=args.instances,
        sample_depth=args.depth
    )
    
    # Analysis
    print()
    print("="*70)
    print("RESULTS")
    print("="*70)
    
    epsilon_vals = sorted(results.keys())
    s_low = results[0.0].mean_entropy
    s_high = results[1.0].mean_entropy
    
    # Find transition point
    entropies = np.array([results[eps].mean_entropy for eps in epsilon_vals])
    dentropies = np.diff(entropies)
    max_jump_idx = np.argmax(dentropies)
    eps_transition = (epsilon_vals[max_jump_idx] + epsilon_vals[max_jump_idx + 1]) / 2
    
    print(f"Branching entropy at ε=0.0:  S = {s_low:.3f}")
    print(f"Branching entropy at ε=1.0:  S = {s_high:.3f}")
    print(f"Entropy increase:            ΔS = {s_high - s_low:.3f}")
    print()
    print(f"Maximum entropy jump at:     ε* ≈ {eps_transition:.2f}")
    print(f"Expected transition:         εc = 0.67")
    print(f"Match quality:               |ε* - εc| = {abs(eps_transition - 0.67):.2f}")
    
    if abs(eps_transition - 0.67) < 0.10:
        print()
        print("✓ EXCELLENT MATCH - Branching entropy jumps at εc!")
        print("  Interpretation: NTM tree 'unfolds' when 2-SAT backbone releases")
    else:
        print()
        print("⚠ Transition location mismatch")
    
    # Save results
    print()
    save_results(results, args.output)
    
    # Generate plot
    print()
    print("Generating figures...")
    plot_results(results, save_path='branching_entropy.pdf')
    
    print()
    print("="*70)
    print("ANALYSIS COMPLETE")
    print("="*70)


if __name__ == '__main__':
    main()
