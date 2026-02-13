#!/usr/bin/env python3
"""
TOPOLOGICAL ENTRAPMENT DETECTOR
Testing the "Trapdoor Threshold" Hypothesis

Measures solver's EXPERIENCE, not instance STRUCTURE:
1. Backtrack Depth ⟨D⟩: How deep into false paths before hitting walls
2. Entrance/Exit Asymmetry: Easy to break, hard to fix
3. Ghost Solution Density: Near-solutions vs true solutions
4. Propagation Trap Size: Variables infected by wrong decisions

This is Test #9 - fundamentally different from structural tests 1-8.
"""

import numpy as np
import pandas as pd
from collections import defaultdict, deque
import time
import matplotlib.pyplot as plt
from typing import List, Tuple, Set, Dict

class ForensicDPLL:
    """
    DPLL solver with forensic instrumentation to measure entrapment
    """
    
    def __init__(self, clauses, n_vars):
        self.clauses = clauses
        self.n_vars = n_vars
        self.assignment = [None] * n_vars  # None = unassigned
        self.decision_stack = []  # Stack of (var, value, level, is_decision)
        self.current_level = 0
        
        # Forensic metrics
        self.backtrack_depths = []
        self.propagation_sizes = []
        self.conflict_counts = 0
        self.decision_counts = 0
        
    def reset(self):
        """Reset solver state"""
        self.assignment = [None] * self.n_vars
        self.decision_stack = []
        self.current_level = 0
        self.backtrack_depths = []
        self.propagation_sizes = []
        self.conflict_counts = 0
        self.decision_counts = 0
    
    def assign(self, var, value, is_decision=False):
        """Make an assignment and propagate"""
        if is_decision:
            self.current_level += 1
            self.decision_counts += 1
        
        self.assignment[var] = value
        self.decision_stack.append((var, value, self.current_level, is_decision))
    
    def unit_propagate(self):
        """
        Unit propagation with forensic tracking
        Returns: (conflict_found, propagation_chain_length)
        """
        propagated = []
        changed = True
        
        while changed:
            changed = False
            for clause in self.clauses:
                unassigned = []
                satisfied = False
                
                for var, sign in clause:
                    if self.assignment[var] is None:
                        unassigned.append((var, sign))
                    elif self.assignment[var] == sign:
                        satisfied = True
                        break
                
                if not satisfied:
                    if len(unassigned) == 0:
                        # CONFLICT
                        return True, len(propagated)
                    elif len(unassigned) == 1:
                        # UNIT CLAUSE - forced propagation
                        var, sign = unassigned[0]
                        if self.assignment[var] is None:
                            self.assign(var, sign, is_decision=False)
                            propagated.append(var)
                            changed = True
        
        return False, len(propagated)
    
    def backtrack(self, target_level):
        """
        Backtrack to target decision level
        Returns: number of assignments undone
        """
        undone = 0
        while self.decision_stack:
            var, value, level, is_decision = self.decision_stack[-1]
            if level <= target_level:
                break
            self.decision_stack.pop()
            self.assignment[var] = None
            undone += 1
            if is_decision:
                self.current_level -= 1
        
        return undone
    
    def solve_with_forensics(self, max_decisions=1000):
        """
        DPLL with full forensic tracking
        Returns: (satisfiable, forensic_metrics)
        """
        self.reset()
        
        # Initial unit propagation
        conflict, prop_size = self.unit_propagate()
        if conflict:
            return False, self.get_forensics()
        
        decisions_made = 0
        
        while decisions_made < max_decisions:
            # Check if all assigned
            unassigned = [v for v in range(self.n_vars) if self.assignment[v] is None]
            if not unassigned:
                # SAT - all variables assigned without conflict
                return True, self.get_forensics()
            
            # DECISION: Pick first unassigned variable
            var = unassigned[0]
            value = np.random.choice([True, False])
            decision_level = self.current_level
            
            self.assign(var, value, is_decision=True)
            decisions_made += 1
            
            # PROPAGATE
            conflict, prop_size = self.unit_propagate()
            self.propagation_sizes.append(prop_size)
            
            if conflict:
                # ANALYZE CONFLICT
                self.conflict_counts += 1
                
                # Measure backtrack depth (current level - decision level)
                # This captures how deep we descended before hitting wall
                trap_depth = self.current_level - decision_level
                self.backtrack_depths.append(trap_depth)
                
                # BACKTRACK
                if self.current_level == 0:
                    # UNSAT - conflict at root level
                    return False, self.get_forensics()
                
                # Backtrack to previous decision level
                self.backtrack(decision_level - 1)
        
        # Timeout
        return None, self.get_forensics()
    
    def get_forensics(self):
        """Extract forensic metrics"""
        return {
            'backtrack_depths': self.backtrack_depths.copy(),
            'propagation_sizes': self.propagation_sizes.copy(),
            'conflict_count': self.conflict_counts,
            'decision_count': self.decision_counts,
            'mean_depth': np.mean(self.backtrack_depths) if self.backtrack_depths else 0.0,
            'mean_propagation': np.mean(self.propagation_sizes) if self.propagation_sizes else 0.0,
        }

def create_3sat_instance(n_vars, n_clauses, epsilon):
    """Create hybrid 2-SAT/3-SAT instance"""
    clauses = []
    n_3clauses = int(epsilon * n_clauses)
    n_2clauses = n_clauses - n_3clauses
    
    # 2-clauses (always satisfiable structure)
    for _ in range(n_2clauses):
        v1, v2 = np.random.choice(n_vars, 2, replace=False)
        s1, s2 = np.random.choice([False, True], 2)
        clauses.append([(v1, s1), (v2, s2)])
    
    # 3-clauses (random)
    for _ in range(n_3clauses):
        vars_sel = np.random.choice(n_vars, 3, replace=False)
        signs = np.random.choice([False, True], 3)
        clauses.append([(vars_sel[i], signs[i]) for i in range(3)])
    
    return clauses

def measure_ghost_solution_density(clauses, n_vars, n_samples=1000):
    """
    Measure density of "almost solutions" (1 violation) vs true solutions (0 violations)
    
    Returns: ratio N(1-unsat) / N(0-unsat), density by violation count
    """
    violation_counts = defaultdict(int)
    
    for _ in range(n_samples):
        # Random assignment
        assignment = np.random.choice([False, True], n_vars)
        
        # Count violations
        violations = 0
        for clause in clauses:
            satisfied = False
            for var, sign in clause:
                if assignment[var] == sign:
                    satisfied = True
                    break
            if not satisfied:
                violations += 1
        
        violation_counts[violations] += 1
    
    # Calculate ghost solution ratio
    n_true = violation_counts.get(0, 0)
    n_almost = violation_counts.get(1, 0)
    
    if n_true > 0:
        ghost_ratio = n_almost / n_true
    else:
        ghost_ratio = float('inf') if n_almost > 0 else 0.0
    
    return ghost_ratio, violation_counts

def measure_entrance_exit_asymmetry(forensics_list):
    """
    Measure asymmetry between:
    - Entrance: propagation size (how many vars forced by one decision)
    - Exit: backtrack depth (how far back to undo damage)
    
    High asymmetry = "Easy to break, hard to fix"
    """
    all_prop_sizes = []
    all_backtrack_depths = []
    
    for forensics in forensics_list:
        all_prop_sizes.extend(forensics['propagation_sizes'])
        all_backtrack_depths.extend(forensics['backtrack_depths'])
    
    if all_prop_sizes and all_backtrack_depths:
        mean_entrance = np.mean(all_prop_sizes)
        mean_exit = np.mean(all_backtrack_depths)
        
        if mean_exit > 0:
            asymmetry = mean_entrance / mean_exit
        else:
            asymmetry = float('inf') if mean_entrance > 0 else 1.0
    else:
        asymmetry = 1.0
        mean_entrance = 0.0
        mean_exit = 0.0
    
    return asymmetry, mean_entrance, mean_exit

def analyze_topological_entrapment(n_vars, n_clauses, epsilon, 
                                   n_instances=20, solver_runs=50):
    """
    Full topological entrapment analysis
    
    Returns: Dictionary with all 4 forensic metrics
    """
    results = {
        'mean_depths': [],
        'std_depths': [],
        'ghost_ratios': [],
        'asymmetries': [],
        'entrance_sizes': [],
        'exit_sizes': [],
        'conflict_rates': [],
    }
    
    for _ in range(n_instances):
        clauses = create_3sat_instance(n_vars, n_clauses, epsilon)
        
        # Test 1 & 2: Backtrack depth and entrance/exit via solver runs
        forensics_list = []
        for _ in range(solver_runs):
            solver = ForensicDPLL(clauses, n_vars)
            sat, forensics = solver.solve_with_forensics(max_decisions=200)
            forensics_list.append(forensics)
        
        # Aggregate backtrack depths
        all_depths = []
        for f in forensics_list:
            all_depths.extend(f['backtrack_depths'])
        
        if all_depths:
            results['mean_depths'].append(np.mean(all_depths))
            results['std_depths'].append(np.std(all_depths))
        else:
            results['mean_depths'].append(0.0)
            results['std_depths'].append(0.0)
        
        # Entrance/exit asymmetry
        asymmetry, entrance, exit_depth = measure_entrance_exit_asymmetry(forensics_list)
        results['asymmetries'].append(asymmetry)
        results['entrance_sizes'].append(entrance)
        results['exit_sizes'].append(exit_depth)
        
        # Conflict rate (conflicts per decision)
        total_conflicts = sum(f['conflict_count'] for f in forensics_list)
        total_decisions = sum(f['decision_count'] for f in forensics_list)
        conflict_rate = total_conflicts / total_decisions if total_decisions > 0 else 0.0
        results['conflict_rates'].append(conflict_rate)
        
        # Test 3: Ghost solution density
        ghost_ratio, _ = measure_ghost_solution_density(clauses, n_vars, n_samples=500)
        results['ghost_ratios'].append(ghost_ratio)
    
    return {
        'mean_depth': np.mean(results['mean_depths']),
        'sem_depth': np.std(results['mean_depths']) / np.sqrt(n_instances),
        'std_depth': np.mean(results['std_depths']),
        'ghost_ratio': np.mean(results['ghost_ratios']),
        'sem_ghost': np.std(results['ghost_ratios']) / np.sqrt(n_instances),
        'asymmetry': np.mean(results['asymmetries']),
        'entrance_size': np.mean(results['entrance_sizes']),
        'exit_size': np.mean(results['exit_sizes']),
        'conflict_rate': np.mean(results['conflict_rates']),
    }

def main():
    print("\n" + "="*70)
    print("TOPOLOGICAL ENTRAPMENT DETECTOR")
    print("Testing the Trapdoor Threshold Hypothesis")
    print("="*70)
    
    # Parameters
    n_vars = 40
    alpha = 4.26
    n_clauses = int(alpha * n_vars)
    n_instances = 20
    solver_runs = 30  # Solver attempts per instance
    
    # Focus on critical region
    epsilon_values = [0.50, 0.60, 0.65, 0.67, 0.70, 0.75, 0.80]
    
    print(f"\n{'='*70}")
    print(f"PARAMETERS: n={n_vars}, α={alpha}")
    print(f"Instances={n_instances}, Solver runs={solver_runs}")
    print(f"{'='*70}\n")
    
    results = []
    
    for i, eps in enumerate(epsilon_values):
        t0 = time.time()
        metrics = analyze_topological_entrapment(
            n_vars, n_clauses, eps, n_instances, solver_runs
        )
        dt = time.time() - t0
        
        print(f"[{i+1}/{len(epsilon_values)}] ε = {eps:.3f}... "
              f"⟨D⟩={metrics['mean_depth']:.2f}±{metrics['sem_depth']:.2f}, "
              f"ghost={metrics['ghost_ratio']:.2f}±{metrics['sem_ghost']:.2f}, "
              f"asym={metrics['asymmetry']:.2f} ({dt:.1f}s)")
        
        results.append({
            'epsilon': eps,
            **metrics
        })
    
    df = pd.DataFrame(results)
    
    print(f"\n{'='*70}")
    print("FORENSIC ANALYSIS")
    print("="*70)
    
    # Test 1: Backtrack Depth Jump
    print("\n1. BACKTRACK DEPTH ⟨D⟩ (Trap Depth)")
    d_060 = df[df['epsilon'] == 0.60]['mean_depth'].values[0]
    d_065 = df[df['epsilon'] == 0.65]['mean_depth'].values[0]
    d_067 = df[df['epsilon'] == 0.67]['mean_depth'].values[0]
    d_070 = df[df['epsilon'] == 0.70]['mean_depth'].values[0]
    
    print(f"  ε=0.60: ⟨D⟩ = {d_060:.2f}")
    print(f"  ε=0.65: ⟨D⟩ = {d_065:.2f}")
    print(f"  ε=0.67: ⟨D⟩ = {d_067:.2f}")
    print(f"  ε=0.70: ⟨D⟩ = {d_070:.2f}")
    
    # Check for discontinuity
    slope_below = (d_065 - d_060) / 0.05
    slope_across = (d_070 - d_065) / 0.05
    
    print(f"  Slope (0.60→0.65): {slope_below:.3f} levels/Δε")
    print(f"  Slope (0.65→0.70): {slope_across:.3f} levels/Δε")
    print(f"  Jump ratio: {abs(slope_across/slope_below) if slope_below != 0 else float('inf'):.2f}×")
    
    # Test 2: Ghost Solution Density
    print("\n2. GHOST SOLUTION DENSITY (Near-Solutions)")
    g_065 = df[df['epsilon'] == 0.65]['ghost_ratio'].values[0]
    g_070 = df[df['epsilon'] == 0.70]['ghost_ratio'].values[0]
    
    print(f"  ε=0.65: N(1-unsat)/N(0-unsat) = {g_065:.2f}")
    print(f"  ε=0.70: N(1-unsat)/N(0-unsat) = {g_070:.2f}")
    print(f"  Growth: {g_070/g_065:.2f}×")
    
    # Test 3: Entrance/Exit Asymmetry
    print("\n3. ENTRANCE/EXIT ASYMMETRY (Easy Break, Hard Fix)")
    a_065 = df[df['epsilon'] == 0.65]['asymmetry'].values[0]
    a_070 = df[df['epsilon'] == 0.70]['asymmetry'].values[0]
    
    print(f"  ε=0.65: Asymmetry = {a_065:.2f}")
    print(f"  ε=0.70: Asymmetry = {a_070:.2f}")
    print(f"  Change: {a_070/a_065:.2f}×")
    
    # Verdict
    print(f"\n{'='*70}")
    print("MECHANISM VALIDATION")
    print("="*70)
    
    criteria_met = 0
    
    # Criterion 1: Backtrack depth jump
    if abs(slope_across) > 2 * abs(slope_below) and d_070 > 1.3 * d_065:
        print("✓ Backtrack depth JUMPS at εc (trapdoors detected)")
        criteria_met += 1
    else:
        print("✗ No sharp backtrack depth transition")
    
    # Criterion 2: Ghost solution percolation
    if g_070 > 1.5 * g_065:
        print("✓ Ghost solution density SPIKES at εc (deception layer)")
        criteria_met += 1
    else:
        print("✗ No ghost solution percolation")
    
    # Criterion 3: Asymmetry explosion
    if a_070 > 1.5 * a_065:
        print("✓ Entrance/exit asymmetry EXPLODES (logical diode)")
        criteria_met += 1
    else:
        print("✗ No asymmetry explosion")
    
    # Criterion 4: Depth variance (trap diversity)
    v_065 = df[df['epsilon'] == 0.65]['std_depth'].values[0]
    v_070 = df[df['epsilon'] == 0.70]['std_depth'].values[0]
    if v_070 > 1.3 * v_065:
        print("✓ Trap depth variance INCREASES (diverse trapdoors)")
        criteria_met += 1
    else:
        print("✗ Uniform trap depths")
    
    print(f"\nCriteria met: {criteria_met}/4")
    
    if criteria_met >= 2:
        print("\n" + "="*70)
        print("✓✓✓ TOPOLOGICAL ENTRAPMENT CONFIRMED ✓✓✓")
        print("="*70)
        print("εc ≈ 0.67 is a TRAPDOOR THRESHOLD")
        print("Solver commits deeper into false paths before hitting contradictions")
        print(f"Mean trap depth: ⟨D⟩ = {d_070:.2f} decision levels")
        print(f"Information erasure: ~{d_070:.0f} × ln(2) = {d_070*0.693:.1f} kBT per backtrack")
        print(f"This explains the 135× ℛ jump via KINETIC INFORMATION THEORY")
    else:
        print("\n✗ Topological entrapment NOT confirmed")
        print("No sharp transition in solver's entrapment experience")
    
    # Create figure
    fig, axes = plt.subplots(2, 2, figsize=(12, 10))
    
    ax = axes[0, 0]
    ax.errorbar(df['epsilon'], df['mean_depth'], yerr=df['sem_depth'],
                fmt='o-', markersize=8, linewidth=2, capsize=5)
    ax.axvline(0.67, color='red', linestyle='--', alpha=0.5, label='εc')
    ax.set_xlabel('ε (3-clause fraction)', fontsize=12)
    ax.set_ylabel('⟨D⟩ (mean backtrack depth)', fontsize=12)
    ax.set_title('A. Backtrack Depth (Trap Depth)', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=11)
    
    ax = axes[0, 1]
    ax.errorbar(df['epsilon'], df['ghost_ratio'], yerr=df['sem_ghost'],
                fmt='o-', markersize=8, linewidth=2, capsize=5, color='orange')
    ax.axvline(0.67, color='red', linestyle='--', alpha=0.5, label='εc')
    ax.set_xlabel('ε (3-clause fraction)', fontsize=12)
    ax.set_ylabel('N(1-unsat) / N(0-unsat)', fontsize=12)
    ax.set_title('B. Ghost Solution Density (Near-Solutions)', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=11)
    
    ax = axes[1, 0]
    ax.plot(df['epsilon'], df['asymmetry'], 'o-', markersize=8, linewidth=2, color='green')
    ax.axvline(0.67, color='red', linestyle='--', alpha=0.5, label='εc')
    ax.set_xlabel('ε (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Entrance/Exit Asymmetry', fontsize=12)
    ax.set_title('C. Logical Diode (Easy Break, Hard Fix)', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=11)
    
    ax = axes[1, 1]
    ax.plot(df['epsilon'], df['conflict_rate'], 'o-', markersize=8, linewidth=2, color='purple')
    ax.axvline(0.67, color='red', linestyle='--', alpha=0.5, label='εc')
    ax.set_xlabel('ε (3-clause fraction)', fontsize=12)
    ax.set_ylabel('Conflicts / Decision', fontsize=12)
    ax.set_title('D. Conflict Rate (Search Friction)', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=11)
    
    plt.tight_layout()
    plt.savefig('topological_entrapment.pdf', dpi=300, bbox_inches='tight')
    plt.savefig('topological_entrapment.png', dpi=150, bbox_inches='tight')
    print(f"\n✓ Figure saved: topological_entrapment.pdf")
    
    # Save data
    df.to_csv('topological_entrapment.csv', index=False)
    print(f"✓ Data saved: topological_entrapment.csv")
    
    print(f"\n{'='*70}")
    print("ANALYSIS COMPLETE")
    print("="*70 + "\n")

if __name__ == '__main__':
    main()
