#!/usr/bin/env python3
"""
Holographic Area Law Test

Tests if constraint graph surface/volume ratio approaches 1 at critical epsilon,
suggesting extremal holographic encoding (information concentrated at boundary).

Measures:
- Build constraint graph from CNF
- Identify boundary nodes via community detection
- Compute S/V ratio across sizes and epsilons

Expected: S/V → 1 as n increases, specifically at ε_c
"""

import argparse
import json
import random
import numpy as np
import networkx as nx
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, asdict
from tqdm import tqdm

from pysat.formula import CNF


@dataclass
class AreaLawResult:
    """Results for holographic area law measurement."""
    epsilon: float
    n_vars: int
    instance_id: int
    
    n_nodes: int  # V = volume
    n_boundary: int  # S = surface (boundary nodes)
    surface_volume_ratio: float  # S/V
    
    n_communities: int
    modularity: float


def generate_hybrid_sat(n_vars: int, epsilon: float, alpha: float = 4.26,
                       seed: Optional[int] = None) -> CNF:
    """Generate (2+ε)-SAT instance."""
    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)
    
    n_clauses = int(alpha * n_vars)
    n_3clauses = int(epsilon * n_clauses)
    n_2clauses = n_clauses - n_3clauses
    
    cnf = CNF()
    
    for _ in range(n_2clauses):
        vars_selected = random.sample(range(1, n_vars + 1), 2)
        signs = [random.choice([-1, 1]) for _ in range(2)]
        clause = [signs[i] * vars_selected[i] for i in range(2)]
        cnf.append(clause)
    
    for _ in range(n_3clauses):
        vars_selected = random.sample(range(1, n_vars + 1), 3)
        signs = [random.choice([-1, 1]) for _ in range(3)]
        clause = [signs[i] * vars_selected[i] for i in range(3)]
        cnf.append(clause)
    
    return cnf


def build_constraint_graph(cnf: CNF) -> nx.Graph:
    """
    Build constraint graph where nodes are variables and edges connect
    variables that appear together in clauses.
    """
    G = nx.Graph()
    
    # Add all variables as nodes
    all_vars = set()
    for clause in cnf.clauses:
        all_vars.update(abs(lit) for lit in clause)
    
    G.add_nodes_from(all_vars)
    
    # Add edges for variables appearing together in clauses
    for clause in cnf.clauses:
        vars_in_clause = [abs(lit) for lit in clause]
        for i in range(len(vars_in_clause)):
            for j in range(i+1, len(vars_in_clause)):
                if G.has_edge(vars_in_clause[i], vars_in_clause[j]):
                    G[vars_in_clause[i]][vars_in_clause[j]]['weight'] += 1
                else:
                    G.add_edge(vars_in_clause[i], vars_in_clause[j], weight=1)
    
    return G


def compute_boundary_nodes(G: nx.Graph) -> Tuple[int, int, float]:
    """
    Identify boundary nodes via community detection.
    
    Boundary nodes are those that connect different communities.
    
    Returns:
        (n_boundary_nodes, n_communities, modularity)
    """
    try:
        # Use Louvain community detection
        communities = nx.community.louvain_communities(G)
        
        # Build community membership dict
        node_to_community = {}
        for i, comm in enumerate(communities):
            for node in comm:
                node_to_community[node] = i
        
        # Find boundary nodes
        boundary_nodes = set()
        for node in G.nodes():
            node_comm = node_to_community.get(node, -1)
            for neighbor in G.neighbors(node):
                neighbor_comm = node_to_community.get(neighbor, -1)
                if node_comm != neighbor_comm:
                    boundary_nodes.add(node)
                    break
        
        # Compute modularity
        modularity = nx.community.modularity(G, communities)
        
        return len(boundary_nodes), len(communities), modularity
        
    except:
        # Fallback if community detection fails
        return len(G.nodes()), 1, 0.0


def run_area_law_test(n_vars: int,
                     epsilon_values: List[float],
                     n_instances: int,
                     output_file: Path) -> dict:
    """Run holographic area law test."""
    
    print(f"\n{'='*80}")
    print(f"HOLOGRAPHIC AREA LAW TEST: n={n_vars}")
    print(f"Testing {len(epsilon_values)} epsilon values, {n_instances} instances each")
    print(f"{'='*80}\n")
    
    all_results = []
    
    for epsilon in tqdm(epsilon_values, desc="Epsilon scan"):
        for instance_id in range(n_instances):
            # Generate instance
            seed = hash((n_vars, epsilon, instance_id)) % (2**31)
            cnf = generate_hybrid_sat(n_vars, epsilon, 4.26, seed)
            
            # Build constraint graph
            G = build_constraint_graph(cnf)
            
            # Compute boundary
            n_boundary, n_communities, modularity = compute_boundary_nodes(G)
            
            n_nodes = len(G.nodes())
            sv_ratio = n_boundary / n_nodes if n_nodes > 0 else 0.0
            
            result = AreaLawResult(
                epsilon=float(epsilon),
                n_vars=int(n_vars),
                instance_id=int(instance_id),
                n_nodes=int(n_nodes),
                n_boundary=int(n_boundary),
                surface_volume_ratio=float(sv_ratio),
                n_communities=int(n_communities),
                modularity=float(modularity)
            )
            
            all_results.append(result)
    
    # Compute statistics per epsilon
    eps_stats = {}
    for eps in epsilon_values:
        eps_results = [r for r in all_results if abs(r.epsilon - eps) < 0.001]
        
        if eps_results:
            sv_ratios = [r.surface_volume_ratio for r in eps_results]
            
            eps_stats[f"{eps:.3f}"] = {
                'sv_ratio_mean': float(np.mean(sv_ratios)),
                'sv_ratio_std': float(np.std(sv_ratios)),
                'sv_ratio_median': float(np.median(sv_ratios)),
                'n_communities_mean': float(np.mean([r.n_communities for r in eps_results])),
                'modularity_mean': float(np.mean([r.modularity for r in eps_results])),
                'n_samples': len(eps_results)
            }
    
    # Find maximum S/V ratio
    max_sv = max(stats['sv_ratio_mean'] for stats in eps_stats.values())
    eps_at_max = min(float(eps) for eps, stats in eps_stats.items()
                     if abs(stats['sv_ratio_mean'] - max_sv) < 0.001)
    
    print(f"\nMax S/V ratio: {max_sv:.4f} at ε = {eps_at_max:.3f}")
    print(f"Holographic limit (S/V = 1.0): deviation = {abs(max_sv - 1.0):.4f}")
    
    # Save results
    output = {
        'parameters': {
            'n_vars': n_vars,
            'epsilon_values': [float(e) for e in epsilon_values],
            'n_instances': n_instances
        },
        'raw_results': [asdict(r) for r in all_results],
        'summary': {
            'epsilon_stats': eps_stats,
            'max_sv_ratio': max_sv,
            'epsilon_at_max_sv': eps_at_max,
            'holographic_limit': 1.0,
            'deviation_from_limit': abs(max_sv - 1.0)
        }
    }
    
    with open(output_file, 'w') as f:
        json.dump(output, f, indent=2)
    
    print(f"Results saved to: {output_file}")
    
    return output


def main():
    parser = argparse.ArgumentParser(description='Holographic area law test')
    parser.add_argument('--sizes', type=str, default='50,100,200,300,500',
                       help='Comma-separated problem sizes')
    parser.add_argument('--epsilon-min', type=float, default=0.85)
    parser.add_argument('--epsilon-max', type=float, default=1.0)
    parser.add_argument('--epsilon-step', type=float, default=0.02)
    parser.add_argument('--instances', type=int, default=100)
    parser.add_argument('--output', type=str, default='holographic_area_law.json')
    
    args = parser.parse_args()
    
    sizes = [int(s) for s in args.sizes.split(',')]
    epsilon_values = np.arange(args.epsilon_min, args.epsilon_max + args.epsilon_step/2,
                              args.epsilon_step).tolist()
    
    for n in sizes:
        output_file = Path(args.output.replace('.json', f'_n{n}.json'))
        run_area_law_test(
            n_vars=n,
            epsilon_values=epsilon_values,
            n_instances=args.instances,
            output_file=output_file
        )


if __name__ == '__main__':
    main()
