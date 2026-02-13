#!/usr/bin/env python3
"""
Progress Monitor: Track Long-Running Experiments
================================================

Monitors:
- n=500 scaling experiment (PID 97704, running since 12:41 PM)
- Validation test suite progress
- Generates status reports
"""

import subprocess
import time
import json
from pathlib import Path
from datetime import datetime, timedelta
import sys

class bcolors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

def check_process(pid):
    """Check if process is running"""
    try:
        subprocess.check_output(f"ps -p {pid}", shell=True)
        return True
    except subprocess.CalledProcessError:
        return False

def get_process_info(pid):
    """Get CPU time and other info for process"""
    try:
        output = subprocess.check_output(
            f"ps -p {pid} -o pid,etime,cputime,rss,%cpu",
            shell=True,
            text=True
        )
        lines = output.strip().split('\n')
        if len(lines) > 1:
            parts = lines[1].split()
            return {
                'pid': parts[0],
                'elapsed': parts[1],
                'cpu_time': parts[2],
                'memory_mb': int(parts[3]) // 1024,
                'cpu_percent': parts[4]
            }
    except:
        pass
    return None

def check_scaling_experiment():
    """Check n=500 experiment status"""
    print(f"\n{bcolors.HEADER}{bcolors.BOLD}N=500 SCALING EXPERIMENT{bcolors.ENDC}")
    print("="*70)
    
    # Known PID from earlier
    pid = 97704
    
    if check_process(pid):
        info = get_process_info(pid)
        if info:
            print(f"{bcolors.OKGREEN}✓ RUNNING{bcolors.ENDC} (PID {pid})")
            print(f"  Elapsed: {info['elapsed']}")
            print(f"  CPU time: {info['cpu_time']}")
            print(f"  Memory: {info['memory_mb']} MB")
            print(f"  CPU: {info['cpu_percent']}%")
            
            # Check log file
            log_file = Path("/Users/rchshtr/Work/entelec-paper/papers/sat/figures/scaling_n500.log")
            if log_file.exists():
                lines = log_file.read_text().split('\n')
                recent = [l for l in lines[-10:] if l.strip()]
                if recent:
                    print(f"\n  Recent log entries:")
                    for line in recent[-3:]:
                        print(f"    {line[:67]}")
            
            # Check output file
            output_file = Path("/Users/rchshtr/Work/entelec-paper/papers/sat/figures/scaling_results/scaling_n500_i100.json")
            if output_file.exists():
                print(f"\n  {bcolors.WARNING}⚠ Output file already exists!{bcolors.ENDC}")
                print(f"    Size: {output_file.stat().st_size / 1024:.1f} KB")
                print(f"    Modified: {datetime.fromtimestamp(output_file.stat().st_mtime).strftime('%Y-%m-%d %H:%M:%S')}")
            else:
                print(f"\n  Output pending: scaling_n500_i100.json")
        
        return True
    else:
        print(f"{bcolors.FAIL}✗ NOT RUNNING{bcolors.ENDC}")
        
        # Check if output was created
        output_file = Path("/Users/rchshtr/Work/entelec-paper/papers/sat/figures/scaling_results/scaling_n500_i100.json")
        if output_file.exists():
            print(f"\n{bcolors.OKGREEN}✓ COMPLETED{bcolors.ENDC}")
            print(f"  Output: {output_file}")
            print(f"  Size: {output_file.stat().st_size / 1024:.1f} KB")
            print(f"  Modified: {datetime.fromtimestamp(output_file.stat().st_mtime).strftime('%Y-%m-%d %H:%M:%S')}")
            
            # Load and show results
            try:
                with open(output_file) as f:
                    data = json.load(f)
                    print(f"\n  Results summary:")
                    if 'results' in data:
                        for result in data['results'][:3]:
                            solver = result.get('solver', 'Unknown')
                            eps = result.get('epsilon', 0)
                            mean_dec = result.get('mean_decisions', 0)
                            print(f"    {solver:12s} ε={eps:.2f}: {mean_dec:10.0f} decisions")
            except:
                pass
            
            return True
        else:
            print(f"  {bcolors.WARNING}Process stopped but no output file found{bcolors.ENDC}")
            return False

def check_validation_suite():
    """Check validation suite status"""
    print(f"\n{bcolors.HEADER}{bcolors.BOLD}VALIDATION TEST SUITE{bcolors.ENDC}")
    print("="*70)
    
    # Check if master process is running
    try:
        output = subprocess.check_output(
            "ps aux | grep run_validation_suite | grep -v grep",
            shell=True,
            text=True
        )
        lines = [l for l in output.strip().split('\n') if l.strip()]
        if lines:
            parts = lines[0].split()
            pid = parts[1]
            print(f"{bcolors.OKGREEN}✓ RUNNING{bcolors.ENDC} (PID {pid})")
            
            # Check progress
            results_dir = Path("validation_results")
            if results_dir.exists():
                logs = list(results_dir.glob("*.log"))
                print(f"\n  Test logs found: {len(logs)}")
                for log in sorted(logs):
                    size_kb = log.stat().st_size / 1024
                    print(f"    {log.name:40s} {size_kb:6.1f} KB")
            
            return True
    except subprocess.CalledProcessError:
        pass
    
    print(f"{bcolors.WARNING}○ NOT RUNNING{bcolors.ENDC}")
    
    # Check for completed tests
    results_dir = Path("validation_results")
    if results_dir.exists():
        pdfs = list(results_dir.glob("../*.pdf"))
        jsons = list(results_dir.glob("../*_results.json"))
        
        completed = []
        tests = [
            ('surface_gravity', 'Surface Gravity + Photon Sphere'),
            ('exponential_escape', 'Exponential Escape (Hawking)'),
            ('walksat', 'WalkSAT Comparison'),
            ('structured', 'Structured Instances')
        ]
        
        for prefix, name in tests:
            pdf_exists = any(prefix in str(p) for p in pdfs)
            json_exists = any(prefix in str(j) for j in jsons)
            if pdf_exists and json_exists:
                completed.append(name)
        
        if completed:
            print(f"\n{bcolors.OKGREEN}  Completed tests: {len(completed)}/4{bcolors.ENDC}")
            for test in completed:
                print(f"    ✓ {test}")
        else:
            print(f"\n  No completed tests found")
    else:
        print(f"  No validation results directory")
    
    return False

def show_summary():
    """Show overall status summary"""
    print(f"\n{bcolors.HEADER}{bcolors.BOLD}SUMMARY{bcolors.ENDC}")
    print("="*70)
    
    # Check completed scaling experiments
    scaling_dir = Path("/Users/rchshtr/Work/entelec-paper/papers/sat/figures/scaling_results")
    if scaling_dir.exists():
        results = sorted(scaling_dir.glob("scaling_n*.json"))
        print(f"\nCompleted scaling experiments: {len(results)}")
        for result in results:
            size_kb = result.stat().st_size / 1024
            n_vars = result.stem.split('_')[1].replace('n', '')
            print(f"  ✓ n={n_vars:4s} {size_kb:6.1f} KB")
    
    # Next steps
    print(f"\n{bcolors.OKCYAN}Next steps:{bcolors.ENDC}")
    print("  1. Wait for n=500 to complete (expected 2-4 AM)")
    print("  2. Run: python analyze_four_sizes.py")
    print("  3. Fix and re-run validation tests")
    print("  4. Create publication figures")
    print("  5. Submit to Nature Communications")

def main():
    """Main monitoring loop"""
    print("\n" + "="*70)
    print(f"{bcolors.BOLD}EXPERIMENT PROGRESS MONITOR{bcolors.ENDC}")
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*70)
    
    scaling_running = check_scaling_experiment()
    validation_running = check_validation_suite()
    show_summary()
    
    print("\n" + "="*70)
    print(f"\n{bcolors.OKCYAN}To monitor continuously:{bcolors.ENDC}")
    print("  watch -n 60 python progress_monitor.py")
    print()

if __name__ == '__main__':
    main()
