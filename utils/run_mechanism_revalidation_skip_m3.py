#!/usr/bin/env python3
"""
Master Orchestrator: Re-run mechanism hypothesis tests M3-M9

M3 now uses iterative version (no recursion crashes).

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

# Test catalog - M3 uses iterative version
MECHANISM_TESTS = [
    {
        "id": "M3",
        "name": "Branching Factor (ITERATIVE)",
        "script": "branching_factor_analysis_iterative.py",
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
    """Run a single mechanism test with detailed logging"""
    print(f"\n{'='*80}", flush=True)
    print(f"RUNNING {test_info['id']}: {test_info['name']}", flush=True)
    print(f"{'='*80}", flush=True)
    print(f"Hypothesis: {test_info['hypothesis']}", flush=True)
    print(f"Script: {test_info['script']}", flush=True)
    print(f"Started at: {time.strftime('%H:%M:%S')}", flush=True)
    
    start_time = time.time()
    
    # Check if script exists
    script_path = Path(test_info['script'])
    if not script_path.exists():
        print(f"⚠️  WARNING: Script not found, skipping...", flush=True)
        return {"status": "skipped", "reason": "script_not_found", "duration": 0}
    
    # Run the test
    python_bin = "/Users/rchshtr/Work/entelec-paper/.venv/bin/python3"
    cmd = [python_bin, test_info['script']]
    log_file = OUTPUT_DIR / f"{test_info['id']}_revalidation.log"
    
    try:
        print(f"📝 Logging to: {log_file}", flush=True)
        print(f"⏳ Test running...", flush=True)
        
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
            print(f"✅ COMPLETED in {duration/60:.1f} minutes", flush=True)
            print(f"   Log size: {log_file.stat().st_size / 1024:.1f} KB", flush=True)
            return {"status": "success", "duration": duration, "log": str(log_file)}
        else:
            print(f"❌ FAILED with exit code {result.returncode}", flush=True)
            print(f"   Check log: {log_file}", flush=True)
            return {"status": "failed", "exit_code": result.returncode, "duration": duration, "log": str(log_file)}
            
    except subprocess.TimeoutExpired:
        duration = time.time() - start_time
        print(f"⏱️  TIMEOUT after {duration/60:.1f} minutes", flush=True)
        return {"status": "timeout", "duration": duration, "log": str(log_file)}
    except Exception as e:
        duration = time.time() - start_time
        print(f"💥 ERROR: {e}", flush=True)
        return {"status": "error", "error": str(e), "duration": duration, "log": str(log_file)}


def main():
    """Run mechanism hypothesis tests M3-M9"""
    print("""
╔═══════════════════════════════════════════════════════════════════════════╗
║         MECHANISM HYPOTHESIS RE-VALIDATION (M3-M9)                       ║
║                                                                           ║
║  M1, M2: Already completed successfully                                  ║
║  M3: Using NEW iterative version (no recursion)                          ║
║  M4-M9: Running sequentially with detailed logging                       ║
╚═══════════════════════════════════════════════════════════════════════════╝
    """, flush=True)
    
    print(f"Start time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", flush=True)
    print(f"Output directory: {OUTPUT_DIR}", flush=True)
    print(flush=True)
    
    # Load existing summary
    summary_file = OUTPUT_DIR / "revalidation_summary.json"
    if summary_file.exists():
        with open(summary_file) as f:
            summary = json.load(f)
        print(f"📋 Loaded existing results: {len(summary['tests'])} tests already complete", flush=True)
    else:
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
    
    # Run tests sequentially
    for i, test in enumerate(MECHANISM_TESTS, 1):
        print(f"\n{'#'*80}", flush=True)
        print(f"TEST {i}/{len(MECHANISM_TESTS)}: {test['id']} - {test['name']}", flush=True)
        print(f"{'#'*80}", flush=True)
        
        result = run_test(test)
        
        # Add to summary
        summary["tests"].append({
            "id": test["id"],
            "name": test["name"],
            "hypothesis": test["hypothesis"],
            "script": test["script"],
            **result
        })
        
        # Save after each test (crash recovery)
        with open(summary_file, 'w') as f:
            json.dump(summary, f, indent=2)
        
        print(f"\n✓ Progress: {len(summary['tests'])} tests complete", flush=True)
        print(f"✓ Summary updated: {summary_file}", flush=True)
        print(flush=True)
    
    # Final summary
    total_duration = time.time() - total_start
    summary["metadata"]["total_duration"] = total_duration
    summary["metadata"]["completion_time"] = datetime.now().isoformat()
    
    with open(summary_file, 'w') as f:
        json.dump(summary, f, indent=2)
    
    print(f"\n{'='*80}", flush=True)
    print(f"ALL MECHANISM TESTS COMPLETE", flush=True)
    print(f"Total duration: {total_duration/60:.1f} minutes", flush=True)
    print(f"Completion time: {datetime.now().strftime('%H:%M:%S')}", flush=True)
    print(f"Summary: {summary_file}", flush=True)
    print(f"{'='*80}", flush=True)


if __name__ == "__main__":
    main()
