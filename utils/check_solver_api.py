#!/usr/bin/env python3
"""Check what stats PySAT solvers expose."""

from pysat.solvers import Glucose3, Minisat22, Cadical153
from pysat.formula import CNF
import numpy as np

# Generate a small test instance
np.random.seed(42)
n = 50
alpha = 4.26
m = int(alpha * n)
cnf = CNF()
for _ in range(m):
    vs = np.random.choice(n, size=3, replace=False) + 1
    signs = np.random.choice([1, -1], size=3)
    cnf.append([int(s*v) for s,v in zip(signs, vs)])

# Test each solver
for SolverClass, name in [(Glucose3, 'Glucose3'), (Minisat22, 'Minisat22'), (Cadical153, 'Cadical153')]:
    s = SolverClass()
    for c in cnf.clauses:
        s.add_clause(c)
    result = s.solve()
    stats = s.accum_stats()
    print(f'=== {name} ===')
    print(f'  Result: {result}')
    print(f'  Stats: {stats}')
    print(f'  Methods: {[m for m in dir(s) if not m.startswith("_")]}')
    print()
    s.delete()
