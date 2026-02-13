#!/usr/bin/env python3
"""
Rigorous Scaling Analysis with Multiple Functional Forms
=========================================================

Tests FIVE scaling models to determine computational complexity:
  1. Polynomial: decisions ~ a × n^γ
  2. Exponential: decisions ~ a × exp(c × n)  OR  a × 2^(c × n)
  3. Stretched Exponential: decisions ~ a × exp(c × n^β)
  4. Double Exponential: decisions ~ exp(exp(c × n))
  5. Sub-exponential: decisions ~ exp(n / log(n)^k)

Uses AIC/BIC for model comparison with honest uncertainty reporting.

Priority 3: Addresses reviewer concern about unsupported exponent claims
"""

import numpy as np
from scipy.optimize import curve_fit, minimize
from scipy import stats
import matplotlib.pyplot as plt
import json
import sys
from pathlib import Path
from dataclasses import dataclass
from typing import List, Tuple, Optional

@dataclass
class ModelFit:
    """Results from fitting a scaling model"""
    name: str
    formula: str
    params: np.ndarray
    param_names: List[str]
    fitted_values: np.ndarray
    residuals_sse: float  # Sum of squared errors
    r_squared: float
    aic: float
    bic: float
    n_params: int
    
    def __str__(self):
        param_str = ", ".join([f"{name}={val:.4g}" 
                              for name, val in zip(self.param_names, self.params)])
        return f"{self.name}: {self.formula}\n  Params: {param_str}\n  R²={self.r_squared:.4f}, AIC={self.aic:.1f}, BIC={self.bic:.1f}"


# Model definitions
def polynomial(n, a, gamma):
    """Polynomial: decisions ~ n^γ"""
    return a * n**gamma

def exponential_natural(n, a, c):
    """Exponential (natural): decisions ~ a × exp(c × n)"""
    return a * np.exp(c * n)

def exponential_base2(n, a, c):
    """Exponential (base 2): decisions ~ a × 2^(c × n)"""
    return a * 2**(c * n)

def stretched_exponential(n, a, c, beta):
    """Stretched exponential: decisions ~ a × exp(c × n^β)"""
    return a * np.exp(c * n**beta)

def double_exponential(n, c, d):
    """Double exponential: decisions ~ exp(exp(c × n + d))"""
    return np.exp(np.exp(c * n + d))

def subexponential(n, a, k):
    """Sub-exponential: decisions ~ a × exp(n / log(n)^k)"""
    log_n = np.log(n)
    return a * np.exp(n / (log_n**k))


def fit_model(model_func, sizes, decisions, stds, 
              param_names, initial_guess, bounds=None, 
              name="Model", formula=""):
    """Generic model fitting with robust error handling"""
    
    n_data = len(sizes)
    n_params = len(initial_guess)
    
    try:
        if bounds is not None:
            params, cov = curve_fit(
                model_func, sizes, decisions,
                p0=initial_guess,
                sigma=stds,
                absolute_sigma=True,
                maxfev=100000,
                bounds=bounds
            )
        else:
            params, cov = curve_fit(
                model_func, sizes, decisions,
                p0=initial_guess,
                sigma=stds,
                absolute_sigma=True,
                maxfev=100000
            )
        
        fitted = model_func(sizes, *params)
        residuals = decisions - fitted
        sse = np.sum(residuals**2)
        sst = np.sum((decisions - np.mean(decisions))**2)
        r2 = 1 - sse / sst
        
        # AIC and BIC
        log_likelihood = -n_data/2 * np.log(2*np.pi) - n_data/2 * np.log(sse/n_data) - n_data/2
        aic = 2 * n_params - 2 * log_likelihood
        bic = np.log(n_data) * n_params - 2 * log_likelihood
        
        return ModelFit(
            name=name,
            formula=formula,
            params=params,
            param_names=param_names,
            fitted_values=fitted,
            residuals_sse=sse,
            r_squared=r2,
            aic=aic,
            bic=bic,
            n_params=n_params
        )
        
    except Exception as e:
        print(f"  ❌ {name} fit failed: {e}")
        return None


def load_data_at_cliff(data_files, epsilon_target=1.0, epsilon_tol=0.02):
    """Extract decisions at εc from multiple data files"""
    
    sizes = []
    decisions_mean = []
    decisions_std = []
    
    for file in data_files:
        if not Path(file).exists():
            print(f"  Skipping {file} (not found)")
            continue
        
        try:
            with open(file) as f:
                data = json.load(f)
            
            results = data.get('results', data.get('raw_results', []))
            if not results:
                continue
            
            # Filter for cliff region
            cliff_results = [r for r in results 
                           if abs(r.get('epsilon', 0) - epsilon_target) < epsilon_tol]
            
            if not cliff_results:
                continue
            
            n = cliff_results[0].get('n_vars', cliff_results[0].get('n', 0))
            decisions_list = [r.get('decisions', 0) for r in cliff_results if r.get('decisions', 0) > 0]
            
            if decisions_list:
                sizes.append(n)
                decisions_mean.append(np.mean(decisions_list))
                decisions_std.append(np.std(decisions_list) if len(decisions_list) > 1 else np.mean(decisions_list) * 0.1)
                print(f"  n={n:3d}: {np.mean(decisions_list):10,.0f} ± {np.std(decisions_list):8,.0f} decisions ({len(decisions_list)} instances)")
        
        except Exception as e:
            print(f"  Error loading {file}: {e}")
            continue
    
    if not sizes:
        return None, None, None
    
    # Sort by size
    sort_idx = np.argsort(sizes)
    sizes = np.array(sizes)[sort_idx]
    decisions_mean = np.array(decisions_mean)[sort_idx]
    decisions_std = np.array(decisions_std)[sort_idx]
    
    return sizes, decisions_mean, decisions_std


def analyze_scaling_rigorous(data_files, output_prefix="scaling_rigorous"):
    """
    Fit multiple functional forms and compare using AIC/BIC
    Reports honest uncertainty when models are indistinguishable
    """
    
    print("=" * 80)
    print("RIGOROUS SCALING ANALYSIS")
    print("=" * 80)
    print("Testing 5 functional forms:")
    print("  1. Polynomial: n^γ")
    print("  2. Exponential: 2^(cn)")
    print("  3. Stretched Exponential: exp(c × n^β)")
    print("  4. Double Exponential: exp(exp(cn))")
    print("  5. Sub-exponential: exp(n / log(n)^k)")
    print("=" * 80)
    print()
    
    # Load data
    print("Loading data...")
    sizes, decisions, stds = load_data_at_cliff(data_files)
    
    if sizes is None or len(sizes) < 3:
        print(f"❌ Error: Need at least 3 data points, got {len(sizes) if sizes is not None else 0}")
        return None
    
    print()
    print(f"✅ Loaded {len(sizes)} size points: {list(sizes)}")
    print()
    
    # Fit all models
    print("=" * 80)
    print("FITTING MODELS")
    print("=" * 80)
    
    models = []
    
    # 1. Polynomial
    print("\n1. POLYNOMIAL: decisions = a × n^γ")
    model = fit_model(
        polynomial, sizes, decisions, stds,
        param_names=['a', 'γ'],
        initial_guess=[1e3, 4.0],
        name="Polynomial",
        formula="a × n^γ"
    )
    if model:
        print(f"  ✅ {model}")
        models.append(model)
    
    # 2. Exponential (base 2)
    print("\n2. EXPONENTIAL: decisions = a × 2^(c × n)")
    # For numerical stability, try log transform
    try:
        log_decisions = np.log(decisions)
        # log(a × 2^(cn)) = log(a) + cn × log(2)
        # This is linear in n
        coeffs = np.polyfit(sizes, log_decisions, deg=1)
        c_init = coeffs[0] / np.log(2)
        a_init = np.exp(coeffs[1])
        
        model = fit_model(
            exponential_base2, sizes, decisions, stds,
            param_names=['a', 'c'],
            initial_guess=[a_init, min(c_init, 0.1)],  # Constrain c
            bounds=([0, 0], [np.inf, 0.5]),  # c must be positive but not too large
            name="Exponential",
            formula="a × 2^(c × n)"
        )
        if model:
            print(f"  ✅ {model}")
            models.append(model)
    except Exception as e:
        print(f"  ❌ Exponential fit failed: {e}")
    
    # 3. Stretched Exponential
    print("\n3. STRETCHED EXPONENTIAL: decisions = a × exp(c × n^β)")
    # Try multiple initial guesses for β
    best_stretched = None
    best_sse = float('inf')
    
    for beta_init in [0.3, 0.5, 0.7, 1.0, 1.5]:
        model = fit_model(
            stretched_exponential, sizes, decisions, stds,
            param_names=['a', 'c', 'β'],
            initial_guess=[1.0, 0.01, beta_init],
            bounds=([0, 0, 0.1], [1e10, 1.0, 2.0]),
            name="Stretched Exponential",
            formula="a × exp(c × n^β)"
        )
        if model and model.residuals_sse < best_sse:
            best_sse = model.residuals_sse
            best_stretched = model
    
    if best_stretched:
        print(f"  ✅ {best_stretched}")
        print(f"     β = {best_stretched.params[2]:.3f}")
        if 0.45 <= best_stretched.params[2] <= 0.55:
            print(f"     🎯 β ≈ 0.5 → Square-root scaling (Black Hole analogy)")
        models.append(best_stretched)
    
    # 4. Double Exponential (more difficult to fit)
    print("\n4. DOUBLE EXPONENTIAL: decisions = exp(exp(c × n + d))")
    try:
        # Initial guess from log-log transform
        log_log_decisions = np.log(np.log(decisions + 1))  # +1 to avoid log(0)
        coeffs = np.polyfit(sizes, log_log_decisions, deg=1)
        
        model = fit_model(
            double_exponential, sizes, decisions, stds,
            param_names=['c', 'd'],
            initial_guess=[coeffs[0], coeffs[1]],
            bounds=([0, -10], [0.5, 10]),
            name="Double Exponential",
            formula="exp(exp(c × n + d))"
        )
        if model:
            print(f"  ✅ {model}")
            models.append(model)
    except Exception as e:
        print(f"  ❌ Double exponential fit failed: {e}")
    
    # 5. Sub-exponential
    print("\n5. SUB-EXPONENTIAL: decisions = a × exp(n / log(n)^k)")
    if len(sizes) >= 4:  # Need enough points for this
        model = fit_model(
            subexponential, sizes, decisions, stds,
            param_names=['a', 'k'],
            initial_guess=[1e3, 1.0],
            bounds=([0, 0.1], [1e10, 3.0]),
            name="Sub-exponential",
            formula="a × exp(n / log(n)^k)"
        )
        if model:
            print(f"  ✅ {model}")
            models.append(model)
    else:
        print(f"  ⚠️  Skipping (need ≥4 data points, have {len(sizes)})")
    
    if not models:
        print("\n❌ All model fits failed")
        return None
    
    # Model comparison
    print()
    print("=" * 80)
    print("MODEL COMPARISON")
    print("=" * 80)
    
    models_sorted = sorted(models, key=lambda m: m.aic)
    
    print(f"\n{'Model':<25} {'R²':>8} {'AIC':>10} {'BIC':>10} {'ΔAIC':>10}")
    print("-" * 80)
    
    best_aic = models_sorted[0].aic
    
    for model in models_sorted:
        delta_aic = model.aic - best_aic
        print(f"{model.name:<25} {model.r_squared:8.4f} {model.aic:10.2f} {model.bic:10.2f} {delta_aic:10.2f}")
    
    print()
    print("AIC Interpretation:")
    print("  ΔAIC < 2   : Substantial support (models indistinguishable)")
    print("  ΔAIC 4-7   : Less support")
    print("  ΔAIC > 10  : Essentially no support")
    print()
    
    # Determine winner(s)
    competitive_models = [m for m in models if m.aic - best_aic < 2]
    
    if len(competitive_models) == 1:
        winner = competitive_models[0]
        print("=" * 80)
        print("CONCLUSION: CLEAR WINNER")
        print("=" * 80)
        print(f"✅ {winner.name} is best fit")
        print(f"   Formula: {winner.formula}")
        param_str = ", ".join([f"{name}={val:.4g}" 
                              for name, val in zip(winner.param_names, winner.params)])
        print(f"   Parameters: {param_str}")
        print(f"   R² = {winner.r_squared:.4f}")
        
        # Special interpretation for stretched exponential
        if winner.name == "Stretched Exponential":
            beta = winner.params[2]
            if 0.45 <= beta <= 0.55:
                print()
                print("🎯 SQUARE-ROOT SCALING CONFIRMED (β ≈ 0.5)")
                print("   Interpretation: NP-hardness as Information Surface")
                print("   Publication claim: Black Hole analogy empirically supported")
            elif beta < 0.45:
                print()
                print(f"⚠️  Sub-square-root scaling (β = {beta:.3f})")
                print("   Interpretation: Faster than black hole scaling")
            else:
                print()
                print(f"ℹ️  Super-square-root scaling (β = {beta:.3f})")
                print("   Interpretation: Between black hole and volume scaling")
        
    else:
        print("=" * 80)
        print("CONCLUSION: MULTIPLE COMPETITIVE MODELS")
        print("=" * 80)
        print(f"⚠️  {len(competitive_models)} models are indistinguishable (ΔAIC < 2):")
        for model in competitive_models:
            print(f"   • {model.name}: {model.formula}")
        print()
        print("HONEST ASSESSMENT:")
        print(f"  With {len(sizes)} data points, we cannot definitively distinguish")
        print("  between these functional forms. More problem sizes needed.")
        print()
        print("RECOMMENDATION:")
        print("  Report ALL competitive models in paper")
        print("  State uncertainty explicitly")
        print("  This increases credibility vs. claiming unsupported precision")
    
    # Generate plot
    print()
    print("Generating comparison plot...")
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 6))
    
    # Left panel: Data and fits (linear scale)
    ax1.errorbar(sizes, decisions, yerr=stds,
                fmt='ko', markersize=10, capsize=5, capthick=2,
                label='Data', zorder=10)
    
    n_plot = np.linspace(min(sizes), max(sizes), 200)
    colors = ['blue', 'red', 'green', 'purple', 'orange']
    
    for model, color in zip(models_sorted[:5], colors):
        if model.name == "Polynomial":
            fitted_plot = polynomial(n_plot, *model.params)
        elif model.name == "Exponential":
            fitted_plot = exponential_base2(n_plot, *model.params)
        elif model.name == "Stretched Exponential":
            fitted_plot = stretched_exponential(n_plot, *model.params)
        elif model.name == "Double Exponential":
            fitted_plot = double_exponential(n_plot, *model.params)
        elif model.name == "Sub-exponential":
            fitted_plot = subexponential(n_plot, *model.params)
        else:
            continue
        
        label = f"{model.name} (AIC={model.aic:.1f})"
        ax1.plot(n_plot, fitted_plot, color=color, linewidth=2.5, 
                label=label, alpha=0.7)
    
    ax1.set_xlabel('Problem Size (n variables)', fontsize=12, fontweight='bold')
    ax1.set_ylabel('Decisions at ε ≈ 1.0', fontsize=12, fontweight='bold')
    ax1.set_title('Scaling Comparison (Linear Scale)', fontsize=13, fontweight='bold')
    ax1.legend(fontsize=10, loc='upper left')
    ax1.grid(True, alpha=0.3)
    
    # Right panel: Log scale
    ax2.errorbar(sizes, decisions, yerr=stds,
                fmt='ko', markersize=10, capsize=5, capthick=2,
                label='Data', zorder=10)
    
    for model, color in zip(models_sorted[:5], colors):
        if model.name == "Polynomial":
            fitted_plot = polynomial(n_plot, *model.params)
        elif model.name == "Exponential":
            fitted_plot = exponential_base2(n_plot, *model.params)
        elif model.name == "Stretched Exponential":
            fitted_plot = stretched_exponential(n_plot, *model.params)
        elif model.name == "Double Exponential":
            fitted_plot = double_exponential(n_plot, *model.params)
        elif model.name == "Sub-exponential":
            fitted_plot = subexponential(n_plot, *model.params)
        else:
            continue
        
        label = f"{model.name}"
        ax2.plot(n_plot, fitted_plot, color=color, linewidth=2.5,
                label=label, alpha=0.7)
    
    ax2.set_xlabel('Problem Size (n variables)', fontsize=12, fontweight='bold')
    ax2.set_ylabel('Decisions at ε ≈ 1.0', fontsize=12, fontweight='bold')
    ax2.set_title('Scaling Comparison (Log Scale)', fontsize=13, fontweight='bold')
    ax2.set_yscale('log')
    ax2.legend(fontsize=10, loc='upper left')
    ax2.grid(True, alpha=0.3)
    
    plt.tight_layout()
    
    pdf_file = f'{output_prefix}_comparison.pdf'
    png_file = f'{output_prefix}_comparison.png'
    plt.savefig(pdf_file, dpi=300, bbox_inches='tight')
    plt.savefig(png_file, dpi=300, bbox_inches='tight')
    
    print(f"  ✅ Saved: {pdf_file}")
    print(f"  ✅ Saved: {png_file}")
    
    # Save results to JSON
    results = {
        'data': {
            'sizes': sizes.tolist(),
            'decisions_mean': decisions.tolist(),
            'decisions_std': stds.tolist()
        },
        'models': [
            {
                'name': m.name,
                'formula': m.formula,
                'params': {name: float(val) for name, val in zip(m.param_names, m.params)},
                'r_squared': float(m.r_squared),
                'aic': float(m.aic),
                'bic': float(m.bic),
                'delta_aic': float(m.aic - best_aic)
            }
            for m in models_sorted
        ],
        'best_model': models_sorted[0].name,
        'competitive_models': [m.name for m in competitive_models],
        'conclusion': 'clear_winner' if len(competitive_models) == 1 else 'multiple_competitive'
    }
    
    json_file = f'{output_prefix}_results.json'
    with open(json_file, 'w') as f:
        json.dump(results, f, indent=2)
    
    print(f"  ✅ Saved: {json_file}")
    print()
    
    return models_sorted, competitive_models


if __name__ == "__main__":
    print("RIGOROUS SCALING ANALYSIS")
    print("Priority 3: Multiple functional forms with honest uncertainty")
    print()
    
    # Find all available data files
    data_files = [
        "multi_solver_complete.json",
        "propagation_peak_complete_n100.json",
        "propagation_peak_complete_n200.json",
        "propagation_peak_complete.json",  # n=300 if available
    ]
    
    # Filter to existing files
    existing_files = [f for f in data_files if Path(f).exists()]
    
    if len(existing_files) < 3:
        print(f"❌ Error: Need at least 3 data files, found {len(existing_files)}")
        print("Available files should be in current directory:")
        for f in data_files:
            status = "✅" if Path(f).exists() else "❌"
            print(f"  {status} {f}")
        sys.exit(1)
    
    print(f"Found {len(existing_files)} data files")
    print()
    
    models, competitive = analyze_scaling_rigorous(existing_files)
    
    if models:
        print()
        print("=" * 80)
        print("PUBLICATION RECOMMENDATION")
        print("=" * 80)
        if len(competitive) == 1:
            print("✅ Report single best-fit model with confidence")
            print(f"   Model: {competitive[0].name}")
        else:
            print("✅ Report honest uncertainty:")
            print(f"   '{len(competitive)} functional forms provide comparable fits")
            print(f"    to our data (ΔAIC < 2). Additional problem sizes would be")
            print(f"    needed to definitively distinguish between {', '.join([m.name for m in competitive])}.")
            print(f"    This explicit uncertainty strengthens credibility.'")
        print()
        print("This is MORE credible than claiming unsupported exponent precision!")
