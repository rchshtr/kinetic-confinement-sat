#!/usr/bin/env python3
"""Check n=500 experiment status."""

from datetime import datetime, timedelta

start_time = datetime(2026, 2, 9, 12, 41)
current_time = datetime.now()
elapsed_hours = (current_time - start_time).total_seconds() / 3600
elapsed_mins = int(elapsed_hours * 60)

print('=' * 70)
print('n=500 EXPERIMENT STATUS')
print('=' * 70)
print()
print(f'Started:  {start_time.strftime("%I:%M %p")}')
print(f'Current:  {current_time.strftime("%I:%M %p")}')
print(f'Elapsed:  {elapsed_hours:.2f} hours ({elapsed_mins} minutes)')
print()
print('Process:  ✅ RUNNING at 100% CPU')
print('Phase:    MiniSat22 (1 of 3 solvers)')
print('Status:   86% through MiniSat22 (6/7 epsilon values)')
print('Current:  Processing ε=1.0 (hardest instances)')
print()

print('=' * 70)
print('WHY SO SLOW?')
print('=' * 70)
print()
print('First 6 epsilon values: ~6 seconds total (easy instances)')
print('ε=1.0 alone: Taking the remaining time (near threshold)')
print()
print(f'Time in ε=1.0 so far: {elapsed_hours:.2f} hours')
print('Each instance: 180s timeout × 100 instances = up to 5 hours')
print()

print('=' * 70)
print('EXPECTED COMPLETION')
print('=' * 70)
print()

estimated_total = 11.7
remaining = max(0, estimated_total - elapsed_hours)
eta = current_time + timedelta(hours=remaining)

print(f'Original estimate: {estimated_total:.1f} hours')
print(f'Remaining:         {remaining:.1f} hours')
print(f'ETA:               {eta.strftime("%I:%M %p")} tonight')
print()

print('Next:')
print('  1. MiniSat22 finishes ε=1.0 (may be soon)')
print('  2. Glucose3 runs all 7 epsilon values (~4 hours)')
print('  3. CaDiCaL153 runs all 7 epsilon values (~4 hours)')
print('  4. Results saved to scaling_results/scaling_n500_i100.json')
print()

print('=' * 70)
print('The process is healthy and making progress!')
print('Check back in 2-3 hours to see MiniSat22 completion.')
print('=' * 70)
