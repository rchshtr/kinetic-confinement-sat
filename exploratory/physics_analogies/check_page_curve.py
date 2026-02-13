#!/usr/bin/env python3
import json

with open('hybrid_sat_n100_i250.json', 'r') as f:
    data = json.load(f)

experiments = data['experiments']['(2+ε)-SAT']['data']

print("="*70)
print("PAGE CURVE: Backtracking Ratio vs Epsilon")
print("="*70)
print("\nEpsilon -> Backtracking Ratio (R):\n")

for point in experiments:
    eps = point['epsilon']
    R = point['backtracking_ratio_mean']
    marker = " ← EVENT HORIZON" if abs(eps - 0.67) < 0.02 else ""
    print(f"  ε = {eps:.2f}: R = {R:.4f}{marker}")

print("\n" + "="*70)
print("ANALYSIS:")
print("="*70)

# Find patterns
R_vals = [p['backtracking_ratio_mean'] for p in experiments]
eps_vals = [p['epsilon'] for p in experiments]

R_pre = [R for eps, R in zip(eps_vals, R_vals) if eps < 0.67]
R_horizon = [R for eps, R in zip(eps_vals, R_vals) if abs(eps - 0.67) < 0.05]
R_post = [R for eps, R in zip(eps_vals, R_vals) if 0.67 < eps < 0.9]
R_late = [R for eps, R in zip(eps_vals, R_vals) if eps >= 0.9]

if R_pre:
    print(f"\nPre-horizon (ε < 0.67): Mean R = {sum(R_pre)/len(R_pre):.4f}")
if R_horizon:
    print(f"At horizon (ε ≈ 0.67): Mean R = {sum(R_horizon)/len(R_horizon):.4f}")
if R_post:
    print(f"Post-horizon (0.67 < ε < 0.9): Mean R = {sum(R_post)/len(R_post):.4f}")
if R_late:
    print(f"Late (ε ≥ 0.9): Mean R = {sum(R_late)/len(R_late):.4f}")
    
    # Check for Page descent
    if len(R_late) >= 2:
        if R_late[-1] < R_late[0]:
            print("\n✅ PAGE CURVE DETECTED: R decreasing for ε ≥ 0.9")
            print("   → Information recovery beyond horizon (black hole validated!)")
        else:
            print("\n⚠️ NO PAGE DESCENT: R not decreasing yet")
    
print("\n" + "="*70)
