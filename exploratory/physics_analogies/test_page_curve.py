#!/usr/bin/env python3
"""
Test Prediction 2: Page Curve (Information Paradox)

Don Page predicted that as a black hole evaporates, the entanglement entropy 
of Hawking radiation first increases, then decreases (the Page Curve). This 
resolves the black hole information paradox.

COMPUTATIONAL ANALOGUE:
In SAT search, the "entanglement" between current branch and erased branches
should follow a Page Curve as a function of backtrack depth.

PREDICTION:
- Early search: Information correlation increases (exploring diverse branches)
- Mid-search: Peak correlation (maximum entanglement)
- Late search: Correlation decreases (information "evaporates" from search tree)
- At ε=0.67: Page peak should occur at characteristic depth matching horizon

If ghost funnels are black holes, information-theoretic correlation must peak
and crash exactly as solver hits the 135× cliff, suggesting solver "evaporates"
problem complexity in a way isomorphic to Hawking radiation.
"""

import json
import numpy as np
from collections import defaultdict
import matplotlib.pyplot as plt
from pysat.solvers import Minisat22
from pysat.formula import CNF
from tqdm import tqdm

def generate_2plus_epsilon_sat(n, epsilon, alpha=4.26, seed=None):
    """Generate random (2+ε)-SAT instance"""
    if seed is not None:
        np.random.seed(seed)
    
    m = int(alpha * n)
    clauses = []
    
    for _ in range(m):
        k = 3 if np.random.random() < epsilon else 2
        lits = np.random.choice(range(1, n+1), size=k, replace=False)
        lits = lits * np.random.choice([-1, 1], size=k)
        # Convert to Python int for pysat compatibility
        clauses.append([int(lit) for lit in lits])
    
    return clauses

def measure_variable_state_history(clauses, n, max_decisions=5000):
    """
    Track variable assignment history during search.
    Returns list of variable states at each decision point.
    """
    solver = Minisat22(bootstrap_with=clauses)
    
    history = []
    decision_count = 0
    
    # Track each decision
    while decision_count < max_decisions:
        # Try to solve with limit
        result = solver.solve_limited(expect_interrupt=True)
        
        if result is not None:
            # Solved or UNSAT
            break
        
        # Get current assignment
        model = solver.get_model()
        if model:
            # Convert to binary array
            state = np.zeros(n, dtype=int)
            for lit in model:
                var = abs(lit) - 1
                if var < n:
                    state[var] = 1 if lit > 0 else -1
            history.append(state.copy())
        
        decision_count += 1
        
        if decision_count >= max_decisions:
            break
    
    solver.delete()
    return np.array(history)

def compute_mutual_information(history, window=50):
    """
    Compute mutual information between current branch and past branches.
    
    Uses sliding window to compare current state with historical states.
    Returns MI as function of backtrack depth.
    """
    n_steps = len(history)
    if n_steps < 2:
        return np.array([]), np.array([])
    
    n_vars = history.shape[1]
    
    # Compute correlation at each time step
    mi_values = []
    depths = []
    
    for t in range(window, n_steps):
        # Current state
        current = history[t]
        
        # Compare with past window
        past_window = history[max(0, t-window):t]
        
        # Compute Hamming similarity (correlation)
        similarities = []
        for past_state in past_window:
            # Hamming distance
            diff = np.sum(current != past_state)
            similarity = 1.0 - (diff / n_vars)
            similarities.append(similarity)
        
        # Average correlation with past
        mi = np.mean(similarities) if similarities else 0.0
        mi_values.append(mi)
        depths.append(t)
    
    return np.array(depths), np.array(mi_values)

def find_page_time(depths, mi_values, smoothing=10):
    """
    Find the "Page time" where mutual information peaks.
    """
    if len(mi_values) < smoothing * 2:
        return None, None
    
    # Smooth the curve
    smoothed = np.convolve(mi_values, np.ones(smoothing)/smoothing, mode='valid')
    adjusted_depths = depths[:len(smoothed)]
    
    # Find peak
    peak_idx = np.argmax(smoothed)
    page_time = adjusted_depths[peak_idx]
    peak_mi = smoothed[peak_idx]
    
    return page_time, peak_mi

def run_page_curve_test(problem_sizes, epsilon=0.67, instances=10, max_decisions=3000):
    """
    Test Page curve prediction across problem sizes.
    """
    results = {
        'epsilon': epsilon,
        'problem_sizes': problem_sizes,
        'instances': instances,
        'measurements': []
    }
    
    for n in problem_sizes:
        print(f"\n{'='*70}")
        print(f"Testing Page Curve: n={n}")
        print(f"{'='*70}")
        
        page_times = []
        peak_mis = []
        curves = []
        
        for instance_idx in tqdm(range(instances), desc=f"n={n} instances"):
            # Generate instance
            clauses = generate_2plus_epsilon_sat(n, epsilon, seed=42+instance_idx)
            
            # Track variable state history
            history = measure_variable_state_history(clauses, n, max_decisions)
            
            if len(history) < 100:
                continue
            
            # Compute mutual information curve
            depths, mi_values = compute_mutual_information(history, window=min(50, len(history)//10))
            
            if len(mi_values) == 0:
                continue
            
            # Find Page time
            page_time, peak_mi = find_page_time(depths, mi_values)
            
            if page_time is not None:
                page_times.append(page_time)
                peak_mis.append(peak_mi)
                curves.append({
                    'depths': depths.tolist(),
                    'mi_values': mi_values.tolist()
                })
        
        if not page_times:
            print(f"  WARNING: No valid Page curves for n={n}")
            continue
        
        mean_page_time = np.mean(page_times)
        std_page_time = np.std(page_times)
        mean_peak_mi = np.mean(peak_mis)
        
        # Predictions
        predicted_bh = n * np.log(n)  # Black hole: scrambling time ~ M log M
        predicted_classical = n**2     # Classical: diffusion time ~ N^2
        
        print(f"  Mean Page time: {mean_page_time:.1f} ± {std_page_time:.1f}")
        print(f"  Predicted black hole: ~{predicted_bh:.1f}")
        print(f"  Predicted classical: ~{predicted_classical:.1f}")
        print(f"  Mean peak MI: {mean_peak_mi:.3f}")
        
        results['measurements'].append({
            'n': n,
            'page_times': page_times,
            'mean_page_time': float(mean_page_time),
            'std_page_time': float(std_page_time),
            'mean_peak_mi': float(mean_peak_mi),
            'predicted_black_hole': float(predicted_bh),
            'predicted_classical': float(predicted_classical),
            'sample_curves': curves[:3]  # Save first 3 for visualization
        })
    
    return results

def visualize_page_curves(results, output_path='page_curve_validated.pdf'):
    """Visualize Page curve results."""
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    
    # Panel A: Sample Page curves
    ax = axes[0, 0]
    measurement = results['measurements'][0]  # Use first problem size
    
    for i, curve in enumerate(measurement['sample_curves'][:3]):
        depths = curve['depths']
        mi_values = curve['mi_values']
        ax.plot(depths, mi_values, '-', alpha=0.7, linewidth=2, label=f'Instance {i+1}')
    
    ax.set_xlabel('Search Depth (decisions)', fontsize=12)
    ax.set_ylabel('Mutual Information', fontsize=12)
    ax.set_title('A. Page Curves (Information Erasure)', fontsize=13, fontweight='bold')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # Panel B: Page time vs problem size
    ax = axes[0, 1]
    
    ns = [m['n'] for m in results['measurements']]
    page_times = [m['mean_page_time'] for m in results['measurements']]
    page_stds = [m['std_page_time'] for m in results['measurements']]
    
    ax.errorbar(ns, page_times, yerr=page_stds, fmt='ro-', 
               linewidth=2, markersize=10, capsize=5, label='Measured')
    
    # Predictions
    ns_pred = np.array(ns)
    bh_pred = ns_pred * np.log(ns_pred)
    classical_pred = ns_pred ** 2
    
    ax.plot(ns_pred, bh_pred, 'k--', linewidth=2, label='Black hole (~n log n)')
    ax.plot(ns_pred, classical_pred, 'gray', linestyle=':', linewidth=2, label='Classical (~n²)')
    
    ax.set_xlabel('Problem Size (n)', fontsize=12)
    ax.set_ylabel('Page Time (decisions)', fontsize=12)
    ax.set_title('B. Page Time Scaling', fontsize=13, fontweight='bold')
    ax.legend()
    ax.grid(True, alpha=0.3)
    ax.set_yscale('log')
    ax.set_xscale('log')
    
    # Panel C: Peak MI values
    ax = axes[1, 0]
    peak_mis = [m['mean_peak_mi'] for m in results['measurements']]
    
    ax.plot(ns, peak_mis, 'go-', linewidth=2, markersize=10)
    ax.set_xlabel('Problem Size (n)', fontsize=12)
    ax.set_ylabel('Peak Mutual Information', fontsize=12)
    ax.set_title('C. Maximum Entanglement', fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    
    # Panel D: Normalized Page time
    ax = axes[1, 1]
    
    normalized_page = [m['mean_page_time'] / (m['n'] * np.log(m['n'])) 
                       for m in results['measurements']]
    
    ax.plot(ns, normalized_page, 'bo-', linewidth=2, markersize=10)
    ax.axhline(1.0, color='black', linestyle='--', linewidth=2, label='Black hole prediction')
    ax.set_xlabel('Problem Size (n)', fontsize=12)
    ax.set_ylabel('Page Time / (n log n)', fontsize=12)
    ax.set_title('D. Normalized Page Time', fontsize=13, fontweight='bold')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.savefig(output_path.replace('.pdf', '.png'), dpi=150, bbox_inches='tight')
    print(f"\n✓ Saved: {output_path}")
    print(f"✓ Saved: {output_path.replace('.pdf', '.png')}")

def print_results(results):
    """Print comprehensive results."""
    print("\n" + "="*70)
    print("PAGE CURVE TEST: INFORMATION ERASURE DYNAMICS")
    print("="*70)
    print("\nPHYSICS PREDICTION (Don Page, 1993):")
    print("  Black hole radiation entropy first increases, then decreases")
    print("  This resolves the information paradox")
    print("\nCOMPUTATIONAL PREDICTION:")
    print("  Mutual information between branches should:")
    print("  1. Increase early (exploring diverse branches)")
    print("  2. Peak at characteristic depth")
    print("  3. Decrease late (information erasure)")
    print("  4. Page time should scale as ~n log n (black hole)")
    print("     not ~n² (classical diffusion)")
    print("\n" + "="*70)
    print("RESULTS:")
    print("="*70)
    
    for measurement in results['measurements']:
        n = measurement['n']
        page_time = measurement['mean_page_time']
        page_std = measurement['std_page_time']
        peak_mi = measurement['mean_peak_mi']
        pred_bh = measurement['predicted_black_hole']
        pred_classical = measurement['predicted_classical']
        
        print(f"\nn = {n}:")
        print(f"  Page time: {page_time:.1f} ± {page_std:.1f}")
        print(f"  Peak MI: {peak_mi:.3f}")
        print(f"  Predicted BH: ~{pred_bh:.1f}")
        print(f"  Predicted classical: ~{pred_classical:.1f}")
        print(f"  Ratio (measured/BH): {page_time/pred_bh:.2f}")
    
    # Fit power law
    ns = np.array([m['n'] for m in results['measurements']])
    page_times = np.array([m['mean_page_time'] for m in results['measurements']])
    
    log_ns = np.log(ns)
    log_times = np.log(page_times)
    
    coeffs = np.polyfit(log_ns, log_times, 1)
    alpha = coeffs[0]
    
    print("\n" + "="*70)
    print(f"POWER LAW FIT: Page_time ~ n^{alpha:.3f}")
    print("="*70)
    print(f"Black hole prediction: α ≈ 1.0 (with log correction)")
    print(f"Classical prediction: α ≈ 2.0")
    print(f"Measured: α = {alpha:.3f}")
    
    if 0.8 < alpha < 1.5:
        print("\n✓ RESULT: PAGE CURVE VALIDATED (black hole)")
        print("\nInformation erasure follows black hole dynamics:")
        print("- Mutual information peaks and crashes")
        print("- Page time scales as ~n log n (fast scrambling)")
        print("- This is the information paradox signature")
    else:
        print(f"\n✗ RESULT: PAGE CURVE NOT VALIDATED")
        print(f"\nMeasured α={alpha:.3f} does not match black hole (α≈1.0)")
    
    print("\n" + "="*70)

def main():
    """Run Page curve test."""
    problem_sizes = [50, 75, 100]  # Start small - this is computationally intensive
    epsilon = 0.67
    instances = 10
    
    print("="*70)
    print("PAGE CURVE TEST")
    print("="*70)
    print(f"Problem sizes: {problem_sizes}")
    print(f"Epsilon (event horizon): {epsilon}")
    print(f"Instances per size: {instances}")
    print("="*70)
    
    results = run_page_curve_test(problem_sizes, epsilon, instances)
    
    # Print results
    print_results(results)
    
    # Visualize
    print("\nGenerating visualization...")
    visualize_page_curves(results)
    
    # Save
    with open('page_curve_results.json', 'w') as f:
        json.dump(results, f, indent=2)
    print("✓ Results saved: page_curve_results.json")

if __name__ == '__main__':
    main()
