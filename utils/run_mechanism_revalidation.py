#!/usr/bin/env python3
"""
Master Orchestrator: Re-run all 9 mechanism hypothesis tests

CONTEXT:
--------
Previous tests assumed ε_c ≈ 0.67 (WRONG).
Fine-grained epsilon discovery revealed actual critical point: ε_c ≈ 0.98-1.00

This script re-executes ALL 9 mechanism tests. Scripts use built-in parameters.

Date: February 10, 2026
"""

import subprocess
import json
import time
from pathlib import Path
from datetime import datetime

# Output directory
OUTPUT_DIR = Path("mechanism_revalidation")
OUTPUT_DIR.mkdir(exist_ok=True)

# Test catalog - scripts will use their internal parameters
MECHANISM_TESTS = [
    {
        "id": "M1",
        "name": "Percolation Transition",
        "script": "percolation_analysis.py",
        "hypothesis": "Giant component emerges at ε_c"
    },
    {
        "id": "M2",
        "name": "Replica Symmetry Breaking",
        "script": "survey_propagation.py",
        "hypothesis": "RSB transition via configurational entropy Σ"
    },
    {
        "id": "M3",
        "name": "Branching Factor",
        "script": "branching_factor_analysis.py",
        "hypothesis": "Branching factor b diverges at ε_c"
    },
    {
        "id": "M4",
        "name": "Rigidity/Frustration",
        "script": "frustration_analysis.py",
        "hypothesis": "Rigidity R increases → frustration → jamming"
    },
    {
        "id": "M5",
        "name": "Symmetry Breaking",
        "script": "symmetry_breaking_audit.py",
        "hypothesis": "3-clauses break skew-symmetry"
    },
    {
        "id": "M6",
        "name": "Coherence Length",
        "script": "coherence_length_analysis.py",
        "hypothesis": "Decision propagation distance ξ diverges at ε_c"
    },
    {
        "id": "M7",
        "name": "Decision Back-Action",
        "script": "decision_backaction_analysis.py",
        "hypothesis": "Decisions destabilize system (ΔS > 0, λ > 0) at ε_c"
    },
    {
        "id": "M8",
        "name": "Cluster Shattering",
        "script": "cluster_shattering_fast.py",
        "hypothesis": "Solution space fragments at ε_c"
    },
    {
        "id": "M9",
        "name": "Topological Entrapment",
        "script": "topological_entrapment_analysis.py",
        "hypothesis": "Trapdoor depth increases at ε_c"
    }
]


def run_test(test_info):
    """Run a single mechanism test"""
    print(f"\n{'='*80}")
    print(f"RUNNING {test_info['id']}: {test_info['name']}")
    print(f"{'='*80}")
    print(f"Hypothesis: {test_info['hypothesis']}")
    print(f"Script: {test_info['script']}")
    
    start_time = time.time()
    
    # Check if script exists
    script_path = Path(test_info['script'])
    if not script_path.exists():
        print(f"⚠️  WARNING: Script not found, skipping...")
        return {"status": "skipped", "reason": "script_not_found", "duration": 0}
    
    # Run the test using python from venv
    python_bin = "/Users/rchshtr/Work/entelec-paper/.venv/bin/python3"
    cmd = [python_bin, test_info['script']]
    log_file = OUTPUT_DIR / f"{test_info['id']}_revalidation.log"
    
    try:
        with open(log_file, 'w') as logf:
            result = subprocess.run(
                cmd,
                stdout=logf,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=3600  # 1 hour timeout per test
            )
        
        duration = time.time() - start_time
        
        if result.returncode == 0:
            print(f"✅ COMPLETED in {duration/60:.1f} minutes")
            return {"status": "success", "duration": duration, "log": str(log_file)}
        else:
            print(f"❌ FAILED with exit code {result.returncode}")
            return {"status": "failed", "exit_code": result.returncode, "duration": duration, "log": str(log_file)}
            
    except subprocess.TimeoutExpired:
        duration = time.time() - start_time
        print(f"⏱️  TIMEOUT after {duration/60:.1f} minutes")
        return {"status": "timeout", "duration": duration, "log": str(log_file)}
    except Exception as e:
        duration = time.time() - start_time
        print(f"💥 ERROR: {e}")
        return {"status": "error", "error": str(e), "duration": duration, "log": str(log_file)}


def main():
    print("""
╔═══════════════════════════════════════════════════════════════════════════╗
║                 MECHANISM HYPOTHESIS RE-VALIDATION                        ║
║                                                                           ║
║  Context: Original tests assumed ε_c ≈ 0.67 (WRONG)                     ║
║  Discovery: Actual critical point is ε_c ≈ 0.98-1.00                    ║
║  Action: Re-run all 9 mechanism tests to check at correct epsilon        ║
╚═══════════════════════════════════════════════════════════════════════════╝
    """)
    
    summary = {
        "metadata": {
            "date": datetime.now().isoformat(),
            "context": "Re-validation at corrected ε_c",
            "actual_epsilon_c": "0.98-1.00",
            "original_assumption": "0.67"
        },
        "tests": []
    }
    
    total_start = time.time()
    
    # Run all tests
    for i, test in enumerate(MECHANISM_TESTS, 1):
        print(f"\n[{i}/{len(MECHANISM_TESTS)}] Starting {test['id']}: {test['name']}")
        result = run_test(test)
        summary["tests"].append({
            "id": test["id"],
            "name": test["name"],
            "hypothesis": test["hypothesis"],
            "script": test["script"],
            **result
        })
        
        # Save after each test
        with open(OUTPUT_DIR / "revalidation_summary.json", 'w') as f:
            json.dump(summary, f, indent=2)
    
    # Final summary
    total_duration = time.time() - total_start
    summary["metadata"]["total_duration_hours"] = total_duration / 3600
    
    with open(OUTPUT_DIR / "revalidation_summary.json", 'w') as f:
        json.dump(summary, f, indent=2)
    
    # Print report
    print(f"\n\n{'='*80}")
    print("FINAL SUMMARY")
    print(f"{'='*80}")
    
    successful = sum(1 for t in summary["tests"] if t["status"] == "success")
    failed = sum(1 for t in summary["tests"] if t["status"] == "failed")
    
    print(f"Total: {len(MECHANISM_TESTS)} | Success: {successful} | Failed: {failed}")
    print(f"Duration: {total_duration/3600:.2f} hours")
    print(f"Results: {OUTPUT_DIR}/revalidation_summary.json")
    print(f"{'='*80}\n")


if __name__ == "__main__":
    main()
