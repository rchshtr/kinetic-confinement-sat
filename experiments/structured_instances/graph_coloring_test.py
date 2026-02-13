#!/usr/bin/env python3
"""
GRAPH COLORING: 3-Colorability Hardness Test

Tests whether (2+ε)-SAT phenomenon transfers to structured instances.

Converts graph 3-coloring to SAT:
- For each vertex v and color c: variable x_{v,c}
- Constraints:
  1. Each vertex has ≥1 color: ∨_{c} x_{v,c}
  2. Each vertex has ≤1 color: ¬x_{v,c1} ∨ ¬x_{v,c2} for all c1≠c2
  3. Adjacent vertices differ: ¬x_{u,c} ∨ ¬x_{v,c} for edge (u,v)

Graph types:
1. Random G(n,p): Erdős-Rényi with varying edge density
2. Regular: k-regular graphs
3. Scale-free: Barabási-Albert
4. Planted: Random 3-colorable (solution known)

Expected: Hardness cliff near chromatic number transition p_c
"""

import argparse
import json
import random
import time
import numpy as np
from pathlib import Path
from typing import List, Tuple, Set, Dict
from dataclasses import dataclass, asdict
from tqdm import tqdm

from pysat.formula import CNF
from pysat.solvers import Minisat22, Glucose3, Cadical153


@dataclass
class ColoringResult:
    """Result from graph coloring test."""
    n_vertices: int
    edge_density: float  # p in G(n,p)
    graph_type: str  # "random", "regular", "scale_free", "planted"
    k_colors: int  # Number of colors (usually 3)
    instance_id: int
    solver_name: str
    
    # SAT encoding stats
    n_vars: int  # n * k
    n_clauses: int
    clause_size_dist: Dict[int, int]  # {size: count}
    
    # Solver stats
    decisions: int
    propagations: int
    conflicts: int
    solve_time: float
    is_sat: bool
    is_planted_sat: bool  # If planted solution exists, was it SAT?


def generate_random_graph(n_vertices: int, p: float, seed: int = None) -> List[Tuple[int, int]]:
    """Generate Erdős-Rényi random graph G(n,p)."""
    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)
    
    edges = []
    for u in range(n_vertices):
        for v in range(u + 1, n_vertices):
            if random.random() < p:
                edges.append((u, v))
    return edges


def generate_regular_graph(n_vertices: int, degree: int, seed: int = None) -> List[Tuple[int, int]]:
    """Generate k-regular graph (approximately)."""
    if seed is not None:
        random.seed(seed)
    
    # Simple construction: random matching repeated
    if degree * n_vertices % 2 != 0:
        degree += 1  # Make even
    
    edges = set()
    vertices = list(range(n_vertices))
    
    for _ in range(degree // 2):
        random.shuffle(vertices)
        for i in range(0, n_vertices - 1, 2):
            u, v = vertices[i], vertices[i + 1]
            edges.add((min(u, v), max(u, v)))
    
    return list(edges)


def generate_barabasi_albert(n_vertices: int, m: int, seed: int = None) -> List[Tuple[int, int]]:
    """Generate scale-free graph using BA model."""
    if seed is not None:
        random.seed(seed)
    
    edges = []
    degrees = [0] * n_vertices
    
    # Start with m+1 vertices fully connected
    for u in range(m + 1):
        for v in range(u + 1, m + 1):
            edges.append((u, v))
            degrees[u] += 1
            degrees[v] += 1
    
    # Add remaining vertices with preferential attachment
    for new_v in range(m + 1, n_vertices):
        # Select m vertices with probability ∝ degree
        total_degree = sum(degrees[:new_v])
        if total_degree == 0:
            targets = random.sample(range(new_v), min(m, new_v))
        else:
            targets = []
            for _ in range(m):
                r = random.random() * total_degree
                cumsum = 0
                for u in range(new_v):
                    cumsum += degrees[u]
                    if cumsum >= r:
                        if u not in targets:
                            targets.append(u)
                        break
        
        for u in targets:
            edges.append((u, new_v))
            degrees[u] += 1
            degrees[new_v] += 1
    
    return edges


def generate_planted_3coloring(n_vertices: int, p: float, seed: int = None) -> Tuple[List[Tuple[int, int]], List[int]]:
    """Generate graph with planted 3-coloring."""
    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)
    
    # Assign colors randomly
    colors = [random.randint(0, 2) for _ in range(n_vertices)]
    
    # Add edges only between vertices with DIFFERENT colors
    edges = []
    for u in range(n_vertices):
        for v in range(u + 1, n_vertices):
            if colors[u] != colors[v] and random.random() < p:
                edges.append((u, v))
    
    return edges, colors


def graph_to_sat(n_vertices: int, edges: List[Tuple[int, int]], k_colors: int = 3) -> CNF:
    """
    Convert graph k-coloring to SAT.
    
    Variable encoding: x_{v,c} = vertex v has color c
    Variable ID: v * k_colors + c + 1 (SAT uses 1-indexed)
    """
    cnf = CNF()
    
    def var_id(vertex: int, color: int) -> int:
        return vertex * k_colors + color + 1
    
    # Constraint 1: Each vertex has at least one color
    for v in range(n_vertices):
        clause = [var_id(v, c) for c in range(k_colors)]
        cnf.append(clause)
    
    # Constraint 2: Each vertex has at most one color
    for v in range(n_vertices):
        for c1 in range(k_colors):
            for c2 in range(c1 + 1, k_colors):
                cnf.append([-var_id(v, c1), -var_id(v, c2)])
    
    # Constraint 3: Adjacent vertices have different colors
    for u, v in edges:
        for c in range(k_colors):
            cnf.append([-var_id(u, c), -var_id(v, c)])
    
    return cnf


def analyze_clause_distribution(cnf: CNF) -> Dict[int, int]:
    """Get distribution of clause sizes."""
    dist = {}
    for clause in cnf.clauses:
        size = len(clause)
        dist[size] = dist.get(size, 0) + 1
    return dist


def test_coloring_instance(
    n_vertices: int,
    edge_density: float,
    graph_type: str,
    k_colors: int,
    instance_id: int,
    solver_name: str,
    seed: int = None
) -> ColoringResult:
    """Test a single graph coloring instance."""
    
    # Generate graph
    if graph_type == "random":
        edges = generate_random_graph(n_vertices, edge_density, seed)
        is_planted = False
        planted_colors = None
    elif graph_type == "regular":
        degree = max(2, int(edge_density * n_vertices))
        edges = generate_regular_graph(n_vertices, degree, seed)
        is_planted = False
        planted_colors = None
    elif graph_type == "scale_free":
        m = max(1, int(edge_density * n_vertices / 2))
        edges = generate_barabasi_albert(n_vertices, m, seed)
        is_planted = False
        planted_colors = None
    elif graph_type == "planted":
        edges, planted_colors = generate_planted_3coloring(n_vertices, edge_density, seed)
        is_planted = True
    else:
        raise ValueError(f"Unknown graph type: {graph_type}")
    
    # Convert to SAT
    cnf = graph_to_sat(n_vertices, edges, k_colors)
    n_vars = n_vertices * k_colors
    n_clauses = len(cnf.clauses)
    clause_dist = analyze_clause_distribution(cnf)
    
    # Solve
    if solver_name.lower() == "minisat":
        solver = Minisat22(bootstrap_with=cnf.clauses)
    elif solver_name.lower() == "glucose":
        solver = Glucose3(bootstrap_with=cnf.clauses)
    elif solver_name.lower() == "cadical":
        solver = Cadical153(bootstrap_with=cnf.clauses)
    else:
        raise ValueError(f"Unknown solver: {solver_name}")
    
    start = time.time()
    is_sat = solver.solve()
    solve_time = time.time() - start
    
    # Get statistics
    stats = solver.accum_stats()
    decisions = stats.get('decisions', 0)
    propagations = stats.get('propagations', 0)
    conflicts = stats.get('conflicts', 0)
    
    solver.delete()
    
    return ColoringResult(
        n_vertices=n_vertices,
        edge_density=edge_density,
        graph_type=graph_type,
        k_colors=k_colors,
        instance_id=instance_id,
        solver_name=solver_name,
        n_vars=n_vars,
        n_clauses=n_clauses,
        clause_size_dist=clause_dist,
        decisions=decisions,
        propagations=propagations,
        conflicts=conflicts,
        solve_time=solve_time,
        is_sat=is_sat,
        is_planted_sat=is_planted if is_planted else is_sat
    )


def main():
    parser = argparse.ArgumentParser(description="Graph 3-coloring hardness test")
    parser.add_argument("--vertices", type=int, default=50, help="Number of vertices")
    parser.add_argument("--densities", type=str, default="0.05,0.10,0.15,0.20,0.25,0.30",
                       help="Edge densities (comma-separated)")
    parser.add_argument("--graph-types", type=str, default="random,planted",
                       help="Graph types (comma-separated)")
    parser.add_argument("--instances", type=int, default=50, help="Instances per density")
    parser.add_argument("--solvers", type=str, default="Glucose,MiniSat,CaDiCaL",
                       help="Solvers (comma-separated)")
    parser.add_argument("--k-colors", type=int, default=3, help="Number of colors")
    parser.add_argument("--output", type=str, default="graph_coloring_results.json",
                       help="Output file")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    args = parser.parse_args()
    
    densities = [float(x) for x in args.densities.split(",")]
    graph_types = args.graph_types.split(",")
    solvers = args.solvers.split(",")
    
    results = []
    
    total = len(densities) * len(graph_types) * args.instances * len(solvers)
    pbar = tqdm(total=total, desc="Graph coloring tests")
    
    for density in densities:
        for graph_type in graph_types:
            for inst in range(args.instances):
                for solver in solvers:
                    seed = args.seed + len(results)
                    
                    try:
                        result = test_coloring_instance(
                            n_vertices=args.vertices,
                            edge_density=density,
                            graph_type=graph_type,
                            k_colors=args.k_colors,
                            instance_id=inst,
                            solver_name=solver,
                            seed=seed
                        )
                        results.append(asdict(result))
                        
                    except Exception as e:
                        print(f"\nError at density={density}, type={graph_type}, "
                              f"inst={inst}, solver={solver}: {e}")
                    
                    pbar.update(1)
                    
                    # Progress report every 100 instances
                    if len(results) % 100 == 0:
                        pbar.set_postfix({
                            "density": density,
                            "type": graph_type,
                            "completed": len(results)
                        })
    
    pbar.close()
    
    # Save results
    output_path = Path(args.output)
    with open(output_path, 'w') as f:
        json.dump({
            "metadata": {
                "n_vertices": args.vertices,
                "densities": densities,
                "graph_types": graph_types,
                "k_colors": args.k_colors,
                "instances_per_density": args.instances,
                "solvers": solvers,
                "total_experiments": len(results),
                "seed": args.seed
            },
            "results": results
        }, f, indent=2)
    
    print(f"\n✓ Completed {len(results)} experiments")
    print(f"✓ Saved to {output_path}")
    
    # Quick analysis
    if results:
        avg_decisions = np.mean([r['decisions'] for r in results])
        avg_time = np.mean([r['solve_time'] for r in results])
        sat_ratio = np.mean([r['is_sat'] for r in results])
        
        print(f"\nQuick Stats:")
        print(f"  Avg decisions: {avg_decisions:.0f}")
        print(f"  Avg time: {avg_time:.3f}s")
        print(f"  SAT ratio: {sat_ratio:.2%}")


if __name__ == "__main__":
    main()
