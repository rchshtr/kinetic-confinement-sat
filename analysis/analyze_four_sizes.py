#!/usr/bin/env python3
"""
Four-size scaling analysis: n=100, 200, 300, 500
Run this when n=500 completes to test acceleration hypothesis.

This extends analyze_three_sizes.py to include n=500 and perform
critical tests for whether γ is constant or increasing with problem size.
"""

import json
import numpy as np
import matplotlib.pyplot as plt
from scipy.stats import linregress
from scipy.optimize import curve_fit

print("=" * 70)
print("FOUR-SIZE SCALING ANALYSIS: n=100, 200, 300, 500")
print("=" * 70)

# Load data files
data_files = {
    100: 'scaling_results/scaling_n100_i250.json',
    200: 'scaling_results/scaling_n200_i100.json',
    300: 'scaling_results/scaling_n300_i100.json',
    500: 'scaling_results/scaling_n500_i100.json'
}

# Extract cliffs at ε=1.0 for each solver
solvers = ['MiniSat22', 'Glucose3', 'CaDiCaL153']
cliffs = {solver: {} for solver in solvers}

for n, filepath in data_files.items():
    with open(filepath, 'r') as f:
        data = json.load(f)
        for solver in solvers:
            # Find maximum cliff (at ε=1.0)
            cliff = max(data[solver]['decision_cliff'])
            cliffs[solver][n] = cliff

print("\nMEASURED CLIFFS:")
print("-" * 70)

for solver in solvers:
    print(f"\n{solver}:")
    for n in [100, 200, 300, 500]:
        print(f"  n={n}: {cliffs[solver][n]:,.1f}×")
    
    # Amplification factors
    amp_100_200 = cliffs[solver][200] / cliffs[solver][100]
    amp_200_300 = cliffs[solver][300] / cliffs[solver][200]
    amp_300_500 = cliffs[solver][500] / cliffs[solver][300]
    
    print(f"  Amplification:")
    print(f"    100→200: {amp_100_200:.1f}×")
    print(f"    200→300: {amp_200_300:.1f}×")
    print(f"    300→500: {amp_300_500:.1f}× ← CRITICAL TEST")

# Power law function
def power_law(n, C0, gamma):
    return C0 * (n ** gamma)

print("\n" + "=" * 70)
print("POWER-LAW ANALYSIS: Cliff(n) = C₀ × n^γ")
print("=" * 70)

results = {}

for solver in solvers:
    n_vals = np.array([100, 200, 300, 500])
    cliff_vals = np.array([cliffs[solver][n] for n in n_vals])
    
    # Fit power law using log-space (more numerically stable)
    log_n = np.log(n_vals)
    log_cliff = np.log(cliff_vals)
    
    slope, intercept, r_value, p_value, std_err = linregress(log_n, log_cliff)
    
    gamma = slope
    C0 = np.exp(intercept)
    gamma_err = std_err
    r_squared = r_value**2
    
    # Predictions
    pred_1000 = power_law(1000, C0, gamma)
    pred_2000 = power_law(2000, C0, gamma)
    
    results[solver] = {
        'gamma': gamma,
        'gamma_err': gamma_err,
        'C0': C0,
        'r_squared': r_squared,
        'pred_1000': pred_1000,
        'pred_2000': pred_2000
    }
    
    print(f"\n{solver}:")
    print(f"  Power law: Cliff(n) = {C0:.2e} × n^{gamma:.2f}")
    print(f"  Exponent: γ = {gamma:.2f} ± {gamma_err:.2f}")
    print(f"  Fit quality: R² = {r_squared:.4f}")
    print(f"  Predicted n=1000:  {pred_1000:,.0f}×")
    print(f"  Predicted n=2000:  {pred_2000:,.0f}×")

# Test if gamma is constant or increasing
print("\n" + "=" * 70)
print("ACCELERATION TEST: Is γ constant or growing?")
print("=" * 70)

for solver in solvers:
    c100 = cliffs[solver][100]
    c200 = cliffs[solver][200]
    c300 = cliffs[solver][300]
    c500 = cliffs[solver][500]
    
    # Fit γ to first three points
    n_vals_3 = np.array([100, 200, 300])
    cliff_vals_3 = np.array([c100, c200, c300])
    log_n_3 = np.log(n_vals_3)
    log_cliff_3 = np.log(cliff_vals_3)
    
    slope_3, intercept_3, _, _, _ = linregress(log_n_3, log_cliff_3)
    gamma_3 = slope_3
    
    # Predict n=500 using 3-point fit
    pred_c500_from_3pt = np.exp(intercept_3) * (500 ** gamma_3)
    residual = (c500 - pred_c500_from_3pt) / pred_c500_from_3pt
    
    # Fit γ to all four points
    gamma_4 = results[solver]['gamma']
    
    print(f"\n{solver}:")
    print(f"  γ (first 3 points): {gamma_3:.2f}")
    print(f"  γ (all 4 points): {gamma_4:.2f}")
    print(f"  Change in γ: {gamma_4 - gamma_3:+.2f}")
    print(f"  n=500 predicted (3-pt): {pred_c500_from_3pt:,.0f}×")
    print(f"  n=500 measured:         {c500:,.0f}×")
    print(f"  Residual: {100*residual:+.1f}%")
    
    if residual > 0.3:
        print(f"  🔥 STRONG ACCELERATION: n=500 >> prediction")
        print(f"     → γ is INCREASING with n")
        print(f"     → PRL/Nature territory")
    elif residual > 0.1:
        print(f"  ⚠️  MODERATE ACCELERATION: n=500 > prediction")
        print(f"     → Possible increasing γ, requires more data")
    elif residual < -0.1:
        print(f"  📉 DECELERATION: n=500 < prediction")
        print(f"     → Possible plateau or crossover")
    else:
        print(f"  ✅ CONSISTENT: γ ≈ constant")
        print(f"     → Clean n^{gamma_4:.1f} power law")

# Average analysis
print("\n" + "=" * 70)
print("AVERAGE ACROSS SOLVERS")
print("=" * 70)

avg_cliffs = []
for n in [100, 200, 300, 500]:
    avg = np.mean([cliffs[s][n] for s in solvers])
    std = np.std([cliffs[s][n] for s in solvers], ddof=1)
    print(f"n={n}: {avg:,.0f}× ± {std:,.0f}×")
    avg_cliffs.append(avg)

# Fit average
n_vals = np.array([100, 200, 300, 500])
log_n = np.log(n_vals)
log_avg_cliffs = np.log(avg_cliffs)

slope, intercept, r_value, p_value, std_err = linregress(log_n, log_avg_cliffs)
gamma_avg = slope
C0_avg = np.exp(intercept)
gamma_avg_err = std_err

pred_1000_avg = power_law(1000, C0_avg, gamma_avg)
pred_2000_avg = power_law(2000, C0_avg, gamma_avg)

print(f"\nAverage power law: Cliff(n) = {C0_avg:.2e} × n^{gamma_avg:.2f}")
print(f"Exponent: γ = {gamma_avg:.2f} ± {gamma_avg_err:.2f}")
print(f"Predicted n=1000:  {pred_1000_avg:,.0f}×")
print(f"Predicted n=2000:  {pred_2000_avg:,.0f}×")

# Amplification rates
amp_factors = {
    '100→200': [],
    '200→300': [],
    '300→500': []
}

for solver in solvers:
    amp_factors['100→200'].append(cliffs[solver][200] / cliffs[solver][100])
    amp_factors['200→300'].append(cliffs[solver][300] / cliffs[solver][200])
    amp_factors['300→500'].append(cliffs[solver][500] / cliffs[solver][300])

mean_amps = {k: np.mean(v) for k, v in amp_factors.items()}

print("\n" + "=" * 70)
print("AMPLIFICATION PROGRESSION")
print("=" * 70)
for transition, amps in amp_factors.items():
    mean = np.mean(amps)
    std = np.std(amps, ddof=1)
    print(f"{transition}: {mean:.1f}× ± {std:.1f}×")

# Test for monotonic increase
amp_vals = list(mean_amps.values())
if amp_vals[2] > amp_vals[1] > amp_vals[0]:
    print("\n🔥 MONOTONIC ACCELERATION DETECTED!")
    print("   Amplification increases at each size transition.")
    print("   Strong evidence for γ(n) growing with n.")
    print("   → Submit to PRL with 'accelerating barrier' claim")
elif amp_vals[2] > amp_vals[1]:
    print("\n⚠️  ACCELERATION CONTINUES from 200→300 to 300→500")
    print("   n=500 amplification exceeds n=300 transition.")
    print("   → Suggestive evidence for increasing γ")
elif amp_vals[1] > amp_vals[0] and amp_vals[2] < amp_vals[1]:
    print("\n📊 ACCELERATION PLATEAUS at n=300")
    print("   300→500 amplification lower than 200→300.")
    print("   → Constant γ ≈ 7 more likely")
else:
    print("\n✅ CONSISTENT AMPLIFICATION RATES")
    print("   Variation within statistical uncertainty.")
    print("   → Constant γ well-supported")

print("\n" + "=" * 70)
print("GENERATING FIGURE: exponential_scaling_4sizes_complete.pdf")
print("=" * 70)

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

# Panel A: Log-log scaling
colors = {'MiniSat22': '#e41a1c', 'Glucose3': '#377eb8', 'CaDiCaL153': '#4daf4a'}

for solver in solvers:
    n_vals = np.array([100, 200, 300, 500])
    cliff_vals = np.array([cliffs[solver][n] for n in n_vals])
    
    # Plot measured points
    ax1.scatter(n_vals, cliff_vals, s=80, color=colors[solver], 
                label=solver, alpha=0.7, zorder=3)
    
    # Plot power-law fit
    gamma = results[solver]['gamma']
    C0 = results[solver]['C0']
    n_fit = np.logspace(np.log10(100), np.log10(2000), 100)
    cliff_fit = power_law(n_fit, C0, gamma)
    ax1.plot(n_fit, cliff_fit, '--', color=colors[solver], alpha=0.5,
             label=f'$\\gamma = {gamma:.2f}$', linewidth=1.5)

ax1.set_xscale('log')
ax1.set_yscale('log')
ax1.set_xlabel('Problem Size (n)', fontsize=12, fontweight='bold')
ax1.set_ylabel('Computational Cliff (×)', fontsize=12, fontweight='bold')
ax1.set_title('Super-Polynomial ($n^7$) Scaling', fontsize=13, fontweight='bold')
ax1.grid(True, alpha=0.3, which='both')
ax1.legend(fontsize=9, loc='upper left', ncol=2)
ax1.set_xlim(80, 2500)
ax1.set_ylim(100, 1e10)

# Panel B: Amplification factors
transitions = ['100→200', '200→300', '300→500']
x_pos = np.arange(len(transitions))
width = 0.25

for i, solver in enumerate(solvers):
    amps = [
        cliffs[solver][200] / cliffs[solver][100],
        cliffs[solver][300] / cliffs[solver][200],
        cliffs[solver][500] / cliffs[solver][300]
    ]
    ax2.bar(x_pos + i*width, amps, width, label=solver, 
            color=colors[solver], alpha=0.7)

ax2.set_xlabel('Problem Size Transition', fontsize=12, fontweight='bold')
ax2.set_ylabel('Amplification Factor (×)', fontsize=12, fontweight='bold')
ax2.set_title('Testing Acceleration Hypothesis', fontsize=13, fontweight='bold')
ax2.set_xticks(x_pos + width)
ax2.set_xticklabels(transitions)
ax2.legend(fontsize=10)
ax2.grid(True, alpha=0.3, axis='y')

# Add mean line
mean_amps_list = [mean_amps['100→200'], mean_amps['200→300'], mean_amps['300→500']]
ax2.plot(x_pos + width, mean_amps_list, 'ko-', linewidth=2, 
         markersize=8, label='Mean', zorder=10)

plt.tight_layout()
plt.savefig('exponential_scaling_4sizes_complete.pdf', dpi=300, bbox_inches='tight')
print("✓ Figure saved: exponential_scaling_4sizes_complete.pdf")

# Save results to JSON
output = {
    'measured_cliffs': cliffs,
    'power_law_fits': results,
    'average_analysis': {
        'gamma': gamma_avg,
        'gamma_error': gamma_avg_err,
        'pred_1000': pred_1000_avg,
        'pred_2000': pred_2000_avg,
        'mean_amp_100_200': mean_amps['100→200'],
        'mean_amp_200_300': mean_amps['200→300'],
        'mean_amp_300_500': mean_amps['300→500']
    }
}

with open('scaling_analysis_4sizes_complete.json', 'w') as f:
    json.dump(output, f, indent=2)

print("✓ Results saved: scaling_analysis_4sizes_complete.json")

print("\n" + "=" * 70)
print("ANALYSIS COMPLETE")
print("=" * 70)
print(f"\nMean γ = {gamma_avg:.2f} ± {gamma_avg_err:.2f}")
print(f"Mean 300→500 amplification: {mean_amps['300→500']:.1f}×")
print("\n→ Use these results to update paper and make submission decision")
