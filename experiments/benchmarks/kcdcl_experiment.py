#!/usr/bin/env python3
"""
K-CDCL Benchmark Experiment

Compares K-CDCL (Kinetic Confinement-Aware CDCL) against standard CaDiCaL
at the 3-SAT phase transition (α ≈ 4.267).

Methods tested:
  1. Standard CaDiCaL (50K conflict budget)
  2. Standard CaDiCaL (250K budget — matched total work control)
  3. K-CDCL v2 with f=0.03 (3 seeds at n=100, directed polarity search)
  4. K-CDCL v2 with f=0.05 (5 seeds at n=100)
  5. K-CDCL v2 with f=0.08 (8 seeds at n=100)

For each instance, we first verify satisfiability with a large-budget oracle.
Only confirmed SAT instances are benchmarked.

Output: summary table + JSON results for further analysis.
"""

import json
import os
import random
import sys
import time

from kcdcl_solver import (
    generate_random_3sat, verify_solution, measure_fixpoint_depth,
    solve_standard, solve_kcdcl_v2, compute_polarity_cache, select_seeds,
    Cadical153,
)


def find_sat_instances(n, n_target, alpha=4.267, oracle_budget=1000000,
                       start_seed=0):
    """Generate random 3-SAT instances and filter to confirmed SAT."""
    instances = []
    seed = start_seed
    attempts = 0
    while len(instances) < n_target and attempts < n_target * 5:
        rng = random.Random(seed)
        clauses = generate_random_3sat(n, alpha=alpha, rng=rng)
        attempts += 1

        # Oracle: large-budget solve to confirm SAT
        s = Cadical153()
        for c in clauses:
            s.add_clause(c)
        s.conf_budget(oracle_budget)
        result = s.solve_limited()
        if result is True:
            model = s.get_model()
            s.delete()
            instances.append({
                'clauses': clauses,
                'n_vars': n,
                'seed': seed,
                'oracle_model': model,
            })
        else:
            s.delete()
        seed += 1

    return instances, attempts


def run_instance(inst, methods_config):
    """Run all methods on one instance. Returns dict of results."""
    clauses = inst['clauses']
    n = inst['n_vars']
    results = {}

    for name, method_fn in methods_config.items():
        status, model, stats = method_fn(clauses, n)
        entry = {
            'status': status,
            'decisions': stats.get('decisions', 0),
            'conflicts': stats.get('conflicts', 0),
            'propagations': stats.get('propagations', 0),
            'time': stats.get('time', 0),
        }
        # K-CDCL specific stats
        for k in ['polarity_attempts', 'variable_resets', 'mab_time',
                   'solve_time', 'mab_decisions', 'determined_after_mab',
                   'vortex_restarts', 'total_budget_used']:
            if k in stats:
                entry[k] = stats[k]

        # Measure fixpoint depth for SAT solutions
        if model is not None:
            assert verify_solution(clauses, model), \
                f"VERIFICATION FAILED: {name} on seed={inst['seed']}"
            entry['fixpoint_depth'] = measure_fixpoint_depth(clauses, model, n)

        results[name] = entry

    return results


def print_summary(all_results, sizes_config):
    """Print formatted summary table."""
    print("\n" + "=" * 80)
    print("K-CDCL BENCHMARK RESULTS")
    print("=" * 80)

    for size_name, size_results in all_results.items():
        n_inst = len(size_results)
        if n_inst == 0:
            continue

        # Gather all method names
        method_names = list(size_results[0].keys())

        print(f"\n{'─' * 80}")
        print(f"  {size_name}: {n_inst} confirmed-SAT instances")
        print(f"{'─' * 80}")

        # Header
        print(f"{'Method':<22s} {'Solved':>6s} {'Rate':>6s} "
              f"{'Avg Dec':>9s} {'Avg Conf':>9s} {'Avg Time':>9s} "
              f"{'Avg FD':>7s} {'Extra':>20s}")
        print("─" * 95)

        for method in method_names:
            solved = 0
            total_dec = 0
            total_conf = 0
            total_time = 0
            fds = []
            pol_attempts = []
            var_resets = []

            for inst_results in size_results:
                r = inst_results[method]
                if r['status'] == 'SAT':
                    solved += 1
                    if 'fixpoint_depth' in r:
                        fds.append(r['fixpoint_depth'])
                total_dec += r['decisions']
                total_conf += r['conflicts']
                total_time += r['time']
                if 'polarity_attempts' in r:
                    pol_attempts.append(r['polarity_attempts'])
                if 'variable_resets' in r:
                    var_resets.append(r['variable_resets'])

            rate = f"{solved}/{n_inst}"
            pct = f"{100*solved/n_inst:.0f}%"
            avg_dec = f"{total_dec/n_inst:.0f}"
            avg_conf = f"{total_conf/n_inst:.0f}"
            avg_time = f"{total_time/n_inst:.4f}s"
            avg_fd = f"{sum(fds)/len(fds):.3f}" if fds else "---"

            extra = ""
            if pol_attempts:
                extra = f"pol={sum(pol_attempts)/len(pol_attempts):.1f}"
            if var_resets and any(v > 0 for v in var_resets):
                extra += f" vr={sum(var_resets)/len(var_resets):.1f}"

            print(f"{method:<22s} {rate:>6s} {pct:>6s} "
                  f"{avg_dec:>9s} {avg_conf:>9s} {avg_time:>9s} "
                  f"{avg_fd:>7s} {extra:>20s}")

    print("\n" + "=" * 80)


def main():
    print("K-CDCL Benchmark Experiment")
    print("=" * 60)
    print(f"Started: {time.strftime('%Y-%m-%d %H:%M:%S')}")

    # Configuration
    sizes = [
        ('n=100', 100, 50),   # (label, n, target_instances)
        ('n=200', 200, 30),
    ]
    budget = 50000

    # Define methods
    def make_methods(n):
        return {
            'Standard-50K': lambda c, nv: solve_standard(c, nv, budget),
            'Standard-250K': lambda c, nv: solve_standard(c, nv, 5 * budget),
            'K-CDCL-v2-f03': lambda c, nv: solve_kcdcl_v2(
                c, nv, structural_frac=0.03,
                budget_per_attempt=budget, max_polarity_flips=64),
            'K-CDCL-v2-f05': lambda c, nv: solve_kcdcl_v2(
                c, nv, structural_frac=0.05,
                budget_per_attempt=budget, max_polarity_flips=64),
            'K-CDCL-v2-f08': lambda c, nv: solve_kcdcl_v2(
                c, nv, structural_frac=0.08,
                budget_per_attempt=budget, max_polarity_flips=64),
        }

    all_results = {}
    all_raw = {}

    for size_name, n, n_target in sizes:
        print(f"\n--- {size_name}: generating SAT instances (target={n_target}) ---")
        t0 = time.time()
        instances, attempts = find_sat_instances(
            n, n_target, oracle_budget=1000000 if n <= 200 else 5000000)
        elapsed = time.time() - t0
        print(f"  Found {len(instances)} SAT in {attempts} attempts "
              f"({elapsed:.1f}s, rate={len(instances)/attempts:.0%})")

        if not instances:
            print(f"  SKIPPING {size_name}: no SAT instances found")
            continue

        methods = make_methods(n)
        size_results = []
        raw_data = []

        for i, inst in enumerate(instances):
            t1 = time.time()
            results = run_instance(inst, methods)
            elapsed = time.time() - t1

            size_results.append(results)
            raw_data.append({
                'instance_seed': inst['seed'],
                'n': n,
                'results': {k: {kk: vv for kk, vv in v.items()
                                if kk != 'fixpoint_depth' or isinstance(vv, float)}
                            for k, v in results.items()},
            })

            # Progress
            solved_str = " | ".join(
                f"{m}: {r['status']}" for m, r in results.items())
            sys.stdout.write(f"\r  Instance {i+1}/{len(instances)} [{elapsed:.2f}s] "
                             f"{solved_str[:80]}")
            sys.stdout.flush()

        print()  # newline after progress
        all_results[size_name] = size_results
        all_raw[size_name] = raw_data

    # Print summary
    print_summary(all_results, sizes)

    # Detailed breakdown for K-CDCL
    print("\n--- K-CDCL v2 Detailed Breakdown ---")
    for size_name, size_results in all_results.items():
        if not size_results:
            continue
        print(f"\n  {size_name}:")
        for method in ['K-CDCL-v2-f03', 'K-CDCL-v2-f05', 'K-CDCL-v2-f08']:
            solved = [r[method] for r in size_results if r[method]['status'] == 'SAT']
            unsolved = [r[method] for r in size_results if r[method]['status'] != 'SAT']
            if solved:
                avg_pa = sum(r['polarity_attempts'] for r in solved) / len(solved)
                avg_dec_solved = sum(r['decisions'] for r in solved) / len(solved)
                avg_fd = sum(r.get('fixpoint_depth', 0) for r in solved) / len(solved)
                print(f"    {method}: {len(solved)} solved, "
                      f"avg_pol_attempts={avg_pa:.1f}, "
                      f"avg_decisions={avg_dec_solved:.0f}, "
                      f"avg_fixpoint={avg_fd:.3f}")
            if unsolved:
                avg_pa = sum(r['polarity_attempts'] for r in unsolved) / len(unsolved)
                print(f"    {method}: {len(unsolved)} UNSOLVED, "
                      f"avg_pol_attempts={avg_pa:.1f}")

    # MAB structural analysis: degree distribution of selected seeds
    print("\n--- MAB Seed Structure Analysis (first instance per size) ---")
    for size_name, size_results in all_results.items():
        if not size_results:
            continue
        inst = None
        # Find first instance data
        for raw in all_raw[size_name]:
            seed_val = raw['instance_seed']
            # Regenerate instance
            rng = random.Random(seed_val)
            n = raw['n']
            clauses = generate_random_3sat(n, rng=rng)
            inst = (clauses, n)
            break
        if not inst:
            continue
        clauses, n = inst
        from kcdcl_solver import compute_degree
        degree = compute_degree(clauses, n)
        avg_deg = sum(degree[1:]) / n

        print(f"\n  {size_name} (avg degree={avg_deg:.1f}):")
        for frac, label in [(0.03, 'f=0.03'), (0.05, 'f=0.05'), (0.08, 'f=0.08')]:
            target = max(1, int(frac * n))
            for mode in ['min_amp', 'max_amp']:
                seeds, det = select_seeds(
                    clauses, n, target, mode=mode, rng=random.Random(42))
                seed_degs = [degree[abs(s)] for s in seeds]
                avg_sd = sum(seed_degs) / len(seed_degs) if seed_degs else 0
                print(f"    {label} {mode:8s}: {len(seeds)} seeds, "
                      f"det={det}/{n} ({det/n:.0%}), "
                      f"mean_seed_deg={avg_sd:.1f} vs avg={avg_deg:.1f}")

    # Save results
    out_path = os.path.join(os.path.dirname(__file__), 'kcdcl_results.json')
    with open(out_path, 'w') as f:
        json.dump(all_raw, f, indent=2, default=str)
    print(f"\nResults saved to {out_path}")
    print(f"Finished: {time.strftime('%Y-%m-%d %H:%M:%S')}")


if __name__ == '__main__':
    main()
