#!/usr/bin/env python3
"""
Quantum Tunneling Test for (2+epsilon)-SAT Phase Transition

Tests the prediction from black hole physics that quantum methods should
show sqrt(n) speedup (n^3.5) vs classical exponential (n^7.0) at epsilon=0.67.

Usage:
    # Classical baseline (runs immediately):
    python quantum_tunneling_test.py --mode classical --sizes 50,75,100,150

    # Simulated annealing control:
    python quantum_tunneling_test.py --mode simulated --sizes 50,75,100,150
    
    # Quantum (requires D-Wave access):
    python quantum_tunneling_test.py --mode quantum --sizes 50,75,100,150
"""

import argparse
import json
import time
import numpy as np
from pathlib import Path
from pysat.solvers import Minisat22, Glucose3
from pysat.formula import CNF
import random

# Try to import quantum libraries (fail gracefully if not available)
DWAVE_AVAILABLE = False
try:
    from dwave.system import DWaveSampler, EmbeddingComposite
    from dimod import BinaryQuadraticModel
    DWAVE_AVAILABLE = True
except ImportError:
    print("⚠️  D-Wave libraries not available. Quantum mode disabled.")
    print("   Install with: pip install dwave-ocean-sdk")

QISKIT_AVAILABLE = False
try:
    from qiskit import QuantumCircuit, transpile
    from qiskit_aer import AerSimulator
    QISKIT_AVAILABLE = True
except ImportError:
    print("⚠️  Qiskit not available. IBM Quantum mode disabled.")
    print("   Install with: pip install qiskit qiskit-aer")


class SATGenerator:
    """Generate (2+epsilon)-SAT instances at critical epsilon=0.67"""
    
    @staticmethod
    def generate_instance(n, epsilon=0.67, alpha=4.26, seed=None):
        """
        Generate random (2+epsilon)-SAT instance.
        
        Args:
            n: Number of variables
            epsilon: Fraction of 3-clauses (0.67 = critical)
            alpha: Clause-to-variable ratio
            seed: Random seed for reproducibility
        
        Returns:
            CNF formula
        """
        if seed is not None:
            random.seed(seed)
            np.random.seed(seed)
        
        m = int(alpha * n)  # Total clauses
        m3 = int(epsilon * m)  # 3-clauses
        m2 = m - m3  # 2-clauses
        
        clauses = []
        
        # Generate 2-clauses
        for _ in range(m2):
            vars_in_clause = random.sample(range(1, n+1), 2)
            clause = [v * random.choice([-1, 1]) for v in vars_in_clause]
            clauses.append(clause)
        
        # Generate 3-clauses
        for _ in range(m3):
            vars_in_clause = random.sample(range(1, n+1), 3)
            clause = [v * random.choice([-1, 1]) for v in vars_in_clause]
            clauses.append(clause)
        
        formula = CNF()
        for clause in clauses:
            formula.append(clause)
        
        return formula


class ClassicalSolver:
    """Classical CDCL solver baseline"""
    
    @staticmethod
    def solve(formula, timeout=300):
        """
        Solve SAT instance with classical CDCL.
        
        Args:
            formula: CNF formula
            timeout: Maximum time in seconds
        
        Returns:
            dict with 'satisfiable', 'decisions', 'propagations', 'time'
        """
        solver = Minisat22()
        solver.append_formula(formula)
        
        start = time.time()
        satisfiable = solver.solve()
        elapsed = time.time() - start
        
        stats = solver.accum_stats()
        
        return {
            'satisfiable': satisfiable,
            'decisions': stats.get('decisions', 0),
            'propagations': stats.get('propagations', 0),
            'conflicts': stats.get('conflicts', 0),
            'time': elapsed,
            'method': 'classical_cdcl'
        }


class SimulatedAnnealingSolver:
    """Classical simulated annealing (thermal control)"""
    
    @staticmethod
    def solve(formula, timeout=300, temperature=1.0):
        """
        Solve SAT using simulated annealing.
        
        This is classical (no quantum tunneling), but uses thermal noise
        as control for quantum annealing comparison.
        
        Args:
            formula: CNF formula
            timeout: Maximum time in seconds
            temperature: Initial temperature for annealing
        
        Returns:
            dict with 'satisfiable', 'iterations', 'time'
        """
        n_vars = formula.nv
        clauses = [clause for clause in formula.clauses]
        
        # Random initial assignment
        assignment = {i: random.choice([True, False]) for i in range(1, n_vars+1)}
        
        def evaluate(assign):
            """Count satisfied clauses"""
            satisfied = 0
            for clause in clauses:
                clause_sat = any(
                    assign[abs(lit)] if lit > 0 else not assign[abs(lit)]
                    for lit in clause
                )
                if clause_sat:
                    satisfied += 1
            return satisfied
        
        start = time.time()
        iterations = 0
        best_score = evaluate(assignment)
        current_score = best_score
        
        T = temperature
        cooling_rate = 0.9995
        
        while time.time() - start < timeout and current_score < len(clauses):
            iterations += 1
            
            # Flip random variable
            var = random.randint(1, n_vars)
            old_val = assignment[var]
            assignment[var] = not assignment[var]
            
            new_score = evaluate(assignment)
            delta = new_score - current_score
            
            # Metropolis criterion
            if delta > 0 or random.random() < np.exp(delta / T):
                current_score = new_score
                if current_score > best_score:
                    best_score = current_score
            else:
                assignment[var] = old_val  # Reject move
            
            T *= cooling_rate
        
        elapsed = time.time() - start
        satisfiable = (current_score == len(clauses))
        
        return {
            'satisfiable': satisfiable,
            'iterations': iterations,
            'satisfied_clauses': current_score,
            'total_clauses': len(clauses),
            'time': elapsed,
            'method': 'simulated_annealing'
        }


class QuantumSolver:
    """Quantum annealing solver (D-Wave or simulator)"""
    
    @staticmethod
    def sat_to_qubo(formula, penalty=10):
        """
        Convert SAT formula to QUBO (Quadratic Unconstrained Binary Optimization).
        
        Each clause contributes penalty if unsatisfied.
        """
        n_vars = formula.nv
        clauses = [clause for clause in formula.clauses]
        
        # QUBO: minimize sum of unsatisfied clause penalties
        # For each clause, add penalty term
        Q = {}
        
        for clause in clauses:
            # Clause is satisfied if at least one literal is true
            # Penalty if all literals false
            
            # For 2-clause (a ∨ b): penalty if ¬a ∧ ¬b
            # QUBO: penalty * (1-a)(1-b) = penalty * (1 - a - b + ab)
            #     = penalty + linear(-a,-b) + quadratic(ab)
            
            if len(clause) == 2:
                v1, v2 = abs(clause[0]), abs(clause[1])
                sign1 = 1 if clause[0] > 0 else -1
                sign2 = 1 if clause[1] > 0 else -1
                
                # If positive literal: variable should be 1
                # If negative literal: variable should be 0
                # Transform to QUBO variables (0/1)
                
                # Add linear terms
                if (v1, v1) not in Q:
                    Q[(v1, v1)] = 0
                if (v2, v2) not in Q:
                    Q[(v2, v2)] = 0
                
                Q[(v1, v1)] += penalty * (0 if sign1 > 0 else 1)
                Q[(v2, v2)] += penalty * (0 if sign2 > 0 else 1)
                
                # Add quadratic term
                key = (min(v1, v2), max(v1, v2))
                if key not in Q:
                    Q[key] = 0
                Q[key] += penalty * sign1 * sign2
            
            elif len(clause) == 3:
                # 3-clause: more complex encoding
                # Use auxiliary variable for reduction
                # TODO: Proper 3-SAT to QUBO encoding
                pass
        
        return Q
    
    @staticmethod
    def solve_dwave(formula, timeout=300):
        """
        Solve using D-Wave quantum annealer.
        
        Requires D-Wave account and API token set in environment:
        export DWAVE_API_TOKEN='your-token'
        """
        if not DWAVE_AVAILABLE:
            raise RuntimeError("D-Wave libraries not installed")
        
        Q = QuantumSolver.sat_to_qubo(formula)
        
        # Create BQM (Binary Quadratic Model)
        bqm = BinaryQuadraticModel.from_qubo(Q)
        
        # Sample from D-Wave
        sampler = EmbeddingComposite(DWaveSampler())
        
        start = time.time()
        response = sampler.sample(bqm, num_reads=100)
        elapsed = time.time() - start
        
        # Get best solution
        best_sample = response.first.sample
        best_energy = response.first.energy
        
        # Check if solution satisfies formula
        assignment = {i+1: best_sample[i] for i in range(formula.nv)}
        satisfiable = all(
            any(
                assignment[abs(lit)] if lit > 0 else not assignment[abs(lit)]
                for lit in clause
            )
            for clause in formula.clauses
        )
        
        return {
            'satisfiable': satisfiable,
            'energy': best_energy,
            'num_reads': 100,
            'time': elapsed,
            'method': 'quantum_annealing_dwave'
        }


def run_scaling_experiment(mode, problem_sizes, instances_per_size=20, epsilon=0.67):
    """
    Run scaling experiment across problem sizes.
    
    Args:
        mode: 'classical', 'simulated', or 'quantum'
        problem_sizes: List of problem sizes [50, 75, 100, ...]
        instances_per_size: Number of instances per size
        epsilon: (2+epsilon) parameter (0.67 = critical)
    
    Returns:
        dict with results
    """
    print(f"\n{'='*70}")
    print(f"Quantum Tunneling Test: {mode.upper()} MODE")
    print(f"{'='*70}")
    print(f"Epsilon: {epsilon} (critical phase transition)")
    print(f"Problem sizes: {problem_sizes}")
    print(f"Instances per size: {instances_per_size}")
    print()
    
    results = {
        'mode': mode,
        'epsilon': epsilon,
        'sizes': []
    }
    
    for n in problem_sizes:
        print(f"\n📊 Testing n={n} variables...")
        size_results = {
            'n': n,
            'instances': []
        }
        
        for instance_idx in range(instances_per_size):
            print(f"   Instance {instance_idx+1}/{instances_per_size}...", end=' ', flush=True)
            
            # Generate instance
            formula = SATGenerator.generate_instance(n, epsilon=epsilon, seed=42+instance_idx)
            
            # Solve with selected method
            try:
                if mode == 'classical':
                    result = ClassicalSolver.solve(formula)
                elif mode == 'simulated':
                    result = SimulatedAnnealingSolver.solve(formula)
                elif mode == 'quantum':
                    result = QuantumSolver.solve_dwave(formula)
                else:
                    raise ValueError(f"Unknown mode: {mode}")
                
                size_results['instances'].append(result)
                
                # Print key metric
                if mode == 'classical':
                    print(f"✓ {result['decisions']:,} decisions")
                elif mode == 'simulated':
                    print(f"✓ {result['iterations']:,} iterations")
                else:
                    print(f"✓ solved")
                    
            except Exception as e:
                print(f"✗ Error: {e}")
                continue
        
        # Compute statistics
        if mode == 'classical':
            decisions = [r['decisions'] for r in size_results['instances']]
            size_results['mean_decisions'] = np.mean(decisions)
            size_results['std_decisions'] = np.std(decisions)
            print(f"\n   Mean decisions: {size_results['mean_decisions']:,.0f} ± {size_results['std_decisions']:,.0f}")
        
        elif mode == 'simulated':
            iterations = [r['iterations'] for r in size_results['instances']]
            size_results['mean_iterations'] = np.mean(iterations)
            size_results['std_iterations'] = np.std(iterations)
            print(f"\n   Mean iterations: {size_results['mean_iterations']:,.0f} ± {size_results['std_iterations']:,.0f}")
        
        results['sizes'].append(size_results)
    
    # Fit scaling exponent
    if mode in ['classical', 'simulated']:
        metric_name = 'mean_decisions' if mode == 'classical' else 'mean_iterations'
        sizes = np.array([s['n'] for s in results['sizes']])
        costs = np.array([s[metric_name] for s in results['sizes']])
        
        # Fit: cost = A * n^gamma
        log_sizes = np.log(sizes)
        log_costs = np.log(costs)
        gamma, log_A = np.polyfit(log_sizes, log_costs, 1)
        
        results['scaling_exponent'] = gamma
        results['fit_r2'] = np.corrcoef(log_sizes, log_costs)[0, 1]**2
        
        print(f"\n{'='*70}")
        print(f"SCALING ANALYSIS:")
        print(f"{'='*70}")
        print(f"Fitted exponent γ: {gamma:.2f}")
        print(f"R² fit quality: {results['fit_r2']:.4f}")
        print(f"\nClassical prediction: γ ≈ 7.0")
        print(f"Quantum prediction:   γ ≈ 3.5")
        print(f"Measured:             γ = {gamma:.2f}")
        
        if mode == 'classical' and 6.0 <= gamma <= 8.0:
            print(f"\n✅ MATCHES classical prediction (n^7)")
        elif mode == 'quantum' and 3.0 <= gamma <= 4.0:
            print(f"\n✅ MATCHES quantum tunneling prediction (n^3.5)!")
            print(f"   → Evidence for information-geometric barriers")
        else:
            print(f"\n⚠️  Unexpected scaling exponent")
    
    return results


def main():
    parser = argparse.ArgumentParser(description='Quantum Tunneling Test for SAT Phase Transition')
    parser.add_argument('--mode', type=str, required=True,
                       choices=['classical', 'simulated', 'quantum'],
                       help='Solver mode: classical CDCL, simulated annealing, or quantum')
    parser.add_argument('--sizes', type=str, default='50,75,100',
                       help='Comma-separated problem sizes (default: 50,75,100)')
    parser.add_argument('--instances', type=int, default=20,
                       help='Instances per size (default: 20)')
    parser.add_argument('--epsilon', type=float, default=0.67,
                       help='Epsilon parameter (default: 0.67 = critical)')
    parser.add_argument('--output', type=str, default='quantum_test_results.json',
                       help='Output JSON file')
    
    args = parser.parse_args()
    
    # Parse sizes
    sizes = [int(s) for s in args.sizes.split(',')]
    
    # Check quantum availability
    if args.mode == 'quantum' and not DWAVE_AVAILABLE:
        print("\n❌ ERROR: Quantum mode requested but D-Wave not available")
        print("\nInstall with: pip install dwave-ocean-sdk")
        print("Then set: export DWAVE_API_TOKEN='your-token'")
        print("\nYou can get free access at: https://cloud.dwavesys.com/leap/")
        return 1
    
    # Run experiment
    results = run_scaling_experiment(
        mode=args.mode,
        problem_sizes=sizes,
        instances_per_size=args.instances,
        epsilon=args.epsilon
    )
    
    # Save results
    output_path = Path(args.output)
    with open(output_path, 'w') as f:
        json.dump(results, f, indent=2)
    
    print(f"\n✅ Results saved to: {output_path}")
    print(f"\nNext steps:")
    if args.mode == 'classical':
        print("  1. Run simulated annealing: --mode simulated")
        print("  2. Compare classical vs simulated (both should show γ ≈ 7)")
        print("  3. Apply for D-Wave access to test quantum prediction")
    elif args.mode == 'simulated':
        print("  1. Compare with classical results")
        print("  2. Apply for D-Wave access if both show γ ≈ 7")
    elif args.mode == 'quantum':
        print("  1. Compare quantum γ vs classical γ")
        print("  2. If quantum ≈ 3.5, classical ≈ 7: VALIDATED!")
        print("  3. Update paper with quantum results")
    
    return 0


if __name__ == '__main__':
    exit(main())
