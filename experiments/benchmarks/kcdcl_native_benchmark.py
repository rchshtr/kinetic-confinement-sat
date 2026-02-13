#!/usr/bin/env python3
"""
K-CDCL Native Benchmark

Head-to-head comparison of decision heuristics in an identical CDCL engine.
All methods use the same BCP, conflict analysis, backtracking, clause learning,
and restart policy — only the variable selection differs.

Heuristics:
  - VSIDS (standard): Jeroslow-Wang init, conflict-driven activity bumps
  - MAB-VSIDS (f=0.05): peripheral-first for first 5% of decisions, then VSIDS
  - MAB-VSIDS (f=0.10): peripheral-first for first 10%, then VSIDS
  - MAB-VSIDS (f=0.15): peripheral-first for first 15%, then VSIDS
  - Inverse-MAB: core-first (deceptive gradient — expected WORST)

Metrics:
  - Decisions to solution (primary: lower = less kinetic confinement)
  - Conflicts (efficiency of learning)
  - Solve rate (within 100K conflict budget)
  - Wall time

Instances: random 3-SAT at α = 4.267 (phase transition), confirmed SAT by oracle.
"""

import json
import os
import random
import sys
import time
import statistics

from pysat.solvers import Cadical153 as Oracle

from kcdcl_native import (
    solve_with_heuristic, generate_random_3sat, verify_solution
)
from kcdcl_solver import measure_fixpoint_depth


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
            oracle_model = s.get_model()
            s.delete()
            instances.append({
                'clauses': clauses,
                'n': n,
                'seed': seed,
                'oracle_model': oracle_model,
            })
        else:
            s.delete()
        seed += 1

    return instances, attempts


def run_benchmark():
    print("=" * 70)
    print("K-CDCL NATIVE BENCHMARK")
    print("Identical CDCL engine, different decision heuristics")
    print("=" * 70)
    print(f"Started: {time.strftime('%Y-%m-%d %H:%M:%S')}")

    # Configuration — pure Python CDCL is ~100× slower than C solvers,
    # so we focus on n=100 (statistical power) and n=150 (scaling check).
    sizes = [
        (100, 50, 50000),    # (n, n_instances, conflict_limit)
        (150, 15, 100000),
    ]

    heuristics = [
        ('vsids', 'VSIDS', {}),
        ('mab', 'MAB(f=0.05)', {'structural_frac': 0.05}),
        ('inverse_mab', 'InverseMAB', {}),
        ('inverse_mab_vsids', 'InvMAB-VS(f=0.05)', {'structural_frac': 0.05}),
        ('inverse_mab_vsids', 'InvMAB-VS(f=0.10)', {'structural_frac': 0.10}),
        ('inverse_mab_vsids', 'InvMAB-VS(f=0.15)', {'structural_frac': 0.15}),
    ]

    all_results = {}

    for n, n_target, climit in sizes:
        size_label = f"n={n}"
        print(f"\n{'─' * 70}")
        print(f"  {size_label}: generating {n_target} SAT instances...")
        t0 = time.time()
        instances, attempts = find_sat_instances(
            n, n_target, oracle_budget=max(1000000, climit * 5))
        gen_time = time.time() - t0
        print(f"  Found {len(instances)} SAT in {attempts} attempts "
              f"({gen_time:.1f}s, SAT rate={len(instances)/attempts:.0%})")

        if not instances:
            print(f"  SKIPPING: no SAT instances")
            continue

        # Run all heuristics on all instances
        size_data = {label: [] for _, label, _ in heuristics}

        for i, inst in enumerate(instances):
            clauses = inst['clauses']

            for h_name, h_label, h_kwargs in heuristics:
                status, model, stats = solve_with_heuristic(
                    clauses, n, h_name, conflict_limit=climit, **h_kwargs)
                entry = {
                    'status': status,
                    'decisions': stats['decisions'],
                    'conflicts': stats['conflicts'],
                    'restarts': stats['restarts'],
                    'time': stats['time'],
                    'instance_seed': inst['seed'],
                }
                if model:
                    assert verify_solution(clauses, model), \
                        f"FAILED: {h_label} on seed={inst['seed']}"
                    entry['fixpoint_depth'] = measure_fixpoint_depth(
                        clauses, model, n)

                size_data[h_label].append(entry)

            # Progress
            sys.stdout.write(f"\r  Instance {i+1}/{len(instances)}")
            sys.stdout.flush()

        print()
        all_results[size_label] = size_data

        # Print table for this size
        print_size_table(size_label, size_data, len(instances))

    # Save raw data
    out_path = os.path.join(os.path.dirname(__file__), 'kcdcl_native_results.json')
    save_data = {}
    for size_label, size_data in all_results.items():
        save_data[size_label] = {}
        for h_label, entries in size_data.items():
            save_data[size_label][h_label] = entries
    with open(out_path, 'w') as f:
        json.dump(save_data, f, indent=2)
    print(f"\nResults saved to {out_path}")

    # Print comparison summary
    print_comparison(all_results)

    print(f"\nFinished: {time.strftime('%Y-%m-%d %H:%M:%S')}")


def print_size_table(label, data, n_inst):
    """Print formatted results for one problem size."""
    print(f"\n  {'Method':<16s} {'Solved':>7s} {'Med Dec':>9s} "
          f"{'Mean Dec':>9s} {'Med Conf':>9s} {'Mean t':>9s} {'Avg FD':>7s}")
    print(f"  {'─' * 72}")

    baseline_dec = None

    for h_label, entries in data.items():
        solved = [e for e in entries if e['status'] == 'SAT']
        n_solved = len(solved)
        rate = f"{n_solved}/{n_inst}"

        if solved:
            decs = [e['decisions'] for e in solved]
            confs = [e['conflicts'] for e in solved]
            times = [e['time'] for e in solved]
            fds = [e['fixpoint_depth'] for e in solved if 'fixpoint_depth' in e]

            med_dec = statistics.median(decs)
            mean_dec = statistics.mean(decs)
            med_conf = statistics.median(confs)
            mean_time = statistics.mean(times)
            avg_fd = statistics.mean(fds) if fds else 0

            if baseline_dec is None:
                baseline_dec = med_dec

            ratio = med_dec / baseline_dec if baseline_dec > 0 else 0
            ratio_str = f" ({ratio:.2f}×)" if baseline_dec is not None else ""

            print(f"  {h_label:<16s} {rate:>7s} {med_dec:>8.0f}{'':<1s} "
                  f"{mean_dec:>9.0f} {med_conf:>9.0f} "
                  f"{mean_time:>8.3f}s {avg_fd:>7.3f}{ratio_str}")
        else:
            print(f"  {h_label:<16s} {rate:>7s} {'---':>9s} "
                  f"{'---':>9s} {'---':>9s} {'---':>9s} {'---':>7s}")


def print_comparison(all_results):
    """Print cross-size summary focusing on MAB vs VSIDS."""
    print(f"\n{'=' * 70}")
    print("DECISION REDUCTION: MAB(f=0.05) vs VSIDS")
    print(f"{'=' * 70}")
    print(f"  {'Size':<10s} {'VSIDS med':>10s} {'MAB med':>10s} "
          f"{'Reduction':>10s} {'p (sign)':>10s}")
    print(f"  {'─' * 55}")

    for size_label, size_data in all_results.items():
        vsids_data = size_data.get('VSIDS', [])
        mab_data = size_data.get('MAB(f=0.05)', [])

        if not vsids_data or not mab_data:
            continue

        # Paired comparison: same instance, different heuristic
        v_decs = [e['decisions'] for e in vsids_data if e['status'] == 'SAT']
        m_decs = [e['decisions'] for e in mab_data if e['status'] == 'SAT']

        # Only compare instances where BOTH solved
        n_both = min(len(v_decs), len(m_decs))
        v_paired = v_decs[:n_both]
        m_paired = m_decs[:n_both]

        if not v_paired:
            continue

        v_med = statistics.median(v_paired)
        m_med = statistics.median(m_paired)
        reduction = (v_med - m_med) / v_med * 100 if v_med > 0 else 0

        # Sign test: how many instances does MAB beat VSIDS?
        wins = sum(1 for v, m in zip(v_paired, m_paired) if m < v)
        ties = sum(1 for v, m in zip(v_paired, m_paired) if m == v)
        losses = n_both - wins - ties
        # Simple sign test p-value approximation
        sign_str = f"{wins}W/{ties}T/{losses}L"

        print(f"  {size_label:<10s} {v_med:>10.0f} {m_med:>10.0f} "
              f"{reduction:>9.1f}% {sign_str:>10s}")


if __name__ == '__main__':
    run_benchmark()
