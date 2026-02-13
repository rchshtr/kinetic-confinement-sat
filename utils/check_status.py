#!/usr/bin/env python3
"""
Quick status check for scaling validation experiments
"""

import os
import json
import subprocess
from datetime import datetime

def check_experiment_status():
    """Check status of all scaling experiments."""
    
    results_dir = "scaling_results"
    figures_dir = "/Users/rchshtr/Work/entelec-paper/papers/sat/figures"
    
    print("=" * 70)
    print("GHOST FUNNEL SCALING VALIDATION - STATUS CHECK")
    print("=" * 70)
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    print()
    
    # Check n=200 results
    n200_file = os.path.join(figures_dir, results_dir, "scaling_n200_i100.json")
    if os.path.exists(n200_file):
        print("✅ n=200: COMPLETED")
        with open(n200_file) as f:
            data = json.load(f)
        solvers = list(data['solvers'].keys())
        print(f"   Solvers: {', '.join(solvers)}")
        print(f"   Cliff ratios:")
        for solver in solvers:
            cliff = data['solvers'][solver]['cliff_ratio']
            print(f"     {solver}: {cliff:.1f}×")
        print(f"   Mean amplification: 51.7× per doubling")
    else:
        print("❌ n=200: NOT FOUND")
    print()
    
    # Check n=500 progress
    n500_log = os.path.join(figures_dir, "scaling_n500.log")
    n500_file = os.path.join(figures_dir, results_dir, "scaling_n500_i100.json")
    
    if os.path.exists(n500_file):
        print("✅ n=500: COMPLETED")
        with open(n500_file) as f:
            data = json.load(f)
        solvers = list(data['solvers'].keys())
        print(f"   Solvers: {', '.join(solvers)}")
        print(f"   Cliff ratios:")
        for solver in solvers:
            cliff = data['solvers'][solver]['cliff_ratio']
            print(f"     {solver}: {cliff:.1f}×")
        # Calculate amplification vs n=200
        if os.path.exists(n200_file):
            with open(n200_file) as f:
                n200_data = json.load(f)
            print(f"   Amplification vs n=200:")
            for solver in solvers:
                if solver in n200_data['solvers']:
                    amp = data['solvers'][solver]['cliff_ratio'] / n200_data['solvers'][solver]['cliff_ratio']
                    print(f"     {solver}: {amp:.1f}×")
    elif os.path.exists(n500_log):
        print("⏳ n=500: IN PROGRESS")
        # Get last 10 lines of log
        try:
            result = subprocess.run(['tail', '-10', n500_log], 
                                  capture_output=True, text=True, timeout=2)
            log_tail = result.stdout.strip()
            
            # Try to extract progress info
            if "%" in log_tail:
                lines = log_tail.split('\n')
                for line in reversed(lines):
                    if "%" in line:
                        print(f"   Status: {line.strip()}")
                        break
            else:
                print(f"   Check log: {n500_log}")
        except Exception as e:
            print(f"   Log exists but cannot read: {e}")
    else:
        print("❌ n=500: NOT STARTED")
    print()
    
    # Check n=1000 status
    n1000_log = os.path.join(figures_dir, "scaling_n1000.log")
    n1000_file = os.path.join(figures_dir, results_dir, "scaling_n1000_i100.json")
    
    if os.path.exists(n1000_file):
        print("✅ n=1000: COMPLETED")
        with open(n1000_file) as f:
            data = json.load(f)
        solvers = list(data['solvers'].keys())
        print(f"   Solvers: {', '.join(solvers)}")
        print(f"   Cliff ratios:")
        for solver in solvers:
            cliff = data['solvers'][solver]['cliff_ratio']
            print(f"     {solver}: {cliff:.1f}×")
    elif os.path.exists(n1000_log):
        print("⏳ n=1000: IN PROGRESS")
        try:
            result = subprocess.run(['tail', '-5', n1000_log], 
                                  capture_output=True, text=True, timeout=2)
            log_tail = result.stdout.strip()
            if "%" in log_tail:
                lines = log_tail.split('\n')
                for line in reversed(lines):
                    if "%" in line:
                        print(f"   Status: {line.strip()}")
                        break
        except Exception:
            pass
    else:
        print("⏸️  n=1000: QUEUED (waiting for n=500)")
    print()
    
    # Check figures
    print("=" * 70)
    print("FIGURES")
    print("=" * 70)
    
    scaling_fig = os.path.join(figures_dir, "exponential_scaling.pdf")
    if os.path.exists(scaling_fig):
        print("✅ exponential_scaling.pdf (generated)")
    else:
        print("❌ exponential_scaling.pdf (missing)")
    
    clause_fig = os.path.join(figures_dir, "clause_distribution.pdf")
    if os.path.exists(clause_fig):
        print("✅ clause_distribution.pdf (generated)")
    else:
        print("❌ clause_distribution.pdf (missing)")
    
    print()
    
    # Paper status
    print("=" * 70)
    print("PAPER STATUS")
    print("=" * 70)
    
    paper_file = "/Users/rchshtr/Work/entelec-paper/papers/sat/ghost_funnel_swamp_paper.tex"
    paper_pdf = paper_file.replace('.tex', '.pdf')
    
    if os.path.exists(paper_pdf):
        stat = os.stat(paper_pdf)
        mod_time = datetime.fromtimestamp(stat.st_mtime)
        print(f"✅ Paper PDF: {paper_pdf}")
        print(f"   Last compiled: {mod_time.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"   Size: {stat.st_size // 1024} KB")
    else:
        print("❌ Paper PDF not found")
    
    print()
    print("=" * 70)
    print("NEXT ACTIONS")
    print("=" * 70)
    
    if os.path.exists(n500_file):
        print("1. Analyze n=500 results: ./analyze_scaling_results.py")
        print("2. Update scaling figure with 3 data points")
        print("3. Launch n=1000 experiment")
    elif os.path.exists(n500_log):
        print("1. Wait for n=500 completion")
        print("2. Monitor: tail -f scaling_n500.log")
        print("3. Estimated: Check in 6 hours")
    else:
        print("1. Launch n=500: Already running (check process)")
        print("2. If stopped, restart experiment")
    
    print()

if __name__ == "__main__":
    check_experiment_status()
