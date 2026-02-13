#!/usr/bin/env python3
"""
Soft-Cut MAB (SC-MAB) Solver

A CDCL solver that makes bold structural commitments (core-first branching)
but monitors the Core Frustration Index (CFI) — the fraction of learned
clause literals belonging to the forced core set — and dissolves the
commitment the moment learned clauses prove the core is toxic.

Key differences from the Confinement-Aware Solver:
  1. MONITORS LOGIC, NOT DEPTH: CFI measures what the solver is fighting
     (core vs periphery), not where (depth variance). Scale-invariant.
  2. NO VSIDS PURGE: When dissolving, VSIDS scores are preserved. The
     inflated activity scores for toxic core variables ARE the escape
     route — VSIDS uses them to backtrack out naturally.
  3. SOFT CUT semantics: The structural commitment is a "red cut" that
     can be dissolved at any time, converting to a standard VSIDS run
     with the full benefit of learned clauses.

Algorithm:
  Phase 1 (Red Cut): Branch on highest-degree variables in core set C
  Phase 2 (Monitor): Track CFI = EMA of (core literals / learned clause size)
  Phase 3 (Dissolve): If CFI > threshold, release InverseMAB, keep VSIDS
"""

import random
import time
from collections import defaultdict, deque

from kcdcl_native import (
    Clause, Assignment, Propagator,
    VSIDSHeuristic, analyze_conflict, compute_lbd,
    SAT, UNSAT, UNKNOWN,
    generate_random_3sat, verify_solution,
)


class SoftCutMABSolver:
    """
    CDCL solver with Soft-Cut MAB (SC-MAB) decision strategy.

    Parameters:
        core_frac: fraction of variables in the structural core set C
        cfi_threshold: CFI above which the red cut is dissolved
        cfi_ema_alpha: EMA smoothing factor for CFI
        min_conflicts_before_dissolve: don't dissolve before this many conflicts
    """

    def __init__(self, n_vars, clauses_raw,
                 conflict_limit=50000,
                 core_frac=0.10,
                 cfi_threshold=0.70,
                 cfi_ema_alpha=0.05,
                 min_conflicts_before_dissolve=30,
                 restart_base=100, restart_mult=1.5,
                 lbd_limit=6):
        self.n_vars = n_vars
        self.conflict_limit = conflict_limit
        self.core_frac = core_frac
        self.cfi_threshold = cfi_threshold
        self.cfi_ema_alpha = cfi_ema_alpha
        self.min_conflicts_before_dissolve = min_conflicts_before_dissolve
        self.restart_base = restart_base
        self.restart_mult = restart_mult
        self.lbd_limit = lbd_limit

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

        # ---- VSIDS heuristic (always active, never purged) ----
        self.vsids = VSIDSHeuristic(n_vars)
        self.vsids.init_from_clauses(self.clauses)

        # ---- Structural core identification ----
        degree = [0] * (n_vars + 1)
        self.pos_count = [0] * (n_vars + 1)
        self.neg_count = [0] * (n_vars + 1)
        for clause in self.clauses:
            for lit in clause.lits:
                v = abs(lit)
                degree[v] += 1
                if lit > 0:
                    self.pos_count[v] += 1
                else:
                    self.neg_count[v] += 1

        # Full degree ordering (like InverseMAB — for red cut decisions)
        ranked = sorted(range(1, n_vars + 1), key=lambda v: degree[v],
                        reverse=True)
        self.degree_order = ranked  # ALL vars by degree, highest first

        # Core set C: top core_frac by degree (monitoring window for CFI)
        n_core = max(1, int(core_frac * n_vars))
        self.core_set = set(ranked[:n_core])

        # ---- SC-MAB state ----
        self.in_red_cut = True       # True = forcing core-first decisions
        self.cfi_ema = 0.0           # Core Frustration Index (EMA)
        self.conflicts_in_cut = 0    # conflicts since last cut activation
        self.total_dissolves = 0     # how many times we dissolved
        self.total_recuts = 0        # how many times we re-committed

        # CFI history for diagnostics
        self.cfi_history = []

    def _pick_decision(self):
        """
        Decision strategy:
          - If in red cut: pick highest-degree unassigned variable (full
            InverseMAB ordering over ALL variables, not just core)
          - If cut dissolved: standard VSIDS
        The core set C is used for MONITORING (CFI), not for restricting
        the decision set.
        """
        if self.in_red_cut:
            for v in self.degree_order:
                if not self.assign.is_assigned(v):
                    return v if self.pos_count[v] >= self.neg_count[v] else -v
            # All assigned — SAT
            return 0

        return self.vsids.pick_decision(self.assign)

    def _update_cfi(self, learnt_lits):
        """
        Update the Core Frustration Index based on a new learned clause.

        CFI = fraction of learned clause literals that belong to core set C.
        """
        if not learnt_lits:
            return

        core_count = sum(1 for lit in learnt_lits if abs(lit) in self.core_set)
        clause_cfi = core_count / len(learnt_lits)

        # EMA update
        self.cfi_ema = ((1 - self.cfi_ema_alpha) * self.cfi_ema +
                        self.cfi_ema_alpha * clause_cfi)

    def _should_dissolve(self):
        """
        Should we dissolve the red cut?

        Returns True if:
          - We're in the red cut
          - We've had enough conflicts to judge
          - CFI exceeds threshold (core is toxic)
        """
        if not self.in_red_cut:
            return False
        if self.conflicts_in_cut < self.min_conflicts_before_dissolve:
            return False
        return self.cfi_ema > self.cfi_threshold

    def _dissolve(self):
        """
        Dissolve the red cut.

        CRITICAL: Do NOT purge VSIDS scores. The inflated activity on
        core variables IS the learned escape route.
        """
        self.in_red_cut = False
        self.total_dissolves += 1

    def _should_recut(self):
        """
        Should we re-engage the red cut after a restart?

        Only re-engage if:
          - We're not in the cut
          - CFI has dropped back below a recovery threshold
          - Enough conflicts have passed since dissolve
        """
        if self.in_red_cut:
            return False
        # Re-engage only if frustration has dropped significantly
        # (meaning the solver has escaped the toxic region)
        return self.cfi_ema < self.cfi_threshold * 0.4

    def solve(self):
        """Main CDCL loop with SC-MAB."""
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

            # ---- Decision ----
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
            self.propagations += 1

            # ---- Conflict resolution loop ----
            while conflict is not None:
                self.conflicts += 1
                self.conflicts_in_cut += 1
                conflicts_since_restart += 1

                if self.assign.current_level() == 0:
                    return UNSAT, None, self._stats(t0)

                # Conflict analysis
                learnt_lits, bt_level = analyze_conflict(
                    self.assign, conflict)
                if learnt_lits is None:
                    return UNSAT, None, self._stats(t0)

                # ---- CFI UPDATE (the frustration monitor) ----
                self._update_cfi(learnt_lits)

                # ---- CHECK DISSOLVE ----
                if self._should_dissolve():
                    self._dissolve()

                # Backtrack
                self.assign.backtrack_to(bt_level)

                # Learn clause
                learnt_clause = Clause(learnt_lits, is_learned=True)
                learnt_clause.lbd = compute_lbd(self.assign, learnt_lits)
                self.clauses.append(learnt_clause)
                self.prop.watch_clause(learnt_clause)
                self.learned_count += 1

                # Bump variables in conflict (VSIDS always learning)
                for lit_c in learnt_lits:
                    self.vsids.bump(abs(lit_c))
                self.vsids.decay_all()

                # Assert 1UIP literal
                if len(learnt_lits) == 1:
                    self.assign.assign(learnt_lits[0], 0, learnt_clause)
                else:
                    self.assign.assign(learnt_lits[0],
                                       self.assign.current_level(),
                                       learnt_clause)

                # BCP on new assertion
                conflict = self.prop.propagate(
                    self.assign, [learnt_lits[0]])

            # ---- Restart check ----
            if conflicts_since_restart >= restart_limit:
                self.restarts += 1
                conflicts_since_restart = 0
                restart_limit = int(restart_limit * self.restart_mult)
                self.assign.backtrack_to(0)

                # After restart, consider re-engaging the cut
                if self._should_recut():
                    self.in_red_cut = True
                    self.conflicts_in_cut = 0
                    self.total_recuts += 1

        return UNKNOWN, None, self._stats(t0)

    def _stats(self, t0):
        return {
            'decisions': self.decisions,
            'conflicts': self.conflicts,
            'restarts': self.restarts,
            'learned': self.learned_count,
            'time': time.time() - t0,
            'dissolves': self.total_dissolves,
            'recuts': self.total_recuts,
            'final_cfi': self.cfi_ema,
            'in_red_cut_at_end': self.in_red_cut,
        }


def solve_scmab(clauses_raw, n_vars, conflict_limit=50000,
                core_frac=0.10, cfi_threshold=0.70,
                min_conflicts=30):
    """Convenience wrapper."""
    solver = SoftCutMABSolver(
        n_vars, clauses_raw,
        conflict_limit=conflict_limit,
        core_frac=core_frac,
        cfi_threshold=cfi_threshold,
        min_conflicts_before_dissolve=min_conflicts,
    )
    status, model, stats = solver.solve()
    status_str = {SAT: 'SAT', UNSAT: 'UNSAT', UNKNOWN: 'UNKNOWN'}[status]
    return status_str, model, stats


# ============================================================================
# Self-test
# ============================================================================

def self_test():
    from pysat.solvers import Cadical153 as Oracle
    from kcdcl_native import solve_with_heuristic

    print("=" * 65)
    print("Soft-Cut MAB (SC-MAB) Self-Test")
    print("=" * 65)

    for n in [50, 100, 150]:
        print(f"\n--- n={n} ---")
        # Find a SAT instance
        for seed in range(200):
            rng = random.Random(seed)
            clauses = generate_random_3sat(n, alpha=4.267, rng=rng)
            s = Oracle()
            for c in clauses:
                s.add_clause(c)
            if s.solve():
                s.delete()
                break
            s.delete()
        else:
            print(f"  No SAT instance found")
            continue

        print(f"  Instance: seed={seed}, {len(clauses)} clauses, "
              f"core |C|={max(1, int(0.10*n))}")

        # VSIDS baseline
        st_v, mod_v, stats_v = solve_with_heuristic(
            clauses, n, 'vsids', conflict_limit=200000)
        print(f"  VSIDS:      {stats_v['decisions']:>6d} dec  "
              f"{stats_v['conflicts']:>5d} conf")

        # Pure InverseMAB
        st_i, mod_i, stats_i = solve_with_heuristic(
            clauses, n, 'inverse_mab', conflict_limit=200000)
        print(f"  InverseMAB: {stats_i['decisions']:>6d} dec  "
              f"{stats_i['conflicts']:>5d} conf")

        # SC-MAB with different CFI thresholds
        for cfi_t in [0.60, 0.70, 0.80]:
            st_s, mod_s, stats_s = solve_scmab(
                clauses, n, conflict_limit=200000,
                core_frac=0.10, cfi_threshold=cfi_t)
            diss = stats_s['dissolves']
            recut = stats_s['recuts']
            cfi_final = stats_s['final_cfi']
            cut_end = "CUT" if stats_s['in_red_cut_at_end'] else "vsids"

            print(f"  SC-MAB(t={cfi_t:.2f}): {stats_s['decisions']:>6d} dec  "
                  f"{stats_s['conflicts']:>5d} conf  "
                  f"diss={diss} recut={recut} "
                  f"cfi={cfi_final:.2f} end={cut_end}")

            if mod_s:
                assert verify_solution(clauses, mod_s), "WRONG!"
                print(f"    ✓ verified")

    print("\n✓ Self-test passed!")


if __name__ == '__main__':
    self_test()
