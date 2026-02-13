#!/usr/bin/env python3
"""
PRIORITY 1: RUN MINISAT ABLATION EXPERIMENTS

THE MAKE-OR-BREAK TEST: Which CDCL features cause the epsilon cliff?

METHODOLOGY:
1. Generate same test instances for all 4 variants (controlled comparison)
2. Run all 4 variants on identical instances
3. Compare decision counts across variants
4. Determine which feature causes the cliff

EXPECTED PATTERNS:
- If dpll-base shows no cliff, dpll-l shows cliff → Learning causes it
- If dpll-l no cliff, dpll-v shows cliff → VSIDS causes it  
- If dpll-v no cliff, cdcl-full shows cliff → Restarts cause it
- If need all three → Emergent from full interaction

This answers: "Which CDCL features amplify near the epsilon cliff?"
"""

import json
import argparse
import numpy as np
from pathlib import Path
from typing import List, Dict
from dataclasses import dataclass, asdict
import subprocess
import time
import tempfile

@dataclass
class AblationResult:
    """Result for one instance with one variant"""
    variant: str
    n_vars: int
    epsilon: float
    instance_id: int
    
    result: str  # "SAT", "UNSAT", "TIMEOUT"
    decisions: int
    conflicts: int
    propagations: int
    cpu_time: float
    
    learning_enabled: bool
    vsids_enabled: bool
    restarts_enabled: bool


def generate_2epsilonsat_cnf(n: int, epsilon: float, alpha: float = 4.26, 
                              seed: int = 0, output_file: str = None) -> str:
    """
    Generate (2+ε)-SAT instance in DIMACS CNF format
    
    Returns path to CNF file
    """
    np.random.seed(seed)
    m = int(alpha * n)
    
    # Generate clauses
    clauses = []
    for _ in range(m):
        if np.random.random() < epsilon:
            # 3-clause
            vars_clause = np.random.choice(n, size=3, replace=False) + 1
            signs = np.random.choice([1, -1], size=3)
        else:
            # 2-clause
            vars_clause = np.random.choice(n, size=2, replace=False) + 1
            signs = np.random.choice([1, -1], size=2)
        
        clause = [int(s * v) for s, v in zip(signs, vars_clause)]
        clauses.append(clause)
    
    # Write to file
    if output_file is None:
        output_file = tempfile.mktemp(suffix='.cnf')
    
    with open(output_file, 'w') as f:
        f.write(f"p cnf {n} {m}\n")
        for clause in clauses:
            f.write(' '.join(map(str, clause)) + ' 0\n')
    
    return output_file


def run_minisat_variant(executable: str, cnf_file: str, timeout: int = 300) -> Dict:
    """
    Run one MiniSat variant on one instance
    
    Parses MiniSat output to extract statistics
    """
    try:
        result = subprocess.run(
            [executable, cnf_file],
            capture_output=True,
            text=True,
            timeout=timeout
        )
        
        output = result.stdout + result.stderr
        
        # Parse result
        if 'UNSATISFIABLE' in output:
            sat_result = 'UNSAT'
        elif 'SATISFIABLE' in output:
            sat_result = 'SAT'
        else:
            sat_result = 'UNKNOWN'
        
        # Parse statistics
        decisions = 0
        conflicts = 0
        propagations = 0
        cpu_time = 0.0
        
        for line in output.split('\n'):
            if 'decisions' in line.lower():
                parts = line.split()
                for i, part in enumerate(parts):
                    if 'decision' in part.lower() and i > 0:
                        try:
                            decisions = int(parts[i-1])
                        except:
                            pass
            
            if 'conflicts' in line.lower():
                parts = line.split()
                for i, part in enumerate(parts):
                    if 'conflict' in part.lower() and i > 0:
                        try:
                            conflicts = int(parts[i-1])
                        except:
                            pass
            
            if 'propagations' in line.lower():
                parts = line.split()
                for i, part in enumerate(parts):
                    if 'propagation' in part.lower() and i > 0:
                        try:
                            propagations = int(parts[i-1])
                        except:
                            pass
            
            if 'CPU time' in line:
                parts = line.split()
                for i, part in enumerate(parts):
                    if part == 's' and i > 0:
                        try:
                            cpu_time = float(parts[i-1])
                        except:
                            pass
        
        return {
            'result': sat_result,
            'decisions': decisions,
            'conflicts': conflicts,
            'propagations': propagations,
            'cpu_time': cpu_time
        }
    
    except subprocess.TimeoutExpired:
        return {
            'result': 'TIMEOUT',
            'decisions': -1,
            'conflicts': -1,
            'propagations': -1,
            'cpu_time': timeout
        }
    except Exception as e:
        print(f"    Error running {executable}: {e}")
        return {
            'result': 'ERROR',
            'decisions': -1,
            'conflicts': -1,
            'propagations': -1,
            'cpu_time': 0.0
        }


def run_ablation_suite(
    executables: Dict[str, str],
    sizes: List[int],
    epsilon_values: List[float],
    instances_per_config: int,
    output_file: str,
    timeout: int = 300
):
    """
    Run complete ablation test suite
    
    All 4 variants run on identical instances (controlled comparison)
    """
    print("=" * 70)
    print("MINISAT SOURCE-LEVEL ABLATION EXPERIMENTS")
    print("The make-or-break test: Which CDCL features cause the cliff?")
    print("=" * 70)
    print()
    
    # Variant configurations
    variant_configs = {
        'dpll-base': {'learning': False, 'vsids': False, 'restarts': False},
        'dpll-l': {'learning': True, 'vsids': False, 'restarts': False},
        'dpll-v': {'learning': True, 'vsids': True, 'restarts': False},
        'cdcl-full': {'learning': True, 'vsids': True, 'restarts': True}
    }
    
    print("VARIANTS:")
    for name, config in variant_configs.items():
        if name in executables:
            print(f"  {name}: Learn={config['learning']}, "
                  f"VSIDS={config['vsids']}, Restart={config['restarts']}")
            print(f"    → {executables[name]}")
    print()
    
    print("CONFIGURATION:")
    print(f"  Problem sizes: {sizes}")
    print(f"  Epsilon values: {epsilon_values}")
    print(f"  Instances per config: {instances_per_config}")
    print(f"  Timeout: {timeout}s per instance")
    print(f"  Total runs: {len(executables) * len(sizes) * len(epsilon_values) * instances_per_config}")
    print()
    
    results = []
    total = len(sizes) * len(epsilon_values) * instances_per_config
    count = 0
    
    for n in sizes:
        for eps in epsilon_values:
            print(f"\nTesting n={n}, ε={eps:.2f} ({instances_per_config} instances, "
                  f"{len(executables)} variants)...")
            
            for inst_id in range(instances_per_config):
                # Generate instance (same for all variants!)
                cnf_file = generate_2epsilonsat_cnf(
                    n=n,
                    epsilon=eps,
                    seed=inst_id
                )
                
                # Run all variants on this instance
                instance_results = {}
                for variant_name, exe_path in executables.items():
                    stats = run_minisat_variant(exe_path, cnf_file, timeout=timeout)
                    
                    config = variant_configs[variant_name]
                    result = AblationResult(
                        variant=variant_name,
                        n_vars=n,
                        epsilon=eps,
                        instance_id=inst_id,
                        result=stats['result'],
                        decisions=stats['decisions'],
                        conflicts=stats['conflicts'],
                        propagations=stats['propagations'],
                        cpu_time=stats['cpu_time'],
                        learning_enabled=config['learning'],
                        vsids_enabled=config['vsids'],
                        restarts_enabled=config['restarts']
                    )
                    
                    results.append(result)
                    instance_results[variant_name] = stats['decisions']
                
                # Report instance results
                count += 1
                if count % 5 == 0:
                    print(f"  Instance {count}/{total}: ", end='')
                    for name in sorted(instance_results.keys()):
                        print(f"{name}={instance_results[name]:>6} ", end='')
                    print()
                
                # Clean up CNF file
                Path(cnf_file).unlink()
    
    # Analysis
    print("\n" + "=" * 70)
    print("ABLATION ANALYSIS: Which features cause the cliff?")
    print("=" * 70)
    
    for n in sizes:
        print(f"\nProblem size n={n}:")
        
        # Group results by epsilon and variant
        size_results = [r for r in results if r.n_vars == n]
        
        eps_variant_decisions = {}
        for eps in epsilon_values:
            eps_variant_decisions[eps] = {}
            for variant_name in variant_configs.keys():
                variant_results = [r for r in size_results 
                                 if r.epsilon == eps and r.variant == variant_name]
                if variant_results:
                    mean_decisions = np.mean([r.decisions for r in variant_results 
                                            if r.decisions >= 0])
                    eps_variant_decisions[eps][variant_name] = mean_decisions
                else:
                    eps_variant_decisions[eps][variant_name] = 0
        
        # Compare variants across epsilon
        print("\n  Epsilon progression (mean decisions):")
        print(f"  {'ε':>6} | {'dpll-base':>12} | {'dpll-l':>12} | "
              f"{'dpll-v':>12} | {'cdcl-full':>12}")
        print("  " + "-" * 66)
        
        for eps in sorted(epsilon_values):
            decisions = eps_variant_decisions[eps]
            print(f"  {eps:>6.2f} | {decisions.get('dpll-base', 0):>12.0f} | "
                  f"{decisions.get('dpll-l', 0):>12.0f} | "
                  f"{decisions.get('dpll-v', 0):>12.0f} | "
                  f"{decisions.get('cdcl-full', 0):>12.0f}")
        
        # Identify when cliff appears for each variant
        print("\n  Cliff identification:")
        
        for variant_name in variant_configs.keys():
            variant_decisions = [eps_variant_decisions[eps].get(variant_name, 0) 
                                for eps in sorted(epsilon_values)]
            
            # Find when decisions explode (>10x increase)
            cliff_eps = None
            for i in range(1, len(variant_decisions)):
                if variant_decisions[i] > 10 * variant_decisions[i-1]:
                    cliff_eps = sorted(epsilon_values)[i]
                    break
            
            config = variant_configs[variant_name]
            features = []
            if config['learning']:
                features.append('L')
            if config['vsids']:
                features.append('V')
            if config['restarts']:
                features.append('R')
            feature_str = '+'.join(features) if features else 'none'
            
            if cliff_eps:
                print(f"    {variant_name:15} (features: {feature_str:10}): "
                      f"Cliff at ε≈{cliff_eps:.2f}")
            else:
                print(f"    {variant_name:15} (features: {feature_str:10}): "
                      f"No cliff detected")
        
        # Interpret results
        print("\n  Interpretation:")
        
        dpll_base_cliff = any(eps_variant_decisions[eps].get('dpll-base', 0) > 10000 
                             for eps in epsilon_values)
        dpll_l_cliff = any(eps_variant_decisions[eps].get('dpll-l', 0) > 10000 
                          for eps in epsilon_values)
        dpll_v_cliff = any(eps_variant_decisions[eps].get('dpll-v', 0) > 10000 
                          for eps in epsilon_values)
        cdcl_cliff = any(eps_variant_decisions[eps].get('cdcl-full', 0) > 10000 
                        for eps in epsilon_values)
        
        if not dpll_base_cliff and dpll_l_cliff:
            print("    → Learning causes the cliff")
        elif not dpll_l_cliff and dpll_v_cliff:
            print("    → VSIDS heuristic causes the cliff")
        elif not dpll_v_cliff and cdcl_cliff:
            print("    → Restarts cause the cliff")
        elif cdcl_cliff and not (dpll_base_cliff or dpll_l_cliff or dpll_v_cliff):
            print("    → Cliff emerges from full CDCL interaction")
        else:
            print("    → Pattern unclear, need more analysis")
    
    # Save results
    output_data = {
        'configuration': {
            'variants': variant_configs,
            'problem_sizes': sizes,
            'epsilon_values': epsilon_values,
            'instances_per_config': instances_per_config,
            'timeout': timeout
        },
        'results': [asdict(r) for r in results]
    }
    
    with open(output_file, 'w') as f:
        json.dump(output_data, f, indent=2)
    
    print(f"\n✓ Results saved to {output_file}")
    print(f"  Total instances: {len(results)}")
    
    return results


def main():
    parser = argparse.ArgumentParser(
        description="Run MiniSat ablation experiments (Priority 1)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
THE MAKE-OR-BREAK EXPERIMENT

Question: Which CDCL features cause the epsilon cliff?

This runs 4 MiniSat variants on identical instances:
1. dpll-base: No learning, random order, no restarts
2. dpll-l: Add learning only
3. dpll-v: Add VSIDS heuristic
4. cdcl-full: Full CDCL (all features)

By comparing where the cliff appears, we determine which features cause it.

Example:
  python run_minisat_ablation.py \\
    --executables minisat_ablation_executables.json \\
    --sizes 100 \\
    --epsilon-values 0.85,0.90,0.95,0.96,0.97,0.98,0.99,1.0 \\
    --instances 100 \\
    --output minisat_ablation_results.json
        """
    )
    
    parser.add_argument('--executables', type=str, 
                       default='minisat_ablation_executables.json',
                       help='JSON file with executable paths')
    parser.add_argument('--sizes', type=str, default='100',
                       help='Problem sizes (comma-separated)')
    parser.add_argument('--epsilon-values', type=str,
                       default='0.85,0.90,0.95,0.96,0.97,0.98,0.99,1.0',
                       help='Epsilon values (comma-separated)')
    parser.add_argument('--instances', type=int, default=100,
                       help='Instances per configuration')
    parser.add_argument('--timeout', type=int, default=300,
                       help='Timeout per instance (seconds)')
    parser.add_argument('--output', type=str, default='minisat_ablation_results.json',
                       help='Output JSON file')
    
    args = parser.parse_args()
    
    # Load executables
    with open(args.executables, 'r') as f:
        executables = json.load(f)
    
    sizes = [int(x) for x in args.sizes.split(',')]
    epsilon_values = [float(x) for x in args.epsilon_values.split(',')]
    
    run_ablation_suite(
        executables=executables,
        sizes=sizes,
        epsilon_values=epsilon_values,
        instances_per_config=args.instances,
        output_file=args.output,
        timeout=args.timeout
    )


if __name__ == '__main__':
    main()
