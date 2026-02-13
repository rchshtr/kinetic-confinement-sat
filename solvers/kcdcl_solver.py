#!/usr/bin/env python3
"""
Kinetic-CDCL (K-CDCL): A meta-solver designed to break kinetic confinement
at the 3-SAT phase transition.

Based on ARIZ analysis of "Kinetic Confinement at the 3-SAT Phase Transition":
  1. Minimum Amplification Branching (MAB): seed variables with minimal BCP cascade
  2. Vortex-Triggered Restarts (VTR): detect kinetic traps, ban seed combinations
  3. BP-Guided Polarity: clause-frequency bias for polarity selection

Key insight: at the phase transition, standard CDCL follows a "deceptive gradient"
where high BCP amplification pulls it into shallow-repetitive cycling. K-CDCL inverts
this by choosing low-amplification seed decisions, distributing them across the
constraint graph periphery to avoid the structural-baseline trap.

Amplification is measured INCREMENTALLY (in context of prior assumptions) because
single-variable propagation in 3-SAT yields no cascades (clauses need >=2 determined
literals). Tiebreaking uses variable DEGREE — low-degree = peripheral.

Reference: Recheshter (2026), "Kinetic Confinement at the 3-SAT Phase Transition"
"""

import random
import time
from pysat.solvers import Cadical153


# =============================================================================
# Utility functions
# =============================================================================

def compute_polarity_cache(clauses, n_vars):
    """Clause-frequency polarity bias (lightweight BP approximation)."""
    pos = [0] * (n_vars + 1)
    neg = [0] * (n_vars + 1)
    for clause in clauses:
        for lit in clause:
            v = abs(lit)
            if lit > 0:
                pos[v] += 1
            else:
                neg[v] += 1
    return {v: (v if pos[v] >= neg[v] else -v) for v in range(1, n_vars + 1)}


def compute_degree(clauses, n_vars):
    """Variable degree: number of clause occurrences (either polarity)."""
    deg = [0] * (n_vars + 1)
    for clause in clauses:
        for lit in clause:
            deg[abs(lit)] += 1
    return deg


def generate_random_3sat(n, alpha=4.267, rng=None):
    """Generate random 3-SAT instance with n vars and m ~ alpha*n clauses."""
    if rng is None:
        rng = random.Random()
    m = round(alpha * n)
    clauses = []
    for _ in range(m):
        vs = rng.sample(range(1, n + 1), 3)
        clause = [v if rng.random() > 0.5 else -v for v in vs]
        clauses.append(clause)
    return clauses


def verify_solution(clauses, model):
    """Verify model satisfies all clauses."""
    vals = set(model)
    return all(any(lit in vals for lit in c) for c in clauses)


def measure_fixpoint_depth(clauses, model, n_vars):
    """
    Measure propagation fixpoint depth d/n.
    For each variable in order, if not determined by BCP from prior
    assumptions, add it as an explicit decision.
    """
    assignment = {}
    for lit in model:
        v = abs(lit)
        if v <= n_vars:
            assignment[v] = lit

    s = Cadical153()
    for c in clauses:
        s.add_clause(c)

    assumptions = []
    determined = set()
    decisions = 0

    for v in range(1, n_vars + 1):
        if v in determined:
            continue
        if assumptions:
            ok, prop = s.propagate(assumptions=assumptions)
            if ok:
                determined = {abs(l) for l in prop}
            if v in determined:
                continue
        lit = assignment.get(v, v)
        assumptions.append(lit)
        decisions += 1
        determined.add(v)
        ok, prop = s.propagate(assumptions=assumptions)
        if ok:
            determined = {abs(l) for l in prop}

    s.delete()
    return decisions / n_vars


# =============================================================================
# Seed selection strategies (core MAB algorithm)
# =============================================================================

def select_seeds(clauses, n_vars, target, mode='min_amp',
                 polarity_cache=None, extra_clauses=None,
                 rng=None, pool_size=3):
    """
    Select seed decisions using incremental BCP amplification.

    At each step, tests BOTH polarities of each candidate variable:
      - Variable ranking: by MINIMUM amplification across polarities
        (quietest possible interpretation = peripheral in constraint graph)
      - Polarity choice: the polarity with HIGHER amplification
        (more BCP consistency = more constraints naturally satisfied)

    This dual strategy avoids the deceptive gradient (WHERE to branch)
    while maximizing constraint alignment (WHICH WAY to branch).

    Modes:
      'min_amp' (MAB): quietest variables, best-consistency polarity
      'max_amp':       loudest variables, loudest polarity
      'random':        random variable order, best-consistency polarity

    Returns: (assumptions_list, n_vars_determined_after_seeds)
    """
    if rng is None:
        rng = random.Random(42)
    if polarity_cache is None:
        polarity_cache = compute_polarity_cache(clauses, n_vars)

    all_clauses = list(clauses) + (extra_clauses or [])
    degree = compute_degree(all_clauses, n_vars)

    s = Cadical153()
    for c in all_clauses:
        s.add_clause(c)

    assumptions = []
    base_det = set()

    for step in range(target):
        # Update base determined set
        if assumptions:
            ok, prop = s.propagate(assumptions=assumptions)
            if not ok:
                assumptions.pop()
                break
            base_det = {abs(l) for l in prop}

        # Evaluate BOTH polarities of each candidate
        candidates = []
        for v in range(1, n_vars + 1):
            if v in base_det:
                continue

            amps = {}  # lit -> inc_amp
            for lit in [v, -v]:
                trial = assumptions + [lit]
                trial_ok, trial_prop = s.propagate(assumptions=trial)
                if trial_ok:
                    trial_det = {abs(l) for l in trial_prop}
                    amps[lit] = len(trial_det - base_det) - 1

            if not amps:
                continue  # both polarities contradict

            # Variable selection key: MINIMUM amp (quietest interpretation)
            min_amp = min(amps.values())
            # Polarity choice: MAXIMUM amp (most constraint-consistent)
            best_polarity = max(amps, key=amps.get)
            max_amp = amps[best_polarity]

            candidates.append((min_amp, max_amp, degree[v], best_polarity, v))

        if not candidates:
            break

        if mode == 'min_amp':
            # Sort by (min_amp ASC, degree ASC) — quietest, peripheral
            # Use best_polarity (max amp) for the actual assignment
            candidates.sort(key=lambda x: (x[0], x[2]))
            pool = min(pool_size, len(candidates))
            idx = rng.randint(0, pool - 1)
        elif mode == 'max_amp':
            # Sort by (max_amp DESC, degree DESC) — loudest, core
            candidates.sort(key=lambda x: (-x[1], -x[2]))
            idx = 0
        elif mode == 'random':
            rng.shuffle(candidates)
            idx = 0
        else:
            raise ValueError(f"Unknown mode: {mode}")

        _, _, _, pick_lit, pick_var = candidates[idx]
        assumptions.append(pick_lit)
        base_det.add(pick_var)

    # Final determined count
    n_determined = len(base_det)
    if assumptions:
        ok, prop = s.propagate(assumptions=assumptions)
        if ok:
            n_determined = len({abs(l) for l in prop})

    s.delete()
    return assumptions, n_determined


# =============================================================================
# Solver wrappers
# =============================================================================

def solve_standard(clauses, n_vars, conflict_budget=50000):
    """Standard CaDiCaL with given conflict budget."""
    t0 = time.time()
    s = Cadical153()
    for c in clauses:
        s.add_clause(c)
    s.conf_budget(conflict_budget)
    result = s.solve_limited()

    acc = s.accum_stats()
    stats = {
        'decisions': acc.get('decisions', 0),
        'conflicts': acc.get('conflicts', 0),
        'propagations': acc.get('propagations', 0),
        'time': time.time() - t0,
    }

    if result is True:
        model = s.get_model()
        s.delete()
        return 'SAT', model, stats
    elif result is False:
        s.delete()
        return 'UNSAT', None, stats
    else:
        s.delete()
        return 'UNKNOWN', None, stats


def solve_with_seeds(clauses, n_vars, seeds, conflict_budget=50000):
    """Solve with pre-computed seed assumptions (single attempt)."""
    t0 = time.time()
    s = Cadical153()
    for c in clauses:
        s.add_clause(c)
    s.conf_budget(conflict_budget)
    result = s.solve_limited(assumptions=seeds)

    acc = s.accum_stats()
    stats = {
        'decisions': acc.get('decisions', 0),
        'conflicts': acc.get('conflicts', 0),
        'propagations': acc.get('propagations', 0),
        'n_seeds': len(seeds),
        'time': time.time() - t0,
    }

    model = None
    if result is True:
        model = s.get_model()
        status = 'SAT'
    elif result is False:
        core = s.get_core()
        stats['core'] = list(core) if core else []
        stats['core_size'] = len(core) if core else 0
        status = 'UNSAT-ASSUMPTIONS' if core else 'UNSAT'
    else:
        status = 'UNKNOWN'

    s.delete()
    return status, model, stats


def solve_kcdcl(clauses, n_vars, structural_frac=0.12,
                budget_per_attempt=50000, max_restarts=5,
                seed=42, pool_size=3):
    """
    Full K-CDCL: MAB + VTR restart loop.

    Phase 1 (MAB): select ~structural_frac*n quiet seed decisions
    Phase 2 (CDCL): solve with those seeds + ban clauses
    VTR: on failure, learn ban clause from conflict core and reseed MAB
    """
    t_start = time.time()
    rng = random.Random(seed)
    polarity = compute_polarity_cache(clauses, n_vars)
    target = max(1, int(structural_frac * n_vars))
    ban_clauses = []

    stats = {
        'decisions': 0,
        'conflicts': 0,
        'propagations': 0,
        'mab_time': 0.0,
        'solve_time': 0.0,
        'vortex_restarts': 0,
        'mab_decisions': 0,
        'determined_after_mab': 0,
        'total_budget_used': 0,
    }

    for attempt in range(max_restarts):
        # Phase 1: MAB
        t_mab = time.time()
        seeds, n_det = select_seeds(
            clauses, n_vars, target, mode='min_amp',
            polarity_cache=polarity, extra_clauses=ban_clauses,
            rng=rng, pool_size=pool_size,
        )
        stats['mab_time'] += time.time() - t_mab
        stats['mab_decisions'] = len(seeds)
        stats['determined_after_mab'] = n_det

        # Phase 2: CDCL
        t_solve = time.time()
        s = Cadical153()
        for c in clauses:
            s.add_clause(c)
        for bc in ban_clauses:
            s.add_clause(bc)

        s.conf_budget(budget_per_attempt)
        result = s.solve_limited(assumptions=seeds)

        acc = s.accum_stats()
        stats['decisions'] += acc.get('decisions', 0)
        stats['conflicts'] += acc.get('conflicts', 0)
        stats['propagations'] += acc.get('propagations', 0)
        stats['total_budget_used'] += acc.get('conflicts', 0)
        stats['solve_time'] += time.time() - t_solve

        if result is True:
            model = s.get_model()
            s.delete()
            stats['time'] = time.time() - t_start
            return 'SAT', model, stats

        if result is False:
            core = s.get_core()
            s.delete()
            if core:
                ban_clauses.append([-lit for lit in core])
            else:
                stats['time'] = time.time() - t_start
                return 'UNSAT', None, stats
        else:
            s.delete()
            if len(seeds) >= 2:
                ban_clauses.append([-x for x in seeds[:min(len(seeds), 4)]])

        stats['vortex_restarts'] += 1
        rng = random.Random(rng.randint(0, 2**32 - 1))

    stats['time'] = time.time() - t_start
    return 'UNKNOWN', None, stats


def solve_kcdcl_v2(clauses, n_vars, structural_frac=0.05,
                   budget_per_attempt=50000, max_polarity_flips=64,
                   seed=42, pool_size=3):
    """
    K-CDCL v2: directed polarity search over MAB seed variables.

    Key insight: UNSAT-ASSUMPTIONS detection is fast (~100 conflicts).
    So trying many polarity combinations is cheap. We:
    1. Select MAB variables (peripheral, fixed across attempts)
    2. Start with BCP-optimal polarities
    3. On UNSAT-ASSUMPTIONS: use conflict core to flip specific seed polarities
    4. On UNKNOWN (budget exhausted): these seeds are compatible but hard,
       try a different MAB variable set

    Total cost: ~100 conflicts per failed polarity + full budget for success.
    For 5 seeds (32 combos), typical cost: ~5K conflicts to find right polarity
    + ~50K for the actual solve = ~55K total.
    """
    t_start = time.time()
    rng = random.Random(seed)
    polarity = compute_polarity_cache(clauses, n_vars)
    target = max(1, int(structural_frac * n_vars))

    stats = {
        'decisions': 0, 'conflicts': 0, 'propagations': 0,
        'polarity_attempts': 0, 'variable_resets': 0,
        'mab_time': 0.0, 'solve_time': 0.0,
        'mab_decisions': 0, 'determined_after_mab': 0,
    }

    # Allow 3 different MAB variable sets
    for var_round in range(3):
        t_mab = time.time()
        seeds, n_det = select_seeds(
            clauses, n_vars, target, mode='min_amp',
            polarity_cache=polarity, rng=rng, pool_size=pool_size,
        )
        stats['mab_time'] += time.time() - t_mab
        stats['mab_decisions'] = len(seeds)
        stats['determined_after_mab'] = n_det

        current = list(seeds)  # mutable polarity state
        tried = set()
        budget_exhausted = False

        for flip in range(max_polarity_flips):
            combo = tuple(current)
            if combo in tried:
                # Already tried — flip a random seed
                idx = rng.randint(0, len(current) - 1)
                current[idx] = -current[idx]
                continue
            tried.add(combo)
            stats['polarity_attempts'] += 1

            t_s = time.time()
            status, model, ss = solve_with_seeds(
                clauses, n_vars, current, budget_per_attempt)
            stats['solve_time'] += time.time() - t_s
            stats['decisions'] += ss['decisions']
            stats['conflicts'] += ss['conflicts']
            stats['propagations'] += ss['propagations']

            if status == 'SAT':
                stats['time'] = time.time() - t_start
                return 'SAT', model, stats

            if status == 'UNSAT':
                stats['time'] = time.time() - t_start
                return 'UNSAT', None, stats

            if status == 'UNSAT-ASSUMPTIONS':
                core = ss.get('core', [])
                if core:
                    # Directed flip: choose one core literal to flip
                    # Find which seed indices are in the core
                    core_set = set(core)
                    core_indices = [i for i, s in enumerate(current)
                                    if s in core_set]
                    if core_indices:
                        idx = rng.choice(core_indices)
                        current[idx] = -current[idx]
                    else:
                        idx = rng.randint(0, len(current) - 1)
                        current[idx] = -current[idx]
                else:
                    idx = rng.randint(0, len(current) - 1)
                    current[idx] = -current[idx]

            else:  # UNKNOWN — budget exhausted with these seeds
                budget_exhausted = True
                break

            # Safety: if we've tried all 2^k combos, give up on this var set
            if len(tried) >= 2 ** len(seeds):
                break

        if budget_exhausted:
            # These seeds are compatible but solver couldn't solve —
            # this is actually interesting, means the MAB assumptions
            # didn't help enough. Try different variables.
            stats['variable_resets'] += 1
            rng = random.Random(rng.randint(0, 2**32 - 1))
            continue

        # Exhausted polarity space for this variable set
        stats['variable_resets'] += 1
        rng = random.Random(rng.randint(0, 2**32 - 1))

    stats['time'] = time.time() - t_start
    return 'UNKNOWN', None, stats


# =============================================================================
# Self-test
# =============================================================================

if __name__ == '__main__':
    print("=" * 60)
    print("K-CDCL Self-Test")
    print("=" * 60)

    # Find a SAT instance
    for trial_seed in range(100):
        rng = random.Random(trial_seed)
        n = 100
        clauses = generate_random_3sat(n, alpha=4.267, rng=rng)
        s = Cadical153()
        for c in clauses:
            s.add_clause(c)
        s.conf_budget(500000)
        res = s.solve_limited()
        if res is True:
            oracle_model = s.get_model()
            s.delete()
            print(f"\nSAT instance found (seed={trial_seed}): n={n}, m={len(clauses)}")
            break
        s.delete()
    else:
        print("No SAT instance in 100 trials")
        exit(1)

    # Seed selection comparison
    polarity = compute_polarity_cache(clauses, n)
    degree = compute_degree(clauses, n)
    print(f"\nDegree: min={min(degree[1:])}, max={max(degree[1:])}, "
          f"mean={sum(degree[1:])/n:.1f}")

    print("\n--- Seed selection (target=12) ---")
    for mode in ['min_amp', 'max_amp', 'random']:
        t0 = time.time()
        seeds, n_det = select_seeds(
            clauses, n, target=12, mode=mode,
            polarity_cache=polarity, rng=random.Random(42),
        )
        elapsed = time.time() - t0
        seed_degs = [degree[abs(s)] for s in seeds]
        print(f"  {mode:8s}: {len(seeds)} seeds -> {n_det}/{n} determined ({n_det/n:.0%}), "
              f"mean_seed_degree={sum(seed_degs)/max(len(seed_degs),1):.1f}, "
              f"time={elapsed:.3f}s")

    # Solver comparison
    print("\n--- Solve comparison ---")
    status, model, stats = solve_standard(clauses, n, 50000)
    print(f"Standard (50K):  {status}, decisions={stats['decisions']}, "
          f"time={stats['time']:.4f}s")
    if model:
        fd = measure_fixpoint_depth(clauses, model, n)
        print(f"  fixpoint depth: {fd:.3f}")

    # Test K-CDCL v1 (original VTR)
    status2, model2, stats2 = solve_kcdcl(clauses, n, structural_frac=0.05,
                                          max_restarts=20)
    print(f"K-CDCL v1 (f=0.05, 20r): {status2}, decisions={stats2['decisions']}, "
          f"mab={stats2['mab_time']:.3f}s, solve={stats2['solve_time']:.3f}s, "
          f"restarts={stats2['vortex_restarts']}")
    if model2:
        assert verify_solution(clauses, model2), "K-CDCL v1 VERIFICATION FAILED"
        fd2 = measure_fixpoint_depth(clauses, model2, n)
        print(f"  fixpoint depth: {fd2:.3f}")

    # Test K-CDCL v2 (directed polarity search)
    for frac in [0.03, 0.05, 0.08, 0.12]:
        st2, m2, ss2 = solve_kcdcl_v2(clauses, n, structural_frac=frac)
        line = (f"K-CDCL v2 (f={frac:.2f}): {st2}, dec={ss2['decisions']}, "
                f"pol_attempts={ss2['polarity_attempts']}, "
                f"var_resets={ss2['variable_resets']}, time={ss2['time']:.3f}s")
        if m2:
            assert verify_solution(clauses, m2), f"K-CDCL v2 f={frac} FAILED"
            fd2 = measure_fixpoint_depth(clauses, m2, n)
            line += f", fixpoint={fd2:.3f}"
        print(line)

    # Seed mode comparison (one-shot)
    print("\n--- One-shot seed modes (target=5) ---")
    for mode, label in [('min_amp', 'MAB'), ('max_amp', 'MaxAmp'), ('random', 'Random')]:
        seeds, n_det = select_seeds(clauses, n, 5, mode=mode,
                                    polarity_cache=polarity, rng=random.Random(42))
        st, m, ss = solve_with_seeds(clauses, n, seeds, 50000)
        line = f"{label:8s} seeds:  {st}, dec={ss['decisions']}, det={n_det}"
        if m:
            fd3 = measure_fixpoint_depth(clauses, m, n)
            line += f", fixpoint={fd3:.3f}"
        print(line)

    print("\n✓ Self-test passed!")
