#!/usr/bin/env python3
"""
Confinement-Aware Solver Benchmark

Tests the adaptive solver against VSIDS, InverseMAB, and the static
InvMAB-VSIDS hybrid across 50 instances at n=100 and 15 at n=150.

Also sweeps over sonar threshold parameters to find the optimal
sensitivity.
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


def find_sat_instances(n, target, alpha=4.267, oracle_budget=1000000):
    """Generate random 3-SAT instances, keep confirmed-SAT ones."""
    instances = []
    seed = 0
    attempts = 0
    while len(instances) < target and attempts < target * 6:
        rng = random.Random(seed)
        clauses = generate_random_3sat(n, alpha=alpha, rng=rng)
        attempts += 1
        s = Oracle()
        for c in clauses:
            s.add_clause(c)
        s.conf_budget(oracle_budget)
        result = s.solve_limited()
        if result is True:
            s.delete()
            instances.append({'clauses': clauses, 'n': n, 'seed': seed})
        else:
            s.delete()
        seed += 1
    return instances, attempts


def run_confinement_solver(clauses, n, conflict_limit,
                           escape_depth=None,
                           sonar_window=50,
                           depth_var_threshold=None,
                           amp_threshold=None,
                           cooldown=None):
    """Run confinement-aware solver with given parameters."""
    solver = ConfinementAwareSolver(
        n, clauses, conflict_limit=conflict_limit,
        escape_depth=escape_depth,
        sonar_window=sonar_window,
        depth_var_threshold=depth_var_threshold,
        amp_threshold=amp_threshold,
        cooldown_conflicts=cooldown,
    )
    status, model, stats = solver.solve()
    status_str = {SAT: 'SAT', UNSAT: 'UNSAT', UNKNOWN: 'UNKNOWN'}[status]
    return status_str, model, stats


def run_benchmark():
    print("=" * 70)
    print("CONFINEMENT-AWARE SOLVER BENCHMARK")
    print("=" * 70)
    print(f"Started: {time.strftime('%Y-%m-%d %H:%M:%S')}")

    sizes = [
        (100, 50, 50000),
        (150, 15, 100000),
    ]

    # Methods to compare
    # Static heuristics from kcdcl_native
    static_methods = [
        ('vsids', 'VSIDS', {}),
        ('inverse_mab', 'InverseMAB', {}),
        ('inverse_mab_vsids', 'InvMAB-VS(0.10)', {'structural_frac': 0.10}),
    ]

    # Adaptive configs: (label, kwargs for ConfinementAwareSolver)
    adaptive_configs = [
        ('Conf-Aw(tight)', {
            'sonar_window': 40,
            'depth_var_threshold': None,  # default (0.04*n)^2
            'amp_threshold': 5.0,
            'escape_depth': None,  # default 10% of n
            'cooldown': None,  # default 2*window
        }),
        ('Conf-Aw(loose)', {
            'sonar_window': 40,
            'depth_var_threshold': None,
            'amp_threshold': 3.0,  # lower threshold = trigger more often
            'escape_depth': None,
            'cooldown': 60,
        }),
        ('Conf-Aw(deep)', {
            'sonar_window': 40,
            'depth_var_threshold': None,
            'amp_threshold': 5.0,
            'escape_depth': None,  # will be set per-size below
            'cooldown': None,
        }),
    ]

    all_results = {}

    for n, n_target, climit in sizes:
        size_label = f"n={n}"
        print(f"\n{'─' * 70}")
        print(f"  {size_label}: generating {n_target} SAT instances...")
        t0 = time.time()
        instances, attempts = find_sat_instances(n, n_target)
        gen_time = time.time() - t0
        print(f"  Found {len(instances)} SAT in {attempts} attempts "
              f"({gen_time:.1f}s)")

        if not instances:
            continue

        size_data = {}

        # Run static methods
        for h_name, h_label, h_kwargs in static_methods:
            size_data[h_label] = []
            for i, inst in enumerate(instances):
                status, model, stats = solve_with_heuristic(
                    inst['clauses'], n, h_name, conflict_limit=climit,
                    **h_kwargs)
                entry = {
                    'status': status,
                    'decisions': stats['decisions'],
                    'conflicts': stats['conflicts'],
                    'restarts': stats['restarts'],
                    'time': stats['time'],
                    'escapes': 0,
                }
                if model:
                    assert verify_solution(inst['clauses'], model)
                    entry['fixpoint_depth'] = measure_fixpoint_depth(
                        inst['clauses'], model, n)
                size_data[h_label].append(entry)
            sys.stdout.write(f"\r  {h_label} done ({len(instances)} instances)")
            sys.stdout.flush()
            print()

        # Run adaptive configs
        for label, config in adaptive_configs:
            # Set escape_depth for 'deep' variant
            cfg = dict(config)
            if label == 'Conf-Aw(deep)':
                cfg['escape_depth'] = max(3, int(0.15 * n))

            size_data[label] = []
            for i, inst in enumerate(instances):
                status, model, stats = run_confinement_solver(
                    inst['clauses'], n, climit, **cfg)
                entry = {
                    'status': status,
                    'decisions': stats['decisions'],
                    'conflicts': stats['conflicts'],
                    'restarts': stats['restarts'],
                    'time': stats['time'],
                    'escapes': stats.get('escapes', 0),
                }
                if model:
                    assert verify_solution(inst['clauses'], model)
                    entry['fixpoint_depth'] = measure_fixpoint_depth(
                        inst['clauses'], model, n)
                size_data[label].append(entry)
                if (i + 1) % 10 == 0:
                    sys.stdout.write(f"\r  {label}: {i+1}/{len(instances)}")
                    sys.stdout.flush()
            print(f"\r  {label} done ({len(instances)} instances)")

        all_results[size_label] = size_data
        print_table(size_label, size_data, len(instances))

    # Save
    out_path = os.path.join(os.path.dirname(__file__),
                            'confinement_aware_results.json')
    with open(out_path, 'w') as f:
        json.dump(all_results, f, indent=2)
    print(f"\nResults saved to {out_path}")

    # Print key comparison
    print_key_comparison(all_results)

    print(f"\nFinished: {time.strftime('%Y-%m-%d %H:%M:%S')}")


def print_table(label, data, n_inst):
    print(f"\n  {'Method':<20s} {'Solved':>7s} {'Med Dec':>8s} "
          f"{'Mean Dec':>9s} {'Med Conf':>9s} {'Avg FD':>7s} {'Esc':>4s}")
    print(f"  {'─' * 70}")

    baseline_med = None
    for method, entries in data.items():
        solved = [e for e in entries if e['status'] == 'SAT']
        n_s = len(solved)
        rate = f"{n_s}/{n_inst}"

        if solved:
            decs = [e['decisions'] for e in solved]
            confs = [e['conflicts'] for e in solved]
            fds = [e.get('fixpoint_depth', 0) for e in solved]
            escs = [e.get('escapes', 0) for e in solved]
            med = statistics.median(decs)
            mean = statistics.mean(decs)
            med_c = statistics.median(confs)
            avg_fd = statistics.mean(fds)
            avg_esc = statistics.mean(escs)

            if baseline_med is None:
                baseline_med = med
            ratio = med / baseline_med if baseline_med > 0 else 0

            print(f"  {method:<20s} {rate:>7s} {med:>8.0f} "
                  f"{mean:>9.0f} {med_c:>9.0f} "
                  f"{avg_fd:>7.3f} {avg_esc:>4.1f}  ({ratio:.2f}x)")
        else:
            print(f"  {method:<20s} {rate:>7s}")


def print_key_comparison(all_results):
    print(f"\n{'=' * 70}")
    print("KEY COMPARISON: Confinement-Aware vs VSIDS vs InverseMAB")
    print(f"{'=' * 70}")

    for size_label, size_data in all_results.items():
        vs = size_data.get('VSIDS', [])
        im = size_data.get('InverseMAB', [])

        if not vs:
            continue

        print(f"\n  {size_label}:")
        print(f"  {'Method':<20s} {'Win/Tie/Loss':>14s} "
              f"{'MedRatio':>9s} {'MeanRatio':>10s}")
        print(f"  {'─' * 58}")

        for comp_name in size_data:
            if comp_name == 'VSIDS':
                continue
            comp = size_data[comp_name]
            wins = ties = losses = 0
            ratios = []
            for i in range(min(len(vs), len(comp))):
                if vs[i]['status'] == 'SAT' and comp[i]['status'] == 'SAT':
                    vd = vs[i]['decisions']
                    cd = comp[i]['decisions']
                    r = cd / vd if vd > 0 else 0
                    ratios.append(r)
                    if cd < vd: wins += 1
                    elif cd == vd: ties += 1
                    else: losses += 1
            if ratios:
                wtl = f"{wins}W/{ties}T/{losses}L"
                print(f"  {comp_name:<20s} {wtl:>14s} "
                      f"{statistics.median(ratios):>9.3f} "
                      f"{statistics.mean(ratios):>10.3f}")


if __name__ == '__main__':
    run_benchmark()
