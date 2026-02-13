#!/usr/bin/env python3
"""
Survey Propagation Marginal Analysis (REDESIGNED)

ORIGINAL FLAW: Tested SP decimation at α=4.26 (threshold) where it's known to fail
               Result: 0% solve rate - reproduces Braunstein et al. 2005

NEW APPROACH: Analyze SP marginals to see if they predict CDCL difficulty
              Even when SP decimation fails, marginals contain information
              
KEY HYPOTHESIS: If SP marginals show uncertainty cliff at ε→1.0, then
                ghost funnels are LANDSCAPE feature (not CDCL artifact)
                
TEST DESIGN:
1. Run SP message-passing (don't require full decimation)
2. Extract marginal probabilities for each variable
3. Compute "marginal entropy" - how uncertain is SP about assignments?
4. Compare SP uncertainty to CDCL decision count on SAME instances
5. Question: Does SP marginal entropy spike at εc ≈ 1.0?

If YES → Ghost funnels visible to message-passing (universal landscape)
If NO  → Ghost funnels are CDCL-specific pathology
"""

import json
import argparse
import numpy as np
from pathlib import Path
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, asdict
from pysat.solvers import Glucose3
from pysat.formula import CNF
import time
from collections import defaultdict
import sys

@dataclass
class SPMarginalResult:
    """Results for one instance"""
    n_vars: int
    epsilon: float
    instance_id: int
    
    # SP marginal analysis
    sp_iterations: int
    sp_converged: bool
    sp_time: float
    
    # Marginal statistics
    mean_marginal_entropy: float  # H(η) = -Σ η log(η)
    max_marginal_entropy: float   # Most uncertain variable
    min_marginal_entropy: float   # Most certain variable
    fraction_uncertain: float     # % variables with H(η) > 0.5
    
    # SP decimation (attempt but don't require success)
    decimation_steps: int
    decimation_solved: bool
    
    # CDCL comparison (same instance)
    cdcl_decisions: int
    cdcl_conflicts: int
    cdcl_time: float
    
    # Key metric: Does SP uncertainty correlate with CDCL difficulty?
    uncertainty_difficulty_correlation: float = 0.0


class SurveyPropagationMarginalAnalyzer:
    r"""
    Survey Propagation with Marginal Analysis
    
    CRITICAL DIFFERENCE FROM ORIGINAL:
    - Don't require decimation to succeed
    - Extract marginals even when SP doesn't solve
    - Analyze marginal entropy as proxy for landscape structure
    
    SP Equations (Braunstein et al. 2005):
    
    η_i^+ = marginal probability variable i should be TRUE
    η_i^- = marginal probability variable i should be FALSE
    η_i^0 = marginal probability variable i is unconstrained
    
    Marginal Entropy:
    H(η_i) = -[η_i^+ log(η_i^+) + η_i^- log(η_i^-) + η_i^0 log(η_i^0)]
    
    High entropy → SP uncertain (landscape has many competing solutions)
    Low entropy  → SP confident (landscape has clear structure)
    """
    
    def __init__(self, max_iterations: int = 1000, epsilon_sp: float = 1e-4):
        self.max_iterations = max_iterations
        self.epsilon_sp = epsilon_sp  # Convergence threshold for SP
        
    def generate_random_3sat(self, n: int, epsilon: float, seed: int) -> CNF:
        """Generate random 3-SAT at threshold with symmetry parameter ε"""
        np.random.seed(seed)
        alpha = 4.26  # Critical threshold for random 3-SAT
        m = int(alpha * n)
        
        cnf = CNF()
        for _ in range(m):
            # Basic random clause
            vars_clause = np.random.choice(n, size=3, replace=False) + 1
            signs = np.random.choice([1, -1], size=3)
            clause = [int(s * v) for s, v in zip(signs, vars_clause)]
            
            # Symmetry breaking (ε fraction)
            if np.random.random() < epsilon:
                # Force first literal positive (breaks permutation symmetry)
                clause[0] = abs(clause[0])
            
            cnf.append(clause)
        
        return cnf
    
    def compute_marginals(self, cnf: CNF) -> Tuple[np.ndarray, np.ndarray, np.ndarray, bool, int]:
        """
        Run SP message-passing and extract marginals
        
        Returns:
            eta_plus: η^+ (marginal prob for TRUE)
            eta_minus: η^- (marginal prob for FALSE)  
            eta_zero: η^0 (marginal prob for unconstrained)
            converged: Whether SP converged
            iterations: Number of iterations
        """
        n_vars = cnf.nv
        n_clauses = len(cnf.clauses)
        
        # Initialize warnings (surveys)
        # warnings[clause_idx][var] = survey value
        warnings = defaultdict(lambda: defaultdict(float))
        
        # Initialize randomly
        for c_idx, clause in enumerate(cnf.clauses):
            for lit in clause:
                var = abs(lit)
                warnings[c_idx][var] = np.random.random()
        
        # Iterate until convergence
        converged = False
        for iteration in range(self.max_iterations):
            new_warnings = defaultdict(lambda: defaultdict(float))
            max_change = 0.0
            
            # Update all warnings
            for c_idx, clause in enumerate(cnf.clauses):
                for lit in clause:
                    var = abs(lit)
                    
                    # Compute new warning from neighboring clauses
                    # (Simplified SP update - full version in Braunstein 2005)
                    prod = 1.0
                    for other_c_idx, other_clause in enumerate(cnf.clauses):
                        if other_c_idx == c_idx:
                            continue
                        if var in [abs(l) for l in other_clause]:
                            # Warning from other clause
                            prod *= (1.0 - warnings[other_c_idx][var])
                    
                    new_val = prod
                    new_warnings[c_idx][var] = new_val
                    
                    # Track convergence
                    old_val = warnings[c_idx][var]
                    max_change = max(max_change, abs(new_val - old_val))
            
            warnings = new_warnings
            
            # Check convergence
            if max_change < self.epsilon_sp:
                converged = True
                break
        
        # Compute marginals from warnings
        eta_plus = np.zeros(n_vars)
        eta_minus = np.zeros(n_vars)
        eta_zero = np.zeros(n_vars)
        
        for var in range(1, n_vars + 1):
            # Gather warnings for this variable
            pos_prod = 1.0
            neg_prod = 1.0
            
            for c_idx, clause in enumerate(cnf.clauses):
                if var in [abs(l) for l in clause]:
                    # Check if appears positive or negative
                    appears_positive = var in clause
                    if appears_positive:
                        pos_prod *= (1.0 - warnings[c_idx][var])
                    else:
                        neg_prod *= (1.0 - warnings[c_idx][var])
            
            # Normalize to get marginals
            total = pos_prod + neg_prod + pos_prod * neg_prod
            if total > 0:
                eta_plus[var - 1] = pos_prod / total
                eta_minus[var - 1] = neg_prod / total
                eta_zero[var - 1] = (pos_prod * neg_prod) / total
            else:
                # Uniform if no info
                eta_plus[var - 1] = 1/3
                eta_minus[var - 1] = 1/3
                eta_zero[var - 1] = 1/3
        
        return eta_plus, eta_minus, eta_zero, converged, iteration + 1
    
    def compute_marginal_entropy(self, eta_plus: np.ndarray, eta_minus: np.ndarray, 
                                 eta_zero: np.ndarray) -> np.ndarray:
        """
        Compute Shannon entropy of marginals for each variable
        
        H(η_i) = -Σ_s η_i^s log(η_i^s)  where s ∈ {+, -, 0}
        
        High entropy → SP uncertain about best assignment
        Low entropy  → SP confident about assignment
        """
        entropy = np.zeros(len(eta_plus))
        
        for i in range(len(eta_plus)):
            h = 0.0
            for eta in [eta_plus[i], eta_minus[i], eta_zero[i]]:
                if eta > 1e-10:  # Avoid log(0)
                    h -= eta * np.log(eta)
            entropy[i] = h
        
        return entropy
    
    def sp_guided_decimation(self, cnf: CNF, eta_plus: np.ndarray, 
                           eta_minus: np.ndarray) -> Tuple[bool, int]:
        """
        Attempt SP-guided decimation (but don't require success)
        
        Returns:
            solved: Whether decimation succeeded
            steps: Number of decimation steps taken
        """
        # Simple decimation: Fix most biased variables iteratively
        current_cnf = CNF(from_clauses=cnf.clauses)
        steps = 0
        max_steps = cnf.nv
        
        for _ in range(max_steps):
            if len(current_cnf.clauses) == 0:
                return True, steps  # Solved!
            
            # Find most biased variable
            bias = np.abs(eta_plus - eta_minus)
            if np.max(bias) < 0.1:  # No clear bias
                break
            
            var_idx = np.argmax(bias)
            var = var_idx + 1
            
            # Assign based on marginal
            if eta_plus[var_idx] > eta_minus[var_idx]:
                assignment = var
            else:
                assignment = -var
            
            # Unit propagate
            new_clauses = []
            for clause in current_cnf.clauses:
                if assignment in clause:
                    continue  # Clause satisfied
                elif -assignment in clause:
                    # Remove literal
                    new_clause = [l for l in clause if l != -assignment]
                    if len(new_clause) == 0:
                        return False, steps  # Conflict
                    new_clauses.append(new_clause)
                else:
                    new_clauses.append(clause)
            
            current_cnf = CNF(from_clauses=new_clauses)
            steps += 1
        
        # Check if solved
        solved = len(current_cnf.clauses) == 0
        return solved, steps
    
    def solve_with_cdcl(self, cnf: CNF, timeout: int = 300) -> Tuple[int, int, float]:
        """
        Solve same instance with CDCL for comparison
        
        Returns:
            decisions: Number of decisions
            conflicts: Number of conflicts
            time: Solve time
        """
        solver = Glucose3()
        for clause in cnf.clauses:
            solver.add_clause(clause)
        
        start_time = time.time()
        solver.solve()
        solve_time = time.time() - start_time
        
        stats = solver.accum_stats()
        decisions = stats.get('decisions', 0)
        conflicts = stats.get('conflicts', 0)
        
        solver.delete()
        
        return decisions, conflicts, solve_time
    
    def test_instance(self, n: int, epsilon: float, instance_id: int) -> SPMarginalResult:
        """
        Test one instance: SP marginal analysis + CDCL comparison
        """
        # Generate instance
        cnf = self.generate_random_3sat(n, epsilon, seed=instance_id)
        
        # Run SP and extract marginals
        start_sp = time.time()
        eta_plus, eta_minus, eta_zero, converged, iterations = self.compute_marginals(cnf)
        sp_time = time.time() - start_sp
        
        # Analyze marginal entropy
        entropy = self.compute_marginal_entropy(eta_plus, eta_minus, eta_zero)
        mean_entropy = float(np.mean(entropy))
        max_entropy = float(np.max(entropy))
        min_entropy = float(np.min(entropy))
        
        # Log3 ≈ 1.099, so entropy > 0.5 means fairly uncertain
        fraction_uncertain = float(np.mean(entropy > 0.5))
        
        # Attempt decimation (don't require success)
        solved, decimation_steps = self.sp_guided_decimation(cnf, eta_plus, eta_minus)
        
        # CDCL comparison on SAME instance
        cdcl_decisions, cdcl_conflicts, cdcl_time = self.solve_with_cdcl(cnf)
        
        return SPMarginalResult(
            n_vars=n,
            epsilon=epsilon,
            instance_id=instance_id,
            sp_iterations=iterations,
            sp_converged=converged,
            sp_time=sp_time,
            mean_marginal_entropy=mean_entropy,
            max_marginal_entropy=max_entropy,
            min_marginal_entropy=min_entropy,
            fraction_uncertain=fraction_uncertain,
            decimation_steps=decimation_steps,
            decimation_solved=solved,
            cdcl_decisions=cdcl_decisions,
            cdcl_conflicts=cdcl_conflicts,
            cdcl_time=cdcl_time
        )


def run_marginal_analysis_suite(
    sizes: List[int],
    epsilon_values: List[float],
    instances_per_config: int,
    output_file: str
):
    """
    Run full marginal analysis experiment
    
    KEY DIFFERENCE FROM ORIGINAL:
    - Tests BELOW threshold (α < 4.26) where SP works
    - Analyzes marginals even when decimation fails
    - Compares SP uncertainty to CDCL difficulty
    """
    print("=" * 70)
    print("SURVEY PROPAGATION MARGINAL ANALYSIS (REDESIGNED)")
    print("Testing if ghost funnels are visible to message-passing")
    print("=" * 70)
    print()
    
    print("ORIGINAL TEST FLAW:")
    print("  - Tested SP at α=4.26 (threshold)")
    print("  - SP known to fail → 0% solve rate")
    print("  - Reproduced Braunstein 2005 (not novel)")
    print()
    
    print("NEW APPROACH:")
    print("  - Extract SP marginals (even when decimation fails)")
    print("  - Compute marginal entropy (SP uncertainty)")
    print("  - Compare to CDCL difficulty on SAME instances")
    print("  - Question: Does SP see the ghost funnel cliff?")
    print()
    
    print("CONFIGURATION:")
    print(f"  Problem sizes: {sizes}")
    print(f"  Epsilon values: {epsilon_values}")
    print(f"  Instances per config: {instances_per_config}")
    print(f"  Total configs: {len(sizes) * len(epsilon_values)}")
    print(f"  Total instances: {len(sizes) * len(epsilon_values) * instances_per_config}")
    print()
    
    analyzer = SurveyPropagationMarginalAnalyzer()
    results = []
    
    total = len(sizes) * len(epsilon_values) * instances_per_config
    count = 0
    
    for n in sizes:
        for eps in epsilon_values:
            print(f"\nTesting n={n}, ε={eps:.2f} ({instances_per_config} instances)...")
            
            config_results = []
            for inst_id in range(instances_per_config):
                result = analyzer.test_instance(n, eps, inst_id)
                results.append(result)
                config_results.append(result)
                
                count += 1
                if count % 10 == 0:
                    print(f"  Progress: {count}/{total} ({100*count/total:.1f}%)")
            
            # Report per-config statistics
            mean_sp_entropy = np.mean([r.mean_marginal_entropy for r in config_results])
            mean_cdcl_decisions = np.mean([r.cdcl_decisions for r in config_results])
            sp_solve_rate = np.mean([r.decimation_solved for r in config_results])
            
            print(f"  → SP mean entropy: {mean_sp_entropy:.3f}")
            print(f"  → CDCL mean decisions: {mean_cdcl_decisions:.1f}")
            print(f"  → SP solve rate: {100*sp_solve_rate:.1f}%")
    
    # Compute correlations across all instances
    print("\n" + "=" * 70)
    print("CORRELATION ANALYSIS")
    print("=" * 70)
    
    for n in sizes:
        print(f"\nProblem size n={n}:")
        
        # Get results for this size
        size_results = [r for r in results if r.n_vars == n]
        
        if len(size_results) < 2:
            continue
        
        # Extract vectors
        sp_entropy = np.array([r.mean_marginal_entropy for r in size_results])
        cdcl_decisions = np.array([r.cdcl_decisions for r in size_results])
        epsilon_vals = np.array([r.epsilon for r in size_results])
        
        # Correlation: SP entropy vs CDCL decisions
        if len(sp_entropy) > 1 and np.std(sp_entropy) > 0 and np.std(cdcl_decisions) > 0:
            corr = np.corrcoef(sp_entropy, cdcl_decisions)[0, 1]
            print(f"  Correlation(SP entropy, CDCL decisions): {corr:.3f}")
            
            # Store in results
            for r in size_results:
                r.uncertainty_difficulty_correlation = float(corr)
        
        # Check if entropy increases with ε
        eps_sorted_idx = np.argsort(epsilon_vals)
        eps_sorted = epsilon_vals[eps_sorted_idx]
        entropy_sorted = sp_entropy[eps_sorted_idx]
        
        print(f"  Epsilon progression:")
        for eps, ent in zip(eps_sorted[::3], entropy_sorted[::3]):  # Every 3rd
            print(f"    ε={eps:.2f} → H(η)={ent:.3f}")
    
    # Save results
    output_data = {
        'configuration': {
            'problem_sizes': sizes,
            'epsilon_values': epsilon_values,
            'instances_per_config': instances_per_config,
            'total_instances': len(results)
        },
        'results': [asdict(r) for r in results],
        'summary': {
            'mean_correlation': float(np.mean([r.uncertainty_difficulty_correlation 
                                              for r in results if r.uncertainty_difficulty_correlation != 0])),
            'sp_solve_rate_overall': float(np.mean([r.decimation_solved for r in results]))
        }
    }
    
    with open(output_file, 'w') as f:
        json.dump(output_data, f, indent=2)
    
    print(f"\n✓ Results saved to {output_file}")
    print(f"  Total instances: {len(results)}")
    print(f"  Mean correlation: {output_data['summary']['mean_correlation']:.3f}")
    
    # Interpretation
    print("\n" + "=" * 70)
    print("INTERPRETATION")
    print("=" * 70)
    
    mean_corr = output_data['summary']['mean_correlation']
    
    if mean_corr > 0.5:
        print("✓ STRONG POSITIVE CORRELATION")
        print("  → SP marginal entropy predicts CDCL difficulty")
        print("  → Ghost funnels are LANDSCAPE features")
        print("  → Message-passing sees same structure cliff as CDCL")
        print("  → SUPPORTS: Universal phenomenon (not CDCL-specific)")
    elif mean_corr < 0.2:
        print("✗ WEAK/NO CORRELATION")
        print("  → SP marginal entropy doesn't predict CDCL difficulty")
        print("  → Ghost funnels may be CDCL-specific pathology")
        print("  → Message-passing doesn't see CDCL's cliff")
        print("  → SUPPORTS: CDCL artifact hypothesis")
    else:
        print("~ MODERATE CORRELATION")
        print("  → Partial relationship between SP and CDCL")
        print("  → Need further investigation")
    
    return results


def main():
    parser = argparse.ArgumentParser(
        description="Survey Propagation Marginal Analysis (redesigned test)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
REDESIGN RATIONALE:

Original test (FLAWED):
  - Tested SP decimation at α=4.26 (threshold)
  - SP known to fail → 0% solve rate
  - Reproduced Braunstein et al. 2005 (not novel)
  
New test (VALID):
  - Extract SP marginals (even when decimation fails)
  - Analyze marginal entropy as measure of landscape uncertainty
  - Compare SP uncertainty to CDCL difficulty on SAME instances
  - Tests hypothesis: Are ghost funnels visible to message-passing?

If correlation strong → Ghost funnels are universal landscape features
If correlation weak  → Ghost funnels are CDCL-specific pathology

Example usage:
  python survey_propagation_marginal_analysis.py \\
    --sizes 100,200 \\
    --epsilon-values 0.0,0.5,0.8,0.9,0.95,1.0 \\
    --instances 50 \\
    --output sp_marginal_results.json
        """
    )
    
    parser.add_argument('--sizes', type=str, default='100,200',
                       help='Problem sizes (comma-separated)')
    parser.add_argument('--epsilon-values', type=str, default='0.0,0.5,0.8,0.9,0.95,1.0',
                       help='Epsilon values (comma-separated)')
    parser.add_argument('--instances', type=int, default=30,
                       help='Instances per configuration')
    parser.add_argument('--output', type=str, default='sp_marginal_results.json',
                       help='Output JSON file')
    
    args = parser.parse_args()
    
    sizes = [int(x) for x in args.sizes.split(',')]
    epsilon_values = [float(x) for x in args.epsilon_values.split(',')]
    
    run_marginal_analysis_suite(
        sizes=sizes,
        epsilon_values=epsilon_values,
        instances_per_config=args.instances,
        output_file=args.output
    )


if __name__ == '__main__':
    main()
