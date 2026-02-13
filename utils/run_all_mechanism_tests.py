#!/usr/bin/env python3
"""
Master Test Runner for All 13 Mechanism Tests
==============================================

Runs all mechanism tests with updated parameters:
- 250 instances per ε point (up from 50)
- n = 100 variables
- ε ∈ [0.0, 0.4, 0.6, 0.67, 0.70, 0.80, 0.90, 1.0]

Generates real experimental data to replace all placeholder values.

Usage:
    python run_all_mechanism_tests.py [--quick]
    
Options:
    --quick    Run with reduced instances (50) for testing
"""

import subprocess
import sys
import os
import time
from pathlib import Path
import json

# Test configuration
TESTS = [
    {
        "id": 1,
        "name": "Percolation Threshold",
        "script": "percolation_analysis.py",
        "args": ["--instances", "250", "--variables", "100"],
        "runtime_est": "15 min",
        "output": "percolation_data.json"
    },
    {
        "id": 2,
        "name": "Replica Symmetry Breaking (RSB)",
        "script": "survey_propagation.py",
        "args": ["--instances", "250", "--variables", "100"],
        "runtime_est": "20 min",
        "output": "rsb_analysis_data.json"
    },
    {
        "id": 3,
        "name": "Branching Factor",
        "script": "branching_factor_analysis.py",
        "args": ["--instances", "250", "--variables", "100"],
        "runtime_est": "10 min",
        "output": "branching_data.json"
    },
    {
        "id": 4,
        "name": "Rigidity/Frustration",
        "script": "frustration_analysis.py",
        "args": ["--instances", "250", "--variables", "100"],
        "runtime_est": "12 min",
        "output": "frustration_analysis_data.csv"
    },
    {
        "id": 5,
        "name": "Symmetry Breaking",
        "script": "symmetry_breaking_audit.py",
        "args": ["--instances", "250", "--variables", "100"],
        "runtime_est": "15 min",
        "output": "symmetry_breaking_data.csv"
    },
    {
        "id": 6,
        "name": "Coherence Length",
        "script": "coherence_length_analysis.py",
        "args": ["--instances", "250", "--variables", "100"],
        "runtime_est": "10 min",
        "output": "coherence_analysis_data.csv"
    },
    {
        "id": 7,
        "name": "Decision Dynamics/Chaos",
        "script": "decision_backaction_analysis.py",
        "args": ["--instances", "250", "--variables", "100"],
        "runtime_est": "12 min",
        "output": "dynamics_analysis_data.csv"
    },
    {
        "id": 8,
        "name": "Cluster Shattering",
        "script": "cluster_shattering_fast.py",
        "args": ["--instances", "250", "--variables", "100"],
        "runtime_est": "18 min",
        "output": "shattering_fast.csv"
    },
    {
        "id": 9,
        "name": "Topological Entrapment",
        "script": "topological_entrapment_analysis.py",
        "args": ["--instances", "250", "--variables", "100"],
        "runtime_est": "8 min",
        "output": "topological_entrapment.csv"
    },
    {
        "id": 10,
        "name": "Conflict Width",
        "script": "conflict_width_analysis.py",
        "args": ["--instances", "250", "--variables", "100"],
        "runtime_est": "8 min",
        "output": "conflict_width.csv"
    },
    {
        "id": 11,
        "name": "Unit Propagation Chains",
        "script": "unit_propagation_test.py",
        "args": ["--instances", "250", "--variables", "100"],
        "runtime_est": "10 min",
        "output": "unit_propagation_results.json"
    },
    {
        "id": 12,
        "name": "Backbone Size",
        "script": "backbone_size_test.py",
        "args": ["--instances", "250", "--variables", "100"],
        "runtime_est": "12 min",
        "output": "backbone_size_results.json"
    },
    {
        "id": 13,
        "name": "Search Tree Depth",
        "script": "search_tree_depth_test.py",
        "args": ["--instances", "250", "--variables", "100"],
        "runtime_est": "10 min",
        "output": "search_depth_results.json"
    }
]


def run_test(test, quick_mode=False):
    """Run a single mechanism test"""
    print(f"\n{'='*80}")
    print(f"Test #{test['id']}: {test['name']}")
    print(f"{'='*80}")
    print(f"Script: {test['script']}")
    print(f"Estimated runtime: {test['runtime_est']}")
    
    # Adjust for quick mode
    args = test['args'].copy()
    if quick_mode and '--instances' in args:
        idx = args.index('--instances')
        args[idx + 1] = '50'  # Reduce to 50 for quick testing
        print(f"[QUICK MODE] Reduced to 50 instances")
    
    # Check if script exists
    script_path = Path(test['script'])
    if not script_path.exists():
        print(f"⚠️  WARNING: Script {test['script']} not found - SKIPPING")
        return {"status": "skipped", "reason": "script not found"}
    
    # Run the test
    cmd = [sys.executable, test['script']] + args
    print(f"Running: {' '.join(cmd)}")
    
    start_time = time.time()
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=3600  # 1 hour max per test
        )
        elapsed = time.time() - start_time
        
        if result.returncode == 0:
            print(f"✅ PASSED (took {elapsed/60:.1f} min)")
            print(f"Output saved to: {test['output']}")
            
            # Check if output file was created
            if Path(test['output']).exists():
                file_size = Path(test['output']).stat().st_size
                print(f"File size: {file_size:,} bytes")
                return {
                    "status": "success",
                    "elapsed_time": elapsed,
                    "output_file": test['output'],
                    "file_size": file_size
                }
            else:
                print(f"⚠️  WARNING: Output file {test['output']} not created")
                return {"status": "completed_no_output", "elapsed_time": elapsed}
        else:
            print(f"❌ FAILED (exit code {result.returncode})")
            print(f"STDERR:\n{result.stderr[:500]}")
            return {
                "status": "failed",
                "exit_code": result.returncode,
                "error": result.stderr[:500]
            }
    
    except subprocess.TimeoutExpired:
        print(f"⏱️  TIMEOUT after 60 minutes")
        return {"status": "timeout"}
    
    except Exception as e:
        print(f"❌ ERROR: {str(e)}")
        return {"status": "error", "message": str(e)}


def main():
    # Parse arguments
    quick_mode = '--quick' in sys.argv
    
    print("="*80)
    print("MECHANISM TEST SUITE - COMPLETE RERUN")
    print("="*80)
    print(f"Parameters: 250 instances, n=100 variables")
    if quick_mode:
        print("MODE: Quick test (50 instances)")
    else:
        print("MODE: Full run (250 instances)")
    print(f"Total tests: {len(TESTS)}")
    print(f"Estimated total runtime: ~2.5 hours (full) or ~30 min (quick)")
    print("="*80)
    
    # Confirm before starting
    if not quick_mode:
        response = input("\nRun full test suite? This will take ~2.5 hours. (y/n): ")
        if response.lower() != 'y':
            print("Aborted.")
            return
    
    # Run all tests
    results = {}
    start_total = time.time()
    
    for test in TESTS:
        result = run_test(test, quick_mode)
        results[test['id']] = {
            "name": test['name'],
            "script": test['script'],
            "output": test['output'],
            "result": result
        }
    
    total_elapsed = time.time() - start_total
    
    # Summary report
    print(f"\n{'='*80}")
    print("SUMMARY REPORT")
    print(f"{'='*80}")
    print(f"Total runtime: {total_elapsed/60:.1f} minutes")
    
    success_count = sum(1 for r in results.values() if r['result']['status'] == 'success')
    failed_count = sum(1 for r in results.values() if r['result']['status'] == 'failed')
    skipped_count = sum(1 for r in results.values() if r['result']['status'] == 'skipped')
    
    print(f"\n✅ Passed: {success_count}/{len(TESTS)}")
    print(f"❌ Failed: {failed_count}/{len(TESTS)}")
    print(f"⏩ Skipped: {skipped_count}/{len(TESTS)}")
    
    # Detailed results
    print(f"\nDetailed Results:")
    print("-" * 80)
    for test_id, info in results.items():
        status_icon = {
            'success': '✅',
            'failed': '❌',
            'skipped': '⏩',
            'timeout': '⏱️ ',
            'error': '❌'
        }.get(info['result']['status'], '❓')
        
        print(f"{status_icon} Test #{test_id}: {info['name']}")
        if info['result']['status'] == 'success':
            et = info['result'].get('elapsed_time', 0)
            print(f"   Runtime: {et/60:.1f} min | Output: {info['output']}")
        elif info['result']['status'] == 'failed':
            print(f"   Error: {info['result'].get('error', 'Unknown')}")
    
    # Save results to JSON
    results_file = 'mechanism_tests_results.json'
    with open(results_file, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nFull results saved to: {results_file}")
    
    print(f"\n{'='*80}")
    if success_count == len(TESTS):
        print("🎉 ALL TESTS PASSED! Data collection complete.")
    else:
        print(f"⚠️  {failed_count + skipped_count} tests need attention")
    print(f"{'='*80}\n")


if __name__ == '__main__':
    main()
