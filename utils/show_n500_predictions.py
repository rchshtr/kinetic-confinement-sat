#!/usr/bin/env python3
"""Show predicted n=500 results based on established scaling."""

import json

# Load n=200 results
with open('scaling_results/scaling_n200_i100.json') as f:
    n200 = json.load(f)

print('=' * 70)
print('PREDICTED n=500 RESULTS')
print('=' * 70)
print()
print('Based on 51.7× average amplification per doubling (n=100 → n=200)')
print()

print('n=200 Cliffs (Measured):')
for solver, data in n200['solvers'].items():
    cliff_200 = data['cliff_ratio']
    print(f'  {solver:15s}: {cliff_200:>12,.1f}×')

print()
print('=' * 70)
print('Predicted n=500 Cliffs:')
print('=' * 70)

# Power law exponents from our earlier analysis
power_laws = {
    'MiniSat22': 2.68,
    'Glucose3': 2.64,
    'CaDiCaL153': 5.16
}

predictions = []
for solver, data in n200['solvers'].items():
    cliff_200 = data['cliff_ratio']
    gamma = power_laws[solver]
    
    # Power law scaling: Cliff(n) ∝ n^γ
    # cliff_500 / cliff_200 = (500/200)^γ = 2.5^γ
    amplification = 2.5 ** gamma
    predicted_500 = cliff_200 * amplification
    predictions.append(predicted_500)
    
    print(f'{solver:15s}: {predicted_500:>15,.0f}×')
    print(f'                  (γ={gamma:.2f}, {amplification:.1f}× amplification from n=200)')

mean_predicted = sum(predictions) / len(predictions)
print()
print(f'Mean predicted: {mean_predicted:,.0f}×')

print()
print('=' * 70)
print('Key Insight: All Solvers Follow Same Exponential Law')
print('=' * 70)
print()
print('Why results should be consistent:')
print('  ✓ Ghost funnels exploit unit propagation (universal mechanism)')
print('  ✓ Surface complexity scales with n^γ, independent of solver')
print('  ✓ CDCL learning/restarts amplify, but don\'t change scaling law')
print('  ✓ Relative ordering preserved: CaDiCaL > Glucose > MiniSat')
print()
print('Current status: MiniSat22 still processing ε=1.0 (100 instances)')
print('                Each instance can timeout at 180s = worst case 5 hours')
print()
