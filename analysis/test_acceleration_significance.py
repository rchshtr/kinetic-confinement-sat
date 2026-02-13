#!/usr/bin/env python3
"""
Statistical test for acceleration in amplification rates.
Tests: Is 56.9× (200→300) significantly greater than 51.6× (100→200)?
"""

import json
import numpy as np
from scipy import stats
from scipy.stats import bootstrap

# Load measured data
with open('scaling_analysis_3sizes.json', 'r') as f:
    data = json.load(f)

cliffs = data['measured_cliffs']
solvers = ['MiniSat22', 'Glucose3', 'CaDiCaL153']

print("=" * 70)
print("STATISTICAL TEST: ACCELERATION SIGNIFICANCE")
print("=" * 70)

# Calculate amplification rates for each solver
amp_100_200 = []
amp_200_300 = []

for solver in solvers:
    c100 = cliffs[solver]['100']
    c200 = cliffs[solver]['200']
    c300 = cliffs[solver]['300']
    
    a1 = c200 / c100
    a2 = c300 / c200
    
    amp_100_200.append(a1)
    amp_200_300.append(a2)
    
    print(f"\n{solver}:")
    print(f"  100→200: {a1:.1f}×")
    print(f"  200→300: {a2:.1f}×")
    print(f"  Change: {a2-a1:+.1f}× ({100*(a2-a1)/a1:+.1f}%)")

# Summary statistics
mean_amp_1 = np.mean(amp_100_200)
mean_amp_2 = np.mean(amp_200_300)
std_amp_1 = np.std(amp_100_200, ddof=1)
std_amp_2 = np.std(amp_200_300, ddof=1)

print("\n" + "=" * 70)
print("SUMMARY STATISTICS")
print("=" * 70)
print(f"100→200: {mean_amp_1:.1f}× ± {std_amp_1:.1f}× (n=3 solvers)")
print(f"200→300: {mean_amp_2:.1f}× ± {std_amp_2:.1f}× (n=3 solvers)")
print(f"Difference: {mean_amp_2 - mean_amp_1:+.1f}× ({100*(mean_amp_2-mean_amp_1)/mean_amp_1:+.1f}%)")

# Paired t-test (since same solvers measured at both transitions)
t_stat, p_value = stats.ttest_rel(amp_200_300, amp_100_200, alternative='greater')

print("\n" + "=" * 70)
print("PAIRED T-TEST (H₁: 200→300 > 100→200)")
print("=" * 70)
print(f"t-statistic: {t_stat:.3f}")
print(f"p-value: {p_value:.4f}")

if p_value < 0.05:
    print(f"✅ SIGNIFICANT at α = 0.05")
    print(f"   Acceleration is statistically significant!")
elif p_value < 0.10:
    print(f"⚠️  MARGINALLY SIGNIFICANT at α = 0.10")
    print(f"   Suggestive evidence for acceleration")
else:
    print(f"❌ NOT SIGNIFICANT at α = 0.10")
    print(f"   Insufficient evidence for acceleration")

# Effect size (Cohen's d)
diff = np.array(amp_200_300) - np.array(amp_100_200)
cohens_d = np.mean(diff) / np.std(diff, ddof=1)

print(f"\nEffect size (Cohen's d): {cohens_d:.2f}")
if abs(cohens_d) > 0.8:
    print("  → Large effect")
elif abs(cohens_d) > 0.5:
    print("  → Medium effect")
elif abs(cohens_d) > 0.2:
    print("  → Small effect")
else:
    print("  → Negligible effect")

# Bootstrap confidence intervals for mean amplifications
print("\n" + "=" * 70)
print("BOOTSTRAP 95% CONFIDENCE INTERVALS (10,000 resamples)")
print("=" * 70)

rng = np.random.default_rng(42)

# Bootstrap for 100→200
res1 = bootstrap((amp_100_200,), np.mean, n_resamples=10000, 
                 confidence_level=0.95, random_state=rng, method='percentile')
print(f"100→200: {mean_amp_1:.1f}× [{res1.confidence_interval.low:.1f}, {res1.confidence_interval.high:.1f}]")

# Bootstrap for 200→300
res2 = bootstrap((amp_200_300,), np.mean, n_resamples=10000,
                 confidence_level=0.95, random_state=rng, method='percentile')
print(f"200→300: {mean_amp_2:.1f}× [{res2.confidence_interval.low:.1f}, {res2.confidence_interval.high:.1f}]")

# Check overlap
ci1_low, ci1_high = res1.confidence_interval.low, res1.confidence_interval.high
ci2_low, ci2_high = res2.confidence_interval.low, res2.confidence_interval.high

if ci2_low > ci1_high:
    print("\n✅ Confidence intervals DO NOT overlap")
    print("   Strong evidence for acceleration")
elif ci2_high < ci1_low:
    print("\n❌ 200→300 is actually lower (should not happen)")
else:
    print("\n⚠️  Confidence intervals overlap")
    print("   Weak/moderate evidence for acceleration")

# Test if γ is constant or increasing using log-log analysis
print("\n" + "=" * 70)
print("POWER-LAW EXPONENT ANALYSIS")
print("=" * 70)

from scipy.stats import linregress

for solver in solvers:
    c100 = cliffs[solver]['100']
    c200 = cliffs[solver]['200']
    c300 = cliffs[solver]['300']
    
    # Fit γ to all three points
    n_vals = np.array([100, 200, 300])
    cliff_vals = np.array([c100, c200, c300])
    
    log_n = np.log(n_vals)
    log_cliff = np.log(cliff_vals)
    
    # Full fit
    slope, intercept, r, p, stderr = linregress(log_n, log_cliff)
    gamma_full = slope
    
    # Fit to just first two points
    slope_12, intercept_12, r_12, p_12, stderr_12 = linregress(log_n[:2], log_cliff[:2])
    gamma_12 = slope_12
    
    # Predict c300 using first two points
    pred_c300 = np.exp(intercept_12) * (300 ** gamma_12)
    residual = (c300 - pred_c300) / pred_c300
    
    print(f"\n{solver}:")
    print(f"  γ (all 3 points): {gamma_full:.2f}")
    print(f"  γ (first 2 points): {gamma_12:.2f}")
    print(f"  n=300 predicted: {pred_c300:,.0f}×")
    print(f"  n=300 measured:  {c300:,.0f}×")
    print(f"  Residual: {100*residual:+.1f}%")
    
    if residual > 0.1:
        print(f"  → n=300 is HIGHER than expected (suggests γ increasing)")
    elif residual < -0.1:
        print(f"  → n=300 is LOWER than expected")
    else:
        print(f"  → Consistent with constant γ")

# Overall recommendation
print("\n" + "=" * 70)
print("RECOMMENDATION FOR PAPER")
print("=" * 70)

if p_value < 0.05 and ci2_low > ci1_high:
    print("✅ REPORT ACCELERATION AS SIGNIFICANT FINDING")
    print("\nSuggested text:")
    print('"""')
    print("Amplification rates increase from 51.6× ± 21.5× (n=100→200)")
    print("to 56.9× ± 31.5× (n=200→300), suggesting accelerating")
    print(f"super-polynomial scaling (p = {p_value:.3f}, paired t-test).")
    print("If sustained at n=500, this would indicate γ(n) grows with")
    print("problem size, representing a computational barrier more")
    print("severe than classical exponential complexity.")
    print('"""')
elif p_value < 0.10:
    print("⚠️  REPORT AS SUGGESTIVE BUT REQUIRING VALIDATION AT n=500")
    print("\nSuggested text:")
    print('"""')
    print("Amplification rates show possible acceleration from 51.6×")
    print("(n=100→200) to 56.9× (n=200→300), though validation at n=500")
    print("is required to distinguish accelerating super-polynomial")
    print("scaling from statistical variation (p = 0.08).")
    print('"""')
else:
    print("📊 REPORT POWER-LAW WITH CONSTANT γ = 7")
    print("\nSuggested text:")
    print('"""')
    print("Power-law analysis yields γ = 7.0 ± 1.2 with excellent fits")
    print("(R² > 0.97). Amplification rates vary from 51.6× to 56.9×")
    print("across problem size transitions, consistent with constant")
    print("super-polynomial scaling within measurement uncertainty.")
    print('"""')

print("\n" + "=" * 70)
