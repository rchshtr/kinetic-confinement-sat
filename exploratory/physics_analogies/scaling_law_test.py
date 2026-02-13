#!/usr/bin/env python3
"""
Area vs Volume Scaling Law Test
Distinguishes P-class (polynomial) from NP-hard (exponential surface) complexity

Purpose: Test if computational hardness follows:
  - Volume Law: Work ~ n^α (standard exponential)
  - Area Law: Work ~ exp(c × n^β) where β ≈ 0.5 (black hole analogy)

If β ≈ 0.5 → Square-root scaling suggests NP-hardness is "Information Surface"
"""
import numpy as np
from scipy.optimize import curve_fit
import matplotlib.pyplot as plt
import json
import sys
from pathlib import Path

def volume_law(n, a, alpha):
    """Standard polynomial: Work ~ n^α"""
    return a * n**alpha

def area_law(n, b, c, beta):
    """Black hole: Work ~ exp(c × n^β)"""
    return b * np.exp(c * n**beta)

def load_decisions_at_cliff(data_file, epsilon_target=1.0, epsilon_tol=0.02):
    """Extract mean decisions at εc from data file"""
    with open(data_file) as f:
        data = json.load(f)
    
    # Handle different data formats
    results = data.get('results', data.get('raw_results', []))
    if not results:
        print(f"Warning: No results found in {data_file}")
        return None, None, None
    
    # Filter for cliff region
    cliff_results = [r for r in results 
                    if abs(r.get('epsilon', 0) - epsilon_target) < epsilon_tol]
    
    if not cliff_results:
        print(f"Warning: No results near ε={epsilon_target} in {data_file}")
        return None, None, None
    
    # Extract size and decisions
    n = cliff_results[0].get('n_vars', cliff_results[0].get('n', 0))
    decisions_list = [r.get('decisions', 0) for r in cliff_results]
    
    return n, np.mean(decisions_list), np.std(decisions_list)

def analyze_scaling(data_files, output_prefix="scaling_law"):
    """Fit volume law and area law to scaling data"""
    
    print("=" * 80)
    print("AREA vs VOLUME SCALING LAW TEST")
    print("=" * 80)
    print(f"Analyzing {len(data_files)} data files at ε ≈ 1.0 (cliff)")
    print()
    
    # Extract data
    sizes = []
    decisions_mean = []
    decisions_std = []
    
    for file in data_files:
        if not Path(file).exists():
            print(f"Skipping {file} (not found)")
            continue
            
        n, mean, std = load_decisions_at_cliff(file)
        if n is not None:
            sizes.append(n)
            decisions_mean.append(mean)
            decisions_std.append(std if std > 0 else mean * 0.1)  # Avoid zero std
            print(f"  n={n:3d}: {mean:,.0f} ± {std:,.0f} decisions")
    
    if len(sizes) < 3:
        print(f"\nError: Need at least 3 data points, got {len(sizes)}")
        return None, None
    
    sizes = np.array(sizes)
    decisions_mean = np.array(decisions_mean)
    decisions_std = np.array(decisions_std)
    
    # Sort by size
    sort_idx = np.argsort(sizes)
    sizes = sizes[sort_idx]
    decisions_mean = decisions_mean[sort_idx]
    decisions_std = decisions_std[sort_idx]
    
    print()
    print("=" * 80)
    print("FITTING VOLUME LAW: decisions = a × n^α")
    print("=" * 80)
    
    try:
        vol_params, vol_cov = curve_fit(
            volume_law, sizes, decisions_mean,
            sigma=decisions_std, absolute_sigma=True,
            p0=[1e3, 4.0],  # Initial guess
            maxfev=10000
        )
        vol_a, vol_alpha = vol_params
        vol_fitted = volume_law(sizes, *vol_params)
        vol_residuals = np.sum((decisions_mean - vol_fitted)**2)
        vol_r2 = 1 - vol_residuals / np.sum((decisions_mean - np.mean(decisions_mean))**2)
        
        print(f"✅ VOLUME LAW FIT:")
        print(f"   decisions = {vol_a:.2e} × n^{vol_alpha:.2f}")
        print(f"   R² = {vol_r2:.4f}")
        print(f"   Residuals = {vol_residuals:.2e}")
        print(f"   Standard interpretation: Exponential with base n^{vol_alpha:.2f}")
    except Exception as e:
        print(f"❌ Volume law fit failed: {e}")
        vol_params = None
        vol_fitted = None
    
    print()
    print("=" * 80)
    print("FITTING AREA LAW: decisions = b × exp(c × n^β)")
    print("=" * 80)
    
    try:
        # Try multiple initial guesses
        best_params = None
        best_residual = float('inf')
        
        for beta_init in [0.3, 0.5, 0.7, 1.0]:
            try:
                area_params, area_cov = curve_fit(
                    area_law, sizes, decisions_mean,
                    p0=[1.0, 0.01, beta_init],
                    sigma=decisions_std, absolute_sigma=True,
                    maxfev=50000,
                    bounds=([0, 0, 0], [1e10, 1, 3])  # Constrain β ∈ [0, 3]
                )
                area_fitted = area_law(sizes, *area_params)
                residual = np.sum((decisions_mean - area_fitted)**2)
                
                if residual < best_residual:
                    best_residual = residual
                    best_params = area_params
            except:
                continue
        
        if best_params is not None:
            area_params = best_params
            area_b, area_c, area_beta = area_params
            area_fitted = area_law(sizes, *area_params)
            area_residuals = best_residual
            area_r2 = 1 - area_residuals / np.sum((decisions_mean - np.mean(decisions_mean))**2)
            
            print(f"✅ AREA LAW FIT:")
            print(f"   decisions = {area_b:.2e} × exp({area_c:.4f} × n^{area_beta:.3f})")
            print(f"   β = {area_beta:.3f}")
            print(f"   R² = {area_r2:.4f}")
            print(f"   Residuals = {area_residuals:.2e}")
            print()
            
            if 0.4 < area_beta < 0.6:
                print("🎯 AREA LAW CONFIRMED!")
                print(f"   β = {area_beta:.3f} ≈ 0.5 (square-root scaling)")
                print("   Interpretation: NP-hardness is Information SURFACE (not volume)")
                print("   Supports Black Hole analogy:")
                print("     - Complexity ~ exp(√n) like Bekenstein-Hawking entropy")
                print("     - SAT cliff behaves like event horizon")
            elif area_beta < 0.4:
                print(f"⚠️  β = {area_beta:.3f} < 0.5")
                print("   Sub-square-root scaling (unusual)")
            else:
                print(f"ℹ️  β = {area_beta:.3f} > 0.5")
                print("   Super-square-root scaling (closer to volume law)")
        else:
            raise ValueError("All area law fits failed")
            
    except Exception as e:
        print(f"❌ Area law fit failed: {e}")
        area_params = None
        area_fitted = None
    
    # Model comparison
    if vol_params is not None and area_params is not None:
        n_data = len(sizes)
        
        # AIC (Akaike Information Criterion)
        aic_vol = 2 * 2 + n_data * np.log(vol_residuals / n_data)  # 2 params
        aic_area = 2 * 3 + n_data * np.log(area_residuals / n_data)  # 3 params
        
        # BIC (Bayesian Information Criterion)
        bic_vol = np.log(n_data) * 2 + n_data * np.log(vol_residuals / n_data)
        bic_area = np.log(n_data) * 3 + n_data * np.log(area_residuals / n_data)
        
        print()
        print("=" * 80)
        print("MODEL COMPARISON")
        print("=" * 80)
        print(f"Volume Law:  AIC={aic_vol:6.2f}  BIC={bic_vol:6.2f}  R²={vol_r2:.4f}")
        print(f"Area Law:    AIC={aic_area:6.2f}  BIC={bic_area:6.2f}  R²={area_r2:.4f}")
        print()
        
        if aic_area < aic_vol - 2:
            print("✅ AREA LAW is BETTER fit (ΔAIC < -2)")
            print("   Strong evidence for black hole analogy")
            winner = "area"
        elif aic_vol < aic_area - 2:
            print("✅ VOLUME LAW is BETTER fit (ΔAIC < -2)")
            print("   Standard exponential complexity confirmed")
            winner = "volume"
        else:
            print("⚠️  Models are COMPARABLE (|ΔAIC| < 2)")
            print("   Cannot definitively distinguish scaling laws")
            winner = "inconclusive"
    else:
        winner = None
    
    # Generate plot
    if vol_fitted is not None or area_fitted is not None:
        plt.figure(figsize=(12, 8))
        
        # Data points
        plt.errorbar(sizes, decisions_mean, yerr=decisions_std, 
                    fmt='ko', markersize=10, capsize=5, capthick=2,
                    label='Data (mean ± std)', zorder=10)
        
        # Fits
        n_plot = np.linspace(min(sizes), max(sizes), 100)
        
        if vol_fitted is not None:
            plt.plot(n_plot, volume_law(n_plot, *vol_params), 'b-', 
                    linewidth=3, label=f'Volume Law: n^{vol_alpha:.2f}', alpha=0.7)
        
        if area_fitted is not None:
            plt.plot(n_plot, area_law(n_plot, *area_params), 'r--',
                    linewidth=3, label=f'Area Law: exp(n^{area_beta:.2f})', alpha=0.7)
        
        plt.xlabel('Problem Size (n variables)', fontsize=14, fontweight='bold')
        plt.ylabel('Computational Cost (decisions)', fontsize=14, fontweight='bold')
        plt.title('Scaling Law Test: Area vs Volume', fontsize=16, fontweight='bold')
        plt.legend(fontsize=12, loc='upper left')
        plt.grid(True, alpha=0.3)
        plt.yscale('log')
        plt.tight_layout()
        
        plt.savefig(f'{output_prefix}_comparison.pdf', dpi=300, bbox_inches='tight')
        plt.savefig(f'{output_prefix}_comparison.png', dpi=300, bbox_inches='tight')
        print()
        print(f"📊 Saved: {output_prefix}_comparison.pdf")
        print(f"📊 Saved: {output_prefix}_comparison.png")
    
    return vol_params, area_params, winner

if __name__ == "__main__":
    # Use existing data files (adjust paths as needed)
    data_files = [
        "multi_solver_complete.json",
        "propagation_peak_complete_n100.json",
        "propagation_peak_complete_n200.json",
        "propagation_peak_complete.json",  # n=300 when available
    ]
    
    # Filter to existing files
    data_files = [f for f in data_files if Path(f).exists()]
    
    if len(data_files) < 2:
        print("Error: Need at least 2 data files")
        print("Available: multi_solver_complete.json, propagation_peak_complete_*.json")
        sys.exit(1)
    
    vol, area, winner = analyze_scaling(data_files)
    
    print()
    print("=" * 80)
    print("CONCLUSION")
    print("=" * 80)
    if winner == "area":
        print("🚀 AREA LAW VALIDATED")
        print("   NP-hardness behaves like Information Surface")
        print("   Publication angle: Black hole analogy empirically supported")
    elif winner == "volume":
        print("📊 VOLUME LAW VALIDATED")
        print("   Standard exponential complexity")
        print("   Publication angle: Quantified scaling exponent")
    else:
        print("📈 RESULTS")
        print("   Both models fit data")
        print("   Need more problem sizes for definitive answer")
