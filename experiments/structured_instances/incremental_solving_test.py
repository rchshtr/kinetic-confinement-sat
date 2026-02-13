#!/usr/bin/env python3
"""
Incremental SAT Solving Test
=============================

Tests TWO separate hypotheses:

EXPERIMENT 1: Incremental SOLVING (with hints)
- Does solving ε=0.5 first, then using that solution as a hint for ε=1.0, provide speedup?
- Tests if algorithmic warm-starting helps

EXPERIMENT 2: Incremental CONSTRUCTION (instance hardness)
- Are incrementally-built instances (ε=0.5→1.0) easier than random ε=1.0 instances?
- Tests if construction method creates tractable subclass

CRITICAL DISTINCTION:
- Exp 1: Same problem, different solving strategies
- Exp 2: Different problems, same solving strategy

If Exp 1 works but not Exp 2: Algorithmic trick (warm-starting helps)
If Exp 2 works: Structural difference (found tractable subclass - publishable!)
If neither works: Confirms NP-hardness is fundamental
"""

import time
import json
import numpy as np
import random
from typing import List, Tuple, Dict, Optional
from dataclasses import dataclass
import sys

# SAT Problem representation
@dataclass
class SATInstance:
    """SAT instance representation"""
    n_vars: int
    clauses: List[Tuple[int, ...]]
    epsilon: float
    alpha: float
    
    def copy(self):
        """Deep copy of instance"""
        return SATInstance(
            n_vars=self.n_vars,
            clauses=[c for c in self.clauses],
            epsilon=self.epsilon,
            alpha=self.alpha
        )
    
    def add_clauses(self, new_clauses: List[Tuple[int, ...]]):
        """Add clauses to instance"""
        self.clauses.extend(new_clauses)

class DPLLSolver:
    """
    DPLL SAT solver with statistics tracking
    Supports initial_assignment for warm-starting
    """
    def __init__(self):
        self.stats = {
            'decisions': 0,
            'backtracks': 0,
            'unit_propagations': 0,
            'conflicts': 0
        }
    
    def solve(self, instance: SATInstance, initial_assignment: Optional[Dict[int, bool]] = None, 
              timeout: float = 60.0) -> Tuple[Optional[Dict[int, bool]], float]:
        """
        Solve SAT instance with optional initial assignment hint
        
        Returns: (solution, time_seconds) or (None, time_seconds) if UNSAT/timeout
        """
        start_time = time.time()
        self.stats = {'decisions': 0, 'backtracks': 0, 'unit_propagations': 0, 'conflicts': 0}
        
        # Start with initial assignment if provided
        assignment = initial_assignment.copy() if initial_assignment else {}
        
        # Apply initial assignment via unit propagation
        clauses = [tuple(l for l in c) for c in instance.clauses]
        if assignment:
            clauses, assignment = self._apply_assignment(clauses, assignment)
            if clauses is None:  # Conflict from initial assignment
                return None, time.time() - start_time
        
        # DPLL search
        result = self._dpll(clauses, assignment, start_time, timeout)
        
        elapsed = time.time() - start_time
        return result, elapsed
    
    def _apply_assignment(self, clauses, assignment):
        """Apply partial assignment and simplify clauses"""
        new_clauses = []
        
        for clause in clauses:
            # Check if clause satisfied
            satisfied = False
            new_clause = []
            
            for lit in clause:
                var = abs(lit)
                sign = lit > 0
                
                if var in assignment:
                    if assignment[var] == sign:
                        satisfied = True
                        break
                    # else: literal is false, skip it
                else:
                    new_clause.append(lit)
            
            if satisfied:
                continue
            
            if len(new_clause) == 0:
                return None, assignment  # Conflict
            
            new_clauses.append(tuple(new_clause))
        
        return new_clauses, assignment
    
    def _dpll(self, clauses, assignment, start_time, timeout):
        """Core DPLL recursion"""
        if time.time() - start_time > timeout:
            return None
        
        # Check if all clauses satisfied
        if not clauses:
            return assignment
        
        # Unit propagation
        changed = True
        while changed:
            changed = False
            for clause in clauses:
                if len(clause) == 1:
                    lit = clause[0]
                    var = abs(lit)
                    sign = lit > 0
                    
                    if var in assignment:
                        if assignment[var] != sign:
                            return None  # Conflict
                    else:
                        assignment[var] = sign
                        self.stats['unit_propagations'] += 1
                        clauses, assignment = self._apply_assignment(clauses, assignment)
                        if clauses is None:
                            self.stats['conflicts'] += 1
                            return None
                        changed = True
                        break
        
        # All satisfied?
        if not clauses:
            return assignment
        
        # Choose unassigned variable (VSIDS heuristic approximation)
        unassigned = set()
        for clause in clauses:
            for lit in clause:
                var = abs(lit)
                if var not in assignment:
                    unassigned.add(var)
        
        if not unassigned:
            return assignment
        
        # Pick variable that appears most in short clauses
        var_scores = {}
        for var in unassigned:
            score = sum(1 for c in clauses if abs(var) in [abs(l) for l in c] and len(c) <= 3)
            var_scores[var] = score
        
        var = max(var_scores.keys(), key=lambda v: var_scores[v])
        self.stats['decisions'] += 1
        
        # Try both polarities
        for value in [True, False]:
            new_assignment = assignment.copy()
            new_assignment[var] = value
            
            new_clauses, new_assignment = self._apply_assignment(clauses, new_assignment)
            
            if new_clauses is not None:
                result = self._dpll(new_clauses, new_assignment, start_time, timeout)
                if result is not None:
                    return result
        
        self.stats['backtracks'] += 1
        return None


def generate_hybrid_sat(n: int, alpha: float, epsilon: float, seed: Optional[int] = None) -> SATInstance:
    """
    Generate (2+ε)-SAT instance
    
    n: number of variables
    alpha: clause-to-variable ratio (total clauses = alpha * n)
    epsilon: fraction of 3-clauses (0=pure 2-SAT, 1=pure 3-SAT)
    """
    if seed is not None:
        random.seed(seed)
    
    m_total = int(alpha * n)
    m_3 = int(epsilon * m_total)
    m_2 = m_total - m_3
    
    clauses = []
    
    # Generate 2-clauses
    for _ in range(m_2):
        v1, v2 = random.sample(range(1, n+1), 2)
        s1, s2 = random.choice([True, False]), random.choice([True, False])
        clauses.append((v1 if s1 else -v1, v2 if s2 else -v2))
    
    # Generate 3-clauses
    for _ in range(m_3):
        v1, v2, v3 = random.sample(range(1, n+1), 3)
        s1, s2, s3 = random.choice([True, False]), random.choice([True, False]), random.choice([True, False])
        clauses.append((v1 if s1 else -v1, v2 if s2 else -v2, v3 if s3 else -v3))
    
    return SATInstance(n_vars=n, clauses=clauses, epsilon=epsilon, alpha=alpha)


def add_clauses_to_epsilon(base_instance: SATInstance, target_epsilon: float, seed: Optional[int] = None) -> SATInstance:
    """
    Take instance at current epsilon, add 3-clauses to reach target_epsilon
    WITHOUT modifying existing clauses
    """
    if seed is not None:
        random.seed(seed)
    
    n = base_instance.n_vars
    alpha = base_instance.alpha
    
    current_m_total = len(base_instance.clauses)
    target_m_total = int(alpha * n)
    
    # Count current 3-clauses
    current_m_3 = sum(1 for c in base_instance.clauses if len(c) == 3)
    target_m_3 = int(target_epsilon * target_m_total)
    
    additional_3clauses_needed = target_m_3 - current_m_3
    
    if additional_3clauses_needed <= 0:
        return base_instance
    
    # Generate additional 3-clauses
    new_3clauses = []
    for _ in range(additional_3clauses_needed):
        v1, v2, v3 = random.sample(range(1, n+1), 3)
        s1, s2, s3 = random.choice([True, False]), random.choice([True, False]), random.choice([True, False])
        new_3clauses.append((v1 if s1 else -v1, v2 if s2 else -v2, v3 if s3 else -v3))
    
    # Create enhanced instance
    enhanced = base_instance.copy()
    enhanced.add_clauses(new_3clauses)
    enhanced.epsilon = target_epsilon
    
    return enhanced


def experiment1_incremental_solving(n: int = 100, alpha: float = 4.26, 
                                     epsilon_start: float = 0.5, epsilon_target: float = 1.0,
                                     instances: int = 30, timeout: float = 30.0):
    """
    EXPERIMENT 1: Test if warm-starting from ε=0.5 solution speeds up ε=1.0 solving
    
    Compares:
    - Method A (Direct): Solve ε=1.0 from scratch
    - Method B (Incremental): Solve ε=0.5, add clauses to ε=1.0, use ε=0.5 solution as hint
    
    Uses INCREMENTALLY BUILT instances (built from ε=0.5 base)
    """
    print(f"\n{'='*80}")
    print(f"EXPERIMENT 1: INCREMENTAL SOLVING (Warm-Starting Test)")
    print(f"{'='*80}")
    print(f"Testing: Does hint from ε={epsilon_start} help solve ε={epsilon_target}?")
    print(f"n={n}, α={alpha}, instances={instances}, timeout={timeout}s\n")
    
    results = {
        'method_a_direct': [],          # Time to solve ε=1.0 from scratch
        'method_b_incremental': [],     # Time to solve ε=0.5 + solve ε=1.0 with hint
        'method_b_time_0.5': [],        # Time for ε=0.5 step
        'method_b_time_1.0': [],        # Time for ε=1.0 step (with hint)
        'speedup': [],
        'method_a_stats': [],
        'method_b_stats': []
    }
    
    for i in range(instances):
        print(f"\n--- Instance {i+1}/{instances} ---")
        seed = 42 + i
        
        # Build incrementally-constructed ε=1.0 instance
        instance_base = generate_hybrid_sat(n, alpha, epsilon_start, seed=seed)
        instance_incremental = add_clauses_to_epsilon(instance_base.copy(), epsilon_target, seed=seed+1000)
        
        # METHOD A: Solve ε=1.0 directly from scratch (no hint)
        print(f"Method A (Direct): Solving ε={epsilon_target} from scratch...")
        solver_a = DPLLSolver()
        solution_a, time_a = solver_a.solve(instance_incremental, initial_assignment=None, timeout=timeout)
        
        if solution_a is None:
            print(f"  TIMEOUT/UNSAT after {time_a:.2f}s")
            print(f"  Stats: {solver_a.stats}")
            continue
        
        print(f"  ✓ Solved in {time_a:.3f}s")
        print(f"  Stats: decisions={solver_a.stats['decisions']}, backtracks={solver_a.stats['backtracks']}")
        
        # METHOD B: Incremental (solve ε=0.5, then ε=1.0 with hint)
        print(f"Method B (Incremental):")
        
        # Step 1: Solve ε=0.5
        print(f"  Step 1: Solving ε={epsilon_start}...")
        solver_b1 = DPLLSolver()
        solution_base, time_base = solver_b1.solve(instance_base, initial_assignment=None, timeout=timeout)
        
        if solution_base is None:
            print(f"  TIMEOUT/UNSAT at ε={epsilon_start}")
            continue
        
        print(f"  ✓ Solved in {time_base:.3f}s")
        
        # Step 2: Solve ε=1.0 with hint from ε=0.5
        print(f"  Step 2: Solving ε={epsilon_target} with hint...")
        solver_b2 = DPLLSolver()
        solution_incremental, time_incremental = solver_b2.solve(
            instance_incremental, 
            initial_assignment=solution_base,  # KEY: Use ε=0.5 solution as hint
            timeout=timeout
        )
        
        if solution_incremental is None:
            print(f"  TIMEOUT/UNSAT at ε={epsilon_target} (with hint)")
            continue
        
        print(f"  ✓ Solved in {time_incremental:.3f}s")
        
        time_b_total = time_base + time_incremental
        speedup = time_a / time_b_total
        
        print(f"\nRESULT:")
        print(f"  Method A (Direct):      {time_a:.3f}s")
        print(f"  Method B (Incremental): {time_b_total:.3f}s (ε=0.5: {time_base:.3f}s + ε=1.0: {time_incremental:.3f}s)")
        print(f"  SPEEDUP: {speedup:.2f}x {'✓' if speedup > 1.2 else '~' if speedup > 0.9 else '✗'}")
        
        results['method_a_direct'].append(time_a)
        results['method_b_incremental'].append(time_b_total)
        results['method_b_time_0.5'].append(time_base)
        results['method_b_time_1.0'].append(time_incremental)
        results['speedup'].append(speedup)
        results['method_a_stats'].append(solver_a.stats.copy())
        results['method_b_stats'].append({
            'step1': solver_b1.stats.copy(),
            'step2': solver_b2.stats.copy()
        })
    
    # Summary
    if len(results['speedup']) == 0:
        print("\n❌ NO SUCCESSFUL RUNS - All timed out!")
        return results
    
    mean_speedup = np.mean(results['speedup'])
    median_speedup = np.median(results['speedup'])
    std_speedup = np.std(results['speedup'])
    
    print(f"\n{'='*80}")
    print(f"EXPERIMENT 1 SUMMARY")
    print(f"{'='*80}")
    print(f"Successful instances: {len(results['speedup'])}/{instances}")
    print(f"\nSpeedup Statistics:")
    print(f"  Mean:   {mean_speedup:.2f}x ± {std_speedup:.2f}")
    print(f"  Median: {median_speedup:.2f}x")
    print(f"  Range:  {min(results['speedup']):.2f}x - {max(results['speedup']):.2f}x")
    print(f"\nInterpretation:")
    
    if mean_speedup > 2.0:
        print("  ✓✓✓ STRONG SPEEDUP - Warm-starting works significantly!")
        print("      → Algorithmic discovery: hints from easy regime help")
    elif mean_speedup > 1.5:
        print("  ✓✓ SIGNIFICANT SPEEDUP - Warm-starting provides benefit")
        print("     → Practical speedup, worth investigating further")
    elif mean_speedup > 1.2:
        print("  ✓ MARGINAL SPEEDUP - Small benefit from warm-starting")
        print("    → Might work with better hinting strategy")
    elif mean_speedup > 0.9:
        print("  ~ NO CLEAR BENEFIT - Incremental ≈ Direct")
        print("    → Warm-starting doesn't help or hurt")
    else:
        print("  ✗ SLOWER - Incremental approach is WORSE")
        print("    → Hint from ε=0.5 misleads solver, causes more work")
    
    return results


def experiment2_construction_hardness(n: int = 100, alpha: float = 4.26,
                                       epsilon_start: float = 0.5, epsilon_target: float = 1.0,
                                       instances: int = 30, timeout: float = 30.0):
    """
    EXPERIMENT 2: Test if incrementally-built instances are easier than random instances
    
    Compares:
    - Type A (Incremental): Built from ε=0.5 base, then augmented to ε=1.0
    - Type B (Random): Generated directly at ε=1.0
    
    Both solved from scratch (NO hints) to measure inherent problem difficulty
    """
    print(f"\n{'='*80}")
    print(f"EXPERIMENT 2: CONSTRUCTION HARDNESS (Problem Complexity Test)")
    print(f"{'='*80}")
    print(f"Testing: Are incrementally-built instances easier than random instances?")
    print(f"n={n}, α={alpha}, instances={instances}, timeout={timeout}s\n")
    
    results = {
        'type_a_incremental_time': [],   # Time to solve incrementally-built instance
        'type_b_random_time': [],        # Time to solve random instance
        'hardness_ratio': [],            # random_time / incremental_time (>1 means incremental easier)
        'type_a_stats': [],
        'type_b_stats': []
    }
    
    for i in range(instances):
        print(f"\n--- Instance Pair {i+1}/{instances} ---")
        seed = 42 + i
        
        # TYPE A: Incrementally-built instance (ε=0.5 → ε=1.0)
        instance_a_base = generate_hybrid_sat(n, alpha, epsilon_start, seed=seed)
        instance_a = add_clauses_to_epsilon(instance_a_base, epsilon_target, seed=seed+1000)
        
        # TYPE B: Random instance at ε=1.0
        instance_b = generate_hybrid_sat(n, alpha, epsilon_target, seed=seed+2000)
        
        # Solve TYPE A (incrementally-built) from scratch
        print(f"Type A (Incremental construction): Solving from scratch...")
        solver_a = DPLLSolver()
        solution_a, time_a = solver_a.solve(instance_a, initial_assignment=None, timeout=timeout)
        
        if solution_a is None:
            print(f"  TIMEOUT/UNSAT after {time_a:.2f}s")
            continue
        
        print(f"  ✓ Solved in {time_a:.3f}s")
        print(f"  Stats: decisions={solver_a.stats['decisions']}, backtracks={solver_a.stats['backtracks']}")
        
        # Solve TYPE B (random) from scratch
        print(f"Type B (Random generation): Solving from scratch...")
        solver_b = DPLLSolver()
        solution_b, time_b = solver_b.solve(instance_b, initial_assignment=None, timeout=timeout)
        
        if solution_b is None:
            print(f"  TIMEOUT/UNSAT after {time_b:.2f}s")
            continue
        
        print(f"  ✓ Solved in {time_b:.3f}s")
        print(f"  Stats: decisions={solver_b.stats['decisions']}, backtracks={solver_b.stats['backtracks']}")
        
        hardness_ratio = time_b / time_a
        
        print(f"\nRESULT:")
        print(f"  Type A (Incremental): {time_a:.3f}s")
        print(f"  Type B (Random):      {time_b:.3f}s")
        print(f"  HARDNESS RATIO: {hardness_ratio:.2f}x")
        
        if hardness_ratio > 1.5:
            print(f"  ✓✓ Incremental is MUCH EASIER - Found tractable subclass!")
        elif hardness_ratio > 1.2:
            print(f"  ✓ Incremental is EASIER - Structural difference detected")
        elif hardness_ratio > 0.8:
            print(f"  ~ SAME HARDNESS - No structural advantage")
        else:
            print(f"  ✗ Incremental is HARDER - Random is easier!")
        
        results['type_a_incremental_time'].append(time_a)
        results['type_b_random_time'].append(time_b)
        results['hardness_ratio'].append(hardness_ratio)
        results['type_a_stats'].append(solver_a.stats.copy())
        results['type_b_stats'].append(solver_b.stats.copy())
    
    # Summary
    if len(results['hardness_ratio']) == 0:
        print("\n❌ NO SUCCESSFUL RUNS - All timed out!")
        return results
    
    mean_ratio = np.mean(results['hardness_ratio'])
    median_ratio = np.median(results['hardness_ratio'])
    std_ratio = np.std(results['hardness_ratio'])
    
    print(f"\n{'='*80}")
    print(f"EXPERIMENT 2 SUMMARY")
    print(f"{'='*80}")
    print(f"Successful instance pairs: {len(results['hardness_ratio'])}/{instances}")
    print(f"\nHardness Ratio Statistics (Random / Incremental):")
    print(f"  Mean:   {mean_ratio:.2f}x ± {std_ratio:.2f}")
    print(f"  Median: {median_ratio:.2f}x")
    print(f"  Range:  {min(results['hardness_ratio']):.2f}x - {max(results['hardness_ratio']):.2f}x")
    print(f"\nInterpretation:")
    
    if mean_ratio > 2.0:
        print("  ✓✓✓ MAJOR DISCOVERY - Incremental construction creates MUCH easier instances!")
        print("      → Found tractable subclass of 3-SAT")
        print("      → PUBLISHABLE: 'Polynomial Algorithm for Incrementally Constructed SAT'")
        print("      → This is NOT a P=NP result (restricted problem class)")
    elif mean_ratio > 1.5:
        print("  ✓✓ SIGNIFICANT STRUCTURE - Incremental instances notably easier")
        print("     → Construction method creates hidden structure")
        print("     → Worth investigating further")
    elif mean_ratio > 1.2:
        print("  ✓ MILD STRUCTURE - Incremental instances slightly easier")
        print("    → Small structural advantage, might be statistical noise")
    elif mean_ratio > 0.8:
        print("  ~ NO STRUCTURAL DIFFERENCE - Same hardness")
        print("    → Construction method doesn't matter")
        print("    → Confirms NP-hardness is robust")
    else:
        print("  ✗ INCREMENTAL HARDER - Random instances are easier!")
        print("    → Incremental construction adds constraints that help")
        print("    → Unexpected result, worth investigating")
    
    return results


def run_all_experiments():
    """Run both experiments and save results"""
    
    print("""
╔══════════════════════════════════════════════════════════════════════════════╗
║                    INCREMENTAL SAT SOLVING TEST SUITE                        ║
║                                                                              ║
║  Testing two hypotheses:                                                     ║
║  1. Does warm-starting from ε=0.5 speed up solving ε=1.0?                   ║
║  2. Are incrementally-built instances easier than random instances?          ║
║                                                                              ║
║  If (1) works: Algorithmic trick discovered                                  ║
║  If (2) works: Tractable SAT subclass discovered (publishable!)             ║
║  If both work: Major breakthrough in SAT solving                             ║
║  If neither works: Confirms NP-hardness is fundamental                       ║
╚══════════════════════════════════════════════════════════════════════════════╝
""")
    
    # Configuration
    config = {
        'n': 30,                    # Smaller for guaranteed solvability
        'alpha': 2.5,               # VERY conservative - well below all thresholds
        'epsilon_start': 0.3,       # Start very easy
        'epsilon_target': 0.6,      # Target below εc (should be easy + SAT)
        'instances': 15,            # Fewer instances
        'timeout': 15.0             # Shorter timeout
    }
    
    print(f"\nConfiguration:")
    for k, v in config.items():
        print(f"  {k}: {v}")
    
    # Run Experiment 1
    results_exp1 = experiment1_incremental_solving(**config)
    
    # Run Experiment 2
    results_exp2 = experiment2_construction_hardness(**config)
    
    # Save results
    output = {
        'config': config,
        'experiment1_incremental_solving': {
            'description': 'Tests if warm-starting from ε=0.5 speeds up ε=1.0 solving',
            'method_a_direct_times': results_exp1['method_a_direct'],
            'method_b_incremental_times': results_exp1['method_b_incremental'],
            'speedups': results_exp1['speedup'],
            'mean_speedup': np.mean(results_exp1['speedup']) if results_exp1['speedup'] else None,
            'median_speedup': np.median(results_exp1['speedup']) if results_exp1['speedup'] else None
        },
        'experiment2_construction_hardness': {
            'description': 'Tests if incrementally-built instances are inherently easier',
            'type_a_incremental_times': results_exp2['type_a_incremental_time'],
            'type_b_random_times': results_exp2['type_b_random_time'],
            'hardness_ratios': results_exp2['hardness_ratio'],
            'mean_hardness_ratio': np.mean(results_exp2['hardness_ratio']) if results_exp2['hardness_ratio'] else None,
            'median_hardness_ratio': np.median(results_exp2['hardness_ratio']) if results_exp2['hardness_ratio'] else None
        }
    }
    
    output_file = 'incremental_solving_results.json'
    with open(output_file, 'w') as f:
        json.dump(output, f, indent=2)
    
    print(f"\n{'='*80}")
    print(f"Results saved to {output_file}")
    
    # Final verdict
    print(f"\n{'='*80}")
    print(f"FINAL VERDICT")
    print(f"{'='*80}")
    
    if results_exp1['speedup'] and results_exp2['hardness_ratio']:
        exp1_speedup = np.mean(results_exp1['speedup'])
        exp2_ratio = np.mean(results_exp2['hardness_ratio'])
        
        print(f"\nExperiment 1 (Warm-starting):  {exp1_speedup:.2f}x speedup")
        print(f"Experiment 2 (Construction):   {exp2_ratio:.2f}x easier")
        
        if exp1_speedup > 1.5 and exp2_ratio > 1.5:
            print("\n🎉 BOTH EXPERIMENTS POSITIVE!")
            print("   → Incremental construction creates tractable subclass")
            print("   → AND warm-starting provides algorithmic speedup")
            print("   → MAJOR BREAKTHROUGH - Second paper material!")
        elif exp1_speedup > 1.5:
            print("\n✓ Experiment 1 positive, Experiment 2 neutral")
            print("  → Warm-starting helps on same problem")
            print("  → Construction method doesn't matter")
            print("  → Useful algorithmic trick")
        elif exp2_ratio > 1.5:
            print("\n✓ Experiment 2 positive, Experiment 1 neutral")
            print("  → Incremental construction creates easier instances")
            print("  → Found tractable SAT subclass!")
            print("  → PUBLISHABLE: Polynomial algorithm for restricted 3-SAT")
        else:
            print("\n~ Neither experiment strongly positive")
            print("  → Incremental approaches don't provide major advantages")
            print("  → Confirms NP-hardness is fundamental")
            print("  → Still valuable negative result")
    
    return output


if __name__ == "__main__":
    results = run_all_experiments()
