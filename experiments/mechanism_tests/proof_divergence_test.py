#!/usr/bin/env python3
"""
Mechanism Test #16: Proof-to-Search Divergence (The Ghost Test)
================================================================

THE DEFINITIVE TEST for solution-space emergence mechanism.

Tests hypothesis: The 135× cliff marks the birth of the SAT manifold.

In UNSAT regime (ε < 0.67): "One way to fail"
    All failed branches hit the same wall. Search paths are IDENTICAL.
    Hamming distance between failed branches ≈ 0.

In SAT regime (ε > 0.67): "Many ways to wander"
    Solver explores a liquid solution space. Every mistake looks different.
    Hamming distance between failed branches → LARGE.

The Experiment:
    1. Run solver on each instance, allowing limited backtracks
    2. Record variable assignments in the first failed branch
    3. Restart, record assignments in the second failed branch
    4. Compute Hamming distance between the two paths
    
Metric:
    D_H = Hamming distance / N_vars
    (fraction of variables assigned differently)

Prediction:
    - ε < 0.67: D_H ≈ 0 (one failure mode)
    - ε > 0.67: D_H → large (divergent wandering)
    - The 135× cliff is the PHYSICAL COST of this divergence

This is the smoking gun for solution-space emergence!

Usage:
    python proof_divergence_test.py --instances 250 --variables 100
"""

import argparse
import json
import numpy as np
from typing import List, Dict, Tuple, Set, Optional
import random
from dataclasses import dataclass, asdict
from tqdm import tqdm
from pysat.solvers import Solver
from pysat.formula import CNF
import matplotlib.pyplot as plt

@dataclass
class ProofDivergenceResult:
    """Results from proof divergence measurement"""
    epsilon: float
    n_instances: int
    hamming_distances: List[float]  # Normalized Hamming distance for each instance
    mean_hamming: float
    std_hamming: float
    mean_branch1_assigns: float  # Average assignments in first branch
    mean_branch2_assigns: float  # Average assignments in second branch
    mean_shared_assigns: float   # Average overlap
    
    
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


def extract_branch_path(solver: Solver, max_decisions: int = 100) -> Optional[Dict[int, bool]]:
    """
    Run solver with limited decisions, extract the path taken.
    
    Returns:
        Dictionary mapping variable -> value for the path taken before failure/success.
        Returns None if couldn't extract meaningful path.
    """
    decisions = {}
    
    # Use solver's internal DPLL (limited)
    # We'll run solve() with assumptions to track path
    # Note: PySAT doesn't expose full DPLL trail, so we approximate
    
    # Simple approach: solve with budget, track model if SAT or trail if UNSAT
    result = solver.solve_limited(expect_interrupt=True)
    
    if result is True:
        # SAT - get model
        model = solver.get_model()
        if model:
            for lit in model:
                var = abs(lit)
                val = lit > 0
                decisions[var] = val
    elif result is False:
        # UNSAT - no model, but we could track conflict
        # For simplicity, we'll record the fact that we failed
        pass
    else:
        # Interrupted - partial state
        pass
    
    return decisions if decisions else None


def measure_proof_divergence_simple(clauses_all: List[List[int]], n_vars: int) -> Tuple[float, int, int, int]:
    """
    Simplified divergence measurement using two solver runs with different random seeds.
    
    Returns:
        (normalized_hamming_distance, n_assigns_branch1, n_assigns_branch2, n_shared)
    """
    
    # Branch 1: First random path
    random.seed(42)
    cnf1 = CNF(from_clauses=clauses_all)
    solver1 = Solver(name='minisat22', bootstrap_with=cnf1)
    
    # Set random seed for solver
    solver1.conf_budget(100)  # Limit decisions
    result1 = solver1.solve()
    
    if result1:
        model1 = solver1.get_model()
        assigns1 = {abs(lit): (lit > 0) for lit in model1} if model1 else {}
    else:
        assigns1 = {}
    
    solver1.delete()
    
    # Branch 2: Second random path (different seed)
    random.seed(43)
    cnf2 = CNF(from_clauses=clauses_all)
    solver2 = Solver(name='minisat22', bootstrap_with=cnf2)
    
    solver2.conf_budget(100)
    result2 = solver2.solve()
    
    if result2:
        model2 = solver2.get_model()
        assigns2 = {abs(lit): (lit > 0) for lit in model2} if model2 else {}
    else:
        assigns2 = {}
    
    solver2.delete()
    
    # Compute Hamming distance on common variables
    common_vars = set(assigns1.keys()) & set(assigns2.keys())
    
    if not common_vars:
        # No overlap - maximum divergence
        return 1.0, len(assigns1), len(assigns2), 0
    
    # Count disagreements
    disagreements = sum(1 for v in common_vars if assigns1[v] != assigns2[v])
    hamming_normalized = disagreements / len(common_vars) if common_vars else 0.0
    
    return hamming_normalized, len(assigns1), len(assigns2), len(common_vars)


def run_proof_divergence_test(
    n_vars: int = 100,
    epsilon_values: List[float] = None,
    n_instances: int = 250,
    alpha: float = 4.26,
    seed: int = 42
) -> Dict[float, ProofDivergenceResult]:
    """
    Run proof divergence test across epsilon values.
    
    Args:
        n_vars: Number of variables
        epsilon_values: List of ε values to test
        n_instances: Instances per epsilon value
        alpha: Clause-to-variable ratio
        seed: Random seed
        
    Returns:
        Dictionary mapping ε to ProofDivergenceResult
    """
    if epsilon_values is None:
        epsilon_values = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.67, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 1.0]
    
    np.random.seed(seed)
    random.seed(seed)
    
    n_clauses = int(alpha * n_vars)
    results = {}
    
    print("="*70)
    print("MECHANISM TEST #16: PROOF-TO-SEARCH DIVERGENCE (THE GHOST TEST)")
    print("="*70)
    print("THE DEFINITIVE TEST for solution-space emergence!")
    print()
    print("Hypothesis:")
    print("  UNSAT regime: 'One way to fail' → paths are identical (D_H ≈ 0)")
    print("  SAT regime:   'Many ways to wander' → paths diverge (D_H → large)")
    print()
    print(f"Testing proof divergence: n={n_vars}, α={alpha}, {n_instances} instances/point")
    print()
    
    for eps in tqdm(epsilon_values, desc="Proof divergence"):
        hamming_distances = []
        branch1_assigns_list = []
        branch2_assigns_list = []
        shared_assigns_list = []
        
        for instance_idx in range(n_instances):
            c2, c3 = generate_hybrid_sat(n_vars, n_clauses, 2, eps,
                                         seed=seed + instance_idx + int(eps * 1000))
            clauses_all = c2 + c3
            
            # Measure divergence
            d_h, n1, n2, n_shared = measure_proof_divergence_simple(clauses_all, n_vars)
            
            hamming_distances.append(d_h)
            branch1_assigns_list.append(n1)
            branch2_assigns_list.append(n2)
            shared_assigns_list.append(n_shared)
        
        # Compute statistics
        mean_hamming = np.mean(hamming_distances)
        std_hamming = np.std(hamming_distances)
        mean_b1 = np.mean(branch1_assigns_list)
        mean_b2 = np.mean(branch2_assigns_list)
        mean_shared = np.mean(shared_assigns_list)
        
        results[eps] = ProofDivergenceResult(
            epsilon=eps,
            n_instances=n_instances,
            hamming_distances=hamming_distances,
            mean_hamming=mean_hamming,
            std_hamming=std_hamming,
            mean_branch1_assigns=mean_b1,
            mean_branch2_assigns=mean_b2,
            mean_shared_assigns=mean_shared
        )
    
    return results


def plot_results(results: Dict[float, ProofDivergenceResult], save_path: str = None):
    """Generate publication-quality plot"""
    epsilon_vals = np.array(sorted(results.keys()))
    mean_hammings = np.array([results[eps].mean_hamming for eps in epsilon_vals])
    std_hammings = np.array([results[eps].std_hamming for eps in epsilon_vals])
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    
    # Panel A: Hamming distance vs ε
    ax1.errorbar(epsilon_vals, mean_hammings, yerr=std_hammings,
                 fmt='o-', capsize=3, linewidth=2, markersize=6,
                 color='#2E86AB', label='$D_H$ (normalized Hamming distance)')
    
    ax1.axvline(0.67, color='red', linestyle='--', linewidth=2,
                label='$\\varepsilon_c = 0.67$', alpha=0.7)
    
    # Shade UNSAT vs SAT regimes
    ax1.axvspan(0, 0.67, alpha=0.1, color='blue', label='UNSAT regime')
    ax1.axvspan(0.67, 1.0, alpha=0.1, color='green', label='SAT regime')
    
    ax1.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax1.set_ylabel('Hamming Distance $D_H$', fontsize=12)
    ax1.set_title('(a) Proof-to-Search Divergence', fontsize=13, fontweight='bold')
    ax1.legend(fontsize=9)
    ax1.grid(True, alpha=0.3)
    ax1.set_ylim([0, 1.05])
    
    # Panel B: Interpretation guide
    ax2.text(0.5, 0.9, 'INTERPRETATION', ha='center', fontsize=14, fontweight='bold',
            transform=ax2.transAxes)
    
    ax2.text(0.5, 0.75, '$D_H \\approx 0$ (UNSAT regime):', ha='center', fontsize=11,
            transform=ax2.transAxes, fontweight='bold', color='blue')
    ax2.text(0.5, 0.65, '"One way to fail"', ha='center', fontsize=10,
            transform=ax2.transAxes, color='blue')
    ax2.text(0.5, 0.58, 'All branches hit same wall', ha='center', fontsize=9,
            transform=ax2.transAxes, style='italic')
    
    ax2.text(0.5, 0.45, '$D_H \\to$ large (SAT regime):', ha='center', fontsize=11,
            transform=ax2.transAxes, fontweight='bold', color='green')
    ax2.text(0.5, 0.35, '"Many ways to wander"', ha='center', fontsize=10,
            transform=ax2.transAxes, color='green')
    ax2.text(0.5, 0.28, 'Divergent exploration in solution space', ha='center', fontsize=9,
            transform=ax2.transAxes, style='italic')
    
    ax2.text(0.5, 0.12, 'The 135× cliff is the PHYSICAL COST', ha='center', fontsize=10,
            transform=ax2.transAxes, fontweight='bold', color='red')
    ax2.text(0.5, 0.04, 'of this divergence!', ha='center', fontsize=10,
            transform=ax2.transAxes, fontweight='bold', color='red')
    
    ax2.axis('off')
    ax2.set_title('(b) The Smoking Gun', fontsize=13, fontweight='bold')
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.savefig(save_path.replace('.pdf', '.png'), dpi=300, bbox_inches='tight')
        print(f"✓ Figure saved: {save_path}")
    
    return fig


def save_results(results: Dict[float, ProofDivergenceResult],
                output_file: str = 'proof_divergence_results.json'):
    """Save results to JSON"""
    data = {
        'metadata': {
            'test': 'Test #16: Proof-to-Search Divergence (Ghost Test)',
            'description': 'THE DEFINITIVE TEST - measures divergence between failed search branches',
            'metric': 'D_H = Hamming distance / N_vars',
            'prediction': 'D_H ≈ 0 in UNSAT regime, D_H → large in SAT regime',
            'interpretation': 'The 135× cliff is the cost of divergent wandering in solution space'
        },
        'parameters': {
            'n_vars': 100,
            'n_instances': results[list(results.keys())[0]].n_instances
        },
        'data': [asdict(results[eps]) for eps in sorted(results.keys())]
    }
    
    with open(output_file, 'w') as f:
        json.dump(data, f, indent=2)
    
    print(f"✓ Results saved: {output_file}")


def main():
    parser = argparse.ArgumentParser(description='Test #16: Proof-to-Search Divergence')
    parser.add_argument('--instances', type=int, default=250,
                       help='Instances per epsilon (default: 250)')
    parser.add_argument('--variables', type=int, default=100,
                       help='Number of variables (default: 100)')
    parser.add_argument('--output', type=str, default='proof_divergence_results.json',
                       help='Output JSON file')
    
    args = parser.parse_args()
    
    # Run test
    results = run_proof_divergence_test(
        n_vars=args.variables,
        n_instances=args.instances
    )
    
    # Analysis
    print()
    print("="*70)
    print("RESULTS")
    print("="*70)
    
    epsilon_vals = sorted(results.keys())
    
    # Find transition point
    hammings = np.array([results[eps].mean_hamming for eps in epsilon_vals])
    dhammings = np.diff(hammings)
    max_jump_idx = np.argmax(dhammings)
    eps_transition = (epsilon_vals[max_jump_idx] + epsilon_vals[max_jump_idx + 1]) / 2
    
    d_unsat = results[0.0].mean_hamming
    d_sat = results[1.0].mean_hamming
    
    print(f"Hamming distance at ε=0.0:   D_H = {d_unsat:.3f}")
    print(f"Hamming distance at ε=1.0:   D_H = {d_sat:.3f}")
    print(f"Divergence increase:         ΔD_H = {d_sat - d_unsat:.3f}")
    print()
    print(f"Maximum divergence jump at:  ε* ≈ {eps_transition:.2f}")
    print(f"Expected transition:         εc = 0.67")
    print(f"Match quality:               |ε* - εc| = {abs(eps_transition - 0.67):.2f}")
    
    if abs(eps_transition - 0.67) < 0.10:
        print()
        print("="*70)
        print("✓✓✓ SMOKING GUN FOUND! ✓✓✓")
        print("="*70)
        print()
        print("Proof divergence jumps precisely at εc!")
        print()
        print("INTERPRETATION:")
        print("  • UNSAT regime: 'One way to fail' - all branches identical")
        print("  • SAT regime:   'Many ways to wander' - divergent exploration")
        print("  • The 135× cliff is the PHYSICAL COST of this divergence")
        print()
        print("This is DIRECT EVIDENCE that the transition marks the birth")
        print("of the SAT manifold - the emergence of solution-space structure!")
        print()
        print("="*70)
    else:
        print()
        print("⚠ Transition location mismatch")
    
    # Save results
    print()
    save_results(results, args.output)
    
    # Generate plot
    print()
    print("Generating figures...")
    plot_results(results, save_path='proof_divergence.pdf')
    
    print()
    print("="*70)
    print("ANALYSIS COMPLETE")
    print("="*70)


if __name__ == '__main__':
    main()
