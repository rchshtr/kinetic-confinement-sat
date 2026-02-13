#!/usr/bin/env python3
"""
Benchmark: Soft-Cut MAB vs VSIDS vs InverseMAB vs InvMAB-VSIDS

Head-to-head paired comparison on random 3-SAT at α=4.267.
Measures decisions, conflicts, and time per instance.
"""

import json, random, time, sys, os
from collections import defaultdict
from pysat.solvers import Cadical153 as Oracle
from kcdcl_native import (
    solve_with_heuristic, generate_random_3sat, verify_solution,
    SAT, UNSAT, UNKNOWN,
)
from softcut_mab_solver import solve_scmab


# ============================================================================
# Configuration
# ============================================================================

CONFIGS = [
    {'n': 100, 'n_instances': 50, 'conflict_limit': 50000},
    {'n': 150, 'n_instances': 20, 'conflict_limit': 100000},
]

ALPHA = 4.267

# Heuristics to compare
HEURISTICS = [
    ('VSIDS',              lambda c, n, cl: solve_with_heuristic(c, n, 'vsids', cl)),
    ('InverseMAB',         lambda c, n, cl: solve_with_heuristic(c, n, 'inverse_mab', cl)),
    ('InvMAB-VS(0.10)',    lambda c, n, cl: solve_with_heuristic(c, n, 'inverse_mab_vsids', cl, structural_frac=0.10)),
    ('SC-MAB(t=0.50)',     lambda c, n, cl: solve_scmab(c, n, cl, core_frac=0.10, cfi_threshold=0.50)),
    ('SC-MAB(t=0.60)',     lambda c, n, cl: solve_scmab(c, n, cl, core_frac=0.10, cfi_threshold=0.60)),
    ('SC-MAB(t=0.70)',     lambda c, n, cl: solve_scmab(c, n, cl, core_frac=0.10, cfi_threshold=0.70)),
    ('SC-MAB(t=0.80)',     lambda c, n, cl: solve_scmab(c, n, cl, core_frac=0.10, cfi_threshold=0.80)),
]


def find_sat_instances(n, n_instances, alpha=ALPHA, max_tries=5000):
    """Generate SAT-verified instances at the phase transition."""
    instances = []
    for seed in range(max_tries):
        if len(instances) >= n_instances:
            break
        rng = random.Random(seed)
        clauses = generate_random_3sat(n, alpha, rng=rng)
        s = Oracle()
        for c in clauses:
            s.add_clause(c)
        sat = s.solve()
        s.delete()
        if sat:
            instances.append((seed, clauses))
    return instances


def run_benchmark():
    all_results = {}

    for cfg in CONFIGS:
        n = cfg['n']
        n_inst = cfg['n_instances']
        climit = cfg['conflict_limit']

        print(f"\n{'='*70}")
        print(f"  n={n}  |  {n_inst} SAT instances  |  conflict limit {climit}")
        print(f"{'='*70}")

        instances = find_sat_instances(n, n_inst)
        print(f"  Found {len(instances)} SAT instances")

        results = {name: [] for name, _ in HEURISTICS}

        for i, (seed, clauses) in enumerate(instances):
            print(f"\r  Instance {i+1}/{len(instances)} (seed={seed})", end='', flush=True)
            for name, solver_fn in HEURISTICS:
                status, model, stats = solver_fn(clauses, n, climit)
                if status == 'SAT' and model:
                    assert verify_solution(clauses, model), f"WRONG: {name}"
                results[name].append({
                    'seed': seed,
                    'status': status,
                    'decisions': stats['decisions'],
                    'conflicts': stats['conflicts'],
                    'time': stats['time'],
                    **{k: v for k, v in stats.items()
                       if k in ('dissolves', 'recuts', 'final_cfi', 'in_red_cut_at_end')},
                })

        print()  # newline after progress

        # ---- Analysis ----
        print(f"\n  {'Heuristic':<20s} {'med':>7s} {'mean':>7s} "
              f"{'p25':>6s} {'p75':>6s} {'max':>7s} "
              f"{'win%':>5s} {'mean_r':>6s} {'avg_diss':>8s}")
        print(f"  {'-'*80}")

        vsids_decs = [r['decisions'] for r in results['VSIDS']]
        vsids_med = sorted(vsids_decs)[len(vsids_decs)//2]
        vsids_mean = sum(vsids_decs) / len(vsids_decs)

        for name, _ in HEURISTICS:
            decs = [r['decisions'] for r in results[name]]
            sdecs = sorted(decs)
            med = sdecs[len(sdecs)//2]
            mean = sum(decs) / len(decs)
            p25 = sdecs[len(sdecs)//4]
            p75 = sdecs[3*len(sdecs)//4]
            mx = sdecs[-1]

            # Win rate vs VSIDS (paired)
            wins = sum(1 for d, v in zip(decs, vsids_decs) if d < v)
            win_pct = 100 * wins / len(decs) if decs else 0

            # Mean ratio vs VSIDS
            mean_ratio = mean / vsids_mean if vsids_mean > 0 else float('inf')

            # Average dissolves (SC-MAB only)
            diss_vals = [r.get('dissolves', None) for r in results[name]]
            if diss_vals[0] is not None:
                avg_diss = f"{sum(diss_vals)/len(diss_vals):.1f}"
            else:
                avg_diss = "-"

            print(f"  {name:<20s} {med:>7d} {mean:>7.0f} "
                  f"{p25:>6d} {p75:>6d} {mx:>7d} "
                  f"{win_pct:>4.0f}% {mean_ratio:>6.2f} {avg_diss:>8s}")

        all_results[f'n{n}'] = results

    # Save
    out_path = 'scmab_benchmark_results.json'
    with open(out_path, 'w') as f:
        json.dump(all_results, f, indent=2, default=str)
    print(f"\nResults saved to {out_path}")


if __name__ == '__main__':
    run_benchmark()
