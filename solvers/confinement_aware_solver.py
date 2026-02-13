#!/usr/bin/env python3
"""
Confinement-Aware CDCL Solver

An adaptive solver that monitors three online telemetry signals derived
from the kinetic confinement theory (fixpoint depth, propagation peak,
decision explosion) and dynamically switches from VSIDS to core-first
branching when it detects the solver is trapped in the shallow-repetitive
vortex.

The three sonar channels:
  1. Dynamic Conflict Depth (DCD): moving avg/var of backtrack level
  2. Live Amplification Factor (LAF): BCP propagations per decision
  3. Trail Churn Rate (TCR): fraction of recent trail that overlaps

Detection rule:
  IF  var(conflict_depth) < threshold   [stagnant shallow conflicts]
  AND amplification_factor > threshold  [deceptive gradient active]
  THEN trigger kinetic escape:
    - Purge activity of high-churn variables
    - Force restart to level 0
    - Override next K decisions with InverseMAB (core-first)
    - Hand back to VSIDS

This tests whether adaptive structure-aware search eliminates the
catastrophic outliers of pure InverseMAB while preserving the median
decision reduction.
"""

import random
import time
import math
from collections import defaultdict, deque

from kcdcl_native import (
    Clause, Assignment, Propagator, CDCLSolver,
    VSIDSHeuristic, InverseMABHeuristic,
    analyze_conflict, compute_lbd,
    SAT, UNSAT, UNKNOWN,
    generate_random_3sat, verify_solution,
)


class ConfinementSonar:
    """
    Online telemetry for detecting kinetic confinement.

    Maintains rolling windows of:
      - conflict_depths: decision levels at which conflicts occur
      - amplification:   BCP propagations per decision
      - trail_snapshots: recent trail variable sets for churn detection
    """

    def __init__(self, n_vars, window=50,
                 depth_var_threshold=None,
                 amp_threshold=None,
                 min_conflicts_before_trigger=30):
        self.n_vars = n_vars
        self.window = window

        # Adaptive thresholds (will be set after first window fills)
        # depth_var_threshold: if var(conflict_depth) < this, we're stagnant
        # We default to (0.05 * n)^2 — very tight oscillation around d/n~0.26
        self.depth_var_threshold = depth_var_threshold or (0.04 * n_vars) ** 2
        # amp_threshold: if mean amplification > this, deceptive gradient active
        # At α=4.267 3-SAT, BCP yields ~12-40 propagations/decision near peak
        self.amp_threshold = amp_threshold or 5.0
        self.min_conflicts = min_conflicts_before_trigger

        # Rolling windows
        self.conflict_depths = deque(maxlen=window)
        self.amplifications = deque(maxlen=window)
        self.trail_snapshots = deque(maxlen=5)  # last 5 restart trails
        self.churn_rate = 0.0

        # Counters
        self.total_conflicts = 0
        self.total_escapes = 0
        self.cooldown = 0  # conflicts to wait before next trigger

    def record_conflict(self, decision_level):
        """Called at each conflict with the decision level."""
        self.conflict_depths.append(decision_level)
        self.total_conflicts += 1
        if self.cooldown > 0:
            self.cooldown -= 1

    def record_propagation(self, n_propagated):
        """Called after each decision+BCP with count of propagated literals."""
        self.amplifications.append(n_propagated)

    def record_trail_at_restart(self, trail_vars):
        """Called at each restart with the set of variables on trail."""
        if self.trail_snapshots:
            prev = self.trail_snapshots[-1]
            if prev and trail_vars:
                overlap = len(prev & trail_vars) / max(len(prev | trail_vars), 1)
                self.churn_rate = 0.7 * self.churn_rate + 0.3 * overlap
        self.trail_snapshots.append(set(trail_vars))

    def is_confined(self):
        """
        The sonar trigger: are we in the kinetic trap?

        Returns True if:
          1. We have enough data (>= min_conflicts in window)
          2. Conflict depth variance is low (stagnant shallow conflicts)
          3. Amplification factor is high (deceptive gradient)
          4. Not in cooldown from recent escape
        """
        if self.cooldown > 0:
            return False
        if len(self.conflict_depths) < self.min_conflicts:
            return False
        if len(self.amplifications) < 10:
            return False

        # Compute statistics
        depths = list(self.conflict_depths)
        mean_depth = sum(depths) / len(depths)
        var_depth = sum((d - mean_depth) ** 2 for d in depths) / len(depths)

        mean_amp = sum(self.amplifications) / len(self.amplifications)

        # Shallow-repetitive detector:
        # Low variance in conflict depth + high amplification = trapped
        confined = (var_depth < self.depth_var_threshold and
                    mean_amp > self.amp_threshold)

        return confined

    def get_stats(self):
        """Return current telemetry readings."""
        depths = list(self.conflict_depths)
        amps = list(self.amplifications)
        stats = {}
        if depths:
            mean_d = sum(depths) / len(depths)
            var_d = sum((d - mean_d) ** 2 for d in depths) / len(depths)
            stats['mean_conflict_depth'] = mean_d
            stats['var_conflict_depth'] = var_d
            stats['depth_fraction'] = mean_d / self.n_vars if self.n_vars else 0
        if amps:
            stats['mean_amplification'] = sum(amps) / len(amps)
        stats['churn_rate'] = self.churn_rate
        stats['total_escapes'] = self.total_escapes
        return stats

    def set_cooldown(self, n_conflicts):
        """Prevent re-triggering for n conflicts after escape."""
        self.cooldown = n_conflicts
        self.total_escapes += 1


class ConfinementAwareSolver:
    """
    CDCL solver with kinetic confinement detection and escape.

    Normal operation: VSIDS (fast, agile, reactive).
    When sonar detects confinement: force InverseMAB for K decisions,
    then return to VSIDS.
    """

    def __init__(self, n_vars, clauses_raw, conflict_limit=50000,
                 escape_depth=None, sonar_window=50,
                 depth_var_threshold=None, amp_threshold=None,
                 cooldown_conflicts=None,
                 restart_base=100, restart_mult=1.5,
                 lbd_limit=6, activity_purge_factor=0.1):
        self.n_vars = n_vars
        self.conflict_limit = conflict_limit
        self.restart_base = restart_base
        self.restart_mult = restart_mult
        self.lbd_limit = lbd_limit
        self.activity_purge_factor = activity_purge_factor

        # Escape depth: how many core-first decisions during escape
        # Default: ~10% of variables
        self.escape_depth = escape_depth or max(3, int(0.10 * n_vars))
        # Cooldown: how many conflicts to wait before next escape attempt
        self.cooldown_conflicts = cooldown_conflicts or sonar_window * 2

        # Stats
        self.decisions = 0
        self.conflicts = 0
        self.propagations = 0
        self.restarts = 0
        self.learned_count = 0

        # Build clause objects
        self.clauses = []
        self.assign = Assignment(n_vars)
        self.prop = Propagator(n_vars)
        self._unsat = False

        self.unit_queue = []
        for raw in clauses_raw:
            clause = Clause(raw, is_learned=False)
            if len(raw) == 0:
                self._unsat = True
                return
            if len(raw) == 1:
                lit = raw[0]
                v = abs(lit)
                if not self.assign.is_assigned(v):
                    self.assign.assign(lit, 0, clause)
                    self.unit_queue.append(lit)
            self.clauses.append(clause)
            self.prop.watch_clause(clause)

        # VSIDS heuristic (primary)
        self.vsids = VSIDSHeuristic(n_vars)
        self.vsids.init_from_clauses(self.clauses)

        # Precompute degree ranking for core-first escape
        self.degree = [0] * (n_vars + 1)
        self.pos_count = [0] * (n_vars + 1)
        self.neg_count = [0] * (n_vars + 1)
        for clause in self.clauses:
            for lit in clause.lits:
                v = abs(lit)
                self.degree[v] += 1
                if lit > 0:
                    self.pos_count[v] += 1
                else:
                    self.neg_count[v] += 1

        # Core-first ordering: sorted by degree descending
        self.core_order = sorted(range(1, n_vars + 1),
                                  key=lambda v: self.degree[v],
                                  reverse=True)

        # Sonar
        self.sonar = ConfinementSonar(
            n_vars, window=sonar_window,
            depth_var_threshold=depth_var_threshold,
            amp_threshold=amp_threshold)

        # Escape state
        self.in_escape = False
        self.escape_decisions_remaining = 0
        self.escape_core_idx = 0  # index into core_order during escape

    def _pick_decision(self):
        """Pick next decision literal: core-first during escape, VSIDS otherwise."""
        if self.in_escape and self.escape_decisions_remaining > 0:
            # Core-first: pick highest-degree unassigned variable
            while self.escape_core_idx < len(self.core_order):
                v = self.core_order[self.escape_core_idx]
                self.escape_core_idx += 1
                if not self.assign.is_assigned(v):
                    self.escape_decisions_remaining -= 1
                    if self.escape_decisions_remaining <= 0:
                        self.in_escape = False
                    # Polarity: majority polarity
                    return v if self.pos_count[v] >= self.neg_count[v] else -v
            # Exhausted core order, fall back to VSIDS
            self.in_escape = False

        return self.vsids.pick_decision(self.assign)

    def _trigger_escape(self):
        """
        Kinetic escape protocol:
        1. Purge activity of high-churn trail variables
        2. Force restart to level 0
        3. Set escape mode for next K decisions
        """
        # 1. Purge: decay activities of variables currently on trail
        #    These are the "firefighting" variables VSIDS is chasing
        trail_vars = {abs(lit) for lit in self.assign.trail}
        for v in trail_vars:
            self.vsids.activity[v] *= self.activity_purge_factor

        # 2. Force restart
        self.assign.backtrack_to(0)
        self.restarts += 1

        # 3. Activate escape mode
        self.in_escape = True
        self.escape_decisions_remaining = self.escape_depth
        self.escape_core_idx = 0

        # 4. Cooldown
        self.sonar.set_cooldown(self.cooldown_conflicts)

    def solve(self):
        """Main CDCL loop with confinement detection."""
        t0 = time.time()

        if self._unsat:
            return UNSAT, None, self._stats(t0)

        # Initial BCP
        conflict = self.prop.propagate(self.assign, self.unit_queue)
        if conflict is not None:
            return UNSAT, None, self._stats(t0)

        restart_limit = self.restart_base
        conflicts_since_restart = 0

        while self.conflicts < self.conflict_limit:
            if self.assign.all_assigned():
                model = list(self.assign.trail)
                return SAT, model, self._stats(t0)

            # ---- Sonar check (before decision) ----
            if self.sonar.is_confined() and not self.in_escape:
                self._trigger_escape()
                # After escape trigger, we're at level 0
                conflict = None
                continue

            # ---- Decision ----
            trail_before = len(self.assign.trail)
            lit = self._pick_decision()
            if lit == 0:
                model = list(self.assign.trail)
                return SAT, model, self._stats(t0)

            self.decisions += 1
            self.assign.new_decision_level()
            self.assign.assign(lit, self.assign.current_level(), None)
            self.vsids.save_phase(lit)

            # ---- BCP ----
            conflict = self.prop.propagate(self.assign, [lit])
            trail_after = len(self.assign.trail)
            n_propagated = trail_after - trail_before  # includes decision itself
            self.propagations += n_propagated

            # Telemetry: record amplification
            self.sonar.record_propagation(n_propagated)

            # ---- Conflict resolution loop ----
            while conflict is not None:
                self.conflicts += 1
                conflicts_since_restart += 1

                # Telemetry: record conflict depth
                self.sonar.record_conflict(self.assign.current_level())

                if self.assign.current_level() == 0:
                    return UNSAT, None, self._stats(t0)

                learnt_lits, bt_level = analyze_conflict(
                    self.assign, conflict)
                if learnt_lits is None:
                    return UNSAT, None, self._stats(t0)

                self.assign.backtrack_to(bt_level)

                learnt_clause = Clause(learnt_lits, is_learned=True)
                learnt_clause.lbd = compute_lbd(self.assign, learnt_lits)
                self.clauses.append(learnt_clause)
                self.prop.watch_clause(learnt_clause)
                self.learned_count += 1

                for lit_c in learnt_lits:
                    self.vsids.bump(abs(lit_c))
                self.vsids.decay_all()

                if len(learnt_lits) == 1:
                    self.assign.assign(learnt_lits[0], 0, learnt_clause)
                else:
                    self.assign.assign(learnt_lits[0],
                                       self.assign.current_level(),
                                       learnt_clause)

                conflict = self.prop.propagate(
                    self.assign, [learnt_lits[0]])

            # ---- Restart check ----
            if conflicts_since_restart >= restart_limit:
                self.restarts += 1
                conflicts_since_restart = 0
                restart_limit = int(restart_limit * self.restart_mult)

                # Telemetry: trail churn
                trail_vars = {abs(l) for l in self.assign.trail}
                self.sonar.record_trail_at_restart(trail_vars)

                self.assign.backtrack_to(0)

        return UNKNOWN, None, self._stats(t0)

    def _stats(self, t0):
        sonar_stats = self.sonar.get_stats()
        return {
            'decisions': self.decisions,
            'conflicts': self.conflicts,
            'restarts': self.restarts,
            'learned': self.learned_count,
            'time': time.time() - t0,
            'escapes': self.sonar.total_escapes,
            **sonar_stats,
        }


# ============================================================================
# Self-test
# ============================================================================

def self_test():
    from pysat.solvers import Cadical153 as Oracle

    print("=" * 60)
    print("Confinement-Aware Solver Self-Test")
    print("=" * 60)

    for n in [50, 100]:
        print(f"\n--- n={n} ---")
        # Find a SAT instance
        for seed in range(100):
            rng = random.Random(seed)
            clauses = generate_random_3sat(n, alpha=4.267, rng=rng)
            s = Oracle()
            for c in clauses:
                s.add_clause(c)
            if s.solve():
                oracle_model = s.get_model()
                s.delete()
                break
            s.delete()
        else:
            print(f"  No SAT instance found for n={n}")
            continue

        print(f"  Instance: seed={seed}, {len(clauses)} clauses")

        # Standard VSIDS (from kcdcl_native)
        from kcdcl_native import solve_with_heuristic
        status_v, model_v, stats_v = solve_with_heuristic(
            clauses, n, 'vsids', conflict_limit=100000)
        print(f"  VSIDS:       {stats_v['decisions']:>6d} dec, "
              f"{stats_v['conflicts']:>5d} conf")

        # Pure InverseMAB
        status_i, model_i, stats_i = solve_with_heuristic(
            clauses, n, 'inverse_mab', conflict_limit=100000)
        print(f"  InverseMAB:  {stats_i['decisions']:>6d} dec, "
              f"{stats_i['conflicts']:>5d} conf")

        # Confinement-Aware
        solver = ConfinementAwareSolver(n, clauses, conflict_limit=100000)
        status_c, model_c, stats_c = solver.solve()
        status_str = {SAT: 'SAT', UNSAT: 'UNSAT', UNKNOWN: 'UNKNOWN'}[status_c]
        print(f"  Conf-Aware:  {stats_c['decisions']:>6d} dec, "
              f"{stats_c['conflicts']:>5d} conf, "
              f"{stats_c['escapes']} escapes")

        if model_c:
            assert verify_solution(clauses, model_c), "WRONG ANSWER!"
            print(f"    ✓ Solution verified correct")
        else:
            print(f"    Status: {status_str}")

        # Show sonar readings
        if 'mean_conflict_depth' in stats_c:
            print(f"    Sonar: avg_cdepth={stats_c['mean_conflict_depth']:.1f} "
                  f"var={stats_c['var_conflict_depth']:.1f} "
                  f"amp={stats_c.get('mean_amplification', 0):.1f} "
                  f"churn={stats_c.get('churn_rate', 0):.2f}")

    print("\n✓ Self-test passed!")


if __name__ == '__main__':
    self_test()
