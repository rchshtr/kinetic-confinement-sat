#!/usr/bin/env python3
"""
Analyze scaling validation results
Compare ghost funnel phenomenon across n=200, 500, 1000
"""

import json
import glob
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path


def load_results(pattern='scaling_results/scaling_n*.json'):
    """Load all scaling validation results."""
    results = {}
    for filepath in sorted(glob.glob(pattern)):
        with open(filepath, 'r') as f:
            data = json.load(f)
            n = data['metadata']['n_vars']
            results[n] = data
    return results


def print_cliff_comparison(results):
    """Print cliff ratios across all problem sizes."""
    print("\n" + "="*70)
    print("CLIFF RATIO COMPARISON ACROSS PROBLEM SIZES")
    print("="*70)
    print(f"{'Solver':<15} {'n=100':<12} {'n=200':<12} {'n=500':<12} {'n=1000':<12}")
    print("-"*70)
    
    # Note: n=100 data is from production_solvers_comparison_n100_i250.json
    n100_ratios = {
        'MiniSat22': 204.2,
        'Glucose3': 238.9,
        'CaDiCaL153': 554.1
    }
    
    for solver_name in ['MiniSat22', 'Glucose3', 'CaDiCaL153']:
        ratios = [f"{n100_ratios[solver_name]:.1f}×"]
        
        for n in sorted(results.keys()):
            solver_data = results[n]['solvers'].get(solver_name, {})
            ratio = solver_data.get('cliff_ratio')
            if ratio:
                ratios.append(f"{ratio:.1f}×")
            else:
                ratios.append("N/A")
        
        print(f"{solver_name:<15} {ratios[0]:<12} {ratios[1]:<12} {ratios[2]:<12} {ratios[3]:<12}")
    
    print("="*70)


def analyze_scaling_behavior(results):
    """Analyze whether ghost funnels persist with scaling."""
    print("\n" + "="*70)
    print("SCALING BEHAVIOR ANALYSIS")
    print("="*70)
    
    for solver_name in ['MiniSat22', 'Glucose3', 'CaDiCaL153']:
        print(f"\n{solver_name}:")
        
        sizes = []
        ratios = []
        
        for n in sorted(results.keys()):
            solver_data = results[n]['solvers'].get(solver_name, {})
            ratio = solver_data.get('cliff_ratio')
            if ratio:
                sizes.append(n)
                ratios.append(ratio)
        
        if len(ratios) >= 2:
            # Check trend
            if ratios[-1] > ratios[0] * 0.8:
                trend = "PERSISTS (ratio maintained or increased)"
            elif ratios[-1] > ratios[0] * 0.3:
                trend = "WEAKENS (ratio decreased but still significant)"
            else:
                trend = "DISAPPEARS (ratio collapsed)"
            
            print(f"  Trend: {trend}")
            print(f"  n={sizes[0]}: {ratios[0]:.1f}× → n={sizes[-1]}: {ratios[-1]:.1f}×")
    
    print("="*70)


def check_cliff_location(results):
    """Check if cliff remains at ε≈0.67 across problem sizes."""
    print("\n" + "="*70)
    print("CLIFF LOCATION ANALYSIS (Peak ε Value)")
    print("="*70)
    
    for n in sorted(results.keys()):
        print(f"\nn={n} variables:")
        
        for solver_name in ['MiniSat22', 'Glucose3', 'CaDiCaL153']:
            solver_data = results[n]['solvers'].get(solver_name, {})
            data_points = solver_data.get('data', [])
            
            if data_points:
                # Find epsilon with maximum mean decisions
                max_epsilon = None
                max_decisions = 0
                
                for point in data_points:
                    if 'decisions_mean' in point:
                        if point['decisions_mean'] > max_decisions:
                            max_decisions = point['decisions_mean']
                            max_epsilon = point['epsilon']
                
                if max_epsilon is not None:
                    print(f"  {solver_name:<15}: Peak at ε={max_epsilon:.2f} ({max_decisions:.1f} decisions)")
    
    print("="*70)


def create_scaling_plot(results, output_file='scaling_comparison.pdf'):
    """Create visualization of scaling behavior."""
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    
    solvers = ['MiniSat22', 'Glucose3', 'CaDiCaL153']
    colors = ['blue', 'green', 'red']
    
    for idx, solver_name in enumerate(solvers):
        ax = axes[idx]
        
        for n in sorted(results.keys()):
            solver_data = results[n]['solvers'].get(solver_name, {})
            data_points = solver_data.get('data', [])
            
            if data_points:
                epsilons = [p['epsilon'] for p in data_points if 'decisions_mean' in p]
                decisions = [p['decisions_mean'] for p in data_points if 'decisions_mean' in p]
                
                ax.plot(epsilons, decisions, marker='o', label=f'n={n}', linewidth=2)
        
        ax.set_xlabel('ε (3-clause fraction)', fontsize=12)
        ax.set_ylabel('Mean Decisions', fontsize=12)
        ax.set_title(solver_name, fontsize=14, fontweight='bold')
        ax.set_yscale('log')
        ax.grid(True, alpha=0.3)
        ax.legend()
    
    plt.tight_layout()
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"\n✓ Scaling plot saved to: {output_file}")


def main():
    # Load results
    results = load_results()
    
    if not results:
        print("ERROR: No scaling results found in scaling_results/")
        print("Run experiments first: ./run_scaling_experiments.sh")
        return
    
    print(f"\nFound results for problem sizes: {sorted(results.keys())}")
    
    # Print comprehensive analysis
    print_cliff_comparison(results)
    analyze_scaling_behavior(results)
    check_cliff_location(results)
    
    # Create visualization
    try:
        create_scaling_plot(results)
    except Exception as e:
        print(f"\nNote: Could not create plot: {e}")
        print("(matplotlib may not be installed)")
    
    print("\n" + "="*70)
    print("CONCLUSION")
    print("="*70)
    print("Based on the cliff ratios across problem sizes:")
    print("")
    print("If ratios PERSIST (>80% of original):")
    print("  → Ghost funnels are a FUNDAMENTAL phenomenon")
    print("  → Paper's main claims are VALIDATED")
    print("")
    print("If ratios WEAKEN (30-80% of original):")
    print("  → Ghost funnels exist but scale differently")
    print("  → Paper needs SIGNIFICANT revisions")
    print("")
    print("If ratios DISAPPEAR (<30% of original):")
    print("  → Ghost funnels are FINITE-SIZE artifacts")
    print("  → Paper's main thesis FAILS")
    print("="*70 + "\n")


if __name__ == '__main__':
    main()
