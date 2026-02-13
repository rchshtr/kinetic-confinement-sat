#!/usr/bin/env python3
"""Quick test of PHP formula generation and solving."""

from pysat.formula import CNF
from pysat.solvers import Glucose3
import time

def generate_php(n_pigeons, n_holes):
    """Generate PHP CNF."""
    cnf = CNF()
    
    # Each pigeon in ≥1 hole
    for p in range(1, n_pigeons + 1):
        clause = [(p-1)*n_holes + h for h in range(1, n_holes + 1)]
        cnf.append(clause)
    
    # Each hole ≤1 pigeon
    for h in range(1, n_holes + 1):
        for p1 in range(1, n_pigeons + 1):
            for p2 in range(p1 + 1, n_pigeons + 1):
                cnf.append([-((p1-1)*n_holes + h), -((p2-1)*n_holes + h)])
    
    return cnf

print("Testing PHP instances...")
print()

test_cases = [
    (11, 10, 0),   # PHP(11, 10) - minimal
    (15, 10, 5),   # PHP(15, 10) - k=5
    (20, 10, 10),  # PHP(20, 10) - k=10
    (25, 10, 15),  # PHP(25, 10) - k=15
]

for n_pigeons, n_holes, k in test_cases:
    cnf = generate_php(n_pigeons, n_holes)
    slack_ratio = k / n_holes
    
    print(f"PHP({n_pigeons},{n_holes}) - k/n={slack_ratio:.2f}")
    print(f"  Vars: {n_pigeons*n_holes}, Clauses: {len(cnf.clauses)}")
    
    solver = Glucose3(bootstrap_with=cnf.clauses)
    start = time.time()
    is_sat = solver_solve()
    elapsed = time.time() - start
    
    stats = solver.accum_stats()
    decisions = stats.get('decisions', 0)
    conflicts = stats.get('conflicts', 0)
    
    print(f"  Result: {'SAT' if is_sat else 'UNSAT'}")
    print(f"  Time: {elapsed:.3f}s")
    print(f"  Decisions: {decisions:,}")
    print(f"  Conflicts: {conflicts:,}")
    print()
    
    solver.delete()

print("✓ All tests complete")
