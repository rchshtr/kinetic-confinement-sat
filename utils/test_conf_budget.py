#!/usr/bin/env python3
"""Quick test: does conf_budget + solve_limited terminate?"""
import numpy as np
from pysat.formula import CNF
from pysat.solvers import Glucose3, Minisat22, Cadical153
import time

def gen(n, eps, seed):
    rng = np.random.RandomState(seed)
    m = int(4.26 * n)
    cnf = CNF()
    for _ in range(m):
        k = 3 if rng.random() < eps else 2
        v = rng.choice(n, size=k, replace=False) + 1
        s = rng.choice([1, -1], size=k)
        cnf.append([int(a*b) for a,b in zip(s,v)])
    return cnf

# Test at n=300, eps=1.0 — this is where it gets stuck 
for i in range(5):
    cnf = gen(300, 1.0, seed=420000+300000+100+i)
    for name, cls in [("Glucose3", Glucose3), ("Minisat22", Minisat22), ("Cadical153", Cadical153)]:
        solver = cls()
        solver.append_formula(cnf.clauses)
        solver.conf_budget(10000)  # max 10k conflicts
        t0 = time.time()
        result = solver.solve_limited()
        t1 = time.time()
        stats = solver.accum_stats()
        solver.delete()
        label = {True: "SAT", False: "UNSAT", None: "BUDGET"}[result]
        print(f"  inst={i} {name:12s}: {label:6s}  {t1-t0:.3f}s  "
              f"conflicts={stats['conflicts']} decisions={stats['decisions']}")

print("\nDone! conf_budget works.")
