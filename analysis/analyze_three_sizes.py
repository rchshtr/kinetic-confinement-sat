#!/usr/bin/env python3
"""
Analyze exponential scaling across n=100, 200, 300
Generate comprehensive scaling analysis and predictions
"""

import json
import numpy as np
import matplotlib.pyplot as plt
from scipy.optimize import curve_fit
from scipy.stats import linregress

# Load data
print("="*70)
print("EXPONENTIAL SCALING ANALYSIS: n=100, 200, 300")
print("="*70)
print()

n200_data = json.load(open('scaling_results/scaling_n200_i100.json'))
n300_data = json.load(open('scaling_results/scaling_n300_i100.json'))

# Extract cliff ratios
def get_cliff_ratio(data, solver):
    """Extract cliff ratio from scaling data"""
    for solver_name, solver_data in data['solvers'].items():
        if solver.lower() in solver_name.lower():
            return solver_data['cliff_ratio']
    return None

print("MEASURED CLIFFS:")
print("-" * 70)

solvers = ['MiniSat22', 'Glucose3', 'CaDiCaL153']
cliffs = {}

for solver in solvers:
    cliffs[solver] = {
        100: None,  # We'll use hardcoded values from previous run
        200: get_cliff_ratio(n200_data, solver),
        300: get_cliff_ratio(n300_data, solver)
    }

# Hardcoded n=100 values from production solver comparison
cliffs['MiniSat22'][100] = 204.3
cliffs['Glucose3'][100] = 239.2
cliffs['CaDiCaL153'][100] = 554.3

for solver in solvers:
    n100_cliff = cliffs[solver][100]
    n200_cliff = cliffs[solver][200]
    n300_cliff = cliffs[solver][300]
    
    print(f"\n{solver}:")
    print(f"  n=100: {n100_cliff:,.1f}×")
    print(f"  n=200: {n200_cliff:,.1f}×")
    print(f"  n=300: {n300_cliff:,.1f}×")
    
    amp_200 = n200_cliff / n100_cliff
    amp_300 = n300_cliff / n200_cliff
    
    print(f"  Amplification:")
    print(f"    100→200: {amp_200:.1f}×")
    print(f"    200→300: {amp_300:.1f}×")

print()
print("="*70)
print("POWER-LAW ANALYSIS: Cliff(n) = C₀ × n^γ")
print("="*70)
print()

# Power-law fit for each solver
def power_law(n, C0, gamma):
    return C0 * (n ** gamma)

results = {}

for solver in solvers:
    n_vals = np.array([100, 200, 300])
    cliff_vals = np.array([cliffs[solver][n] for n in [100, 200, 300]])
    
    # Fit power law using log-space (more numerically stable)
    # log(Cliff) = log(C0) + gamma*log(n)
    from scipy.stats import linregress
    log_n = np.log(n_vals)
    log_cliff = np.log(cliff_vals)
    
    slope, intercept, r_value, p_value, std_err = linregress(log_n, log_cliff)
    
    # Convert back to power law parameters
    gamma = slope
    C0 = np.exp(intercept)
    gamma_err = std_err
    r_squared = r_value**2
    
    # Predictions
    pred_500 = power_law(500, C0, gamma)
    pred_1000 = power_law(1000, C0, gamma)
    
    results[solver] = {
        'C0': C0,
        'gamma': gamma,
        'gamma_err': gamma_err,
        'r_squared': r_squared,
        'pred_500': pred_500,
        'pred_1000': pred_1000
    }
    
    print(f"{solver}:")
    print(f"  Power law: Cliff(n) = {C0:.2f} × n^{gamma:.2f}")
    print(f"  Exponent: γ = {gamma:.2f} ± {gamma_err:.2f}")
    print(f"  Fit quality: R² = {r_squared:.4f}")
    print(f"  Predicted n=500:  {pred_500:,.0f}×")
    print(f"  Predicted n=1000: {pred_1000:,.0f}×")
    print()

# Average analysis
print("="*70)
print("AVERAGE ACROSS SOLVERS")
print("="*70)
print()

avg_cliffs = []
for n in [100, 200, 300]:
    avg = np.mean([cliffs[s][n] for s in solvers])
    std = np.std([cliffs[s][n] for s in solvers])
    print(f"n={n}: {avg:,.0f}× ± {std:,.0f}×")
    avg_cliffs.append(avg)

# Fit average using log-space
n_vals = np.array([100, 200, 300])
log_n = np.log(n_vals)
log_avg_cliffs = np.log(avg_cliffs)

slope, intercept, r_value, p_value, std_err = linregress(log_n, log_avg_cliffs)
gamma_avg = slope
C0_avg = np.exp(intercept)
gamma_avg_err = std_err

pred_500_avg = power_law(500, C0_avg, gamma_avg)
pred_1000_avg = power_law(1000, C0_avg, gamma_avg)

print(f"\nAverage power law: Cliff(n) = {C0_avg:.2e} × n^{gamma_avg:.2f}")
print(f"Exponent: γ = {gamma_avg:.2f} ± {gamma_avg_err:.2f}")
print(f"Predicted n=500:  {pred_500_avg:,.0f}×")
print(f"Predicted n=1000: {pred_1000_avg:,.0f}×")

# Amplification factors
amp_200_300 = []
for solver in solvers:
    amp_200_300.append(cliffs[solver][300] / cliffs[solver][200])

avg_amp = np.mean(amp_200_300)
print(f"\nMean amplification (200→300): {avg_amp:.1f}×")

print()
print("="*70)
print("COMPARISON WITH n=100→200 AMPLIFICATION")
print("="*70)
print()

amp_100_200 = []
for solver in solvers:
    amp = cliffs[solver][200] / cliffs[solver][100]
    amp_100_200.append(amp)
    print(f"{solver}: 100→200 = {amp:.1f}×,  200→300 = {cliffs[solver][300] / cliffs[solver][200]:.1f}×")

print(f"\nMean 100→200: {np.mean(amp_100_200):.1f}×")
print(f"Mean 200→300: {np.mean(amp_200_300):.1f}×")

if np.mean(amp_200_300) > np.mean(amp_100_200):
    print("\n⚠️  ACCELERATION DETECTED: Amplification is INCREASING with problem size!")
    print("    Ghost funnels are growing faster than exponential.")
else:
    print("\n✓  Consistent exponential amplification across size ranges")

# Generate figure
print()
print("="*70)
print("GENERATING FIGURE: exponential_scaling_4sizes.pdf")
print("="*70)

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
plt.subplots_adjust(wspace=0.35)  # Double spacing between subplots

# Left plot: Log-log scaling
colors = {'MiniSat22': '#e74c3c', 'Glucose3': '#3498db', 'CaDiCaL153': '#2ecc71'}
markers = {'MiniSat22': 'o', 'Glucose3': 's', 'CaDiCaL153': '^'}

for solver in solvers:
    n_vals = np.array([100, 200, 300])
    cliff_vals = np.array([cliffs[solver][n] for n in [100, 200, 300]])
    
    # Data points
    ax1.loglog(n_vals, cliff_vals, 
              marker=markers[solver], markersize=10, 
              color=colors[solver], label=solver,
              linewidth=2, alpha=0.8)
    
    # Fit line
    n_fine = np.linspace(100, 1000, 100)
    fit_vals = power_law(n_fine, results[solver]['C0'], results[solver]['gamma'])
    ax1.loglog(n_fine, fit_vals, '--', color=colors[solver], alpha=0.5)
    
    # Predictions
    ax1.loglog([500, 1000], 
              [results[solver]['pred_500'], results[solver]['pred_1000']],
              'x', markersize=8, color=colors[solver], alpha=0.6)

ax1.set_xlabel('Problem Size (n variables)', fontsize=12)
ax1.set_ylabel('Computational Cliff (decision ratio)', fontsize=12)
ax1.set_title('A) Log-log Scaling', fontsize=13, fontweight='bold')
ax1.legend(loc='upper left', fontsize=10)
ax1.grid(True, which='both', alpha=0.3)

# Add γ values to plot
y_pos = 50
for solver in solvers:
    gamma = results[solver]['gamma']
    gamma_err = results[solver]['gamma_err']
    ax1.text(0.98, y_pos, f"{solver}: γ = {gamma:.2f} ± {gamma_err:.2f}",
            transform=ax1.transData, fontsize=9, 
            color=colors[solver], ha='right')
    y_pos *= 0.3

# Right plot: Amplification factors
n_transitions = ['100→200', '200→300']
x_pos = np.arange(len(n_transitions))
width = 0.25

for i, solver in enumerate(solvers):
    amp_factors = [
        cliffs[solver][200] / cliffs[solver][100],
        cliffs[solver][300] / cliffs[solver][200]
    ]
    ax2.bar(x_pos + i*width, amp_factors, width, 
           label=solver, color=colors[solver], alpha=0.8)

ax2.set_xlabel('Problem Size Transition', fontsize=12)
ax2.set_ylabel('Amplification Factor', fontsize=12)
ax2.set_title('B) Cliff Amplification', fontsize=13, fontweight='bold')
ax2.set_xticks(x_pos + width)
ax2.set_xticklabels(n_transitions)
ax2.legend(fontsize=10)
ax2.grid(True, axis='y', alpha=0.3)

# Add mean line
mean_100_200 = np.mean([cliffs[s][200]/cliffs[s][100] for s in solvers])
mean_200_300 = np.mean([cliffs[s][300]/cliffs[s][200] for s in solvers])
ax2.axhline(mean_100_200, color='gray', linestyle='--', alpha=0.5, linewidth=1)
ax2.text(0.5, mean_100_200*1.1, f'Mean: {mean_100_200:.1f}×', 
        ha='center', fontsize=9, color='gray')
ax2.axhline(mean_200_300, color='gray', linestyle='--', alpha=0.5, linewidth=1)
ax2.text(1.5, mean_200_300*1.1, f'Mean: {mean_200_300:.1f}×', 
        ha='center', fontsize=9, color='gray')

plt.tight_layout()
plt.savefig('exponential_scaling_4sizes.pdf', dpi=300, bbox_inches='tight')
print("✓ Figure saved: exponential_scaling_4sizes.pdf")

# Save results to JSON
output = {
    'measured_cliffs': cliffs,
    'power_law_fits': results,
    'average_analysis': {
        'gamma': gamma_avg,
        'gamma_error': gamma_avg_err,
        'pred_500': pred_500_avg,
        'pred_1000': pred_1000_avg,
        'mean_amp_100_200': float(np.mean(amp_100_200)),
        'mean_amp_200_300': float(np.mean(amp_200_300))
    }
}

with open('scaling_analysis_3sizes.json', 'w') as f:
    json.dump(output, f, indent=2)

print("✓ Results saved: scaling_analysis_3sizes.json")
print()
print("="*70)
print("ANALYSIS COMPLETE")
print("="*70)
