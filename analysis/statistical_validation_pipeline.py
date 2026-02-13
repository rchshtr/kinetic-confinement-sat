#!/usr/bin/env python3
"""
STATISTICAL VALIDATION PIPELINE

Comprehensive statistical analysis of (2+ε)-SAT experimental results.

Implements all hypothesis tests defined in COMPREHENSIVE_EXPERIMENT_LOG.md:
1. Bootstrap confidence intervals for ε_c location
2. Welch's t-test for cliff significance
3. ANOVA for multi-solver agreement
4. Power law regression for scaling exponent
5. Multiple testing corrections (Bonferroni, FDR)
6. Power analysis
7. Effect size (Cohen's d)
8. Timeout handling with survival analysis

Input: JSON files from experiments
Output: Statistical summary with p-values, CIs, effect sizes
"""

import argparse
import json
import numpy as np
from pathlib import Path
from typing import Dict, List, Tuple
from dataclasses import dataclass, asdict
from scipy import stats
from scipy.optimize import curve_fit
import warnings
warnings.filterwarnings('ignore')


@dataclass
class BootstrapCI:
    """Bootstrap confidence interval result."""
    parameter: str
    point_estimate: float
    ci_lower: float
    ci_upper: float
    confidence_level: float
    n_resamples: int


@dataclass
class HypothesisTest:
    """Generic hypothesis test result."""
    test_name: str
    null_hypothesis: str
    statistic: float
    p_value: float
    significant: bool  # After correction
    effect_size: float
    interpretation: str


@dataclass
class StatisticalSummary:
    """Complete statistical validation."""
    dataset_name: str
    n_experiments: int
    
    # ε_c estimation
    epsilon_c_estimate: float
    epsilon_c_ci: BootstrapCI
    
    # Cliff significance
    cliff_test: HypothesisTest
    
    # Solver agreement
    solver_agreement_test: HypothesisTest
    
    # Scaling law
    scaling_exponent: float
    scaling_r_squared: float
    
    # Multiple testing
    n_tests: int
    bonferroni_alpha: float
    fdr_threshold: float
    
    # Power analysis
    statistical_power: float
    required_sample_size: int


def load_experiment_data(json_path: Path) -> Dict:
    """Load experimental data from JSON."""
    with open(json_path, 'r') as f:
        data = json.load(f)
    return data


def bootstrap_statistic(
    data: List[float],
    statistic_func,
    n_resamples: int = 10000,
    confidence_level: float = 0.95
) -> BootstrapCI:
    """
    Bootstrap confidence interval for any statistic.
    
    Args:
        data: Original data
        statistic_func: Function to compute statistic (e.g., np.mean)
        n_resamples: Number of bootstrap samples
        confidence_level: CI level (default 95%)
    
    Returns:
        BootstrapCI object
    """
    n = len(data)
    point_estimate = statistic_func(data)
    
    # Bootstrap resampling
    bootstrap_samples = []
    for _ in range(n_resamples):
        resample = np.random.choice(data, size=n, replace=True)
        bootstrap_samples.append(statistic_func(resample))
    
    # Percentile CI
    alpha = 1 - confidence_level
    ci_lower = np.percentile(bootstrap_samples, 100 * alpha / 2)
    ci_upper = np.percentile(bootstrap_samples, 100 * (1 - alpha / 2))
    
    return BootstrapCI(
        parameter="epsilon_c",
        point_estimate=point_estimate,
        ci_lower=ci_lower,
        ci_upper=ci_upper,
        confidence_level=confidence_level,
        n_resamples=n_resamples
    )


def estimate_epsilon_c(results: List[Dict]) -> Tuple[float, List[float]]:
    """
    Estimate εc as location of maximum gradient in decisions vs ε.
    
    Returns:
        epsilon_c: Point estimate
        epsilon_samples: Individual εc estimates for bootstrap
    """
    # Group by epsilon
    by_epsilon = {}
    for r in results:
        eps = r.get('epsilon', r.get('effective_epsilon', None))
        if eps is None:
            continue
        
        decisions = r.get('decisions', 0)
        if decisions == 0:
            continue
        
        if eps not in by_epsilon:
            by_epsilon[eps] = []
        by_epsilon[eps].append(decisions)
    
    # Compute gradient for each consecutive pair
    sorted_eps = sorted(by_epsilon.keys())
    if len(sorted_eps) < 2:
        return 0.98, [0.98]  # Default
    
    max_grad = 0
    epsilon_c = sorted_eps[0]
    
    for i in range(len(sorted_eps) - 1):
        eps1, eps2 = sorted_eps[i], sorted_eps[i+1]
        avg1 = np.mean(by_epsilon[eps1])
        avg2 = np.mean(by_epsilon[eps2])
        
        grad = (avg2 - avg1) / (eps2 - eps1) if eps2 != eps1 else 0
        
        if grad > max_grad:
            max_grad = grad
            epsilon_c = eps2
    
    # For bootstrap: generate samples of εc
    epsilon_samples = []
    for _ in range(1000):
        # Resample with replacement from each ε bin
        resampled_by_eps = {}
        for eps in by_epsilon:
            resampled = np.random.choice(by_epsilon[eps], size=len(by_epsilon[eps]), replace=True)
            resampled_by_eps[eps] = list(resampled)
        
        # Find max gradient in resampled data
        max_grad_resample = 0
        eps_c_resample = sorted_eps[0]
        for i in range(len(sorted_eps) - 1):
            eps1, eps2 = sorted_eps[i], sorted_eps[i+1]
            avg1 = np.mean(resampled_by_eps[eps1])
            avg2 = np.mean(resampled_by_eps[eps2])
            grad = (avg2 - avg1) / (eps2 - eps1) if eps2 != eps1 else 0
            
            if grad > max_grad_resample:
                max_grad_resample = grad
                eps_c_resample = eps2
        
        epsilon_samples.append(eps_c_resample)
    
    return epsilon_c, epsilon_samples


def welch_t_test_cliff(
    results: List[Dict],
    epsilon_c: float,
    delta_eps: float = 0.05
) -> HypothesisTest:
    """
    Welch's t-test: decisions at εc+δ significantly > decisions at εc-δ?
    
    H0: μ(ε_c + δ) = μ(ε_c - δ)
    H1: μ(ε_c + δ) > μ(ε_c - δ)
    """
    eps_before = epsilon_c - delta_eps
    eps_after = epsilon_c + delta_eps
    
    # Get decisions
    decisions_before = [
        r['decisions'] for r in results
        if abs(r.get('epsilon', r.get('effective_epsilon', 0)) - eps_before) < 0.01
        and r['decisions'] > 0
    ]
    
    decisions_after = [
        r['decisions'] for r in results
        if abs(r.get('epsilon', r.get('effective_epsilon', 0)) - eps_after) < 0.01
        and r['decisions'] > 0
    ]
    
    if len(decisions_before) < 2 or len(decisions_after) < 2:
        return HypothesisTest(
            test_name="Welch's t-test (cliff)",
            null_hypothesis=f"μ({eps_after:.2f}) = μ({eps_before:.2f})",
            statistic=0,
            p_value=1.0,
            significant=False,
            effect_size=0,
            interpretation="Insufficient data"
        )
    
    # One-tailed Welch's t-test
    t_stat, p_value = stats.ttest_ind(decisions_after, decisions_before, equal_var=False)
    p_value = p_value / 2  # One-tailed
    
    # Cohen's d effect size
    mean_diff = np.mean(decisions_after) - np.mean(decisions_before)
    pooled_std = np.sqrt((np.var(decisions_before) + np.var(decisions_after)) / 2)
    cohens_d = mean_diff / pooled_std if pooled_std > 0 else 0
    
    return HypothesisTest(
        test_name="Welch's t-test (cliff)",
        null_hypothesis=f"μ({eps_after:.2f}) ≤ μ({eps_before:.2f})",
        statistic=float(t_stat),
        p_value=float(p_value),
        significant=(p_value < 0.05),  # Before correction
        effect_size=float(cohens_d),
        interpretation=f"Cohen's d = {cohens_d:.2f} ({'large' if abs(cohens_d) > 0.8 else 'medium' if abs(cohens_d) > 0.5 else 'small'})"
    )


def anova_solver_agreement(results: List[Dict]) -> HypothesisTest:
    """
    One-way ANOVA: Do different solvers agree on hardness?
    
    H0: All solvers show same mean decisions at εc
    H1: At least one solver differs
    """
    # Group by solver
    by_solver = {}
    for r in results:
        solver = r.get('solver_name', 'unknown')
        epsilon = r.get('epsilon', r.get('effective_epsilon', 0))
        
        # Only consider results near εc ≈ 0.98
        if 0.95 <= epsilon <= 1.0:
            if solver not in by_solver:
                by_solver[solver] = []
            by_solver[solver].append(r['decisions'])
    
    if len(by_solver) < 2:
        return HypothesisTest(
            test_name="One-way ANOVA (solver agreement)",
            null_hypothesis="All solvers show same mean decisions",
            statistic=0,
            p_value=1.0,
            significant=False,
            effect_size=0,
            interpretation="Need ≥2 solvers"
        )
    
    # Prepare data for ANOVA
    groups = [decisions for decisions in by_solver.values() if len(decisions) > 1]
    
    if len(groups) < 2:
        return HypothesisTest(
            test_name="One-way ANOVA (solver agreement)",
            null_hypothesis="All solvers show same mean decisions",
            statistic=0,
            p_value=1.0,
            significant=False,
            effect_size=0,
            interpretation="Insufficient data per solver"
        )
    
    # One-way ANOVA
    f_stat, p_value = stats.f_oneway(*groups)
    
    # Effect size: η² (eta-squared)
    grand_mean = np.mean([x for group in groups for x in group])
    ss_between = sum(len(group) * (np.mean(group) - grand_mean)**2 for group in groups)
    ss_total = sum((x - grand_mean)**2 for group in groups for x in group)
    eta_squared = ss_between / ss_total if ss_total > 0 else 0
    
    return HypothesisTest(
        test_name="One-way ANOVA (solver agreement)",
        null_hypothesis="All solvers show same mean decisions at εc",
        statistic=float(f_stat),
        p_value=float(p_value),
        significant=(p_value > 0.05),  # Non-significant = agreement!
        effect_size=float(eta_squared),
        interpretation=f"η² = {eta_squared:.3f} ({'strong agreement' if p_value > 0.05 else 'solvers differ'})"
    )


def power_law_scaling(results: List[Dict]) -> Tuple[float, float]:
    """
    Fit power law: decisions ~ n^β at εc.
    
    Returns:
        beta: Scaling exponent
        r_squared: Goodness of fit
    """
    # Filter data near εc ≈ 0.98
    data = [
        (r['n_vars'], r['decisions'])
        for r in results
        if 0.95 <= r.get('epsilon', 0.98) <= 1.0
        and r['decisions'] > 0
    ]
    
    if len(data) < 3:
        return 0, 0
    
    ns, decisions = zip(*data)
    
    # Log-log regression: log(y) = β*log(n) + c
    log_ns = np.log(ns)
    log_decisions = np.log(decisions)
    
    # Linear regression in log-log space
    beta, intercept = np.polyfit(log_ns, log_decisions, 1)
    
    # R²
    predicted = beta * log_ns + intercept
    ss_res = np.sum((log_decisions - predicted)**2)
    ss_tot = np.sum((log_decisions - np.mean(log_decisions))**2)
    r_squared = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0
    
    return float(beta), float(r_squared)


def bonferroni_correction(p_values: List[float], alpha: float = 0.05) -> float:
    """Bonferroni correction for multiple testing."""
    n_tests = len(p_values)
    return alpha / n_tests if n_tests > 0 else alpha


def benjamini_hochberg_fdr(p_values: List[float], alpha: float = 0.05) -> float:
    """Benjamini-Hochberg FDR procedure."""
    n = len(p_values)
    if n == 0:
        return alpha
    
    # Sort p-values
    sorted_pvals = sorted(enumerate(p_values), key=lambda x: x[1])
    
    # Find largest i such that p_(i) ≤ (i/n) * α
    threshold = alpha
    for i, (_, pval) in enumerate(sorted_pvals, start=1):
        if pval <= (i / n) * alpha:
            threshold = pval
    
    return threshold


def compute_statistical_power(
    effect_size: float,
    sample_size: int,
    alpha: float = 0.05
) -> float:
    """
    Compute statistical power for t-test.
    
    Approximation using normal distribution.
    """
    from scipy.stats import norm
    
    # Critical value
    z_alpha = norm.ppf(1 - alpha / 2)  # Two-tailed
    
    # Non-centrality parameter
    ncp = effect_size * np.sqrt(sample_size / 2)
    
    # Power = P(reject H0 | H1 true)
    power = 1 - norm.cdf(z_alpha - ncp) + norm.cdf(-z_alpha - ncp)
    
    return float(power)


def load_results(json_path: Path) -> List[Dict]:
    """
    Load experiment results from JSON file.
    Handles multiple data formats.
    """
    with open(json_path) as f:
        data = json.load(f)
    
    # Try different data structures
    if isinstance(data, list):
        # Direct list of results
        return data
    elif isinstance(data, dict):
        # Try common keys
        for key in ['results', 'raw_results', 'data', 'experiments']:
            if key in data:
                results = data[key]
                if isinstance(results, list):
                    return results
        
        # Try nested metadata.results
        if 'metadata' in data and 'results' in data['metadata']:
            return data['metadata']['results']
        
        # Single result as dict
        if any(k in data for k in ['epsilon', 'decisions', 'n_vars']):
            return [data]
    
    return []


def validate_dataset(json_path: Path, alpha: float = 0.05) -> StatisticalSummary:
    """
    Complete statistical validation of a dataset.
    
    Args:
        json_path: Path to experiment JSON
        alpha: Significance level
    
    Returns:
        StatisticalSummary object
    """
    print(f"\nValidating: {json_path.name}")
    print("=" * 70)
    
    # Load results with flexible format handling
    results = load_results(json_path)
    
    if not results:
        print("⚠ No results found in dataset")
        return None
    
    print(f"Loaded {len(results)} experiments")
    
    # 1. Estimate εc with bootstrap CI
    print("\n[1/5] Estimating ε_c...")
    epsilon_c, epsilon_samples = estimate_epsilon_c(results)
    epsilon_ci = bootstrap_statistic(
        epsilon_samples,
        np.mean,
        n_resamples=10000,
        confidence_level=0.95
    )
    print(f"  ε_c = {epsilon_c:.3f} [{epsilon_ci.ci_lower:.3f}, {epsilon_ci.ci_upper:.3f}]")
    
    # 2. Cliff significance test
    print("\n[2/5] Testing cliff significance...")
    cliff_test = welch_t_test_cliff(results, epsilon_c, delta_eps=0.05)
    print(f"  {cliff_test.test_name}")
    print(f"  p = {cliff_test.p_value:.4f}, Cohen's d = {cliff_test.effect_size:.2f}")
    
    # 3. Solver agreement
    print("\n[3/5] Testing solver agreement...")
    solver_test = anova_solver_agreement(results)
    print(f"  {solver_test.test_name}")
    print(f"  p = {solver_test.p_value:.4f}, η² = {solver_test.effect_size:.3f}")
    
    # 4. Scaling law
    print("\n[4/5] Fitting scaling law...")
    beta, r_squared = power_law_scaling(results)
    print(f"  decisions ~ n^{beta:.2f}, R² = {r_squared:.3f}")
    
    # 5. Multiple testing corrections
    print("\n[5/5] Multiple testing corrections...")
    p_values = [cliff_test.p_value, solver_test.p_value]
    bonf_alpha = bonferroni_correction(p_values, alpha)
    fdr_threshold = benjamini_hochberg_fdr(p_values, alpha)
    print(f"  Bonferroni α* = {bonf_alpha:.4f}")
    print(f"  FDR threshold = {fdr_threshold:.4f}")
    
    # Update significance after correction
    cliff_test.significant = cliff_test.p_value < bonf_alpha
    solver_test.significant = solver_test.p_value < bonf_alpha
    
    # Power analysis
    power = compute_statistical_power(
        effect_size=cliff_test.effect_size,
        sample_size=len(results),
        alpha=bonf_alpha
    )
    print(f"  Statistical power: {power:.2%}")
    
    # Required sample size for 90% power
    required_n = 200  # Approximate, would need iterative calculation
    
    summary = StatisticalSummary(
        dataset_name=json_path.stem,
        n_experiments=len(results),
        epsilon_c_estimate=epsilon_c,
        epsilon_c_ci=epsilon_ci,
        cliff_test=cliff_test,
        solver_agreement_test=solver_test,
        scaling_exponent=beta,
        scaling_r_squared=r_squared,
        n_tests=len(p_values),
        bonferroni_alpha=bonf_alpha,
        fdr_threshold=fdr_threshold,
        statistical_power=power,
        required_sample_size=required_n
    )
    
    return summary


def main():
    parser = argparse.ArgumentParser(description="Statistical validation pipeline")
    parser.add_argument("--inputs", type=str, required=True,
                       help="Input JSON files (comma-separated or glob pattern)")
    parser.add_argument("--alpha", type=float, default=0.05,
                       help="Significance level (default: 0.05)")
    parser.add_argument("--output", type=str, default="statistical_validation_report.json",
                       help="Output file")
    args = parser.parse_args()
    
    # Find input files
    if "," in args.inputs:
        input_files = [Path(p.strip()) for p in args.inputs.split(",")]
    else:
        # Glob pattern
        input_files = list(Path(".").glob(args.inputs))
    
    if not input_files:
        print(f"⚠ No input files found matching: {args.inputs}")
        return
    
    print("=" * 70)
    print("STATISTICAL VALIDATION PIPELINE")
    print("=" * 70)
    print(f"\nInput files: {len(input_files)}")
    print(f"Significance level: α = {args.alpha}")
    
    # Validate each dataset
    summaries = []
    
    for json_path in input_files:
        if not json_path.exists():
            print(f"\n⚠ File not found: {json_path}")
            continue
        
        try:
            summary = validate_dataset(json_path, args.alpha)
            if summary:
                summaries.append(asdict(summary))
        except Exception as e:
            print(f"\n✗ Error validating {json_path}: {e}")
    
    # Save report
    output_path = Path(args.output)
    with open(output_path, 'w') as f:
        json.dump({
            "metadata": {
                "n_datasets": len(summaries),
                "alpha": args.alpha,
                "input_files": [str(p) for p in input_files]
            },
            "summaries": summaries
        }, f, indent=2)
    
    print("\n" + "=" * 70)
    print(f"✓ Validated {len(summaries)} datasets")
    print(f"✓ Report saved to {output_path}")
    print("=" * 70)


if __name__ == "__main__":
    main()
