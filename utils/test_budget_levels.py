#!/usr/bin/env python3
"""Find what conflict budget is needed for n=300 ε=1.0"""
import numpy as np
from pysat.formula import CNF
from pysat.solvers import Glucose3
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

budgets = [50000, 100000, 500000, 1000000]

for budget in budgets:
    sat = 0; unsat = 0; over = 0
    t0 = time.time()
    for i in range(20):
        cnf = gen(300, 1.0, seed=420000+300000+100+i)
        solver = Glucose3()
        solver.append_formula(cnf.clauses)
        solver.conf_budget(budget)
        result = solver.solve_limited()
        solver.delete()
        if result is True: sat += 1
        elif result is False: unsat += 1
        else: over += 1
    t1 = time.time()
    print(f"budget={budget:>8d}:  SAT={sat:2d}  UNSAT={unsat:2d}  OVER={over:2d}  time={t1-t0:.1f}s")
