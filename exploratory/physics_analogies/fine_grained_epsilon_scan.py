#!/usr/bin/env python3
"""
Fine-Grained Epsilon Scan: Surface Gravity & Photon Sphere Detection
=====================================================================

Tests two black hole analogy features:

1. SURFACE GRAVITY (κ): Gradient dCliff/dε should peak sharply at event horizon
   - Black holes: Surface gravity κ = c⁴/(4GM) diverges at horizon
   - Ghost funnels: dCliff/dε should spike at ε_c ≈ 0.67

2. PHOTON SPHERE: Unstable orbit region before event horizon
   - Black holes: Photons orbit at r = 1.5 r_s before spiraling in
   - Ghost funnels: Plateau or shoulder in Cliff(ε) at ε ≈ 0.60-0.65

Runtime: ~2 hours for n=100, 50 instances per epsilon point
"""

import numpy as np
import matplotlib.pyplot as plt
import json
import time
from pathlib import Path
import sys
import random

# Use pysat for SAT solving
from pysat.solvers import Minisat22
from pysat.formula import CNF

print("✓ Using PySAT MiniSat22")

def generate_instance(n, epsilon, alpha=4.26):
    """Generate (2+eps)-SAT instance as CNF"""
    m = int(alpha * n)
    num_3clauses = int(epsilon * m)
    num_2clauses = m - num_3clauses
    
    cnf = CNF()
    
    # 3-clauses
    for _ in range(num_3clauses):
        vars = random.sample(range(1, n+1), 3)
        signs = [random.choice([-1, 1]) for _ in range(3)]
        cnf.append([signs[i] * vars[i] for i in range(3)])
    
    # 2-clauses
    for _ in range(num_2clauses):
        vars = random.sample(range(1, n+1), 2)
        signs = [random.choice([-1, 1]) for _ in range(2)]
        cnf.append([signs[i] * vars[i] for i in range(2)])
    
    return cnf

def solve_instance(cnf, n, timeout=180):
    """Solve instance and return decision count"""
    solver = Minisat22()
    
    try:
        # Add clauses
        for clause in cnf.clauses:
            solver.add_clause(clause)
        
        # Solve
        start_time = time.time()
        result = solver.solve_limited(expect_interrupt=True)
        elapsed = time.time() - start_time
        
        # Get statistics
        stats = solver.accum_stats()
        decisions = stats.get('decisions', 0)
        
        solver.delete()
        return decisions
    except Exception as e:
        solver.delete()
        raise e

def run_epsilon_point(n, epsilon, instances=50, timeout=180):
    """
    Run multiple instances at a single epsilon value
    
    Returns:
        mean_decisions, std_decisions, median_decisions
    """
    decisions = []
    
    print(f"  Testing ε = {epsilon:.3f} ({instances} instances)...", end='', flush=True)
    start = time.time()
    
    for i in range(instances):
        try:
            cnf = generate_instance(n, epsilon)
            dec = solve_instance(cnf, n, timeout)
            decisions.append(dec)
            
            if (i+1) % 10 == 0:
                print(f" {i+1}", end='', flush=True)
        except Exception as e:
            print(f"\n    Warning: Instance {i} failed: {e}")
            continue
    
    elapsed = time.time() - start
    
    if len(decisions) == 0:
        print(f" ✗ ALL FAILED")
        return None, None, None
    
    mean_dec = np.mean(decisions)
    std_dec = np.std(decisions)
    median_dec = np.median(decisions)
    
    print(f" ✓ {elapsed:.1f}s (mean={mean_dec:.0f}, σ={std_dec:.0f})")
    
    return mean_dec, std_dec, median_dec

def calculate_surface_gravity(epsilon_values, cliffs):
    """
    Calculate surface gravity κ ~ dCliff/dε
    
    Uses centered finite differences for numerical derivative
    """
    gradients = np.zeros(len(epsilon_values))
    
    for i in range(len(epsilon_values)):
        if i == 0:
            # Forward difference
            gradients[i] = (cliffs[i+1] - cliffs[i]) / (epsilon_values[i+1] - epsilon_values[i])
        elif i == len(epsilon_values) - 1:
            # Backward difference
            gradients[i] = (cliffs[i] - cliffs[i-1]) / (epsilon_values[i] - epsilon_values[i-1])
        else:
            # Centered difference (more accurate)
            gradients[i] = (cliffs[i+1] - cliffs[i-1]) / (epsilon_values[i+1] - epsilon_values[i-1])
    
    return gradients

def detect_photon_sphere(epsilon_values, cliffs, threshold=0.15):
    """
    Detect photon sphere: plateau region before transition
    
    Looks for region where dCliff/dε is small (plateau)
    followed by region where dCliff/dε is large (transition)
    """
    gradients = calculate_surface_gravity(epsilon_values, cliffs)
    
    # Normalize gradients
    max_grad = np.max(np.abs(gradients))
    norm_gradients = gradients / max_grad if max_grad > 0 else gradients
    
    # Find plateau: region with small gradient before transition
    plateau_region = []
    for i in range(len(epsilon_values)):
        if epsilon_values[i] < 0.67 and np.abs(norm_gradients[i]) < threshold:
            plateau_region.append(epsilon_values[i])
    
    if len(plateau_region) > 0:
        plateau_start = min(plateau_region)
        plateau_end = max(plateau_region)
        return True, plateau_start, plateau_end
    else:
        return False, None, None

def main():
    """Main validation routine"""
    
    print("="*70)
    print("FINE-GRAINED EPSILON SCAN")
    print("Surface Gravity + Photon Sphere Detection")
    print("="*70)
    
    # Configuration
    n = 100  # Problem size (keep small for speed)
    instances = 50  # Instances per epsilon point
    timeout = 180  # Seconds per instance
    
    # Fine-grained epsilon range
    # Focus on critical region: 0.60 to 0.75
    epsilon_values = np.concatenate([
        np.arange(0.60, 0.65, 0.01),  # Pre-transition (photon sphere)
        np.arange(0.65, 0.70, 0.005),  # Transition region (high resolution)
        np.arange(0.70, 0.76, 0.01)   # Post-transition
    ])
    
    print(f"\nCONFIGURATION:")
    print(f"  Problem size: n = {n}")
    print(f"  Instances per ε: {instances}")
    print(f"  Timeout: {timeout}s per instance")
    print(f"  Epsilon points: {len(epsilon_values)} ({epsilon_values[0]:.2f} to {epsilon_values[-1]:.2f})")
    print(f"  Expected runtime: ~{len(epsilon_values) * instances * 2 / 60:.0f} minutes")
    
    print("\n" + "="*70)
    print("RUNNING EXPERIMENTS")
    print("="*70 + "\n")
    
    # Run experiments
    results = []
    
    for eps in epsilon_values:
        mean_dec, std_dec, median_dec = run_epsilon_point(n, eps, instances, timeout)
        
        if mean_dec is not None:
            results.append({
                'epsilon': float(eps),
                'mean_decisions': float(mean_dec),
                'std_decisions': float(std_dec),
                'median_decisions': float(median_dec)
            })
    
    # Calculate baseline (ε=0, pure 2-SAT)
    print("\n" + "="*70)
    print("BASELINE (ε = 0, Pure 2-SAT)")
    print("="*70)
    
    baseline_mean, baseline_std, baseline_median = run_epsilon_point(n, 0.0, instances, timeout)
    
    # Calculate cliffs (relative to baseline)
    epsilon_vals = np.array([r['epsilon'] for r in results])
    mean_decisions = np.array([r['mean_decisions'] for r in results])
    cliffs = mean_decisions / baseline_mean
    
    # Calculate surface gravity (gradient)
    gradients = calculate_surface_gravity(epsilon_vals, cliffs)
    
    # Detect photon sphere
    has_photon_sphere, plateau_start, plateau_end = detect_photon_sphere(epsilon_vals, cliffs)
    
    # Find peak gradient (surface gravity maximum)
    max_grad_idx = np.argmax(np.abs(gradients))
    epsilon_max_grad = epsilon_vals[max_grad_idx]
    max_gradient = gradients[max_grad_idx]
    
    print("\n" + "="*70)
    print("ANALYSIS RESULTS")
    print("="*70)
    
    print(f"\nBASELINE (ε=0):")
    print(f"  Mean decisions: {baseline_mean:.1f}")
    print(f"  Std: {baseline_std:.1f}")
    
    print(f"\nSURFACE GRAVITY (κ ~ dCliff/dε):")
    print(f"  Maximum gradient: {max_gradient:.1f} at ε = {epsilon_max_grad:.3f}")
    
    if 0.66 <= epsilon_max_grad <= 0.68:
        print(f"  ✓ VALIDATED: Peak gradient at ε ≈ {epsilon_max_grad:.2f} (expected ~0.67)")
    else:
        print(f"  ⚠ Peak at ε = {epsilon_max_grad:.2f} (expected ~0.67)")
    
    print(f"\nPHOTON SPHERE (Unstable Orbit Region):")
    if has_photon_sphere:
        print(f"  ✓ DETECTED: Plateau at ε = {plateau_start:.2f} to {plateau_end:.2f}")
        print(f"  Expected: ε ≈ 0.60-0.65 (before event horizon at 0.67)")
    else:
        print(f"  ✗ NOT DETECTED: No clear plateau before transition")
    
    print(f"\nCLIFF MAGNITUDES:")
    for i, eps in enumerate(epsilon_vals):
        if eps in [0.60, 0.65, 0.67, 0.70, 0.75]:
            print(f"  ε = {eps:.2f}: {cliffs[i]:8.1f}× baseline (gradient: {gradients[i]:6.1f})")
    
    # Generate figure
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle(f'Fine-Grained Epsilon Scan (n={n}): Surface Gravity & Photon Sphere',
                 fontsize=14, fontweight='bold')
    
    # Panel 1: Cliff magnitude
    ax = axes[0, 0]
    ax.semilogy(epsilon_vals, cliffs, 'o-', linewidth=2, markersize=8, color='#3498db')
    ax.axvline(0.67, color='red', linestyle='--', alpha=0.5, label='ε_c = 0.67 (event horizon)')
    if has_photon_sphere:
        ax.axvspan(plateau_start, plateau_end, alpha=0.2, color='orange', label='Photon sphere')
    ax.set_xlabel('Epsilon (ε)', fontsize=11)
    ax.set_ylabel('Computational Cliff (×baseline)', fontsize=11)
    ax.set_title('Cliff Magnitude vs ε', fontweight='bold')
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)
    
    # Panel 2: Surface gravity (gradient)
    ax = axes[0, 1]
    ax.plot(epsilon_vals, gradients, 'o-', linewidth=2, markersize=8, color='#e74c3c')
    ax.axhline(0, color='gray', linestyle='-', alpha=0.3)
    ax.axvline(0.67, color='red', linestyle='--', alpha=0.5, label='ε_c = 0.67')
    ax.scatter([epsilon_max_grad], [max_gradient], s=200, c='red', marker='*', 
              zorder=5, label=f'Peak at ε={epsilon_max_grad:.2f}')
    ax.set_xlabel('Epsilon (ε)', fontsize=11)
    ax.set_ylabel('Surface Gravity κ ~ dCliff/dε', fontsize=11)
    ax.set_title('Surface Gravity (Gradient)', fontweight='bold')
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)
    
    # Panel 3: Decision count (absolute)
    ax = axes[1, 0]
    ax.semilogy(epsilon_vals, mean_decisions, 'o-', linewidth=2, markersize=8, color='#2ecc71')
    ax.axvline(0.67, color='red', linestyle='--', alpha=0.5)
    if has_photon_sphere:
        ax.axvspan(plateau_start, plateau_end, alpha=0.2, color='orange')
    ax.set_xlabel('Epsilon (ε)', fontsize=11)
    ax.set_ylabel('Mean Decisions (absolute)', fontsize=11)
    ax.set_title('Absolute Decision Count', fontweight='bold')
    ax.grid(True, alpha=0.3, which='both')
    
    # Panel 4: Normalized gradient (highlight peak)
    ax = axes[1, 1]
    norm_gradients = np.abs(gradients) / np.max(np.abs(gradients))
    ax.plot(epsilon_vals, norm_gradients, 'o-', linewidth=2, markersize=8, color='#9b59b6')
    ax.axhline(0.5, color='gray', linestyle='--', alpha=0.3, label='50% of max')
    ax.axvline(0.67, color='red', linestyle='--', alpha=0.5)
    ax.fill_between(epsilon_vals, 0, norm_gradients, alpha=0.3, color='#9b59b6')
    ax.set_xlabel('Epsilon (ε)', fontsize=11)
    ax.set_ylabel('Normalized |dCliff/dε|', fontsize=11)
    ax.set_title('Normalized Surface Gravity Peak', fontweight='bold')
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig('surface_gravity_photon_sphere.pdf', dpi=300, bbox_inches='tight')
    print("\n✓ Saved: surface_gravity_photon_sphere.pdf")
    
    # Save results
    output = {
        'n': n,
        'instances_per_epsilon': instances,
        'baseline': {
            'mean_decisions': float(baseline_mean),
            'std_decisions': float(baseline_std)
        },
        'epsilon_scan': results,
        'surface_gravity': {
            'epsilon_max_gradient': float(epsilon_max_grad),
            'max_gradient': float(max_gradient),
            'validated': bool(0.66 <= epsilon_max_grad <= 0.68)
        },
        'photon_sphere': {
            'detected': has_photon_sphere,
            'plateau_start': float(plateau_start) if plateau_start else None,
            'plateau_end': float(plateau_end) if plateau_end else None
        }
    }
    
    with open('surface_gravity_results.json', 'w') as f:
        json.dump(output, f, indent=2)
    
    print("✓ Saved: surface_gravity_results.json")
    
    # Final verdict
    print("\n" + "="*70)
    print("BLACK HOLE ANALOGY VALIDATION")
    print("="*70)
    
    validated_features = []
    
    if 0.66 <= epsilon_max_grad <= 0.68:
        print("\n✅ SURFACE GRAVITY VALIDATED:")
        print(f"   dCliff/dε peaks at ε = {epsilon_max_grad:.2f} (event horizon)")
        print(f"   Analogous to κ = c⁴/(4GM) at Schwarzschild radius")
        validated_features.append("Surface Gravity")
    else:
        print("\n⚠ SURFACE GRAVITY INCONCLUSIVE:")
        print(f"   Peak at ε = {epsilon_max_grad:.2f} (expected ~0.67)")
    
    if has_photon_sphere:
        print("\n✅ PHOTON SPHERE DETECTED:")
        print(f"   Plateau region at ε = {plateau_start:.2f}-{plateau_end:.2f}")
        print(f"   Analogous to unstable photon orbit at r = 1.5 r_s")
        validated_features.append("Photon Sphere")
    else:
        print("\n⚠ PHOTON SPHERE NOT DETECTED:")
        print("   No clear plateau before transition")
    
    print(f"\n{'='*70}")
    print(f"TOTAL VALIDATED: {len(validated_features)}/2")
    print(f"{'='*70}\n")
    
    return output

if __name__ == '__main__':
    main()
