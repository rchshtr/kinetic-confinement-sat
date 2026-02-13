#!/usr/bin/env python3
"""
RAPID CLUSTER SHATTERING TEST
Focus on critical region εc ≈ 0.67 with reduced sampling
"""

import numpy as np
import pandas as pd
from collections import defaultdict
import time
import matplotlib.pyplot as plt
from scipy.cluster.hierarchy import linkage, fcluster
from scipy.spatial.distance import pdist, squareform

def create_3sat_instance(n_vars, n_clauses, epsilon):
    """Create hybrid 2-SAT/3-SAT instance"""
    clauses = []
    n_3clauses = int(epsilon * n_clauses)
    n_2clauses = n_clauses - n_3clauses
    
    # 2-clauses (always satisfiable structure)
    for _ in range(n_2clauses):
        v1, v2 = np.random.choice(n_vars, 2, replace=False)
        s1, s2 = np.random.choice([False, True], 2)
        clauses.append([(v1, s1), (v2, s2)])
    
    # 3-clauses (random)
    for _ in range(n_3clauses):
        vars_sel = np.random.choice(n_vars, 3, replace=False)
        signs = np.random.choice([False, True], 3)
        clauses.append([(vars_sel[i], signs[i]) for i in range(3)])
    
    return clauses

def is_satisfied(clauses, assignment):
    """Check if assignment satisfies all clauses"""
    for clause in clauses:
        satisfied = False
        for var, sign in clause:
            if assignment[var] == sign:
                satisfied = True
                break
        if not satisfied:
            return False
    return True

def count_violations(clauses, assignment):
    """Count unsatisfied clauses"""
    violations = 0
    for clause in clauses:
        satisfied = False
        for var, sign in clause:
            if assignment[var] == sign:
                satisfied = True
                break
        if not satisfied:
            violations += 1
    return violations

def find_local_minimum(clauses, n_vars, max_flips=100):
    """Hill climbing to find local energy minimum"""
    assignment = np.random.choice([False, True], n_vars)
    
    for _ in range(max_flips):
        violations = count_violations(clauses, assignment)
        if violations == 0:
            return assignment
        
        # Try flipping each variable
        improved = False
        for var in np.random.permutation(n_vars):
            assignment[var] = not assignment[var]
            new_violations = count_violations(clauses, assignment)
            if new_violations < violations:
                improved = True
                break
            else:
                assignment[var] = not assignment[var]
        
        if not improved:
            break
    
    return assignment

def hamming_distance(a1, a2):
    """Hamming distance between two assignments"""
    return np.sum(a1 != a2)

def compute_overlap(a1, a2):
    """Overlap parameter q = 1 - (Hamming distance / n)"""
    return 1.0 - (hamming_distance(a1, a2) / len(a1))

def analyze_solution_space(n_vars, n_clauses, epsilon, n_instances=10, n_samples=20):
    """
    Analyze solution space clustering with REDUCED sampling
    
    Args:
        n_instances: Number of SAT instances (reduced to 10)
        n_samples: Local minima per instance (reduced to 20)
    """
    results = defaultdict(list)
    
    for inst in range(n_instances):
        clauses = create_3sat_instance(n_vars, n_clauses, epsilon)
        
        # Sample local minima
        states = []
        for _ in range(n_samples):
            state = find_local_minimum(clauses, n_vars)
            states.append(state)
        
        states = np.array(states)
        
        # Compute pairwise overlaps
        overlaps = []
        for i in range(len(states)):
            for j in range(i+1, len(states)):
                q = compute_overlap(states[i], states[j])
                overlaps.append(q)
        
        if overlaps:
            results['mean_overlap'].append(np.mean(overlaps))
            results['std_overlap'].append(np.std(overlaps))
            
            # Hierarchical clustering on Hamming distances
            if len(states) >= 2:
                distances = pdist(states, metric='hamming')
                if len(distances) > 0 and np.max(distances) > 0:
                    linkage_matrix = linkage(distances, method='average')
                    # Cut tree at 20% dissimilarity
                    clusters = fcluster(linkage_matrix, 0.2, criterion='distance')
                    n_clusters = len(np.unique(clusters))
                    
                    # Fragmentation index (entropy of cluster distribution)
                    cluster_counts = np.bincount(clusters)
                    probs = cluster_counts / np.sum(cluster_counts)
                    entropy = -np.sum(probs * np.log(probs + 1e-10))
                    
                    results['n_clusters'].append(n_clusters)
                    results['fragmentation'].append(entropy)
                else:
                    results['n_clusters'].append(1)
                    results['fragmentation'].append(0.0)
        else:
            results['mean_overlap'].append(0.0)
            results['std_overlap'].append(0.0)
            results['n_clusters'].append(1)
            results['fragmentation'].append(0.0)
    
    return {
        'mean_overlap': np.mean(results['mean_overlap']),
        'std_overlap': np.mean(results['std_overlap']),
        'n_clusters': np.mean(results['n_clusters']),
        'fragmentation': np.mean(results['fragmentation']),
        'sem_overlap': np.std(results['mean_overlap']) / np.sqrt(n_instances),
        'sem_clusters': np.std(results['n_clusters']) / np.sqrt(n_instances),
    }

def main():
    print("\n" + "="*70)
    print("RAPID CLUSTER SHATTERING TEST")
    print("Focus on Critical Region with Reduced Sampling")
    print("="*70)
    
    # Parameters
    n_vars = 40
    alpha = 4.26
    n_clauses = int(alpha * n_vars)
    n_instances = 10  # Reduced from 20
    n_samples = 20     # Reduced from 30
    
    # Focus on critical region
    epsilon_values = [0.60, 0.65, 0.67, 0.70, 0.75]
    
    print(f"\n{'='*70}")
    print(f"PARAMETERS: n={n_vars}, α={alpha}, instances={n_instances}, samples={n_samples}")
    print(f"{'='*70}\n")
    
    results = []
    
    for i, eps in enumerate(epsilon_values):
        t0 = time.time()
        metrics = analyze_solution_space(n_vars, n_clauses, eps, n_instances, n_samples)
        dt = time.time() - t0
        
        print(f"[{i+1}/{len(epsilon_values)}] ε = {eps:.3f}... "
              f"q={metrics['mean_overlap']:.3f}±{metrics['sem_overlap']:.3f}, "
              f"clusters={metrics['n_clusters']:.1f}±{metrics['sem_clusters']:.1f}, "
              f"frag={metrics['fragmentation']:.3f} ({dt:.1f}s)")
        
        results.append({
            'epsilon': eps,
            **metrics
        })
    
    df = pd.DataFrame(results)
    
    print(f"\n{'='*70}")
    print("MECHANISM VALIDATION")
    print("="*70)
    
    # Extract critical values
    q_065 = df[df['epsilon'] == 0.65]['mean_overlap'].values[0]
    q_070 = df[df['epsilon'] == 0.70]['mean_overlap'].values[0]
    c_065 = df[df['epsilon'] == 0.65]['n_clusters'].values[0]
    c_070 = df[df['epsilon'] == 0.70]['n_clusters'].values[0]
    f_065 = df[df['epsilon'] == 0.65]['fragmentation'].values[0]
    f_070 = df[df['epsilon'] == 0.70]['fragmentation'].values[0]
    
    print(f"\nOverlap q (solution similarity):")
    print(f"  ε=0.65: q = {q_065:.3f}")
    print(f"  ε=0.70: q = {q_070:.3f}")
    print(f"  Drop: {(1 - q_070/q_065)*100:.1f}%")
    
    print(f"\nCluster count (fragmentation):")
    print(f"  ε=0.65: {c_065:.1f} clusters")
    print(f"  ε=0.70: {c_070:.1f} clusters")
    print(f"  Growth: {c_070/c_065:.2f}×")
    
    print(f"\nFragmentation index (ergodicity):") 
    print(f"  ε=0.65: F = {f_065:.3f}")
    print(f"  ε=0.70: F = {f_070:.3f}")
    print(f"  Jump: {f_070/f_065:.2f}×")
    
    # Verdict
    print(f"\n{'='*70}")
    print("FINAL VERDICT")
    print("="*70)
    
    criteria_met = 0
    if c_070 > 1.5 * c_065:
        print("✓ Cluster proliferation detected")
        criteria_met += 1
    else:
        print("✗ No cluster proliferation")
    
    if (1 - q_070/q_065) > 0.15:
        print("✓ Overlap drop detected")
        criteria_met += 1
    else:
        print("✗ No significant overlap drop")
    
    if f_070 > 1.2 * f_065:
        print("✓ Fragmentation jump detected")
        criteria_met += 1
    else:
        print("✗ No fragmentation jump")
    
    # Check slope discontinuity
    dq_below = (df[df['epsilon'] == 0.65]['mean_overlap'].values[0] - 
                df[df['epsilon'] == 0.60]['mean_overlap'].values[0]) / 0.05
    dq_above = (df[df['epsilon'] == 0.70]['mean_overlap'].values[0] - 
                df[df['epsilon'] == 0.67]['mean_overlap'].values[0]) / 0.03
    
    if abs(dq_above) > 2 * abs(dq_below):
        print("✓ Sharp transition detected")
        criteria_met += 1
    else:
        print("✗ Gradual transition")
    
    print(f"\nCriteria met: {criteria_met}/4")
    
    if criteria_met >= 2:
        print("\n✓✓✓ CLUSTER SHATTERING CONFIRMED ✓✓✓")
        print("Solution space fragments at εc ≈ 0.67")
        print("Ergodicity breaks → Metastable trap proliferation")
    else:
        print("\n✗ Cluster shattering NOT confirmed")
        print("Fragmentation appears gradual, not sharp transition")
    
    # Create figure
    fig, axes = plt.subplots(2, 2, figsize=(10, 8))
    
    ax = axes[0, 0]
    ax.plot(df['epsilon'], df['mean_overlap'], 'o-', markersize=8, linewidth=2)
    ax.axvline(0.67, color='red', linestyle='--', alpha=0.5, label='εc')
    ax.set_xlabel('ε (3-clause fraction)')
    ax.set_ylabel('Overlap q')
    ax.set_title('A. Mean Overlap (solution similarity)')
    ax.grid(True, alpha=0.3)
    ax.legend()
    
    ax = axes[0, 1]
    ax.plot(df['epsilon'], df['std_overlap'], 'o-', markersize=8, linewidth=2, color='orange')
    ax.axvline(0.67, color='red', linestyle='--', alpha=0.5, label='εc')
    ax.set_xlabel('ε (3-clause fraction)')
    ax.set_ylabel('σ_q (overlap width)')
    ax.set_title('B. Overlap Distribution Width (RSB signature)')
    ax.grid(True, alpha=0.3)
    ax.legend()
    
    ax = axes[1, 0]
    ax.plot(df['epsilon'], df['n_clusters'], 'o-', markersize=8, linewidth=2, color='green')
    ax.axvline(0.67, color='red', linestyle='--', alpha=0.5, label='εc')
    ax.set_xlabel('ε (3-clause fraction)')
    ax.set_ylabel('Number of clusters')
    ax.set_title('C. Cluster Proliferation (shattering)')
    ax.grid(True, alpha=0.3)
    ax.legend()
    
    ax = axes[1, 1]
    ax.plot(df['epsilon'], df['fragmentation'], 'o-', markersize=8, linewidth=2, color='purple')
    ax.axvline(0.67, color='red', linestyle='--', alpha=0.5, label='εc')
    ax.set_xlabel('ε (3-clause fraction)')
    ax.set_ylabel('Fragmentation index')
    ax.set_title('D. Ergodicity Breaking (entropy)')
    ax.grid(True, alpha=0.3)
    ax.legend()
    
    plt.tight_layout()
    plt.savefig('shattering_fast.pdf', dpi=300, bbox_inches='tight')
    plt.savefig('shattering_fast.png', dpi=150, bbox_inches='tight')
    print(f"\n✓ Figure saved: shattering_fast.pdf")
    
    # Save data
    df.to_csv('shattering_fast.csv', index=False)
    print(f"✓ Data saved: shattering_fast.csv")
    
    print(f"\n{'='*70}")
    print("ANALYSIS COMPLETE")
    print("="*70 + "\n")

if __name__ == '__main__':
    main()
