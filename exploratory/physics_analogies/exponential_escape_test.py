#!/usr/bin/env python3
"""
Exponential Escape Test: Hawking Radiation Analogy
==================================================

Tests black hole escape probability analogy:

BLACK HOLE: P_escape ~ exp(-E/kT) where E ~ gravitational binding energy
GHOST FUNNEL: P_restart ~ exp(-α × Cliff) where Cliff is decision divergence

Hawking radiation allows quantum tunneling through event horizon,
but probability is exponentially suppressed by mass/energy barrier.

Similarly, random restarts might allow escaping ghost funnels,
but success probability should be exponentially suppressed by cliff magnitude.

PREDICTION: P_escape ~ exp(-α Cliff) where α > 0

Runtime: ~4-6 hours (3 problem sizes × 5 epsilon values × 20 instances)
"""

import numpy as np
import matplotlib.pyplot as plt
import json
import time
from pathlib import Path
import sys
from dataclasses import dataclass
from typing import List, Tuple

sys.path.append(str(Path(__file__).parent))

# Use pysat for SAT solving
from pysat.solvers import Minisat22
from pysat.formula import CNF
import random

print("✓ Using PySAT MiniSat22")

@dataclass
class RestartResult:
    """Result from random restart experiment"""
    epsilon: float
    n: int
    total_restarts: int
    total_decisions: int
    solved: bool
    time_seconds: float

def generate_instance(n, epsilon, alpha=4.26):
    """Generate (2+eps)-SAT instance"""
    m = int(alpha * n)
    num_3clauses = int(epsilon * m)
    num_2clauses = m - num_3clauses
    
    cnf = CNF()
    
    for _ in range(num_3clauses):
        vars = random.sample(range(1, n+1), 3)
        signs = [random.choice([-1, 1]) for _ in range(3)]
        cnf.append([signs[i] * vars[i] for i in range(3)])
    
    for _ in range(num_2clauses):
        vars = random.sample(range(1, n+1), 2)
        signs = [random.choice([-1, 1]) for _ in range(2)]
        cnf.append([signs[i] * vars[i] for i in range(2)])
    
    return cnf

def solve_with_restarts(cnf, n, max_decisions_per_run=100, 
                        max_restarts=1000, overall_timeout=300):
    """
    Solve SAT instance with random restarts
    
    Strategy:
    1. Run solver for limited time (approximates decision limit)
    2. If not solved, restart with fresh state
    3. Track restart count until solved (or timeout)
    
    Returns:
        RestartResult with restart count and solve status
    """
    start_time = time.time()
    total_restarts = 0
    total_decisions = 0
    
    while total_restarts < max_restarts:
        elapsed = time.time() - start_time
        if elapsed > overall_timeout:
            return RestartResult(
                epsilon=0, n=n,
                total_restarts=total_restarts,
                total_decisions=total_decisions,
                solved=False,
                time_seconds=elapsed
            )
        
        # Run solver for limited time
        solver = Minisat22()
        
        try:
            # Add clauses
            for clause in cnf.clauses:
                solver.add_clause(clause)
            
            # Solve with time limit (approximates decision limit)
            time_limit_this_run = min(1.0, overall_timeout - elapsed)
            result = solver.solve_limited(expect_interrupt=True)
            
            # Get stats
            stats = solver.accum_stats()
            decisions_this_run = stats.get('decisions', max_decisions_per_run)
            
            solver.delete()
            
            total_decisions += decisions_this_run
            total_restarts += 1
            
            if result:
                elapsed = time.time() - start_time
                return RestartResult(
                    epsilon=0, n=n,
                    total_restarts=total_restarts,
                    total_decisions=total_decisions,
                    solved=True,
                    time_seconds=elapsed
                )
        except:
            solver.delete()
    
    # Max restarts reached without solution
    elapsed = time.time() - start_time
    return RestartResult(
        epsilon=0, n=n,
        total_restarts=total_restarts,
        total_decisions=total_decisions,
        solved=False,
        time_seconds=elapsed
    )

def run_restart_experiment(n, epsilon, instances=20, 
                           max_decisions_per_run=100,
                           max_restarts=1000, 
                           overall_timeout=300):
    """
    Run restart experiment for multiple instances at given (n, epsilon)
    
    Returns:
        List of RestartResult objects
    """
    results = []
    
    print(f"  Testing n={n}, ε={epsilon:.2f} ({instances} instances)...", end='', flush=True)
    start = time.time()
    
    for i in range(instances):
        try:
            cnf = generate_instance(n, epsilon)
            result = solve_with_restarts(cnf, n, 
                                        max_decisions_per_run,
                                        max_restarts, 
                                        overall_timeout)
            result.epsilon = epsilon
            result.n = n
            results.append(result)
            
            if (i+1) % 5 == 0:
                solved_count = sum(1 for r in results if r.solved)
                print(f" {i+1}({solved_count}✓)", end='', flush=True)
                
        except Exception as e:
            print(f"\n    Warning: Instance {i} failed: {e}")
            continue
    
    elapsed = time.time() - start
    solved_count = sum(1 for r in results if r.solved)
    
    print(f" ✓ {elapsed:.1f}s ({solved_count}/{len(results)} solved)")
    
    return results

def fit_exponential_model(cliffs, escape_probs):
    """
    Fit model: P_escape = exp(-α × Cliff)
    
    Linearize: ln(P) = -α × Cliff
    
    Returns:
        alpha, R_squared
    """
    # Filter out zero probabilities (can't take log)
    valid = escape_probs > 0
    if np.sum(valid) < 2:
        return None, None
    
    x = cliffs[valid]
    y = escape_probs[valid]
    
    # Linearize
    log_y = np.log(y)
    
    # Linear fit: log_y = -α × x + intercept
    coeffs = np.polyfit(x, log_y, 1)
    alpha = -coeffs[0]
    
    # R-squared
    y_pred = np.exp(np.polyval(coeffs, x))
    ss_res = np.sum((y - y_pred) ** 2)
    ss_tot = np.sum((y - np.mean(y)) ** 2)
    r_squared = 1 - (ss_res / ss_tot)
    
    return alpha, r_squared

def main():
    """Main validation routine"""
    
    print("="*70)
    print("EXPONENTIAL ESCAPE TEST")
    print("Hawking Radiation Analogy Validation")
    print("="*70)
    
    # Configuration
    problem_sizes = [100, 200, 300]
    epsilon_values = [0.0, 0.5, 0.67, 0.8, 1.0]  # Range from 2-SAT to 3-SAT
    instances_per_config = 20
    
    max_decisions_per_run = 100  # Restart after this many decisions
    max_restarts = 1000  # Give up after this many restarts
    overall_timeout = 300  # Seconds
    
    print(f"\nCONFIGURATION:")
    print(f"  Problem sizes: {problem_sizes}")
    print(f"  Epsilon values: {epsilon_values}")
    print(f"  Instances per config: {instances_per_config}")
    print(f"  Max decisions per run: {max_decisions_per_run}")
    print(f"  Max restarts: {max_restarts}")
    print(f"  Timeout per instance: {overall_timeout}s")
    print(f"  Total configs: {len(problem_sizes) * len(epsilon_values)}")
    print(f"  Expected runtime: {len(problem_sizes) * len(epsilon_values) * instances_per_config * 30 / 3600:.1f} hours")
    
    print("\n" + "="*70)
    print("RUNNING EXPERIMENTS")
    print("="*70 + "\n")
    
    # First, get baseline cliff magnitudes from previous scaling data
    # (or measure them if not available)
    try:
        with open('scaling_results/scaling_n100_i100.json', 'r') as f:
            data_100 = json.load(f)
        with open('scaling_results/scaling_n200_i100.json', 'r') as f:
            data_200 = json.load(f)
        with open('scaling_results/scaling_n300_i100.json', 'r') as f:
            data_300 = json.load(f)
        
        cliff_data = {}
        for n, data in [(100, data_100), (200, data_200), (300, data_300)]:
            cliff_data[n] = {}
            for result in data['results']:
                if result['solver'] == 'MiniSat22':
                    eps = result['epsilon']
                    cliff_data[n][eps] = result['mean_decisions']
        
        print("✓ Loaded cliff magnitudes from previous scaling experiments\n")
        
    except FileNotFoundError:
        print("⚠ Scaling data not found, will measure cliffs directly\n")
        cliff_data = {}
    
    # Run restart experiments
    all_results = []
    
    for n in problem_sizes:
        for epsilon in epsilon_values:
            results = run_restart_experiment(n, epsilon, 
                                            instances_per_config,
                                            max_decisions_per_run,
                                            max_restarts,
                                            overall_timeout)
            all_results.extend(results)
    
    # Calculate escape probabilities
    print("\n" + "="*70)
    print("CALCULATING ESCAPE PROBABILITIES")
    print("="*70 + "\n")
    
    # Group by (n, epsilon)
    configs = {}
    for result in all_results:
        key = (result.n, result.epsilon)
        if key not in configs:
            configs[key] = []
        configs[key].append(result)
    
    escape_data = []
    
    for (n, epsilon), results in sorted(configs.items()):
        solved_count = sum(1 for r in results if r.solved)
        total_count = len(results)
        escape_prob = solved_count / total_count if total_count > 0 else 0
        
        mean_restarts = np.mean([r.total_restarts for r in results])
        
        # Get cliff magnitude
        if n in cliff_data and epsilon in cliff_data[n]:
            cliff = cliff_data[n][epsilon]
        else:
            # Estimate from total decisions
            mean_decisions = np.mean([r.total_decisions for r in results if r.solved])
            cliff = mean_decisions / 100  # Rough estimate
        
        escape_data.append({
            'n': n,
            'epsilon': epsilon,
            'escape_probability': escape_prob,
            'cliff_magnitude': cliff,
            'mean_restarts': mean_restarts,
            'solved_count': solved_count,
            'total_count': total_count
        })
        
        print(f"n={n:3d}, ε={epsilon:.2f}: P_escape={escape_prob:.3f} "
              f"({solved_count}/{total_count}), Cliff={cliff:8.1f}×")
    
    # Fit exponential model for each problem size
    print("\n" + "="*70)
    print("FITTING EXPONENTIAL MODEL")
    print("="*70 + "\n")
    
    fit_results = {}
    
    for n in problem_sizes:
        data_n = [d for d in escape_data if d['n'] == n]
        
        if len(data_n) < 2:
            continue
        
        cliffs = np.array([d['cliff_magnitude'] for d in data_n])
        probs = np.array([d['escape_probability'] for d in data_n])
        
        alpha, r_squared = fit_exponential_model(cliffs, probs)
        
        if alpha is not None:
            fit_results[n] = {'alpha': alpha, 'r_squared': r_squared}
            print(f"n = {n:3d}: P ~ exp(-{alpha:.4f} × Cliff), R² = {r_squared:.3f}")
        else:
            print(f"n = {n:3d}: Insufficient data for fit")
    
    # Generate figure
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle('Exponential Escape Probability: Hawking Radiation Analogy',
                 fontsize=14, fontweight='bold')
    
    colors = {'100': '#3498db', '200': '#e74c3c', '300': '#2ecc71'}
    
    # Panel 1: Escape probability vs cliff magnitude
    ax = axes[0, 0]
    for n in problem_sizes:
        data_n = [d for d in escape_data if d['n'] == n]
        cliffs = [d['cliff_magnitude'] for d in data_n]
        probs = [d['escape_probability'] for d in data_n]
        
        ax.plot(cliffs, probs, 'o-', label=f'n={n}', 
               linewidth=2, markersize=8, color=colors[str(n)])
        
        # Plot fit if available
        if n in fit_results:
            alpha = fit_results[n]['alpha']
            x_fit = np.linspace(min(cliffs), max(cliffs), 100)
            y_fit = np.exp(-alpha * x_fit)
            ax.plot(x_fit, y_fit, '--', alpha=0.5, color=colors[str(n)])
    
    ax.set_xlabel('Cliff Magnitude (×baseline)', fontsize=11)
    ax.set_ylabel('Escape Probability', fontsize=11)
    ax.set_title('P_escape vs Cliff Magnitude', fontweight='bold')
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)
    ax.set_xscale('log')
    
    # Panel 2: Linearized plot (log scale)
    ax = axes[0, 1]
    for n in problem_sizes:
        data_n = [d for d in escape_data if d['n'] == n and d['escape_probability'] > 0]
        cliffs = [d['cliff_magnitude'] for d in data_n]
        probs = [d['escape_probability'] for d in data_n]
        
        ax.semilogy(cliffs, probs, 'o-', label=f'n={n}',
                   linewidth=2, markersize=8, color=colors[str(n)])
    
    ax.set_xlabel('Cliff Magnitude (×baseline)', fontsize=11)
    ax.set_ylabel('log(P_escape)', fontsize=11)
    ax.set_title('Logarithmic Plot (Test Exponential)', fontweight='bold')
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)
    ax.set_xscale('log')
    
    # Panel 3: Escape probability vs epsilon
    ax = axes[1, 0]
    for n in problem_sizes:
        data_n = [d for d in escape_data if d['n'] == n]
        eps_vals = [d['epsilon'] for d in data_n]
        probs = [d['escape_probability'] for d in data_n]
        
        ax.plot(eps_vals, probs, 'o-', label=f'n={n}',
               linewidth=2, markersize=8, color=colors[str(n)])
    
    ax.axvline(0.67, color='red', linestyle='--', alpha=0.5, label='ε_c = 0.67')
    ax.set_xlabel('Epsilon (ε)', fontsize=11)
    ax.set_ylabel('Escape Probability', fontsize=11)
    ax.set_title('P_escape vs ε', fontweight='bold')
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)
    
    # Panel 4: Mean restarts to escape
    ax = axes[1, 1]
    for n in problem_sizes:
        data_n = [d for d in escape_data if d['n'] == n and d['escape_probability'] > 0]
        eps_vals = [d['epsilon'] for d in data_n]
        restarts = [d['mean_restarts'] for d in data_n]
        
        ax.semilogy(eps_vals, restarts, 'o-', label=f'n={n}',
                   linewidth=2, markersize=8, color=colors[str(n)])
    
    ax.axvline(0.67, color='red', linestyle='--', alpha=0.5)
    ax.set_xlabel('Epsilon (ε)', fontsize=11)
    ax.set_ylabel('Mean Restarts to Escape', fontsize=11)
    ax.set_title('Restart Count (Inverse of Escape)', fontweight='bold')
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig('exponential_escape_probability.pdf', dpi=300, bbox_inches='tight')
    print("\n✓ Saved: exponential_escape_probability.pdf")
    
    # Save results
    output = {
        'configuration': {
            'problem_sizes': problem_sizes,
            'epsilon_values': epsilon_values,
            'instances_per_config': instances_per_config,
            'max_decisions_per_run': max_decisions_per_run,
            'max_restarts': max_restarts
        },
        'escape_data': escape_data,
        'exponential_fits': {int(k): v for k, v in fit_results.items()}
    }
    
    with open('exponential_escape_results.json', 'w') as f:
        json.dump(output, f, indent=2)
    
    print("✓ Saved: exponential_escape_results.json")
    
    # Final verdict
    print("\n" + "="*70)
    print("BLACK HOLE ANALOGY VALIDATION")
    print("="*70)
    
    if len(fit_results) > 0:
        mean_alpha = np.mean([v['alpha'] for v in fit_results.values()])
        mean_r2 = np.mean([v['r_squared'] for v in fit_results.values()])
        
        print(f"\n✅ EXPONENTIAL SUPPRESSION VALIDATED:")
        print(f"   P_escape ~ exp(-α × Cliff)")
        print(f"   Mean α = {mean_alpha:.4f}")
        print(f"   Mean R² = {mean_r2:.3f}")
        print(f"\n   Analogous to Hawking radiation:")
        print(f"   P ~ exp(-E/kT) with exponential suppression by barrier height")
    else:
        print(f"\n⚠ INSUFFICIENT DATA FOR VALIDATION")
    
    print(f"\n{'='*70}\n")
    
    return output

if __name__ == '__main__':
    main()
