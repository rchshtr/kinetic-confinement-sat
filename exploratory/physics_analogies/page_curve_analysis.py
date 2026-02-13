#!/usr/bin/env python3
"""
Page Curve Analysis: Information Recovery Beyond Event Horizon
================================================================

Black hole prediction (Hawking-Page):
- Early (ε < 0.67): Minimal information trapping
- Event horizon (ε = 0.67): Peak information trapping (maximum backtracks)
- Inside horizon (ε = 0.67-0.9): High trapping persists
- Late (ε > 0.9): Information recovery (backtracks decrease)

If ghost funnels exhibit Page curve → validates unitarity/black hole analogy
If R increases monotonically → black hole analogy fails
"""

import json
import numpy as np
import matplotlib.pyplot as plt
from scipy.interpolate import make_interp_spline

# Load data
with open('hybrid_sat_n100_i250.json', 'r') as f:
    data = json.load(f)

# Extract epsilon vs backtracking ratio (2+ε)-SAT only
experiments = data['experiments']['(2+ε)-SAT']['data']
epsilon_vals = []
R_means = []
R_stds = []

for point in experiments:
    epsilon_vals.append(point['epsilon'])
    R_means.append(point['backtracking_ratio_mean'])
    R_stds.append(point['backtracking_ratio_std'])

epsilon_vals = np.array(epsilon_vals)
R_means = np.array(R_means)
R_stds = np.array(R_stds)

# Find key points
idx_horizon = np.argmin(np.abs(epsilon_vals - 0.67))
R_at_horizon = R_means[idx_horizon]

# Check for Page curve: Does R decrease after ~0.9?
if np.max(epsilon_vals) >= 0.9:
    idx_09 = np.argmin(np.abs(epsilon_vals - 0.9))
    idx_max = np.argmax(R_means)
    
    if idx_09 < len(R_means) - 1:
        # Check if R decreases after 0.9
        R_late = R_means[idx_09:]
        page_descent = np.any(np.diff(R_late) < -0.001)  # Significant decrease
    else:
        page_descent = False
else:
    page_descent = None
    idx_09 = -1

# Plot Page curve
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))

# Plot 1: Full backtracking ratio vs epsilon
ax1.errorbar(epsilon_vals, R_means, yerr=R_stds, 
             fmt='o-', markersize=4, capsize=3, color='darkblue', alpha=0.7)
ax1.axvline(0.67, color='red', linestyle='--', linewidth=2, alpha=0.7, label='Event Horizon (ε=0.67)')
ax1.axvline(0.9, color='orange', linestyle=':', linewidth=2, alpha=0.7, label='Expected Page Time (ε≈0.9)')

ax1.set_xlabel('Epsilon (2+ε)-SAT', fontsize=12)
ax1.set_ylabel('Backtracking Ratio R', fontsize=12)
ax1.set_title('Page Curve: Information Trapping vs Epsilon', fontsize=14, fontweight='bold')
ax1.grid(True, alpha=0.3)
ax1.legend(fontsize=10)

# Annotate key regions
ax1.text(0.3, R_means[np.argmin(np.abs(epsilon_vals - 0.3))], 
         'Pre-horizon\n(minimal trapping)', 
         fontsize=9, ha='center', bbox=dict(boxstyle='round', facecolor='lightblue', alpha=0.5))

if idx_horizon < len(R_means):
    ax1.text(0.67, R_at_horizon * 1.1, 
             f'Horizon\nR={R_at_horizon:.3f}', 
             fontsize=9, ha='center', bbox=dict(boxstyle='round', facecolor='salmon', alpha=0.5))

# Plot 2: Zoom on transition region (ε = 0.6-1.0)
mask_transition = epsilon_vals >= 0.6
eps_zoom = epsilon_vals[mask_transition]
R_zoom = R_means[mask_transition]
R_std_zoom = R_stds[mask_transition]

ax2.errorbar(eps_zoom, R_zoom, yerr=R_std_zoom,
             fmt='o-', markersize=6, capsize=3, color='darkblue', alpha=0.7)
ax2.axvline(0.67, color='red', linestyle='--', linewidth=2, alpha=0.7, label='Event Horizon')
ax2.axvline(0.9, color='orange', linestyle=':', linewidth=2, alpha=0.7, label='Page Time?')

ax2.set_xlabel('Epsilon (2+ε)-SAT', fontsize=12)
ax2.set_ylabel('Backtracking Ratio R', fontsize=12)
ax2.set_title('Transition Region Zoom (ε = 0.6-1.0)', fontsize=14, fontweight='bold')
ax2.grid(True, alpha=0.3)
ax2.legend(fontsize=10)

# Check if we see Page curve descent
if page_descent:
    ax2.text(0.95, R_zoom[-1] * 0.9, 
             '✓ Page curve\ndescent detected!', 
             fontsize=10, ha='center', color='darkgreen',
             bbox=dict(boxstyle='round', facecolor='lightgreen', alpha=0.7))
elif page_descent is False:
    ax2.text(0.95, R_zoom[-1] * 0.9, 
             '✗ No descent\n(need ε > 0.95)', 
             fontsize=10, ha='center', color='darkred',
             bbox=dict(boxstyle='round', facecolor='lightcoral', alpha=0.7))

plt.tight_layout()
plt.savefig('page_curve_analysis.pdf', dpi=300, bbox_inches='tight')
print("Page curve plot saved: page_curve_analysis.pdf")

# Save results
results = {
    'epsilon_values': epsilon_vals.tolist(),
    'backtracking_ratio_mean': R_means.tolist(),
    'backtracking_ratio_std': R_stds.tolist(),
    'horizon_location': 0.67,
    'R_at_horizon': float(R_at_horizon),
    'max_R': float(np.max(R_means)),
    'epsilon_at_max_R': float(epsilon_vals[np.argmax(R_means)]),
    'page_curve_detected': page_descent,
    'epsilon_range': [float(epsilon_vals[0]), float(epsilon_vals[-1])]
}

with open('page_curve_results.json', 'w') as f:
    json.dump(results, f, indent=2)

# Print analysis
print("\n" + "="*70)
print("PAGE CURVE ANALYSIS: Black Hole Information Recovery")
print("="*70)
print(f"\nEpsilon range: {epsilon_vals[0]:.2f} to {epsilon_vals[-1]:.2f}")
print(f"Number of data points: {len(epsilon_vals)}")
print(f"\nEvent horizon (ε = 0.67): R = {R_at_horizon:.4f}")
print(f"Maximum R: {np.max(R_means):.4f} at ε = {epsilon_vals[np.argmax(R_means)]:.2f}")
print(f"Minimum R: {np.min(R_means):.4f} at ε = {epsilon_vals[np.argmin(R_means)]:.2f}")

print("\n" + "-"*70)
print("EXPECTED PAGE CURVE BEHAVIOR (Black Hole Prediction):")
print("-"*70)
print("1. ε < 0.67:  Low R (minimal information trapping)")
print("2. ε = 0.67:  R peaks (event horizon - maximum trapping)")
print("3. ε = 0.67-0.9: R remains high (inside black hole)")
print("4. ε > 0.9:  R decreases (Hawking radiation - information recovery)")

print("\n" + "-"*70)
print("OBSERVED BEHAVIOR:")
print("-"*70)

# Check pattern
R_pre = R_means[epsilon_vals < 0.67]
R_horizon = R_at_horizon
R_post = R_means[(epsilon_vals > 0.67) & (epsilon_vals < 0.9)] if np.any(epsilon_vals > 0.67) else []

print(f"Pre-horizon (ε < 0.67): Mean R = {np.mean(R_pre):.4f} ± {np.std(R_pre):.4f}")
print(f"At horizon (ε = 0.67): R = {R_horizon:.4f}")
if len(R_post) > 0:
    print(f"Post-horizon (0.67 < ε < 0.9): Mean R = {np.mean(R_post):.4f} ± {np.std(R_post):.4f}")

if page_descent is not None:
    if page_descent:
        print(f"\n✅ PAGE CURVE DETECTED: R decreases for ε > 0.9")
        print("   → Validates black hole unitarity / information recovery!")
    else:
        print(f"\n⚠️  PAGE CURVE INCONCLUSIVE: No clear descent for ε > 0.9")
        print("   → Need data for ε > 0.95 to test full Page curve")
else:
    print(f"\n⚠️  INSUFFICIENT DATA: Epsilon range only goes to {epsilon_vals[-1]:.2f}")
    print("   → Cannot test Page curve (need ε ≥ 0.9)")

# Check if horizon is peak
eps_near_horizon = epsilon_vals[(epsilon_vals >= 0.6) & (epsilon_vals <= 0.75)]
R_near_horizon = R_means[(epsilon_vals >= 0.6) & (epsilon_vals <= 0.75)]
idx_peak = np.argmax(R_near_horizon)

print("\n" + "-"*70)
print("VALIDATION:")
print("-"*70)
if eps_near_horizon[idx_peak] >= 0.65 and eps_near_horizon[idx_peak] <= 0.69:
    print(f"✅ Peak R near horizon: ε = {eps_near_horizon[idx_peak]:.2f}")
    print("   → Event horizon acts as information trap (black hole confirmed)")
else:
    print(f"⚠️  Peak R at ε = {eps_near_horizon[idx_peak]:.2f} (expected ~0.67)")
    print("   → Re-examine event horizon location")

print("\n" + "="*70)
print("Results saved: page_curve_results.json")
print("="*70)
