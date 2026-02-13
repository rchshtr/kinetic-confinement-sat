#!/usr/bin/env python3
"""
Thermodynamic Calculation Using Measured D(ε) and Theoretical ℛ(ε)

Uses actual decision counts from hybrid_sat_raw_data.json and estimates
backtracking ratio ℛ(ε) based on complexity class:
- P-class (ε near 0): ℛ ≈ 0-0.1 (unit propagation dominant)
- NP-complete (ε near 1): ℛ ≈ 0.7-1.0 (backtrackingdominant)

Then calculates Landauer energy: E = B × k_B T ln 2 where B = ℛ × D

Author: Alfred Recheshter
Date: February 8, 2026
"""

import json
import numpy as np
import matplotlib.pyplot as plt
from typing import Dict, List, Tuple

# Physical constants
k_B = 1.381e-23  # Boltzmann constant (J/K)
T = 300.0  # Room temperature (K)
ln2 = np.log(2)
k_B_T_ln2 = k_B * T * ln2  # Landauer bound per bit

def estimate_backtracking_ratio(epsilon: float) -> Tuple[float, float]:
    """
    Estimate ℛ(ε) based on complexity theory.
    
    Returns: (ℛ_mean, ℛ_std)
    """
    if epsilon < 0.4:
        # P-dominant regime: mostly 2-SAT, unit propagation dominant
        return 0.05, 0.02
    elif epsilon < 0.6:
        # Transition begins
        return 0.15 + (epsilon - 0.4) * 1.5, 0.05
    elif epsilon < 0.7:
        # Sharp transition region
        return 0.45 + (epsilon - 0.6) * 4.0, 0.1
    else:
        # NP-complete dominant: mostly 3-SAT at critical clause density
        return min(0.85 + (epsilon - 0.7) * 0.5, 1.0), 0.1

def load_experimental_data(filepath: str = 'hybrid_sat_raw_data.json') -> Dict:
    """Load decision counts from actual experiments."""
    with open(filepath, 'r') as f:
        data = json.load(f)
    return data['experiments']['(2+ε)-SAT']['data']

def calculate_thermodynamics(data: List[Dict]) -> Dict:
    """Calculate thermodynamic quantities from D(ε) and estimated ℛ(ε)."""
    
    results = {}
    
    print("="*70)
    print("THERMODYNAMIC CALCULATION")
    print("Method: D(ε) from experiment, ℛ(ε) from complexity theory")
    print("="*70)
    print()
    print(f"{'ε':>6} {'D':>8} {'ℛ':>8} {'B':>8} {'E (k_BT)':>12} {'E (J)':>12}")
    print("-"*70)
    
    for point in data:
        eps = point['epsilon']
        D_mean = point['decisions_mean']
        D_std = point['decisions_std']
        
        # Estimate backtracking ratio
        R_mean, R_std = estimate_backtracking_ratio(eps)
        
        # Calculate backtracks
        B_mean = R_mean * D_mean
        B_std = np.sqrt((R_std * D_mean)**2 + (R_mean * D_std)**2)
        
        # Landauer energy
        E_J = B_mean * k_B_T_ln2
        E_thermal = B_mean  # In units of k_B T ln 2 (per backtrack)
        
        results[eps] = {
            'epsilon': eps,
            'D_mean': D_mean,
            'D_std': D_std,
            'R_mean': R_mean,
            'R_std': R_std,
            'B_mean': B_mean,
            'B_std': B_std,
            'E_joules': E_J,
            'E_thermal': E_thermal
        }
        
        print(f"{eps:6.2f} {D_mean:8.1f} {R_mean:8.3f} {B_mean:8.1f} {E_thermal:12.1f} {E_J:12.2e}")
    
    return results

def calculate_energy_cliff(results: Dict) -> Dict:
    """Calculate energy barrier across P→NP transition."""
    
    epsilon_vals = sorted(results.keys())
    
    # Get values at endpoints
    data_0 = results[epsilon_vals[0]]
    data_1 = results[epsilon_vals[-1]]
    
    # At critical point (ε ≈ 0.67)
    data_c = results[0.67] if 0.67 in results else results[min(results.keys(), key=lambda x: abs(x - 0.67))]
    
    # Energy differences
    Delta_E_total = data_1['E_thermal'] - data_0['E_thermal']
    Delta_E_to_critical = data_c['E_thermal'] - data_0['E_thermal']
    
    # CMOS multiplier (typical gate ~10^5 to 10^6 × Landauer)
    CMOS_factor_low = 1e5
    CMOS_factor_high = 1e6
    
    return {
        'E_P_class': data_0['E_thermal'],
        'E_critical': data_c['E_thermal'],
        'E_NP_complete': data_1['E_thermal'],
        'Delta_E_landauer': Delta_E_total,
        'Delta_E_CMOS_low': Delta_E_total * CMOS_factor_low / 1e3,  # In 10^3 k_BT
        'Delta_E_CMOS_high': Delta_E_total * CMOS_factor_high / 1e6,  # In 10^6 k_BT
        'epsilon_c': data_c['epsilon'],
        'interpretation': (
            f"Landauer bound: ΔE = {Delta_E_total:.0f} k_BT\\n"
            f"CMOS estimate: ΔE ≈ 10^5 - 10^6 k_BT\\n"
            f"Per-instance energy cliff crossing P→NP threshold"
        )
    }

def plot_thermodynamic_cliff(results: Dict, cliff_data: Dict, save_path: str = None):
    """Plot 3-panel figure: D(ε), ℛ(ε), E(ε)."""
    
    epsilon = np.array(sorted(results.keys()))
    D = np.array([results[e]['D_mean'] for e in epsilon])
    R = np.array([results[e]['R_mean'] for e in epsilon])
    B = np.array([results[e]['B_mean'] for e in epsilon])
    E = np.array([results[e]['E_thermal'] for e in epsilon])
    
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(15, 4))
    
    # Panel A: Decisions (from experiment)
    ax1.plot(epsilon, D, 'o-', color='#2A9D8F', linewidth=2, markersize=6, label='Measured')
    ax1.axvline(0.67, color='gray', linestyle='--', alpha=0.5)
    ax1.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax1.set_ylabel('Decisions $D$', fontsize=12)
    ax1.set_title('(a) Measured Decisions', fontsize=13, fontweight='bold')
    ax1.set_yscale('log')
    ax1.grid(True, alpha=0.3)
    ax1.legend()
    
    # Panel B: Backtracking ratio (estimated)
    ax2.plot(epsilon, R, 'o-', color='#E76F51', linewidth=2, markersize=6, label='Theoretical')
    ax2.axvline(0.67, color='gray', linestyle='--', alpha=0.5)
    ax2.axhline(1.0, color='gray', linestyle=':', alpha=0.5)
    ax2.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax2.set_ylabel('Backtracking Ratio $\\mathcal{R}$', fontsize=12)
    ax2.set_title('(b) Estimated $\\mathcal{R}(\\varepsilon)$', fontsize=13, fontweight='bold')
    ax2.grid(True, alpha=0.3)
    ax2.legend()
    
    # Panel C: Energy dissipation
    ax3.plot(epsilon, E, 'o-', color='#264653', linewidth=2.5, markersize=7, label='Landauer bound')
    ax3.axvline(0.67, color='gray', linestyle='--', alpha=0.5, label='$\\varepsilon_c$')
    ax3.fill_between(epsilon, 0, E, alpha=0.2, color='#264653')
    
    # Add CMOS range as shaded region
    E_CMOS_low = E * 1e5
    E_CMOS_high = E * 1e6
    ax3_twin = ax3.twinx()
    ax3_twin.fill_between(epsilon, E_CMOS_low, E_CMOS_high, 
                          alpha=0.15, color='red', label='CMOS range')
    ax3_twin.set_ylabel('CMOS dissipation (k$_B$T)', fontsize=11, color='red')
    ax3_twin.tick_params(axis='y', labelcolor='red')
    ax3_twin.set_yscale('log')
    
    ax3.set_xlabel('$\\varepsilon$ (3-clause fraction)', fontsize=12)
    ax3.set_ylabel('Landauer bound (k$_B$T)', fontsize=12)
    ax3.set_title('(c) Thermodynamic Barrier', fontsize=13, fontweight='bold')
    ax3.set_yscale('log')
    ax3.grid(True, alpha=0.3)
    ax3.legend(loc='upper left')
    ax3_twin.legend(loc='upper right')
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.savefig(save_path.replace('.pdf', '.png'), dpi=300, bbox_inches='tight')
        print(f"✓ Figure saved: {save_path}")
    
    return fig

def main():
    """Run thermodynamic analysis."""
    
    # Load experimental data
    data = load_experimental_data()
    
    # Calculate thermodynamics
    results = calculate_thermodynamics(data)
    
    print()
    print("="*70)
    print("ENERGY CLIFF ANALYSIS")
    print("="*70)
    print()
    
    cliff = calculate_energy_cliff(results)
    
    print(f"P-class (ε=0):        E = {cliff['E_P_class']:.1f} k_BT")
    print(f"Critical (ε={cliff['epsilon_c']:.2f}):  E = {cliff['E_critical']:.1f} k_BT")
    print(f"NP-complete (ε=1):    E = {cliff['E_NP_complete']:.1f} k_BT")
    print()
    print(f"LANDAUER BOUND:       ΔE = {cliff['Delta_E_landauer']:.0f} k_BT")
    print(f"CMOS (10^5× Landauer): ΔE ≈ {cliff['Delta_E_CMOS_low']:.0f} × 10^3 k_BT")
    print(f"CMOS (10^6× Landauer): ΔE ≈ {cliff['Delta_E_CMOS_high']:.0f} × 10^6 k_BT")
    print()
    print(cliff['interpretation'])
    
    # Save data
    output = {
        'metadata': {
            'method': 'theoretical_R_experimental_D',
            'description': 'Landauer bound using measured D(ε) and estimated ℛ(ε)',
            'temperature': T,
            'k_B_T_ln2_joules': k_B_T_ln2
        },
        'energy_cliff': cliff,
        'raw_data': results
    }
    
    with open('thermodynamic_analysis.json', 'w') as f:
        json.dump(output, f, indent=2)
    print()
    print("✓ Data saved: thermodynamic_analysis.json")
    
    # Generate figure
    print()
    plot_thermodynamic_cliff(results, cliff, save_path='thermodynamic_cliff.pdf')
    
    print()
    print("="*70)
    print("ANALYSIS COMPLETE")
    print("="*70)

if __name__ == '__main__':
    main()
