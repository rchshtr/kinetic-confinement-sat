#!/usr/bin/env python3
"""
Scaling test at n=200: does the core-first advantage persist?

Lean experiment: 10 SAT instances, 4 key methods, high conflict limit.
Goal: one more data point on the scaling trend:
  n=100: InverseMAB 0.52× VSIDS
  n=150: InverseMAB 0.40× VSIDS
  n=200: ???
"""

import json
import os
import random
import sys
import time
import statistics

from pysat.solvers import Cadical153 as Oracle

from kcdcl_native import (
    generate_random_3sat, verify_solution, solve_with_heuristic,
    SAT, UNSAT, UNKNOWN,
)
from kcdcl_solver import measure_fixpoint_depth
from confinement_aware_solver import ConfinementAwareSolver


def find_sat_instances(n, target, alpha=4.267):
    instances = []
    seed = 0
    attempts = 0
    while len(instances) < target and attempts < target * 8:
        rng = random.Random(seed)
        clauses = generate_random_3sat(n, alpha=alpha, rng=rng)
        attempts += 1
        s = Oracle()
        for c in clauses:
            s.add_clause(c)
        s.conf_budget(2000000)
        result = s.solve_limited()
        if result is True:
            s.delete()
            instances.append({'clauses': clauses, 'n': n, 'seed': seed})
        else:
            s.delete()
        seed += 1
    return instances, attempts


def main():
    n = 200
    n_instances = 10
    conflict_limit = 200000

    print("=" * 60)
    print(f"SCALING TEST: n={n}, {n_instances} instances")
    print(f"Conflict limit: {conflict_limit}")
    print(f"Started: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    print(f"\nGenerating SAT instances...")
    t0 = time.time()
    instances, attempts = find_sat_instances(n, n_instances)
    print(f"Found {len(instances)} SAT in {attempts} attempts "
          f"({time.time()-t0:.1f}s)")

    methods = [
        ('vsids', 'VSIDS', {}),
        ('inverse_mab', 'InverseMAB', {}),
        ('inverse_mab_vsids', 'InvMAB-VS(0.10)', {'structural_frac': 0.10}),
    ]

    results = {label: [] for _, label, _ in methods}
    # Also test confinement-aware
    results['Conf-Aw(tight)'] = []

    for i, inst in enumerate(instances):
        clauses = inst['clauses']
        print(f"\n--- Instance {i+1}/{len(instances)} (seed={inst['seed']}) ---")

        for h_name, h_label, h_kwargs in methods:
            t1 = time.time()
            status, model, stats = solve_with_heuristic(
                clauses, n, h_name, conflict_limit=conflict_limit,
                **h_kwargs)
            elapsed = time.time() - t1
            entry = {
                'status': status,
                'decisions': stats['decisions'],
                'conflicts': stats['conflicts'],
                'time': elapsed,
                'escapes': 0,
            }
            if model:
                assert verify_solution(clauses, model)
                entry['fixpoint_depth'] = measure_fixpoint_depth(
                    clauses, model, n)
            results[h_label].append(entry)
            print(f"  {h_label:<20s}: {status:>7s} "
                  f"{stats['decisions']:>7d} dec "
                  f"{stats['conflicts']:>6d} conf "
                  f"{elapsed:>6.1f}s")

        # Confinement-aware
        t1 = time.time()
        solver = ConfinementAwareSolver(
            n, clauses, conflict_limit=conflict_limit,
            sonar_window=40, amp_threshold=5.0)
        status_c, model_c, stats_c = solver.solve()
        elapsed = time.time() - t1
        status_str = {SAT: 'SAT', UNSAT: 'UNSAT', UNKNOWN: 'UNKNOWN'}[status_c]
        entry = {
            'status': status_str,
            'decisions': stats_c['decisions'],
            'conflicts': stats_c['conflicts'],
            'time': elapsed,
            'escapes': stats_c.get('escapes', 0),
        }
        if model_c:
            assert verify_solution(clauses, model_c)
            entry['fixpoint_depth'] = measure_fixpoint_depth(
                clauses, model_c, n)
        results['Conf-Aw(tight)'].append(entry)
        print(f"  {'Conf-Aw(tight)':<20s}: {status_str:>7s} "
              f"{stats_c['decisions']:>7d} dec "
              f"{stats_c['conflicts']:>6d} conf "
              f"{elapsed:>6.1f}s  ({stats_c.get('escapes',0)} esc)")

    # Summary
    print(f"\n{'=' * 60}")
    print(f"  SUMMARY n={n}")
    print(f"{'=' * 60}")

    baseline_med = None
    for label in ['VSIDS', 'InverseMAB', 'InvMAB-VS(0.10)', 'Conf-Aw(tight)']:
        entries = results[label]
        solved = [e for e in entries if e['status'] == 'SAT']
        n_total = len(entries)
        if solved:
            decs = [e['decisions'] for e in solved]
            med = statistics.median(decs)
            mean = statistics.mean(decs)
            fds = [e.get('fixpoint_depth', 0) for e in solved]
            avg_fd = statistics.mean(fds) if fds else 0
            if baseline_med is None:
                baseline_med = med
            ratio = med / baseline_med if baseline_med > 0 else 0
            print(f"  {label:<20s}: {len(solved):>2d}/{n_total} solved  "
                  f"med={med:>7.0f}  mean={mean:>8.0f}  "
                  f"FD={avg_fd:.3f}  ({ratio:.2f}x)")
        else:
            print(f"  {label:<20s}:  0/{n_total} solved")

    # Paired comparison
    vs = results['VSIDS']
    print(f"\n  Paired vs VSIDS:")
    for label in ['InverseMAB', 'InvMAB-VS(0.10)', 'Conf-Aw(tight)']:
        comp = results[label]
        wins = losses = 0
        ratios = []
        for j in range(min(len(vs), len(comp))):
            if vs[j]['status'] == 'SAT' and comp[j]['status'] == 'SAT':
                vd = vs[j]['decisions']
                cd = comp[j]['decisions']
                r = cd / vd if vd > 0 else 0
                ratios.append(r)
                if cd < vd: wins += 1
                elif cd > vd: losses += 1
        if ratios:
            print(f"    {label:<20s}: {wins}W/{len(ratios)-wins-losses}T/{losses}L  "
                  f"med_ratio={statistics.median(ratios):.3f}  "
                  f"mean_ratio={statistics.mean(ratios):.3f}")

    # Save
    out = os.path.join(os.path.dirname(__file__), 'n200_scaling_results.json')
    with open(out, 'w') as f:
        json.dump({'n=200': results}, f, indent=2)
    print(f"\nSaved to {out}")
    print(f"Finished: {time.strftime('%Y-%m-%d %H:%M:%S')}")


if __name__ == '__main__':
    main()
