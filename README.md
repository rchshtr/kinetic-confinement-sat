# Kinetic Confinement in SAT: Experimental Code & Data

**Propagation Fixpoint Depth at the 3-SAT Phase Transition**

Code repository for: *Propagation Fixpoint Depth Reveals Kinetic Confinement at the 3-SAT Phase Transition*  
A. Recheshter and Entelec AI Protocol (2026)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.18476562.svg)](https://doi.org/10.5281/zenodo.18476562)

---

## Overview

This repository contains all experimental code, solver implementations, analysis scripts, and raw data for measuring **propagation fixpoint depth** — a structural observable that quantifies the minimal fraction of variables a CDCL solver must decide before Boolean Constraint Propagation (BCP) determines the rest.

### Key Findings

| Result | Value | Evidence |
|--------|-------|----------|
| Fixpoint depth at 3-SAT threshold | d/n ≈ 0.26 | 1,000+ instances, n=100–500 |
| Correlation with difficulty | \|r\| < 0.14 | Uncorrelated across 15× hardness variation |
| WalkSAT agreement | Δ ≤ 0.02 | Solver-independent structural property |
| Threshold specificity | 27% drop from α=3.5 | d/n drops while decisions explode |
| SC-MAB decision reduction | 40–55% median | Structural branching beats VSIDS |

---

## Repository Structure

```
kinetic-confinement-sat/
├── solvers/                          # Core solver implementations
│   ├── kcdcl_native.py               # Native CDCL engine (Python, ~975 lines)
│   ├── softcut_mab_solver.py         # Soft-Cut MAB (SC-MAB) algorithm
│   ├── kcdcl_solver.py               # K-CDCL meta-solver (PySAT wrapper)
│   ├── confinement_aware_solver.py   # Adaptive CDCL with telemetry signals
│   └── survey_propagation.py         # Survey Propagation (SP) implementation
│
├── experiments/
│   ├── fixpoint_depth/               # Core fixpoint depth measurements
│   ├── benchmarks/                   # Benchmark runners (paired comparisons)
│   ├── reviewer_response/            # Experiments addressing reviewer questions
│   ├── mechanism_tests/              # 22 causal mechanism hypothesis tests
│   ├── solver_comparison/            # Cross-solver universality tests
│   ├── structured_instances/         # Non-random SAT instance tests
│   └── thermodynamic/                # Landauer bound / energy analysis
│
├── analysis/                         # Statistical analysis & verification
├── figures/                          # Publication figure generation
├── data/                             # Raw experimental data (JSON)
├── utils/                            # Monitoring & utility scripts
└── exploratory/                      # Exploratory analyses (not in paper)
    ├── physics_analogies/            # Black hole / condensed matter analogies
    └── quantum/                      # Quantum algorithm simulations
```

---

## Test Methodology

### 1. Instance Generation

All experiments use **random k-SAT instances** generated with controlled parameters:

- **Clause-to-variable ratio:** α = m/n, where m = number of clauses, n = number of variables
- **3-SAT threshold:** α_c ≈ 4.267 (Mertens, Mézard & Zecchina, 2006)
- **ε-parameterization:** Instances generated at α = 4.26 with clause structure (2+ε)-SAT, where ε ∈ [0, 1] controls proximity to the phase transition
- **Instance filtering:** Only satisfiable instances verified by CaDiCaL are used
- **Random seeds:** All experiments use seed=42 for exact reproducibility

**Sizes tested:** n ∈ {50, 75, 100, 150, 200, 300, 400, 500}

### 2. Fixpoint Depth Measurement

The **propagation fixpoint depth** d is measured as follows:

```
Algorithm: MeasureFixpointDepth(F, assignment)
  Input:  CNF formula F, satisfying assignment σ
  Output: fixpoint depth d

  1. Initialize assigned = ∅
  2. d ← 0
  3. While |assigned| < n:
     a. Select unassigned variable v (VSIDS order)
     b. Set v ← σ(v)  (use known solution value)
     c. d ← d + 1  (count seed decision)
     d. Run BCP from current partial assignment
     e. Add all propagated variables to assigned
  4. Return d
```

The ratio d/n measures what fraction of variables require explicit decisions vs. being determined by constraint propagation.

**Key controls:**
- **Solver backends:** CaDiCaL, MiniSat, Glucose3 (via PySAT), native CDCL, WalkSAT
- **Conflict budget:** 50K conflicts per instance (truncates hardest instances)
- **Statistical power:** 50–100 instances for descriptive analyses; 1,000+ for confirmatory claims
- **Bootstrap confidence intervals:** 95% CIs via 10,000 bootstrap resamples

### 3. Decomposition Methodology

Fixpoint depth is decomposed into two components:

1. **Structural baseline** (b/n ≈ 0.10–0.14): Fixpoint depth when propagating the *correct* satisfying assignment — measures intrinsic constraint density
2. **Navigation component** (d/n − b/n ≈ 0.15–0.16): Excess depth from needing to navigate solution space — the cost of finding vs. verifying

**Procedure:**
- For each satisfiable instance, extract one solution via CDCL
- Measure fixpoint depth using this known solution (correct-assignment depth)
- For structural baseline: measure depth when propagating a random assignment until contradiction
- Navigation component = total depth − structural baseline

**Caveat:** The decomposition is ordering-dependent (±0.04 across 10 random orderings). Results are reported as means with variance.

### 4. Statistical Framework

| Analysis Type | Instances | Method |
|---------------|-----------|--------|
| Central tendencies | 50–100 per size | Mean ± SE, bootstrap 95% CI |
| Correlation tests | 1,000+ | Pearson r, Spearman ρ |
| Group comparisons | 1,000+ | Welch's t-test, ANOVA |
| Scaling analysis | 3+ sizes | AIC/BIC model comparison |
| Multiple testing | All claims | Bonferroni/FDR correction |
| Effect sizes | All comparisons | Cohen's d |

### 5. Frozen Fraction Comparison

Frozen fraction (the probability a variable takes the same value in all solutions) is estimated via two methods:

1. **Blocking-clause enumeration:** Find multiple solutions by iteratively adding blocking clauses; compute per-variable agreement fraction
2. **Belief propagation marginals:** Run BP (1000 iterations, threshold > 0.99 for frozen classification)

Both methods have known limitations at the 3-SAT threshold (blocking clauses oversample within clusters; BP often fails to converge).

### 6. Solver Validation Protocol

All custom solvers are validated against production implementations:

- **Native CDCL:** Validated against PySAT/CaDiCaL on all benchmark instances
- **Correctness:** Every reported solution verified independently
- **Cross-solver consistency:** Fixpoint depth measured with multiple solver backends; results agree within SE

---

## The Soft-Cut MAB (SC-MAB) Algorithm

### Motivation

CDCL solvers at the 3-SAT phase transition exhibit a characteristic pattern: fixpoint depth remains at ~0.26 while decisions explode exponentially. VSIDS optimizes for *local* conflict activity but misses *global* constraint graph structure. SC-MAB exploits structural information to escape this pattern.

### Algorithm Description

SC-MAB operates in two phases:

#### Phase 1: Red Cut (Structural)

Decisions follow the full variable degree ordering (highest clause-occurrence degree first). The structural core C is defined as the top 10% of variables by degree. VSIDS activity scores are updated normally in the background but do *not* influence decisions during this phase.

**Rationale:** If BCP cascades terminate at depth ~0.25n because the structural core concentrates the constraint bottleneck, resolving the core *first* should either force longer cascades or trigger earlier, more informative conflicts.

#### Phase 2: Dissolve (Adaptive)

When the **Core Frustration Index (CFI)** exceeds threshold τ, the structural commitment is released and the solver reverts to standard VSIDS.

```
Definition: Core Frustration Index (CFI)

Let C = structural core (top 10% by degree).
After learning a clause with literal set L:

  CFI_instant = |{v ∈ C : v ∈ var(L)}| / |L|

  CFI_running = exponential moving average (α = 0.05)
```

The CFI is **scale-invariant**: it measures the *fraction* of conflict activity concentrated in the core, not an absolute count. If 80% of learned clause literals involve core variables, the core is toxic regardless of problem size.

**Critical design feature:** When dissolving to VSIDS, activity scores are *not purged*. The inflated scores on core variables — accumulated during the red cut — encode precisely the information VSIDS needs to backtrack away from the toxic region.

#### Re-engagement

After restarts, SC-MAB may re-engage the red cut if CFI drops below 0.4τ, indicating VSIDS has navigated away from the toxic region and a fresh structural attempt is warranted.

### Implementation

The complete SC-MAB implementation is in [`solvers/softcut_mab_solver.py`](solvers/softcut_mab_solver.py).

The native CDCL engine providing the solver infrastructure (two-watched-literal BCP, 1UIP conflict analysis, non-chronological backtracking, clause learning with LBD scoring, geometric restarts) is in [`solvers/kcdcl_native.py`](solvers/kcdcl_native.py).

### Results Summary

| Size | Heuristic | Median Decisions | Win% vs VSIDS | Worst-case ratio |
|------|-----------|-----------------|---------------|-----------------|
| n=100 | SC-MAB(τ=0.80) | 136 | 74% | 19.9× |
| n=150 | SC-MAB(τ=0.60) | 860 | 65% | 20.5× |
| n=200 | SC-MAB(τ=0.70) | 9,674 | 67% | 10.1× |

**Key properties:**
- **40–55% median decision reduction** across all tested sizes
- **Win rate grows with n:** advantage increases at larger problem sizes
- **Worst-case taming:** SC-MAB's dissolve mechanism limits worst-case to 10× at n=200, vs. pure InverseMAB's 36×
- **Wall-clock speedup:** Despite identical per-decision machinery, 2.6–4.8× wall-clock speedup due to fewer decisions

### Limitations

- **Toy solver:** Pure Python, ~1000× slower than production C++ solvers. Lacks phase saving, LBD-based restarts, inprocessing.
- **Per-instance mean ratio > 1:** On any single instance, expected cost exceeds VSIDS. Benefit is in aggregate.
- **Small samples at n=200:** Only 15 instances due to computational cost.
- **Random instances only:** Untested on structured/industrial SAT.

---

## Experimental Modules

### Core Measurements (`experiments/fixpoint_depth/`)

| Script | Description | Paper Section |
|--------|-------------|---------------|
| `depth_scaling_experiment.py` | Primary fixpoint depth measurement | §3.1–3.2 |
| `depth_scaling_final.py` | With conflict budget for reliable termination | §3.1 |
| `depth_control_alpha.py` | Control: α=3.5 (easy) vs α=4.26 (threshold) | §3.5 |
| `decomposition_extended.py` | Structural/navigation depth decomposition | §3.6–3.7 |
| `ordering_variance_experiment.py` | Variable ordering robustness (±0.04) | §3.7 |
| `four_sat_experiment.py` | 4-SAT generalization test | §4 |
| `frozen_fraction_experiment.py` | Frozen fraction vs fixpoint depth | §3.6 |
| `comprehensive_epsilon_discovery.py` | Fine-grained ε scan (Δε=0.01) | §3 |
| `propagation_peak_test.py` | Unit propagation chain length peak | §3.3 |
| `depth_divergence_measurement.py` | Depth divergence near threshold | §3.4 |

### Benchmarks (`experiments/benchmarks/`)

| Script | Description | Paper Section |
|--------|-------------|---------------|
| `scmab_benchmark.py` | SC-MAB vs VSIDS paired comparison | §7.4 |
| `scmab_n200_benchmark.py` | n=200 extended SC-MAB benchmark | §7.4 |
| `kcdcl_native_benchmark.py` | Native CDCL heuristic comparison | §7.1 |
| `walksat_n200_experiment.py` | WalkSAT fixpoint depth at n=200 | §3.10 |
| `confinement_aware_benchmark.py` | Adaptive solver benchmark | §7 |

### Mechanism Tests (`experiments/mechanism_tests/`)

22 hypothesis tests probing causal mechanisms for the computational cliff:

| Test | Script | What It Tests |
|------|--------|---------------|
| Backbone emergence | `backbone_analysis.py` | Frozen variables in all solutions |
| Branching factor | `branching_factor_analysis.py` | Search tree branching b(ε) transition |
| Cluster shattering | `cluster_shattering_analysis.py` | Solution space fragmentation |
| Core-periphery | `core_periphery_analysis.py` | Constraint graph heterogeneity |
| Frustration cycles | `frustration_analysis.py` | Locally unsatisfiable constraint cycles |
| Ghost funnels | `ghost_funnel_analysis.py` | Failed branch Hamming distance |
| Propagation velocity | `logical_propagation_velocity_test.py` | BCP cascade length degradation |
| Percolation | `percolation_analysis.py` | Giant component threshold |
| Proof divergence | `proof_divergence_test.py` | Hamming distance between failed branches |
| Unit propagation | `unit_propagation_test.py` | UP chain length vs ε |

### Solver Comparison (`experiments/solver_comparison/`)

| Script | Description |
|--------|-------------|
| `multi_solver_extended_test.py` | 5+ solvers including WalkSAT, ProbSAT |
| `walksat_comparison.py` | WalkSAT vs CDCL universality |
| `survey_propagation_comparison.py` | SP vs CDCL — message-passing comparison |
| `test_cdcl_ablation.py` | CDCL feature ablation (DPLL → full CDCL) |
| `planted_sat_test.py` | Planted-SAT control experiment |

---

## Data Format

All experimental results are stored as JSON in `data/`. Example structure:

```json
{
  "parameters": {
    "n": 100,
    "alpha": 4.267,
    "epsilon": 1.0,
    "num_instances": 100,
    "seed": 42
  },
  "results": {
    "depth_ratios": [0.25, 0.27, 0.26, ...],
    "mean_depth_ratio": 0.261,
    "std_depth_ratio": 0.032,
    "decisions": [287, 312, 245, ...],
    "mean_decisions": 346
  }
}
```

---

## Requirements

```
python >= 3.10
python-sat >= 1.8      # PySAT (CaDiCaL, Glucose3, MiniSat backends)
numpy >= 1.24
scipy >= 1.10
matplotlib >= 3.7      # For figure generation
```

### Installation

```bash
git clone https://github.com/rchshtr/kinetic-confinement-sat.git
cd kinetic-confinement-sat
python -m venv .venv
source .venv/bin/activate
pip install python-sat numpy scipy matplotlib
```

### Quick Start

```bash
# Run fixpoint depth measurement at n=100, threshold
python experiments/fixpoint_depth/depth_scaling_final.py

# Run SC-MAB benchmark
python experiments/benchmarks/scmab_benchmark.py

# Generate publication figures
python figures/generate_kinetic_confinement_figure.py
```

---

## Reproducibility

- **All experiments use `seed=42`** for exact reproducibility
- **27,100+ experiments** documented in the complete experimental log
- **Raw data** included in `data/` directory (74 JSON files)
- **Every numerical claim** in the paper can be verified via `analysis/verify_calculations.py`

---

## Citation

```bibtex
@article{recheshter2026kinetic,
  title={Propagation Fixpoint Depth Reveals Kinetic Confinement at the 3-SAT Phase Transition},
  author={Recheshter, A. and {Entelec AI Protocol}},
  year={2026},
  note={Preprint: \url{https://doi.org/10.5281/zenodo.18476562}}
}
```

---

## License

MIT License. See [LICENSE](LICENSE) for details.

## Contact

A. Recheshter — [GitHub](https://github.com/rchshtr)
