#!/usr/bin/env python3
"""n=200 SC-MAB benchmark — lean: 3 heuristics, 15 instances."""

import json, random, time, sys, signal
from pysat.solvers import Cadical153 as Oracle
from kcdcl_native import (
    solve_with_heuristic, generate_random_3sat, verify_solution,
    SAT, UNSAT, UNKNOWN,
)
from softcut_mab_solver import solve_scmab


class TimeoutError(Exception):
    pass

def _timeout_handler(signum, frame):
    raise TimeoutError("timeout")


def run_with_timeout(fn, timeout_sec):
    """Run fn() with a wall-clock timeout. Returns result or None on timeout."""
    old = signal.signal(signal.SIGALRM, _timeout_handler)
    signal.alarm(timeout_sec)
    try:
        result = fn()
        signal.alarm(0)
        return result
    except TimeoutError:
        return None
    finally:
        signal.signal(signal.SIGALRM, old)

N = 200
N_INSTANCES = 15
CLIMIT = 100000       # tighter limit — pure Python can't do 200K at n=200
ALPHA = 4.267
PER_HEURISTIC_TIMEOUT = 120  # seconds — skip if one heuristic is too slow

HEURISTICS = [
    ('VSIDS',           lambda c, n, cl: solve_with_heuristic(c, n, 'vsids', cl)),
    ('InverseMAB',      lambda c, n, cl: solve_with_heuristic(c, n, 'inverse_mab', cl)),
    ('InvMAB-VS(0.10)', lambda c, n, cl: solve_with_heuristic(c, n, 'inverse_mab_vsids', cl, structural_frac=0.10)),
    ('SC-MAB(t=0.60)',  lambda c, n, cl: solve_scmab(c, n, cl, core_frac=0.10, cfi_threshold=0.60)),
    ('SC-MAB(t=0.70)',  lambda c, n, cl: solve_scmab(c, n, cl, core_frac=0.10, cfi_threshold=0.70)),
]

def main():
    # Find SAT instances
    instances = []
    for seed in range(5000):
        if len(instances) >= N_INSTANCES:
            break
        rng = random.Random(seed)
        clauses = generate_random_3sat(N, ALPHA, rng=rng)
        s = Oracle()
        for c in clauses:
            s.add_clause(c)
        sat = s.solve()
        s.delete()
        if sat:
            instances.append((seed, clauses))

    print(f"Found {len(instances)} SAT instances at n={N}")

    results = {name: [] for name, _ in HEURISTICS}

    for i, (seed, clauses) in enumerate(instances):
        print(f"\nInstance {i+1}/{len(instances)} (seed={seed}):", flush=True)
        for name, solver_fn in HEURISTICS:
            result = run_with_timeout(
                lambda _name=name, _fn=solver_fn: _fn(clauses, N, CLIMIT),
                PER_HEURISTIC_TIMEOUT)
            if result is None:
                print(f"  {name:<20s} TIMEOUT ({PER_HEURISTIC_TIMEOUT}s)",
                      flush=True)
                results[name].append({
                    'seed': seed, 'status': 'TIMEOUT',
                    'decisions': CLIMIT, 'conflicts': CLIMIT,
                    'time': PER_HEURISTIC_TIMEOUT,
                })
                continue
            status, model, stats = result
            if status == 'SAT' and model:
                assert verify_solution(clauses, model), f"WRONG: {name}"
            dec = stats['decisions']
            t = stats['time']
            extra = ""
            if 'dissolves' in stats:
                extra = f" diss={stats['dissolves']}"
            print(f"  {name:<20s} {dec:>7d} dec  {t:.2f}s  {status}{extra}",
                  flush=True)
            results[name].append({
                'seed': seed,
                'status': status,
                'decisions': stats['decisions'],
                'conflicts': stats['conflicts'],
                'time': stats['time'],
                **{k: v for k, v in stats.items()
                   if k in ('dissolves', 'recuts', 'final_cfi', 'in_red_cut_at_end')},
            })

    # Summary
    print(f"\n{'='*75}")
    print(f"  n={N}  |  {len(instances)} instances  |  conflict limit {CLIMIT}")
    print(f"{'='*75}")
    print(f"  {'Heuristic':<20s} {'med_d':>6s} {'mean_d':>7s} {'med_t':>7s} "
          f"{'mean_t':>7s} {'win%':>5s} {'mean_r':>6s} {'max_r':>6s}")
    print(f"  {'-'*70}")

    vsids_decs = [r['decisions'] for r in results['VSIDS']]
    vsids_times = [r['time'] for r in results['VSIDS']]
    vs_mean_d = sum(vsids_decs) / len(vsids_decs)
    vs_mean_t = sum(vsids_times) / len(vsids_times)

    for name, _ in HEURISTICS:
        all_r = results[name]
        # Only count solved instances for decision stats
        solved = [r for r in all_r if r['status'] == 'SAT']
        timeouts = sum(1 for r in all_r if r['status'] == 'TIMEOUT')
        decs = [r['decisions'] for r in all_r]  # TIMEOUT gets CLIMIT
        times = [r['time'] for r in all_r]
        n = len(decs)
        sd = sorted(decs)
        st = sorted(times)
        med_d = sd[n//2]
        mean_d = sum(decs)/n
        med_t = st[n//2]
        mean_t = sum(times)/n

        wins = sum(1 for d, v in zip(decs, vsids_decs) if d < v)
        win_pct = 100 * wins / n

        ratios = [d/v if v > 0 else 999 for d, v in zip(decs, vsids_decs)]
        mean_ratio = sum(ratios)/n
        max_ratio = max(ratios)

        to_str = f" TO={timeouts}" if timeouts else ""
        print(f"  {name:<20s} {med_d:>6d} {mean_d:>7.0f} {med_t:>7.2f}s "
              f"{mean_t:>6.2f}s {win_pct:>4.0f}% {mean_ratio:>6.2f} {max_ratio:>6.1f}{to_str}")

    # Save
    with open('scmab_n200_results.json', 'w') as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nSaved to scmab_n200_results.json")

if __name__ == '__main__':
    main()
