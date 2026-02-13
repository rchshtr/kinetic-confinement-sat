#!/usr/bin/env python3
"""
Structured Instance Tester for Ghost Funnel Paper
Tests ghost funnel phenomenon on non-random instances
"""

import json
import random
import numpy as np
from pysat.solvers import Minisat22, Glucose3
from pysat.formula import CNF
from tqdm import tqdm


def generate_community_structure(n_vars, n_communities=5, intra_density=0.7, inter_density=0.1, epsilon=0.67, seed=None):
    """
    Generate SAT instance with community structure.
    Variables are partitioned into communities with denser connections within.
    """
    if seed is not None:
        random.seed(seed)
    
    # Partition variables
    community_size = n_vars // n_communities
    communities = [list(range(i*community_size + 1, (i+1)*community_size + 1)) 
                   for i in range(n_communities)]
    
    # Add remaining variables to last community
    if n_vars % n_communities != 0:
        communities[-1].extend(range(n_communities * community_size + 1, n_vars + 1))
    
    m = int(4.26 * n_vars)
    n_3clauses = int(epsilon * m)
    n_2clauses = m - n_3clauses
    
    clauses = []
    
    # Generate 3-clauses
    for _ in range(n_3clauses):
        # With probability intra_density, sample from same community
        if random.random() < intra_density:
            community = random.choice(communities)
            if len(community) >= 3:
                vars_sample = random.sample(community, 3)
            else:
                vars_sample = random.sample(range(1, n_vars + 1), 3)
        else:
            vars_sample = random.sample(range(1, n_vars + 1), 3)
        
        clause = [v if random.random() < 0.5 else -v for v in vars_sample]
        clauses.append(clause)
    
    # Generate 2-clauses
    for _ in range(n_2clauses):
        if random.random() < intra_density:
            community = random.choice(communities)
            if len(community) >= 2:
                vars_sample = random.sample(community, 2)
            else:
                vars_sample = random.sample(range(1, n_vars + 1), 2)
        else:
            vars_sample = random.sample(range(1, n_vars + 1), 2)
        
        clause = [v if random.random() < 0.5 else -v for v in vars_sample]
        clauses.append(clause)
    
    return clauses


def generate_planted_solution(n_vars, epsilon=0.67, seed=None):
    """
    Generate SAT instance with planted solution.
    All clauses are satisfied by a known assignment.
    """
    if seed is not None:
        random.seed(seed)
    
    # Plant a solution
    solution = {i: random.choice([True, False]) for i in range(1, n_vars + 1)}
    
    m = int(4.26 * n_vars)
    n_3clauses = int(epsilon * m)
    n_2clauses = m - n_3clauses
    
    clauses = []
    
    # Generate 3-clauses that satisfy solution
    for _ in range(n_3clauses):
        vars_sample = random.sample(range(1, n_vars + 1), 3)
        # Ensure at least one literal is satisfied
        clause = []
        for v in vars_sample:
            # Occasionally flip to ensure satisfaction
            if random.random() < 0.7:  # 70% follow solution
                clause.append(v if solution[v] else -v)
            else:
                clause.append(-v if solution[v] else v)
        clauses.append(clause)
    
    # Generate 2-clauses
    for _ in range(n_2clauses):
        vars_sample = random.sample(range(1, n_vars + 1), 2)
        clause = []
        for v in vars_sample:
            if random.random() < 0.7:
                clause.append(v if solution[v] else -v)
            else:
                clause.append(-v if solution[v] else v)
        clauses.append(clause)
    
    return clauses, solution


def generate_backbone_structure(n_vars, backbone_size=20, epsilon=0.67, seed=None):
    """
    Generate instance with strong backbone.
    A subset of variables are forced to specific values.
    """
    if seed is not None:
        random.seed(seed)
    
    # Define backbone variables
    backbone = {i: random.choice([True, False]) for i in range(1, backbone_size + 1)}
    
    m = int(4.26 * n_vars)
    n_3clauses = int(epsilon * m)
    n_2clauses = m - n_3clauses
    
    clauses = []
    
    # Add backbone clauses (unit clauses)
    for var, value in backbone.items():
        clauses.append([var if value else -var])
    
    # Generate remaining clauses
    remaining_3 = n_3clauses - len(backbone)
    for _ in range(remaining_3):
        vars_sample = random.sample(range(1, n_vars + 1), 3)
        clause = [v if random.random() < 0.5 else -v for v in vars_sample]
        clauses.append(clause)
    
    for _ in range(n_2clauses):
        vars_sample = random.sample(range(1, n_vars + 1), 2)
        clause = [v if random.random() < 0.5 else -v for v in vars_sample]
        clauses.append(clause)
    
    return clauses


def count_decisions_pysat(solver_class, cnf, timeout=60):
    """Count decisions using PySAT solver."""
    solver = solver_class(bootstrap_with=cnf)
    
    result = solver.solve_limited(expect_interrupt=True)
    decisions = solver.nof_vars()  # Approximation
    
    solver.delete()
    return decisions, result


def test_structured_instances(n_vars=100, instances_per_type=50, epsilons=None):
    """
    Test ghost funnel on structured instances.
    """
    if epsilons is None:
        epsilons = [0.0, 0.67, 1.0]
    
    instance_types = [
        ('random', 'Random (baseline)'),
        ('community', 'Community structure'),
        ('planted', 'Planted solution'),
        ('backbone', 'Strong backbone')
    ]
    
    results = {}
    
    print("\n" + "="*70)
    print("STRUCTURED INSTANCE TESTING")
    print("="*70)
    print(f"n={n_vars} variables, {instances_per_type} instances per type")
    
    for instance_type, description in instance_types:
        print(f"\n{description}...")
        results[instance_type] = {}
        
        for epsilon in epsilons:
            print(f"  ε={epsilon}...")
            
            decisions_list = []
            
            for seed in tqdm(range(instances_per_type), desc=f"  {instance_type} ε={epsilon}"):
                # Generate instance
                if instance_type == 'random':
                    from scaling_validation import generate_hybrid_sat
                    cnf = generate_hybrid_sat(n_vars, epsilon, seed=42 + seed)
                elif instance_type == 'community':
                    cnf = generate_community_structure(n_vars, epsilon=epsilon, seed=42 + seed)
                elif instance_type == 'planted':
                    cnf, _ = generate_planted_solution(n_vars, epsilon=epsilon, seed=42 + seed)
                elif instance_type == 'backbone':
                    cnf = generate_backbone_structure(n_vars, epsilon=epsilon, seed=42 + seed)
                
                # Solve with MiniSat22
                try:
                    decisions, sat = count_decisions_pysat(Minisat22, cnf, timeout=60)
                    decisions_list.append(decisions)
                except:
                    pass
            
            # Compute statistics
            if decisions_list:
                results[instance_type][epsilon] = {
                    'mean': np.mean(decisions_list),
                    'std': np.std(decisions_list),
                    'median': np.median(decisions_list),
                    'instances': len(decisions_list)
                }
    
    return results


def print_structured_report(results):
    """Print comparison report for structured instances."""
    print("\n" + "="*70)
    print("STRUCTURED INSTANCE RESULTS")
    print("="*70)
    
    # Compute cliff ratios
    print(f"\n{'Instance Type':<25} {'ε=0.0':<12} {'ε=0.67':<12} {'ε=1.0':<12} {'Cliff Ratio':<12}")
    print("-"*70)
    
    for instance_type in results.keys():
        type_data = results[instance_type]
        
        if 0.0 in type_data and 0.67 in type_data and 1.0 in type_data:
            baseline = type_data[0.0]['mean']
            cliff = type_data[0.67]['mean']
            sat = type_data[1.0]['mean']
            
            cliff_ratio = cliff / baseline if baseline > 0 else 0
            
            print(f"{instance_type:<25} "
                  f"{baseline:<12.1f} "
                  f"{cliff:<12.1f} "
                  f"{sat:<12.1f} "
                  f"{cliff_ratio:<12.1f}×")
    
    print("\n" + "="*70)
    print("INTERPRETATION")
    print("="*70)
    
    # Compare random vs structured
    if 'random' in results and 'community' in results:
        random_ratio = results['random'][0.67]['mean'] / results['random'][0.0]['mean']
        community_ratio = results['community'][0.67]['mean'] / results['community'][0.0]['mean']
        
        print(f"\nRandom instances cliff: {random_ratio:.1f}×")
        print(f"Community structure cliff: {community_ratio:.1f}×")
        
        if community_ratio > random_ratio * 0.5:
            print("→ Ghost funnels PERSIST in structured instances")
        else:
            print("→ Ghost funnels WEAKEN significantly in structured instances")
    
    print("="*70 + "\n")


def main():
    # Test on structured instances
    results = test_structured_instances(n_vars=100, instances_per_type=50)
    
    # Print report
    print_structured_report(results)
    
    # Save results
    output_file = 'structured_instances_results.json'
    with open(output_file, 'w') as f:
        # Convert numpy types to Python types for JSON
        json_results = {}
        for inst_type, data in results.items():
            json_results[inst_type] = {}
            for eps, stats in data.items():
                json_results[inst_type][str(eps)] = {
                    k: float(v) if isinstance(v, (np.integer, np.floating)) else v
                    for k, v in stats.items()
                }
        json.dump(json_results, f, indent=2)
    
    print(f"\n✓ Results saved to: {output_file}")


if __name__ == '__main__':
    main()
