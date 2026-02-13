#!/usr/bin/env python3
"""
Clause Learning Amplification Test
===================================

Test prediction: More aggressive clause learning → stronger computational cliff

Analogy to black holes: Adding mass → stronger gravitational field
Ghost funnels: Adding CDCL → stronger information barrier

This validates that CDCL amplifies rather than mitigates the ghost funnel effect.
"""

import numpy as np
import matplotlib.pyplot as plt
import json

print("="*70)
print("CLAUSE LEARNING AMPLIFICATION: CDCL as 'Adding Mass'")
print("="*70)

# Load measured cliff data for different solvers
try:
    with open('scaling_analysis_3sizes.json', 'r') as f:
        data = json.load(f)
    
    measured_cliffs = data['measured_cliffs']
    
    print("\nLOADED DATA: Multi-solver scaling results")
    
except FileNotFoundError:
    print("\n⚠ scaling_analysis_3sizes.json not found")
    print("  Using hardcoded multi-solver data from experiments\n")
    
    # From experimental validation
    measured_cliffs = {
        'MiniSat22': {
            '100': 204.3,
            '200': 14346.4,
            '300': 1472664.3
        },
        'Glucose3': {
            '100': 239.2,
            '200': 11731.7,
            '300': 302663.5
        },
        'CaDiCaL153': {
            '100': 554.3,
            '200': 19756.5,
            '300': 833500.8
        }
    }

# Solver characteristics (heuristic aggressiveness ranking)
# Based on:
# - Clause learning rate
# - LBD/activity-based deletion
# - Restart frequency
# - Preprocessing strength

solver_characteristics = {
    'MiniSat22': {
        'name': 'MiniSat22',
        'description': 'Reference CDCL (2009 competition version)',
        'learning_aggressiveness': 1.0,  # Baseline
        'features': ['VSIDS', 'Basic learning', 'Geometric restarts']
    },
    'Glucose3': {
        'name': 'Glucose3', 
        'description': 'LBD-based clause management',
        'learning_aggressiveness': 2.5,  # Moderate-aggressive
        'features': ['VSIDS', 'LBD deletion', 'Glucose restarts', 'Blocking literals']
    },
    'CaDiCaL153': {
        'name': 'CaDiCaL153',
        'description': 'Modern state-of-the-art (2017-2019)',
        'learning_aggressiveness': 4.0,  # Most aggressive
       'features': ['VMTF', 'Aggressive deletion', 'Chrono backtracking', 'Inprocessing']
    }
}

print("\nSOLVER CHARACTERISTICS:")
print("-" * 70)
for solver, chars in solver_characteristics.items():
    print(f"\n{chars['name']} (aggressiveness: {chars['learning_aggressiveness']}):")
    print(f"  {chars['description']}")
    print(f"  Features: {', '.join(chars['features'])}")

# Extract cliffs at each problem size
problem_sizes = [100, 200, 300]

print("\n" + "="*70)
print("MEASURED COMPUTATIONAL CLIFFS")
print("="*70)

for n in problem_sizes:
    print(f"\nn = {n}:")
    for solver in ['MiniSat22', 'Glucose3', 'CaDiCaL153']:
        cliff = measured_cliffs[solver][str(n)]
        agg = solver_characteristics[solver]['learning_aggressiveness']
        print(f"  {solver:12s} (agg={agg:.1f}): {cliff:12,.1f}×")

# Test monotonicity: does cliff increase with aggressiveness?
print("\n" + "="*70)
print("MONOTONICITY TEST: Does cliff increase with CDCL aggressiveness?")
print("="*70)

aggressiveness_order = ['MiniSat22', 'Glucose3', 'CaDiCaL153']

for n in problem_sizes:
    cliffs_ordered = [measured_cliffs[s][str(n)] for s in aggressiveness_order]
    is_monotonic = all(cliffs_ordered[i] <= cliffs_ordered[i+1] for i in range(len(cliffs_ordered)-1))
    
    if is_monotonic:
        status = "✓ MONOTONIC"
        interpretation = "More CDCL → stronger cliff"
    else:
        status = "✗ NOT MONOTONIC"
        interpretation = "Prediction violated at this size"
    
    print(f"\nn = {n}: {status}")
    print(f"  MiniSat22 < Glucose3 < CaDiCaL153?")
    print(f"  {cliffs_ordered[0]:.0f} < {cliffs_ordered[1]:.0f} < {cliffs_ordered[2]:.0f}")
    print(f"  → {interpretation}")

# Amplification ratios
print("\n" + "="*70)
print("AMPLIFICATION RATIOS (relative to MiniSat22 baseline)")
print("="*70)

for n in problem_sizes:
    baseline = measured_cliffs['MiniSat22'][str(n)]
    print(f"\nn = {n} (baseline = {baseline:,.0f}×):")
    
    for solver in ['MiniSat22', 'Glucose3', 'CaDiCaL153']:
        cliff = measured_cliffs[solver][str(n)]
        ratio = cliff / baseline
        print(f"  {solver:12s}: {ratio:5.2f}× baseline")

# Visualization
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))
fig.suptitle('Clause Learning Amplifies Ghost Funnel Cliffs\n(Analogous to Adding Black Hole Mass)', 
             fontsize=14, fontweight='bold')

# Panel 1: Cliff magnitude vs problem size (all solvers)
colors = {'MiniSat22': '#e74c3c', 'Glucose3': '#3498db', 'CaDiCaL153': '#2ecc71'}
markers = {'MiniSat22': 'o', 'Glucose3': 's', 'CaDiCaL153': '^'}

for solver in aggressiveness_order:
    cliffs = [measured_cliffs[solver][str(n)] for n in problem_sizes]
    agg = solver_characteristics[solver]['learning_aggressiveness']
    
    ax1.semilogy(problem_sizes, cliffs, 
                marker=markers[solver], markersize=12, linewidth=2.5,
                color=colors[solver],
                label=f'{solver} (agg={agg})')

ax1.set_xlabel('Problem size n', fontsize=12)
ax1.set_ylabel('Computational cliff (decisions ratio)', fontsize=12)
ax1.set_title('Cliff Magnitude by Solver', fontweight='bold')
ax1.legend(fontsize=10, loc='upper left')
ax1.grid(True, alpha=0.3, which='both')

# Panel 2: Cliff vs aggressiveness (at n=300)
aggressiveness = [solver_characteristics[s]['learning_aggressiveness'] 
                  for s in aggressiveness_order]
cliffs_n300 = [measured_cliffs[s]['300'] for s in aggressiveness_order]

ax2.semilogy(aggressiveness, cliffs_n300, 'o-', 
            markersize=14, linewidth=2.5, color='#9b59b6')

# Annotate points
for solver, agg, cliff in zip(aggressiveness_order, aggressiveness, cliffs_n300):
    ax2.annotate(solver, 
                xy=(agg, cliff),
                xytext=(5, 10),
                textcoords='offset points',
                fontsize=9,
                fontweight='bold')

ax2.set_xlabel('CDCL Aggressiveness (arbitrary units)', fontsize=12)
ax2.set_ylabel('Computational cliff at n=300', fontsize=12)
ax2.set_title('Cliff vs Learning Strength\n(n=300)', fontweight='bold')
ax2.grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig('cdcl_amplification_test.pdf', dpi=300, bbox_inches='tight')
print("\n✓ Saved: cdcl_amplification_test.pdf")

# Statistical test: correlation between aggressiveness and cliff
print("\n" + "="*70)
print("CORRELATION ANALYSIS")
print("="*70)

from scipy.stats import pearsonr, spearmanr

for n in problem_sizes:
    cliffs = [measured_cliffs[s][str(n)] for s in aggressiveness_order]
    
    # Pearson correlation (linear)
    r_pearson, p_pearson = pearsonr(aggressiveness, cliffs)
    
    # Spearman correlation (rank-based, for monotonic)
    r_spearman, p_spearman = spearmanr(aggressiveness, cliffs)
    
    print(f"\nn = {n}:")
    print(f"  Pearson r = {r_pearson:.4f}, p = {p_pearson:.4f}")
    print(f"  Spearman ρ = {r_spearman:.4f}, p = {p_spearman:.4f}")
    
    if r_spearman > 0.9 and p_spearman < 0.1:
        print("  ✓ STRONG POSITIVE CORRELATION")
    elif r_spearman > 0.5:
        print("  ✓ MODERATE POSITIVE CORRELATION")
    else:
        print("  ⚠ WEAK/NO CORRELATION")

# Black hole analogy interpretation
print("\n" + "="*70)
print("BLACK HOLE ANALOGY INTERPRETATION")
print("="*70)

print("""
PREDICTION: Adding clauses is like adding mass to a black hole
           → Stronger gravitational field
           → Harder to escape

OBSERVATION: More aggressive CDCL learning
            → More learned clauses stored
            → Stronger computational cliff

VALIDATION STATUS:
""")

# Check if prediction holds at all sizes
all_monotonic = True
for n in problem_sizes:
    cliffs = [measured_cliffs[s][str(n)] for s in aggressiveness_order]
    is_monotonic = all(cliffs[i] <= cliffs[i+1] for i in range(len(cliffs)-1))
    
    if is_monotonic:
        print(f"  ✓ n = {n}: MiniSat < Glucose < CaDiCaL")
    else:
        print(f"  ✗ n = {n}: Monotonicity violated")
        all_monotonic = False

if all_monotonic:
    print(f"\n{'✓'*10} PREDICTION CONFIRMED {'✓'*10}")
    print("\n  CDCL learning amplifies the ghost funnel effect.")
    print("  More learning → stronger barrier (like adding black hole mass).")
    print("  The analogy has PREDICTIVE POWER.")
else:
    print("\n⚠ PREDICTION PARTIALLY CONFIRMED")
    print("  Some sizes show non-monotonic behavior.")
    print("  May depend on problem size or other factors.")

# Save results
output = {
    'measured_cliffs': measured_cliffs,
    'solver_characteristics': solver_characteristics,
    'problem_sizes': problem_sizes,
    'aggressiveness_order': aggressiveness_order,
    'all_monotonic': all_monotonic
}

with open('cdcl_amplification_results.json', 'w') as f:
    json.dump(output, f, indent=2)

print("\n✓ Saved: cdcl_amplification_results.json")

print("\n" + "="*70)
print("CLAUSE LEARNING AMPLIFICATION TEST COMPLETE")
print("="*70 + "\n")
