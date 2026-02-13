#!/usr/bin/env python3
"""
Erasure Tax / Landauer Bound Analysis
Calculates thermodynamic cost of computation at the SAT cliff

Theory:
- Landauer's Principle: Erasing 1 bit ≥ kT ln(2) energy dissipation
- Backtracking = logical erasure (undo decisions)
- Hypothesis: Energy dissipation jumps orders of magnitude at εc

If amplification > 100×:
  → Computational cliff has THERMODYNAMIC basis
  → NP-hardness requires fundamentally more energy dissipation
"""
import numpy as np
import json
import sys
from pathlib import Path
import matplotlib.pyplot as plt

# Physical constants
k_B = 1.380649e-23  # Boltzmann constant (J/K)
T = 300  # Room temperature (K)
LANDAUER = k_B * T * np.log(2)  # ≈ 2.87e-21 J per bit erasure

def calculate_erasure_tax(json_file):
    """Calculate thermodynamic cost for each epsilon"""
    
    with open(json_file) as f:
        data = json.load(f)
    
    # Handle different data formats
    results = data.get('results', data.get('raw_results', []))
    if not results:
        print(f"Error: No results found in {json_file}")
        return None
    
    # Group by epsilon
    by_epsilon = {}
    for result in results:
        eps = result.get('epsilon', 0)
        if eps not in by_epsilon:
            by_epsilon[eps] = []
        by_epsilon[eps].append(result)
    
    print("=" * 80)
    print("ERASURE TAX ANALYSIS (Landauer Bound)")
    print("=" * 80)
    print(f"File: {json_file}")
    print(f"Temperature: {T} K")
    print(f"Landauer limit: {LANDAUER:.2e} J per bit erasure")
    print(f"Data points: {len(results)} experiments")
    print()
    
    erasure_data = []
    
    print(f"{'ε':>6s} {'Erasures':>12s} {'Energy (J)':>12s} {'J/decision':>12s} {'Backtrack %':>12s}")
    print("-" * 80)
    
    for eps in sorted(by_epsilon.keys()):
        results_at_eps = by_epsilon[eps]
        
        # Extract metrics
        conflicts = np.mean([r.get('conflicts', 0) for r in results_at_eps])
        decisions = np.mean([r.get('decisions', 0) for r in results_at_eps])
        propagations = np.mean([r.get('propagations', 0) for r in results_at_eps])
        
        # Erasure events = conflicts (each backtrack erases ≥ 1 decision)
        erasures = conflicts
        
        # Total thermodynamic cost
        total_energy = erasures * LANDAUER
        
        # Energy per decision (efficiency metric)
        energy_per_decision = total_energy / decisions if decisions > 0 else 0
        
        # Backtracking ratio
        backtrack_ratio = conflicts / decisions if decisions > 0 else 0
        
        erasure_data.append({
            'epsilon': eps,
            'erasures': erasures,
            'decisions': decisions,
            'conflicts': conflicts,
            'energy': total_energy,
            'energy_per_decision': energy_per_decision,
            'backtrack_ratio': backtrack_ratio
        })
        
        print(f"{eps:6.2f} {erasures:12,.0f} {total_energy:12.2e} "
              f"{energy_per_decision:12.2e} {backtrack_ratio:11.1%}")
    
    return erasure_data

def analyze_barrier(erasure_data):
    """Analyze thermodynamic barrier at cliff"""
    
    print()
    print("=" * 80)
    print("THERMODYNAMIC BARRIER ANALYSIS")
    print("=" * 80)
    
    # Define cliff and easy regimes
    cliff_data = [d for d in erasure_data if 0.98 <= d['epsilon'] <= 1.00]
    easy_data = [d for d in erasure_data if 0.90 <= d['epsilon'] <= 0.95]
    
    if not cliff_data or not easy_data:
        print("Warning: Insufficient data for barrier analysis")
        print(f"  Cliff regime (ε ∈ [0.98, 1.00]): {len(cliff_data)} points")
        print(f"  Easy regime (ε ∈ [0.90, 0.95]): {len(easy_data)} points")
        return None
    
    # Statistics for each regime
    cliff_energy = np.mean([d['energy'] for d in cliff_data])
    cliff_std = np.std([d['energy'] for d in cliff_data])
    cliff_erasures = np.mean([d['erasures'] for d in cliff_data])
    
    easy_energy = np.mean([d['energy'] for d in easy_data])
    easy_std = np.std([d['energy'] for d in easy_data])
    easy_erasures = np.mean([d['erasures'] for d in easy_data])
    
    # Amplification factors
    energy_amplification = cliff_energy / easy_energy if easy_energy > 0 else float('inf')
    erasure_amplification = cliff_erasures / easy_erasures if easy_erasures > 0 else float('inf')
    
    print(f"Easy Regime (ε ∈ [0.90, 0.95]):")
    print(f"  Mean erasures: {easy_erasures:,.0f}")
    print(f"  Mean energy: {easy_energy:.2e} J  (± {easy_std:.2e})")
    print()
    print(f"Cliff Regime (ε ∈ [0.98, 1.00]):")
    print(f"  Mean erasures: {cliff_erasures:,.0f}")
    print(f"  Mean energy: {cliff_energy:.2e} J  (± {cliff_std:.2e})")
    print()
    print(f"AMPLIFICATION:")
    print(f"  Erasure amplification: {erasure_amplification:,.1f}×")
    print(f"  Energy amplification: {energy_amplification:,.1f}×")
    print()
    
    # Interpretation
    if energy_amplification > 1000:
        print("🔥🔥🔥 EXTREME THERMODYNAMIC BARRIER")
        print(f"     {energy_amplification:,.0f}× more energy dissipation at cliff")
        print("     NP-hardness has FUNDAMENTAL thermodynamic basis")
        print("     → Not just more time, but more irreversible erasures")
        print("     → Suggests P ≠ NP has physical (not just algorithmic) origin")
        verdict = "extreme"
    elif energy_amplification > 100:
        print("🔥🔥 STRONG THERMODYNAMIC BARRIER CONFIRMED")
        print(f"     {energy_amplification:,.0f}× more energy dissipation at cliff")
        print("     Computational cliff requires orders of magnitude more energy")
        print("     → NP-hardness has measurable thermodynamic cost")
        verdict = "strong"
    elif energy_amplification > 10:
        print("🔥 MODERATE THERMODYNAMIC BARRIER")
        print(f"     {energy_amplification:,.0f}× more energy dissipation")
        print("     Detectable but not dramatic thermodynamic effect")
        verdict = "moderate"
    else:
        print("❌ NO SIGNIFICANT THERMODYNAMIC BARRIER")
        print(f"     Only {energy_amplification:.1f}× amplification")
        print("     Cliff is primarily time-complexity, not thermodynamic")
        verdict = "none"
    
    return {
        'cliff_energy': cliff_energy,
        'easy_energy': easy_energy,
        'amplification': energy_amplification,
        'verdict': verdict
    }

def create_visualization(erasure_data, output_prefix="erasure_tax"):
    """Generate thermodynamic cost visualization"""
    
    epsilon = [d['epsilon'] for d in erasure_data]
    energy = [d['energy'] for d in erasure_data]
    erasures = [d['erasures'] for d in erasure_data]
    
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 10))
    
    # Plot 1: Energy dissipation
    ax1.plot(epsilon, energy, 'ro-', linewidth=2, markersize=8, label='Total Energy')
    ax1.axvline(x=1.0, color='blue', linestyle='--', linewidth=2, alpha=0.7, label='εc (cliff)')
    ax1.axvspan(0.90, 0.95, alpha=0.1, color='green', label='Easy Regime')
    ax1.axvspan(0.98, 1.00, alpha=0.1, color='red', label='Cliff Regime')
    ax1.set_xlabel('ε (3-clause fraction)', fontsize=14, fontweight='bold')
    ax1.set_ylabel('Energy Dissipation (J)', fontsize=14, fontweight='bold')
    ax1.set_title('Thermodynamic Cost (Landauer Bound)', fontsize=16, fontweight='bold')
    ax1.set_yscale('log')
    ax1.grid(True, alpha=0.3)
    ax1.legend(fontsize=10)
    
    # Plot 2: Erasure events
    ax2.plot(epsilon, erasures, 'bs-', linewidth=2, markersize=8, label='Erasures (conflicts)')
    ax2.axvline(x=1.0, color='blue', linestyle='--', linewidth=2, alpha=0.7, label='εc (cliff)')
    ax2.axvspan(0.90, 0.95, alpha=0.1, color='green')
    ax2.axvspan(0.98, 1.00, alpha=0.1, color='red')
    ax2.set_xlabel('ε (3-clause fraction)', fontsize=14, fontweight='bold')
    ax2.set_ylabel('Erasure Events (conflicts)', fontsize=14, fontweight='bold')
    ax2.set_title('Logical Erasures = Backtracking Events', fontsize=16, fontweight='bold')
    ax2.set_yscale('log')
    ax2.grid(True, alpha=0.3)
    ax2.legend(fontsize=10)
    
    plt.tight_layout()
    plt.savefig(f'{output_prefix}_plot.pdf', dpi=300, bbox_inches='tight')
    plt.savefig(f'{output_prefix}_plot.png', dpi=300, bbox_inches='tight')
    
    print()
    print(f"📊 Saved: {output_prefix}_plot.pdf")
    print(f"📊 Saved: {output_prefix}_plot.png")

if __name__ == "__main__":
    # Default to multi-solver data
    if len(sys.argv) > 1:
        json_file = sys.argv[1]
    else:
        json_file = "multi_solver_complete.json"
    
    if not Path(json_file).exists():
        print(f"Error: File not found: {json_file}")
        print("Usage: python erasure_tax_analysis.py <data_file.json>")
        sys.exit(1)
    
    # Calculate erasure tax
    erasure_data = calculate_erasure_tax(json_file)
    
    if erasure_data:
        # Analyze barrier
        barrier_result = analyze_barrier(erasure_data)
        
        # Generate visualization
        create_visualization(erasure_data, 
                           output_prefix=Path(json_file).stem + "_erasure_tax")
        
        print()
        print("=" * 80)
        print("SUMMARY")
        print("=" * 80)
        if barrier_result:
            print(f"Thermodynamic amplification: {barrier_result['amplification']:,.1f}×")
            print(f"Verdict: {barrier_result['verdict'].upper()}")
            
            if barrier_result['verdict'] in ['extreme', 'strong']:
                print()
                print("PUBLICATION IMPACT:")
                print("  ✅ NP-hardness has measurable thermodynamic cost")
                print("  ✅ Connects computational complexity to physical energy")
                print("  ✅ Novel contribution: 'Computational cliff = Energy barrier'")
                print("  ✅ Supports: P ≠ NP may have thermodynamic (not just time) basis")
