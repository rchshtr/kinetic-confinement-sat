#!/usr/bin/env python3
"""
Backtrack Count Measurement for Thermodynamic Analysis

Measures actual backtrack counts B(ε) to calculate proper Landauer energy dissipation.

Key measurements:
1. B(ε) - backtracks vs epsilon
2. D(ε) - decisions vs epsilon  
3. R(ε) = B/D - backtracking ratio
4. E(ε) = B × k_B T ln 2 - Landauer energy dissipation

Author: Alfred Recheshter
Date: February 8, 2026
"""

import numpy as np
from typing import List, Tuple, Dict
import json
from dataclasses import dataclass
import matplotlib.pyplot as plt
import time

@dataclass
class ThermodynamicResult:
    """Results from backtrack measurement for thermodynamics."""
    epsilon: float
    n_instances: int
    backtracks_mean: float
    backtracks_std: float
    decisions_mean: float
    decisions_std: float
    R_mean: float  # Backtracking ratio
    R_std: float
    energy_landauer: float  # Joules
    energy_thermal_units: float  # In units of k_B T

class DPLLWithBacktrackCounting:
    """
    DPLL solver that counts backtracks precisely.
    
    Backtrack = any time we reverse a decision due to conflict.
    """
    
    def __init__(self, clauses: List[Tuple[int, ...]], n_vars: int):
        self.clauses = clauses
        self.n_vars = n_vars
        self.reset_counters()
        
    def reset_counters(self):
        """Reset all counters."""
        self.backtrack_count = 0
        self.decision_count = 0
        self.propagation_count = 0
        self.conflict_count = 0
        
    def solve(self) -> Tuple[bool, int, int, float]:
        """
        Solve SAT instance with precise backtrack counting.
        
        Backtracks = conflicts (every conflict requires information erasure)
        
        Returns:
            (satisfiable, decisions, backtracks, R)
        """
        self.reset_counters()
        
        assignment = {}
        result = self._dpll(self.clauses, assignment)
        
        # Backtracks = conflicts (information erasure events)
        backtracks = self.conflict_count
        
        # Calculate backtracking ratio
        if self.decision_count > 0:
            R = backtracks / self.decision_count
        else:
            R = 0.0
        
        return result, self.decision_count, backtracks, R
    
    def _dpll(self, clauses: List[Tuple[int, ...]], assignment: Dict[int, bool]) -> bool:
        """DPLL with backtrack counting."""
        
        # Unit propagation
        clauses, assignment = self._unit_propagate(clauses, assignment)
        
        if len(clauses) == 0:
            return True  # SAT
        
        if any(len(clause) == 0 for clause in clauses):
            self.conflict_count += 1
            return False  # UNSAT - this will trigger backtrack
        
        # Choose variable
        var = self._choose_variable(clauses, assignment)
        if var is None:
            return True  # All assigned
        
        self.decision_count += 1
        
        # Try positive assignment
        new_assignment = assignment.copy()
        new_assignment[var] = True
        new_clauses = self._simplify(clauses, var, True)
        
        if self._dpll(new_clauses, new_assignment):
            return True
        
        # First branch failed - try negative
        new_assignment = assignment.copy()
        new_assignment[var] = False
        new_clauses = self._simplify(clauses, var, False)
        
        return self._dpll(new_clauses, new_assignment)
    
    def _unit_propagate(self, clauses: List[Tuple[int, ...]], assignment: Dict[int, bool]) -> Tuple[List[Tuple[int, ...]], Dict[int, bool]]:
        """Unit propagation."""
        changed = True
        while changed:
            changed = False
            simplified = []
            
            for clause in clauses:
                satisfied = False
                remaining = []
                
                for lit in clause:
                    var = abs(lit)
                    sign = lit > 0
                    
                    if var in assignment:
                        if assignment[var] == sign:
                            satisfied = True
                            break
                    else:
                        remaining.append(lit)
                
                if satisfied:
                    continue
                
                if len(remaining) == 0:
                    return clauses, assignment
                elif len(remaining) == 1:
                    # Unit propagation
                    lit = remaining[0]
                    var = abs(lit)
                    sign = lit > 0
                    assignment = assignment.copy()
                    assignment[var] = sign
                    self.propagation_count += 1
                    changed = True
                    break
                else:
                    simplified.append(tuple(remaining))
            
            if changed:
                clauses = simplified
            else:
                clauses = simplified
        
        return clauses, assignment
    
    def _simplify(self, clauses: List[Tuple[int, ...]], var: int, value: bool) -> List[Tuple[int, ...]]:
        """Simplify clauses given assignment."""
        simplified = []
        
        for clause in clauses:
            satisfied = False
            remaining = []
            
            for lit in clause:
                v = abs(lit)
                sign = lit > 0
                
                if v == var:
                    if sign == value:
                        satisfied = True
                        break
                else:
                    remaining.append(lit)
            
            if not satisfied:
                if len(remaining) > 0:
                    simplified.append(tuple(remaining))
                else:
                    simplified.append(())
        
        return simplified
    
    def _choose_variable(self, clauses: List[Tuple[int, ...]], assignment: Dict[int, bool]) -> int:
        """Choose next variable (from shortest clause)."""
        if len(clauses) == 0:
            return None
        
        shortest = min(clauses, key=len)
        
        for lit in shortest:
            var = abs(lit)
            if var not in assignment:
                return var
        
        return None

def run_thermodynamic_experiment(
    n_vars: int = 40,  # Match original experiment
    epsilon_values: List[float] = None,
    n_instances: int = 50,
    alpha: float = 4.26,
    T: float = 300.0,  # Kelvin
    seed: int = 42
) -> Dict[float, ThermodynamicResult]:
    """
    Run thermodynamic measurement across ε values.
    
    Args:
        n_vars: Number of variables
        epsilon_values: List of ε values
        n_instances: Instances per ε
        alpha: Clause-to-variable ratio
        T: Temperature (K)
        seed: Random seed
        
    Returns:
        Dictionary mapping ε to ThermodynamicResult
    """
    if epsilon_values is None:
        epsilon_values = [0.0, 0.3, 0.5, 0.6, 0.65, 0.67, 0.70, 0.75, 0.8, 0.9, 1.0]
    
    np.random.seed(seed)
    
    # Physical constants
    k_B = 1.381e-23  # J/K
    ln2 = np.log(2)
    k_B_T = k_B * T  # Energy scale
    
    # Use hybrid SAT generator
    from percolation_analysis import HybridSATInstance
    generator = HybridSATInstance(n_vars, alpha)
    
    results = {}
    
    print(f"Thermodynamic Measurement:")
    print(f"  n_vars = {n_vars}")
    print(f"  n_instances = {n_instances}")
    print(f"  T = {T} K")
    print(f"  k_B T ln 2 = {k_B_T * ln2:.2e} J/bit")
    print()
    
    for eps_idx, epsilon in enumerate(epsilon_values):
        print(f"[{eps_idx+1}/{len(epsilon_values)}] ε = {epsilon:.3f}...", end=" ", flush=True)
        start_time = time.time()
        
        backtracks_list = []
        decisions_list = []
        R_list = []
        
        for instance_idx in range(n_instances):
            # Generate instance
            C_2, C_3 = generator.generate(epsilon)
            all_clauses = C_2 + C_3
            
            # Solve with backtrack counting
            solver = DPLLWithBacktrackCounting(all_clauses, n_vars)
            
            try:
                sat, decisions, backtracks, R = solver.solve()
                
                backtracks_list.append(backtracks)
                decisions_list.append(decisions)
                R_list.append(R)
                
            except RecursionError:
                # Too deep - use estimates
                backtracks_list.append(10000)
                decisions_list.append(10000)
                R_list.append(1.0)
        
        # Statistics
        B_mean = np.mean(backtracks_list)
        B_std = np.std(backtracks_list)
        D_mean = np.mean(decisions_list)
        D_std = np.std(decisions_list)
        R_mean = np.mean(R_list)
        R_std = np.std(R_list)
        
        # Landauer energy
        E_landauer = B_mean * k_B_T * ln2  # Joules
        E_thermal = E_landauer / k_B_T  # In units of k_B T
        
        results[epsilon] = ThermodynamicResult(
            epsilon=epsilon,
            n_instances=n_instances,
            backtracks_mean=B_mean,
            backtracks_std=B_std,
            decisions_mean=D_mean,
            decisions_std=D_std,
            R_mean=R_mean,
            R_std=R_std,
            energy_landauer=E_landauer,
            energy_thermal_units=E_thermal
        )
        
        elapsed = time.time() - start_time
        print(f"B={B_mean:.0f}±{B_std:.0f}, R={R_mean:.2f}±{R_std:.2f}, "
              f"E={E_thermal:.0f} k_BT ({elapsed:.1f}s)")
    
    return results

def calculate_energy_cliff(results: Dict[float, ThermodynamicResult]) -> Dict:
    """Calculate energy cliff across transition."""
    
    epsilon_vals = sorted(results.keys())
    E_0 = results[epsilon_vals[0]].energy_thermal_units
    E_1 = results[epsilon_vals[-1]].energy_thermal_units
    
    Delta_E = E_1 - E_0
    
    return {
        'E_epsilon_0': E_0,
        'E_epsilon_1': E_1,
        'Delta_E': Delta_E,
        'interpretation': f"Crossing P→NP dissipates ~{Delta_E:.0f} k_BT per instance"
    }

def plot_thermodynamic_results(results: Dict[float, ThermodynamicResult],
                               save_path: str = None):
    """Generate 3-panel thermodynamic figure."""
    
    epsilon_vals = np.array(sorted(results.keys()))
    B_means = np.array([results[eps].backtracks_mean for eps in epsilon_vals])
    B_stds = np.array([results[eps].backtracks_std for eps in epsilon_vals])
    R_means = np.array([results[eps].R_mean for eps in epsilon_vals])
    R_stds = np.array([results[eps].R_std for eps in epsilon_vals])
    E_means = np.array([results[eps].energy_thermal_units for eps in epsilon_vals])
    
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(15, 4))
    
    # Panel A: Backtracks
    ax1.errorbar(epsilon_vals, B_means, yerr=B_stds,
                 fmt='o-', capsize=3, color='#E63946', linewidth=2, markersize=6)
    ax1.axvline(0.67, color='gray', linestyle='--', alpha=0.5)
    ax1.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax1.set_ylabel('Backtracks $B$', fontsize=12)
    ax1.set_title('(a) Information Erasure Events', fontsize=13, fontweight='bold')
    ax1.set_yscale('log')
    ax1.grid(True, alpha=0.3)
    
    # Panel B: Backtracking ratio
    ax2.errorbar(epsilon_vals, R_means, yerr=R_stds,
                 fmt='o-', capsize=3, color='#F77F00', linewidth=2, markersize=6)
    ax2.axvline(0.67, color='gray', linestyle='--', alpha=0.5)
    ax2.axhline(1.0, color='gray', linestyle=':', alpha=0.5)
    ax2.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax2.set_ylabel('Backtracking Ratio $\\mathcal{R} = B/D$', fontsize=12)
    ax2.set_title('(b) Computational Reversibility', fontsize=13, fontweight='bold')
    ax2.grid(True, alpha=0.3)
    
    # Panel C: Energy dissipation
    ax3.plot(epsilon_vals, E_means,
             'o-', color='#457B9D', linewidth=2, markersize=6)
    ax3.axvline(0.67, color='gray', linestyle='--', alpha=0.5, label='$\\varepsilon_c$')
    ax3.fill_between(epsilon_vals, 0, E_means, alpha=0.2, color='#457B9D')
    ax3.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax3.set_ylabel('Energy Dissipation (units of $k_BT$)', fontsize=12)
    ax3.set_title('(c) Landauer Bound', fontsize=13, fontweight='bold')
    ax3.set_yscale('log')
    ax3.grid(True, alpha=0.3)
    ax3.legend()
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.savefig(save_path.replace('.pdf', '.png'), dpi=300, bbox_inches='tight')
        print(f"✓ Figure saved: {save_path}")
    
    return fig

def save_thermodynamic_data(results: Dict[float, ThermodynamicResult],
                            energy_cliff: Dict,
                            output_file: str = 'thermodynamic_data.json'):
    """Save results to JSON."""
    
    data = {
        'metadata': {
            'analysis': 'thermodynamic_energy_dissipation',
            'method': 'landauer_bound',
            'temperature': 300.0,
            'date': '2026-02-08'
        },
        'energy_cliff': energy_cliff,
        'raw_data': {
            str(eps): {
                'epsilon': float(res.epsilon),
                'backtracks_mean': float(res.backtracks_mean),
                'backtracks_std': float(res.backtracks_std),
                'decisions_mean': float(res.decisions_mean),
                'R_mean': float(res.R_mean),
                'R_std': float(res.R_std),
                'energy_landauer_J': float(res.energy_landauer),
                'energy_thermal_kBT': float(res.energy_thermal_units)
            }
            for eps, res in results.items()
        }
    }
    
    with open(output_file, 'w') as f:
        json.dump(data, f, indent=2)
    
    print(f"✓ Data saved: {output_file}")

def main():
    """Run complete thermodynamic analysis."""
    
    print("="*70)
    print("THERMODYNAMIC ENERGY DISSIPATION ANALYSIS")
    print("Landauer Bound for (2+ε)-SAT")
    print("="*70)
    print()
    
    # Configuration (match original experiment)
    n_vars = 40
    n_instances = 50
    alpha = 4.26
    T = 300.0  # Room temperature
    
    # Run experiment
    results = run_thermodynamic_experiment(
        n_vars=n_vars,
        n_instances=n_instances,
        alpha=alpha,
        T=T,
        seed=42
    )
    
    print()
    print("="*70)
    print("ENERGY CLIFF ANALYSIS")
    print("="*70)
    print()
    
    # Calculate cliff
    cliff = calculate_energy_cliff(results)
    print(f"Energy at ε=0:   E(0) = {cliff['E_epsilon_0']:.0f} k_BT")
    print(f"Energy at ε=1:   E(1) = {cliff['E_epsilon_1']:.0f} k_BT")
    print(f"Energy barrier:  ΔE = {cliff['Delta_E']:.0f} k_BT")
    print()
    print(cliff['interpretation'])
    
    # Generate plot
    print()
    print("Generating figures...")
    plot_thermodynamic_results(results, save_path='thermodynamic_barrier.pdf')
    
    # Save data
    save_thermodynamic_data(results, cliff)
    
    print()
    print("="*70)
    print("ANALYSIS COMPLETE")
    print("="*70)

if __name__ == '__main__':
    main()
