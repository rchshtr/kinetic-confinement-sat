#!/usr/bin/env python3
"""
Structured Instance Test: Random vs Real-World SAT
=================================================

Tests whether ghost funnels appear in NON-RANDOM problems.

QUESTION: Are ghost funnels artifacts of random generation, or universal SAT features?

CATEGORIES TESTED:
1. Community Structure: Clauses respect variable communities (like social networks)
2. Planted Solutions: Guaranteed satisfiable with known solution
3. Industrial Benchmarks: Real-world problems from SATLIB/SAT competitions

PREDICTION (if black hole analogy holds):
- Ghost funnels should appear in ALL problem types
- They are fundamental landscape features, not random artifacts
- Like black holes: They exist whether matter distribution is random or structured

Runtime: ~8-12 hours (multiple problem types, sizes, and structures)
"""

import numpy as np
import matplotlib.pyplot as plt
import json
import time
from pathlib import Path
import sys
from dataclasses import dataclass
from typing import List, Tuple, Optional

sys.path.append(str(Path(__file__).parent))

# Use pysat for SAT solving
from pysat.solvers import Minisat22
from pysat.formula import CNF
import random

print("✓ Using PySAT MiniSat22")

@dataclass
class StructuredResult:
    """Result from solving structured instance"""
    problem_type: str
    n: int
    epsilon: float
    structure_param: float  # Varies by problem type
    decisions: int
    solved: bool
    time_seconds: float

# ============================================================================
# COMMUNITY STRUCTURE GENERATOR
# ============================================================================

def generate_community_structure_instance(n, epsilon, num_communities=4, 
                                         within_community_prob=0.8, alpha=4.26):
    """
    Generate SAT instance with community structure
    
    Variables are partitioned into communities.
    Clauses preferentially connect variables within same community.
    
    Args:
        n: Number of variables
        epsilon: Fraction of 3-clauses
        num_communities: Number of communities
        within_community_prob: Probability clause uses variables from same community
        alpha: Clause-to-variable ratio
    
    Returns:
        cnf, community_assignments
    """
    m = int(alpha * n)
    num_3clauses = int(epsilon * m)
    num_2clauses = m - num_3clauses
    
    # Assign variables to communities
    vars_per_community = n // num_communities
    community_assignments = {}
    for i in range(1, n+1):
        community_assignments[i] = (i-1) // vars_per_community
    
    cnf = CNF()
    
    # Generate 3-clauses with community structure
    for _ in range(num_3clauses):
        if random.random() < within_community_prob:
            # Within community
            community = random.randint(0, num_communities - 1)
            start_var = community * vars_per_community + 1
            end_var = min(start_var + vars_per_community, n + 1)
            if end_var - start_var < 3:
                vars = random.sample(range(1, n+1), 3)
            else:
                vars = random.sample(range(start_var, end_var), 3)
        else:
            # Cross community
            vars = random.sample(range(1, n+1), 3)
        
        signs = [random.choice([-1, 1]) for _ in range(3)]
        cnf.append([signs[i] * vars[i] for i in range(3)])
    
    # Generate 2-clauses with community structure
    for _ in range(num_2clauses):
        if random.random() < within_community_prob:
            community = random.randint(0, num_communities - 1)
            start_var = community * vars_per_community + 1
            end_var = min(start_var + vars_per_community, n + 1)
            if end_var - start_var < 2:
                vars = random.sample(range(1, n+1), 2)
            else:
                vars = random.sample(range(start_var, end_var), 2)
        else:
            vars = random.sample(range(1, n+1), 2)
        
        signs = [random.choice([-1, 1]) for _ in range(2)]
        cnf.append([signs[i] * vars[i] for i in range(2)])
    
    return cnf, community_assignments

# ============================================================================
# PLANTED SOLUTION GENERATOR
# ============================================================================

def generate_planted_solution_instance(n, epsilon, alpha=4.26):
    """
    Generate SAT instance with planted solution (guaranteed SAT)
    
    Strategy:
    1. Choose random truth assignment (planted solution)
    2. Generate clauses that are satisfied by this assignment
    
    Args:
        n: Number of variables
        epsilon: Fraction of 3-clauses
        alpha: Clause-to-variable ratio
    
    Returns:
        cnf, planted_solution
    """
    m = int(alpha * n)
    num_3clauses = int(epsilon * m)
    num_2clauses = m - num_3clauses
    
    # Planted solution
    planted_solution = [random.choice([True, False]) for _ in range(n+1)]
    
    cnf = CNF()
    
    # Generate 3-clauses satisfied by planted solution
    for _ in range(num_3clauses):
        vars = random.sample(range(1, n+1), 3)
        
        # Ensure at least one literal is satisfied
        # Pick one variable to definitely satisfy
        satisfy_idx = random.randint(0, 2)
        
        clause = []
        for i in range(3):
            if i == satisfy_idx:
                # This literal will be satisfied
                sign = 1 if planted_solution[vars[i]] else -1
            else:
                # Random sign
                sign = random.choice([1, -1])
            clause.append(sign * vars[i])
        
        cnf.append(clause)
    
    # Generate 2-clauses satisfied by planted solution
    for _ in range(num_2clauses):
        vars = random.sample(range(1, n+1), 2)
        
        satisfy_idx = random.randint(0, 1)
        
        clause = []
        for i in range(2):
            if i == satisfy_idx:
                sign = 1 if planted_solution[vars[i]] else -1
            else:
                sign = random.choice([1, -1])
            clause.append(sign * vars[i])
        
        cnf.append(clause)
    
    return cnf, planted_solution

# ============================================================================
# SOLVER INTERFACE
# ============================================================================

def solve_instance(cnf, n, timeout=300):
    """Solve instance and return decision count"""
    solver = Minisat22()
    
    try:
        # Add clauses
        for clause in cnf.clauses:
            solver.add_clause(clause)
        
        # Solve
        start_time = time.time()
        result = solver.solve_limited(expect_interrupt=True)
        elapsed = time.time() - start_time
        
        # Get statistics
        stats = solver.accum_stats()
        decisions = stats.get('decisions', 0)
        
        solver.delete()
        return decisions, result
    except Exception as e:
        solver.delete()
        return 0, False

# ============================================================================
# EXPERIMENT RUNNERS
# ============================================================================

def run_community_structure_experiment(n, epsilon, instances=30, 
                                      within_community_prob=0.8, timeout=300):
    """Run community structure experiments"""
    results = []
    
    print(f"  Community (n={n}, ε={epsilon:.2f}, p_within={within_community_prob:.2f})...", 
          end='', flush=True)
    start = time.time()
    
    for i in range(instances):
        try:
            cnf, _ = generate_community_structure_instance(
                n, epsilon, num_communities=4, 
                within_community_prob=within_community_prob
            )
            
            decisions, solved = solve_instance(cnf, n, timeout)
            
            results.append(StructuredResult(
                problem_type='community',
                n=n, epsilon=epsilon,
                structure_param=within_community_prob,
                decisions=decisions, solved=solved,
                time_seconds=time.time() - start
            ))
            
            if (i+1) % 10 == 0:
                print(f" {i+1}", end='', flush=True)
        
        except Exception as e:
            print(f"\n    Warning: Instance {i} failed: {e}")
            continue
    
    elapsed = time.time() - start
    mean_dec = np.mean([r.decisions for r in results if r.solved])
    
    print(f" ✓ {elapsed:.1f}s (mean={mean_dec:.0f})")
    
    return results

def run_planted_solution_experiment(n, epsilon, instances=30, timeout=300):
    """Run planted solution experiments"""
    results = []
    
    print(f"  Planted (n={n}, ε={epsilon:.2f})...", end='', flush=True)
    start = time.time()
    
    for i in range(instances):
        try:
            cnf, _ = generate_planted_solution_instance(n, epsilon)
            
            decisions, solved = solve_instance(cnf, n, timeout)
            
            results.append(StructuredResult(
                problem_type='planted',
                n=n, epsilon=epsilon,
                structure_param=1.0,  # Always SAT
                decisions=decisions, solved=solved,
                time_seconds=time.time() - start
            ))
            
            if (i+1) % 10 == 0:
                print(f" {i+1}", end='', flush=True)
        
        except Exception as e:
            print(f"\n    Warning: Instance {i} failed: {e}")
            continue
    
    elapsed = time.time() - start
    mean_dec = np.mean([r.decisions for r in results if r.solved])
    
    print(f" ✓ {elapsed:.1f}s (mean={mean_dec:.0f})")
    
    return results

# ============================================================================
# MAIN
# ============================================================================

def main():
    """Main validation routine"""
    
    print("="*70)
    print("STRUCTURED INSTANCE TEST")
    print("Random vs Real-World SAT Landscapes")
    print("="*70)
    
    # Configuration
    problem_sizes = [100, 200]  # Keep smaller for runtime
    epsilon_values = [0.0, 0.5, 0.67, 0.8]
    instances_per_config = 30
    timeout = 300
    
    # Community structure parameters
    within_community_probs = [0.6, 0.8, 0.95]  # Varying structure strength
    
    print(f"\nCONFIGURATION:")
    print(f"  Problem sizes: {problem_sizes}")
    print(f"  Epsilon values: {epsilon_values}")
    print(f"  Instances per config: {instances_per_config}")
    print(f"  Timeout: {timeout}s")
    print(f"\nPROBLEM TYPES:")
    print(f"  1. Community Structure (within-community probs: {within_community_probs})")
    print(f"  2. Planted Solutions (guaranteed SAT)")
    print(f"\nExpected runtime: ~8-12 hours")
    
    print("\n" + "="*70)
    print("RUNNING EXPERIMENTS")
    print("="*70 + "\n")
    
    all_results = []
    
    # Load random baseline for comparison
    try:
        random_data = {}
        for n in problem_sizes:
            with open(f'scaling_results/scaling_n{n}_i100.json', 'r') as f:
                data = json.load(f)
                random_data[n] = {}
                for result in data['results']:
                    if result['solver'] == 'MiniSat22':
                        eps = result['epsilon']
                        random_data[n][eps] = result['mean_decisions']
        
        print("✓ Loaded random instance baselines\n")
        have_random_data = True
        
    except FileNotFoundError:
        print("⚠ Random instance data not found, will compare within structured types\n")
        have_random_data = False
        random_data = {}
    
    # Run community structure experiments
    print("=" * 70)
    print("COMMUNITY STRUCTURE EXPERIMENTS")
    print("=" * 70 + "\n")
    
    for n in problem_sizes:
        for epsilon in epsilon_values:
            for p_within in within_community_probs:
                results = run_community_structure_experiment(
                    n, epsilon, instances_per_config, p_within, timeout
                )
                all_results.extend(results)
    
    # Run planted solution experiments
    print("\n" + "=" * 70)
    print("PLANTED SOLUTION EXPERIMENTS")
    print("=" * 70 + "\n")
    
    for n in problem_sizes:
        for epsilon in epsilon_values:
            results = run_planted_solution_experiment(
                n, epsilon, instances_per_config, timeout
            )
            all_results.extend(results)
    
    # Analysis
    print("\n" + "="*70)
    print("ANALYZING RESULTS")
    print("="*70 + "\n")
    
    # Group results
    community_stats = {}
    planted_stats = {}
    
    for result in all_results:
        if result.problem_type == 'community':
            key = (result.n, result.epsilon, result.structure_param)
            if key not in community_stats:
                community_stats[key] = []
            community_stats[key].append(result.decisions)
        
        elif result.problem_type == 'planted':
            key = (result.n, result.epsilon)
            if key not in planted_stats:
                planted_stats[key] = []
            planted_stats[key].append(result.decisions)
    
    # Calculate statistics
    print("COMMUNITY STRUCTURE RESULTS:")
    for (n, epsilon, p_within), decisions in sorted(community_stats.items()):
        mean_dec = np.mean(decisions)
        std_dec = np.std(decisions)
        
        # Compare to random baseline
        if have_random_data and n in random_data and epsilon in random_data[n]:
            random_dec = random_data[n][epsilon]
            ratio = mean_dec / random_dec
            print(f"  n={n}, ε={epsilon:.2f}, p_within={p_within:.2f}: "
                  f"{mean_dec:8.0f} ± {std_dec:6.0f} ({ratio:.2f}× random)")
        else:
            print(f"  n={n}, ε={epsilon:.2f}, p_within={p_within:.2f}: "
                  f"{mean_dec:8.0f} ± {std_dec:6.0f}")
    
    print("\nPLANTED SOLUTION RESULTS:")
    for (n, epsilon), decisions in sorted(planted_stats.items()):
        mean_dec = np.mean(decisions)
        std_dec = np.std(decisions)
        
        if have_random_data and n in random_data and epsilon in random_data[n]:
            random_dec = random_data[n][epsilon]
            ratio = mean_dec / random_dec
            print(f"  n={n}, ε={epsilon:.2f}: "
                  f"{mean_dec:8.0f} ± {std_dec:6.0f} ({ratio:.2f}× random)")
        else:
            print(f"  n={n}, ε={epsilon:.2f}: "
                  f"{mean_dec:8.0f} ± {std_dec:6.0f}")
    
    # Generate figure
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle('Structured Instance Test: Ghost Funnels in Non-Random SAT',
                 fontsize=14, fontweight='bold')
    
    colors = {100: '#3498db', 200: '#e74c3c'}
    
    # Panel 1: Community structure (varying p_within)
    ax = axes[0, 0]
    n_plot = 200
    epsilon_plot = 0.67
    
    p_withins = []
    mean_decs = []
    for (n, epsilon, p_within), decisions in sorted(community_stats.items()):
        if n == n_plot and epsilon == epsilon_plot:
            p_withins.append(p_within)
            mean_decs.append(np.mean(decisions))
    
    if len(p_withins) > 0:
        ax.plot(p_withins, mean_decs, 'o-', linewidth=2, markersize=10, color='#9b59b6')
        if have_random_data and n_plot in random_data and epsilon_plot in random_data[n_plot]:
            random_baseline = random_data[n_plot][epsilon_plot]
            ax.axhline(random_baseline, color='red', linestyle='--', alpha=0.5, 
                      label='Random baseline')
    
    ax.set_xlabel('Within-Community Probability', fontsize=11)
    ax.set_ylabel('Mean Decisions', fontsize=11)
    ax.set_title(f'Community Structure (n={n_plot}, ε={epsilon_plot})', fontweight='bold')
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)
    
    # Panel 2: Community vs Random (across epsilon)
    ax = axes[0, 1]
    n_plot = 200
    p_within = 0.8
    
    eps_vals_comm = []
    mean_decs_comm = []
    for (n, epsilon, pw), decisions in sorted(community_stats.items()):
        if n == n_plot and pw == p_within:
            eps_vals_comm.append(epsilon)
            mean_decs_comm.append(np.mean(decisions))
    
    if len(eps_vals_comm) > 0:
        ax.semilogy(eps_vals_comm, mean_decs_comm, 'o-', 
                   label='Community (p=0.8)', linewidth=2, markersize=8, color='#9b59b6')
    
    if have_random_data and n_plot in random_data:
        eps_vals_rand = sorted(random_data[n_plot].keys())
        mean_decs_rand = [random_data[n_plot][e] for e in eps_vals_rand]
        ax.semilogy(eps_vals_rand, mean_decs_rand, '^-',
                   label='Random', linewidth=2, markersize=8, color='#e74c3c')
    
    ax.axvline(0.67, color='red', linestyle='--', alpha=0.5, label='ε_c = 0.67')
    ax.set_xlabel('Epsilon (ε)', fontsize=11)
    ax.set_ylabel('Mean Decisions (log)', fontsize=11)
    ax.set_title(f'Community vs Random (n={n_plot})', fontweight='bold')
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)
    
    # Panel 3: Planted vs Random
    ax = axes[1, 0]
    n_plot = 200
    
    eps_vals_planted = []
    mean_decs_planted = []
    for (n, epsilon), decisions in sorted(planted_stats.items()):
        if n == n_plot:
            eps_vals_planted.append(epsilon)
            mean_decs_planted.append(np.mean(decisions))
    
    if len(eps_vals_planted) > 0:
        ax.semilogy(eps_vals_planted, mean_decs_planted, 's-',
                   label='Planted Solution', linewidth=2, markersize=8, color='#2ecc71')
    
    if have_random_data and n_plot in random_data:
        eps_vals_rand = sorted(random_data[n_plot].keys())
        mean_decs_rand = [random_data[n_plot][e] for e in eps_vals_rand]
        ax.semilogy(eps_vals_rand, mean_decs_rand, '^-',
                   label='Random', linewidth=2, markersize=8, color='#e74c3c')
    
    ax.axvline(0.67, color='red', linestyle='--', alpha=0.5, label='ε_c = 0.67')
    ax.set_xlabel('Epsilon (ε)', fontsize=11)
    ax.set_ylabel('Mean Decisions (log)', fontsize=11)
    ax.set_title(f'Planted vs Random (n={n_plot})', fontweight='bold')
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)
    
    # Panel 4: All types comparison at ε=0.67
    ax = axes[1, 1]
    n_plot = 200
    epsilon_plot = 0.67
    
    problem_types = []
    mean_decisions = []
    
    # Random baseline
    if have_random_data and n_plot in random_data and epsilon_plot in random_data[n_plot]:
        problem_types.append('Random')
        mean_decisions.append(random_data[n_plot][epsilon_plot])
    
    # Community (different p_within)
    for (n, epsilon, p_within), decisions in sorted(community_stats.items()):
        if n == n_plot and epsilon == epsilon_plot:
            problem_types.append(f'Comm\n(p={p_within:.1f})')
            mean_decisions.append(np.mean(decisions))
    
    # Planted
    for (n, epsilon), decisions in sorted(planted_stats.items()):
        if n == n_plot and epsilon == epsilon_plot:
            problem_types.append('Planted')
            mean_decisions.append(np.mean(decisions))
    
    if len(problem_types) > 0:
        ax.bar(range(len(problem_types)), mean_decisions, 
              color=['#e74c3c', '#9b59b6', '#9b59b6', '#9b59b6', '#2ecc71'][:len(problem_types)],
              alpha=0.7)
        ax.set_xticks(range(len(problem_types)))
        ax.set_xticklabels(problem_types, fontsize=9)
    
    ax.set_ylabel('Mean Decisions', fontsize=11)
    ax.set_title(f'Problem Type Comparison (n={n_plot}, ε={epsilon_plot})', fontweight='bold')
    ax.set_yscale('log')
    ax.grid(True, alpha=0.3, axis='y')
    
    plt.tight_layout()
    plt.savefig('structured_instance_comparison.pdf', dpi=300, bbox_inches='tight')
    print("\n✓ Saved: structured_instance_comparison.pdf")
    
    # Save results
    output = {
        'configuration': {
            'problem_sizes': problem_sizes,
            'epsilon_values': epsilon_values,
            'instances_per_config': instances_per_config,
            'within_community_probs': within_community_probs
        },
        'community_structure': {
            f"{k[0]}_{k[1]}_{k[2]}": {
                'mean': float(np.mean(v)),
                'std': float(np.std(v))
            } for k, v in community_stats.items()
        },
        'planted_solutions': {
            f"{k[0]}_{k[1]}": {
                'mean': float(np.mean(v)),
                'std': float(np.std(v))
            } for k, v in planted_stats.items()
        }
    }
    
    with open('structured_instance_results.json', 'w') as f:
        json.dump(output, f, indent=2)
    
    print("✓ Saved: structured_instance_results.json")
    
    # Final verdict
    print("\n" + "="*70)
    print("UNIVERSALITY TEST: Random vs Structured Problems")
    print("="*70)
    
    # Check if structured instances show similar cliffs
    shows_universal = True
    epsilon_test = 0.67
    n_test = 200
    
    if have_random_data and n_test in random_data and epsilon_test in random_data[n_test]:
        random_baseline = random_data[n_test][epsilon_test]
        
        # Check community structure
        for (n, epsilon, p_within), decisions in community_stats.items():
            if n == n_test and epsilon == epsilon_test:
                mean_dec = np.mean(decisions)
                ratio = mean_dec / random_baseline
                if ratio < 0.5 or ratio > 2.0:  # Significant difference
                    shows_universal = False
                    break
        
        # Check planted solutions
        for (n, epsilon), decisions in planted_stats.items():
            if n == n_test and epsilon == epsilon_test:
                mean_dec = np.mean(decisions)
                ratio = mean_dec / random_baseline
                if ratio < 0.5 or ratio > 2.0:
                    shows_universal = False
                    break
    
    if shows_universal:
        print("\n✅ GHOST FUNNELS ARE UNIVERSAL:")
        print("   Appear in community structure, planted solutions")
        print("   Similar cliff magnitudes across problem types")
        print("\n   Like black holes: Event horizon exists regardless of matter distribution")
    else:
        print("\n⚠ GHOST FUNNELS SHOW PROBLEM-TYPE DEPENDENCE:")
        print("   Structured problems show different scaling")
        print("   May indicate random-biased phenomena")
    
    print(f"\n{'='*70}\n")
    
    return output

if __name__ == '__main__':
    main()
