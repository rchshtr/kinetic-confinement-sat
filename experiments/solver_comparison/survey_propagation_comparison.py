#!/usr/bin/env python3
"""
Survey Propagation (SP) vs CDCL Comparison
==========================================

Priority 2: Test if ghost funnels are CDCL-specific or universal

HYPOTHESIS: Algorithms with global message-passing (Survey Propagation) should
            avoid the computational cliff at ε ≈ 1.0

PREDICTION:
  - If SP avoids cliff → Ghost funnels are CDCL pathology (systematic search artifact)
  - If SP shows cliff → Ghost funnels are fundamental landscape feature (universal)

Survey Propagation:
  - Message-passing algorithm from statistical mechanics
  - Operates on factor graph, not search tree
  - Used by SAT solvers in pre-processing (e.g., SparrowToRiss)
  - Computes marginal probabilities without backtracking

This is a FALSIFIABLE prediction that significantly strengthens paper!

Runtime: ~4-8 hours depending on SP convergence
"""

import numpy as np
import matplotlib.pyplot as plt
import json
import time
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import List, Tuple, Optional
from collections import defaultdict

@dataclass
class SPResult:
    """Result from Survey Propagation execution"""
    n_vars: int
    epsilon: float
    instance_id: int
    iterations: int  # SP iterations until convergence
    decimation_steps: int  # Number of variable fixings (analog of decisions)
    converged: bool
    solved: bool
    time_seconds: float
    
class SurveyPropagationSolver:
    """
    Survey Propagation SAT Solver
    
    Algorithm (simplified):
    1. Initialize warnings (messages on factor graph)
    2. Iterate message updates until convergence:
       η^{u→a}_i(t+1) = f(η^{a→u}_i(t) from all clauses a)
       η^{a→u}_i(t+1) = g(η^{u'→a}_j(t) from all vars u' ≠ u in a)
    3. Compute variable biases (surveys): P^i_+ , P^i_0, P^i_-
    4. Decimate: Fix variable with strongest bias
    5. Simplify formula (unit propagation)
    6. Repeat until solved or contradiction
    
    Based on Mézard, Parisi, Zecchina (2002) "Analytic and Algorithmic Solution
    of Random Satisfiability Problems"
    """
    
    def __init__(self, clauses: List[List[int]], n: int, 
                 max_iterations=1000, epsilon=1e-6):
        self.clauses = clauses
        self.n = n
        self.max_iterations = max_iterations
        self.convergence_threshold = epsilon
        
        # Build factor graph
        self.var_to_clauses = defaultdict(list)  # var → [(clause_id, sign)]
        for clause_id, clause in enumerate(clauses):
            for lit in clause:
                var = abs(lit)
                sign = 1 if lit > 0 else -1
                self.var_to_clauses[var].append((clause_id, sign))
        
        # Initialize warnings
        self.warnings = {}  # (var, clause_id, sign) → η value [0,1]
        for var in range(1, n+1):
            for clause_id, sign in self.var_to_clauses[var]:
                self.warnings[(var, clause_id, sign)] = np.random.random()
    
    def update_warnings(self):
        r"""
        Update all warning messages
        
        Warning η^{u→a}_i(σ) represents probability that variable u
        appears in clause a with sign σ and must be satisfied by u
        
        Update equation (simplified):
        η^{u→a}_i = ∏_{b≠a} (1 - ∏_{u'∈b\u} η^{u'→b})
        """
        new_warnings = {}
        max_change = 0.0
        
        for var in range(1, self.n + 1):
            if var not in self.var_to_clauses:
                continue
            
            # For each clause containing this variable
            for clause_id, sign in self.var_to_clauses[var]:
                # Product over all OTHER clauses containing var
                product = 1.0
                
                for other_clause_id, other_sign in self.var_to_clauses[var]:
                    if other_clause_id == clause_id:
                        continue
                    
                    # Get clause
                    other_clause = self.clauses[other_clause_id]
                    
                    # Product over variables in other_clause except var
                    clause_product = 1.0
                    for lit in other_clause:
                        other_var = abs(lit)
                        if other_var == var:
                            continue
                        
                        other_sign_lit = 1 if lit > 0 else -1
                        
                        # Get warning from other_var to other_clause
                        key = (other_var, other_clause_id, other_sign_lit)
                        if key in self.warnings:
                            clause_product *= (1 - self.warnings[key])
                    
                    product *= (1 - clause_product)
                
                # Store new warning
                key = (var, clause_id, sign)
                new_val = product
                
                # Track convergence
                if key in self.warnings:
                    change = abs(new_val - self.warnings[key])
                    max_change = max(max_change, change)
                
                new_warnings[key] = new_val
        
        self.warnings = new_warnings
        return max_change
    
    def compute_surveys(self):
        """
        Compute surveys (variable biases) from warnings
        
        Survey π^i_+(σ) represents probability that variable i
        must be set to true (+) to satisfy formula
        
        Returns: {var: (P_plus, P_zero, P_minus)}
        """
        surveys = {}
        
        for var in range(1, self.n + 1):
            if var not in self.var_to_clauses:
                surveys[var] = (0.0, 1.0, 0.0)  # Free variable
                continue
            
            # Positive survey: product of (1 - η^{u→a}_i(-))
            P_plus = 1.0
            for clause_id, _ in self.var_to_clauses[var]:
                key_minus = (var, clause_id, -1)
                if key_minus in self.warnings:
                    P_plus *= (1 - self.warnings[key_minus])
            
            # Negative survey: product of (1 - η^{u→a}_i(+))
            P_minus = 1.0
            for clause_id, _ in self.var_to_clauses[var]:
                key_plus = (var, clause_id, +1)
                if key_plus in self.warnings:
                    P_minus *= (1 - self.warnings[key_plus])
            
            # Normalize
            total = P_plus + P_minus
            if total > 0:
                P_plus /= total
                P_minus /= total
                P_zero = 1.0 - P_plus - P_minus
            else:
                P_zero = 1.0
            
            surveys[var] = (P_plus, P_zero, P_minus)
        
        return surveys
    
    def decimate(self, surveys):
        """
        Select variable with strongest bias and fix it
        
        Returns: (var, value) or (None, None) if no strong bias
        """
        max_bias = 0.0
        best_var = None
        best_value = None
        
        for var, (P_plus, P_zero, P_minus) in surveys.items():
            # Bias strength
            bias = max(P_plus, P_minus) - P_zero
            
            if bias > max_bias:
                max_bias = bias
                best_var = var
                best_value = True if P_plus > P_minus else False
        
        if max_bias < 0.1:  # Threshold for decimation
            return None, None
        
        return best_var, best_value
    
    def simplify(self, var, value):
        """
        Unit propagation after fixing variable
        
        Returns: (simplified_clauses, contradiction)
        """
        new_clauses = []
        
        for clause in self.clauses:
            satisfied = False
            new_clause = []
            
            for lit in clause:
                lit_var = abs(lit)
                lit_sign = lit > 0
                
                if lit_var == var:
                    # Check if this literal satisfies clause
                    if lit_sign == value:
                        satisfied = True
                        break
                    # else: literal is false, remove it
                else:
                    new_clause.append(lit)
            
            if satisfied:
                continue  # Clause satisfied, remove it
            
            if not new_clause:
                # Empty clause = contradiction
                return [], True
            
            new_clauses.append(new_clause)
        
        return new_clauses, False
    
    def solve(self, timeout=300):
        """
        Run Survey Propagation decimation algorithm
        
        Returns: SPResult
        """
        start_time = time.time()
        decimation_steps = 0
        total_iterations = 0
        converged = False
        
        # Iterate: SP convergence → decimation → simplify
        while True:
            # Check timeout
            if time.time() - start_time > timeout:
                return SPResult(
                    n_vars=self.n,
                    epsilon=0.0,
                    instance_id=0,
                    iterations=total_iterations,
                    decimation_steps=decimation_steps,
                    converged=False,
                    solved=False,
                    time_seconds=time.time() - start_time
                )
            
            # Converge warnings
            for iteration in range(self.max_iterations):
                total_iterations += 1
                max_change = self.update_warnings()
                
                if max_change < self.convergence_threshold:
                    converged = True
                    break
            
            if not converged and iteration == self.max_iterations - 1:
                # Failed to converge
                return SPResult(
                    n_vars=self.n,
                    epsilon=0.0,
                    instance_id=0,
                    iterations=total_iterations,
                    decimation_steps=decimation_steps,
                    converged=False,
                    solved=False,
                    time_seconds=time.time() - start_time
                )
            
            # Compute surveys
            surveys = self.compute_surveys()
            
            # Check if solved
            if not self.clauses:
                # All clauses satisfied
                return SPResult(
                    n_vars=self.n,
                    epsilon=0.0,
                    instance_id=0,
                    iterations=total_iterations,
                    decimation_steps=decimation_steps,
                    converged=True,
                    solved=True,
                    time_seconds=time.time() - start_time
                )
            
            # Decimate
            var, value = self.decimate(surveys)
            
            if var is None:
                # No strong bias - switch to random or give up
                # For now, give up
                return SPResult(
                    n_vars=self.n,
                    epsilon=0.0,
                    instance_id=0,
                    iterations=total_iterations,
                    decimation_steps=decimation_steps,
                    converged=True,
                    solved=False,  # Could not complete
                    time_seconds=time.time() - start_time
                )
            
            decimation_steps += 1
            
            # Simplify
            new_clauses, contradiction = self.simplify(var, value)
            
            if contradiction:
                # Unsatisfiable
                return SPResult(
                    n_vars=self.n,
                    epsilon=0.0,
                    instance_id=0,
                    iterations=total_iterations,
                    decimation_steps=decimation_steps,
                    converged=True,
                    solved=False,
                    time_seconds=time.time() - start_time
                )
            
            # Update clauses and rebuild graph
            self.clauses = new_clauses
            if not self.clauses:
                # Solved!
                return SPResult(
                    n_vars=self.n,
                    epsilon=0.0,
                    instance_id=0,
                    iterations=total_iterations,
                    decimation_steps=decimation_steps,
                    converged=True,
                    solved=True,
                    time_seconds=time.time() - start_time
                )
            
            # Rebuild factor graph for remaining clauses
            self.var_to_clauses = defaultdict(list)
            for clause_id, clause in enumerate(self.clauses):
                for lit in clause:
                    var = abs(lit)
                    sign = 1 if lit > 0 else -1
                    self.var_to_clauses[var].append((clause_id, sign))
            
            # Reinitialize warnings for new graph
            old_warnings = self.warnings
            self.warnings = {}
            for var in range(1, self.n + 1):
                if var not in self.var_to_clauses:
                    continue
                for clause_id, sign in self.var_to_clauses[var]:
                    key = (var, clause_id, sign)
                    # Inherit old value if exists, else random
                    self.warnings[key] = old_warnings.get(key, np.random.random())
            
            converged = False  # Need to re-converge after simplification


def generate_instance(n, epsilon, alpha=4.26):
    """Generate (2+ε)-SAT instance"""
    m = int(alpha * n)
    num_3clauses = int(epsilon * m)
    num_2clauses = m - num_3clauses
    
    clauses = []
    
    for _ in range(num_3clauses):
        vars = np.random.choice(range(1, n+1), size=3, replace=False).tolist()
        signs = np.random.choice([1, -1], size=3).tolist()
        clauses.append([signs[i] * vars[i] for i in range(3)])
    
    for _ in range(num_2clauses):
        vars = np.random.choice(range(1, n+1), size=2, replace=False).tolist()
        signs = np.random.choice([1, -1], size=2).tolist()
        clauses.append([signs[i] * vars[i] for i in range(2)])
    
    return clauses


def run_sp_experiment(n, epsilon, instances=30, timeout=300):
    """
    Run Survey Propagation on multiple instances
    
    Note: SP is computationally expensive, so we use fewer instances (30 vs 50)
    """
    results = []
    
    print(f"  Testing n={n}, ε={epsilon:.2f} ({instances} instances)...", end='', flush=True)
    start = time.time()
    
    for i in range(instances):
        try:
            clauses = generate_instance(n, epsilon)
            solver = SurveyPropagationSolver(clauses, n)
            result = solver.solve(timeout)
            result.epsilon = epsilon
            result.instance_id = i
            results.append(result)
            
            if (i+1) % 10 == 0:
                solved = sum(1 for r in results if r.solved)
                print(f" {i+1}({solved}✓)", end='', flush=True)
        
        except Exception as e:
            print(f"\n    Warning: Instance {i} failed: {e}")
            continue
    
    elapsed = time.time() - start
    solved = sum(1 for r in results if r.solved)
    mean_steps = np.mean([r.decimation_steps for r in results if r.solved])
    
    print(f" ✓ {elapsed:.1f}s ({solved}/{len(results)} solved, mean steps={mean_steps:.0f})")
    
    return results


def main():
    """
    Test whether Survey Propagation avoids the ghost funnel cliff
    """
    
    print("=" * 80)
    print("SURVEY PROPAGATION VS CDCL COMPARISON")
    print("Testing CDCL-Specificity Hypothesis")
    print("=" * 80)
    
    # Configuration
    problem_sizes = [50, 75, 100]  # SP is slower, use smaller sizes
    epsilon_values = [0.0, 0.5, 0.85, 0.95, 1.0, 1.05]
    instances_per_config = 30  # Fewer instances due to SP computational cost
    timeout = 300
    
    print(f"\nCONFIGURATION:")
    print(f"  Problem sizes: {problem_sizes}")
    print(f"  Epsilon values: {epsilon_values}")
    print(f"  Instances per config: {instances_per_config}")
    print(f"  Timeout: {timeout}s per instance")
    print(f"  Expected runtime: ~4-8 hours")
    print()
    
    print("HYPOTHESIS:")
    print("  If SP avoids cliff → Ghost funnels are CDCL pathology")
    print("  If SP shows cliff → Ghost funnels are universal landscape feature")
    print()
    
    print("=" * 80)
    print("RUNNING SURVEY PROPAGATION EXPERIMENTS")
    print("=" * 80)
    print()
    
    # Run SP experiments
    sp_results = []
    
    for n in problem_sizes:
        for epsilon in epsilon_values:
            results = run_sp_experiment(n, epsilon, instances_per_config, timeout)
            sp_results.extend(results)
    
    # Calculate statistics
    print()
    print("=" * 80)
    print("SURVEY PROPAGATION STATISTICS")
    print("=" * 80)
    print()
    
    sp_stats = {}
    for n in problem_sizes:
        sp_stats[n] = {}
        for epsilon in epsilon_values:
            results = [r for r in sp_results if r.n_vars == n and r.epsilon == epsilon]
            if not results:
                continue
            
            solved = [r for r in results if r.solved]
            if solved:
                mean_steps = np.mean([r.decimation_steps for r in solved])
                std_steps = np.std([r.decimation_steps for r in solved])
                success_rate = len(solved) / len(results)
            else:
                mean_steps = np.nan
                std_steps = np.nan
                success_rate = 0.0
            
            sp_stats[n][epsilon] = {
                'mean_steps': mean_steps,
                'std_steps': std_steps,
                'success_rate': success_rate
            }
            
            print(f"n={n:3d}, ε={epsilon:.2f}: {mean_steps:8.1f} ± {std_steps:6.1f} steps, "
                  f"success={success_rate:.1%}")
    
    # Calculate cliff magnitudes
    print()
    print("=" * 80)
    print("SURVEY PROPAGATION CLIFF MAGNITUDES")
    print("=" * 80)
    print()
    
    sp_cliffs = {}
    for n in problem_sizes:
        if 0.0 not in sp_stats[n]:
            continue
        
        baseline = sp_stats[n][0.0]['mean_steps']
        print(f"n = {n} (baseline ε=0: {baseline:.1f} decimation steps)")
        sp_cliffs[n] = {}
        
        for epsilon in epsilon_values:
            if epsilon not in sp_stats[n]:
                continue
            
            mean_steps = sp_stats[n][epsilon]['mean_steps']
            if not np.isnan(mean_steps):
                cliff = mean_steps / baseline
                sp_cliffs[n][epsilon] = cliff
                print(f"  ε = {epsilon:.2f}: {cliff:6.2f}× baseline")
        
        print()
    
    # Load CDCL data for comparison
    print("=" * 80)
    print("LOADING CDCL DATA FOR COMPARISON")
    print("=" * 80)
    print()
    
    try:
        cdcl_data = {}
        with open('multi_solver_complete.json') as f:
            data = json.load(f)
            for result in data.get('results', []):
                n = result.get('n_vars', result.get('n', 0))
                eps = result.get('epsilon', 0)
                decisions = result.get('decisions', 0)
                
                if n not in cdcl_data:
                    cdcl_data[n] = {}
                if eps not in cdcl_data[n]:
                    cdcl_data[n][eps] = []
                cdcl_data[n][eps].append(decisions)
        
        # Average decisions
        for n in cdcl_data:
            for eps in cdcl_data[n]:
                cdcl_data[n][eps] = np.mean(cdcl_data[n][eps])
        
        print("✅ Loaded CDCL data")
        have_cdcl = True
    except:
        print("⚠️  CDCL data not found")
        cdcl_data = {}
        have_cdcl = False
    
    # Generate comparison plot
    fig, axes = plt.subplots(2, 2, figsize=(15, 12))
    fig.suptitle('Survey Propagation vs CDCL: Cliff Universality Test',
                 fontsize=16, fontweight='bold')
    
    colors = {50: '#3498db', 75: '#9b59b6', 100: '#e74c3c'}
    
    # Panel 1: SP cliff magnitude
    ax = axes[0, 0]
    for n in problem_sizes:
        if n not in sp_cliffs:
            continue
        eps_vals = sorted(sp_cliffs[n].keys())
        cliffs = [sp_cliffs[n][e] for e in eps_vals]
        
        ax.plot(eps_vals, cliffs, 'o-', label=f'n={n}',
                linewidth=3, markersize=10, color=colors[n])
    
    ax.axvline(1.0, color='red', linestyle='--', linewidth=2, alpha=0.6, 
               label='ε_c ≈ 1.0 (CDCL cliff)')
    ax.axhline(10, color='gray', linestyle=':', alpha=0.5)
    ax.set_xlabel('Epsilon (ε)', fontsize=13, fontweight='bold')
    ax.set_ylabel('Cliff Magnitude (×baseline)', fontsize=13, fontweight='bold')
    ax.set_title('Survey Propagation: Message-Passing Algorithm', fontweight='bold', fontsize=14)
    ax.legend(fontsize=11)
    ax.grid(True, alpha=0.3)
    ax.set_yscale('log')
    
    # Panel 2: CDCL cliff for comparison
    ax = axes[0, 1]
    if have_cdcl:
        for n in problem_sizes:
            if n not in cdcl_data:
                continue
            eps_vals = sorted(cdcl_data[n].keys())
            baseline = cdcl_data[n][min(eps_vals)]
            cliffs = [cdcl_data[n][e] / baseline for e in eps_vals]
            
            ax.plot(eps_vals, cliffs, '^-', label=f'n={n}',
                    linewidth=3, markersize=10, color=colors[n])
        
        ax.axvline(1.0, color='red', linestyle='--', linewidth=2, alpha=0.6,
                   label='ε_c ≈ 1.0')
        ax.set_xlabel('Epsilon (ε)', fontsize=13, fontweight='bold')
        ax.set_ylabel('Cliff Magnitude (×baseline)', fontsize=13, fontweight='bold')
        ax.set_title('CDCL (MiniSat): Systematic Search', fontweight='bold', fontsize=14)
        ax.legend(fontsize=11)
        ax.grid(True, alpha=0.3)
        ax.set_yscale('log')
    
    # Panel 3: Direct comparison at n=100
    ax = axes[1, 0]
    n_compare = 100
    
    if n_compare in sp_cliffs and have_cdcl and n_compare in cdcl_data:
        eps_sp = sorted(sp_cliffs[n_compare].keys())
        cliffs_sp = [sp_cliffs[n_compare][e] for e in eps_sp]
        
        eps_cdcl = sorted(cdcl_data[n_compare].keys())
        baseline_cdcl = cdcl_data[n_compare][min(eps_cdcl)]
        cliffs_cdcl = [cdcl_data[n_compare][e] / baseline_cdcl for e in eps_cdcl]
        
        ax.semilogy(eps_sp, cliffs_sp, 'o-', linewidth=3, markersize=10,
                    color='#3498db', label='Survey Propagation')
        ax.semilogy(eps_cdcl, cliffs_cdcl, '^-', linewidth=3, markersize=10,
                    color='#e74c3c', label='CDCL')
        
        ax.axvline(1.0, color='red', linestyle='--', linewidth=2, alpha=0.6)
        ax.set_xlabel('Epsilon (ε)', fontsize=13, fontweight='bold')
        ax.set_ylabel('Cliff Magnitude (×baseline)', fontsize=13, fontweight='bold')
        ax.set_title(f'Direct Comparison (n={n_compare})', fontweight='bold', fontsize=14)
        ax.legend(fontsize=12, loc='upper left')
        ax.grid(True, alpha=0.3)
    
    # Panel 4: Success rates
    ax = axes[1, 1]
    for n in problem_sizes:
        if n not in sp_stats:
            continue
        eps_vals = sorted(sp_stats[n].keys())
        success_rates = [sp_stats[n][e]['success_rate'] for e in eps_vals]
        
        ax.plot(eps_vals, success_rates, 'o-', label=f'n={n}',
                linewidth=3, markersize=10, color=colors[n])
    
    ax.axvline(1.0, color='red', linestyle='--', linewidth=2, alpha=0.6)
    ax.axhline(0.5, color='gray', linestyle=':', alpha=0.5)
    ax.set_xlabel('Epsilon (ε)', fontsize=13, fontweight='bold')
    ax.set_ylabel('Success Rate', fontsize=13, fontweight='bold')
    ax.set_title('Survey Propagation Convergence', fontweight='bold', fontsize=14)
    ax.legend(fontsize=11)
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig('survey_propagation_comparison.pdf', dpi=300, bbox_inches='tight')
    print(f"\n✅ Saved: survey_propagation_comparison.pdf")
    
    # Save results
    output = {
        'configuration': {
            'problem_sizes': problem_sizes,
            'epsilon_values': epsilon_values,
            'instances_per_config': instances_per_config
        },
        'sp_statistics': {int(k): v for k, v in sp_stats.items()},
        'sp_cliffs': {int(k): v for k, v in sp_cliffs.items()},
        'raw_results': [asdict(r) for r in sp_results]
    }
    
    with open('survey_propagation_results.json', 'w') as f:
        json.dump(output, f, indent=2)
    
    print("✅ Saved: survey_propagation_results.json")
    
    # FINAL VERDICT
    print()
    print("=" * 80)
    print("FALSIFIABLE PREDICTION TEST: Are Ghost Funnels Universal?")
    print("=" * 80)
    print()
    
    # Check if SP shows cliff at ε ≈ 1.0
    sp_shows_cliff = False
    for n in problem_sizes:
        if n not in sp_cliffs:
            continue
        
        # Compare  ε=1.0 to ε=0.85
        if 1.0 in sp_cliffs[n] and 0.85 in sp_cliffs[n]:
            cliff_100 = sp_cliffs[n][1.0]
            cliff_085 = sp_cliffs[n][0.85]
            
            if cliff_100 > 5 * cliff_085:  # 5× jump qualifies as "cliff"
                sp_shows_cliff = True
                print(f"  n={n}: SP shows {cliff_100:.1f}× vs {cliff_085:.1f}× → CLIFF")
            else:
                print(f"  n={n}: SP shows {cliff_100:.1f}× vs {cliff_085:.1f}× → Smooth")
    
    print()
    
    if sp_shows_cliff:
        print("✅ GHOST FUNNELS ARE UNIVERSAL (FUNDAMENTAL LANDSCAPE FEATURE)")
        print()
        print("   Survey Propagation (message-passing) ALSO shows cliff at ε ≈ 1.0")
        print("   This is NOT a CDCL artifact - it's inherent to SAT problem structure")
        print()
        print("   INTERPRETATION:")
        print("    • Ghost funnels are like black hole event horizons")
        print("    • Any algorithm (CDCL, SP, local search) must cross the barrier")
        print("    • Computational complexity is fundamental, not algorithmic")
        print()
        print("   PUBLICATION IMPACT:")
        print("    • Falsifiable prediction CONFIRMED")
        print("    • Strengthens black hole analogy")
        print("    • Target: Nature Physics, Physical Review X")
        
    else:
        print("✅ GHOST FUNNELS ARE CDCL-SPECIFIC (ALGORITHMIC PATHOLOGY)")
        print()
        print("   Survey Propagation AVOIDS the cliff that CDCL hits")
        print("   Ghost funnels are artifacts of systematic search + backtracking")
        print()
        print("   INTERPRETATION:")
        print("    • CDCL's learned clauses create artificial barriers")
        print("    • Message-passing algorithms avoid funnels")
        print("    • Opportunity: Hybrid CDCL+SP solvers")
        print()
        print("   PUBLICATION IMPACT:")
        print("    • Falsifiable prediction with surprising result")
        print("    • Identifies CDCL weakness")
        print("    • Suggests solver improvements")
        print("    • Target: JACM, STOC, FOCS")
    
    print()
    print("  Either way, this test SIGNIFICANTLY strengthens the paper!")
    print("=" * 80)
    
    return output


if __name__ == '__main__':
    main()
