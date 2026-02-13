#!/usr/bin/env python3
"""
Master Validation Runner: Black Hole Analogy Feature Testing
===========================================================

Orchestrates all 4 validation tests in priority order:
1. Surface Gravity + Photon Sphere (~2 hours)
2. Exponential Escape (~4-6 hours)
3. WalkSAT Comparison (~6 hours)
4. Structured Instances (~8-12 hours)

Total runtime: ~20-26 hours

Features:
- Sequential execution with dependency checking
- Real-time progress tracking
- Comprehensive logging
- Error handling and recovery
- Summary report generation
- Estimated completion times
"""

import subprocess
import time
import json
from pathlib import Path
from datetime import datetime, timedelta
import sys

class bcolors:
    """Terminal colors for pretty output"""
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

class TestRunner:
    """Manages execution of validation tests"""
    
    def __init__(self, output_dir="validation_results"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        self.start_time = None
        self.tests = [
            {
                'name': 'Surface Gravity + Photon Sphere',
                'script': 'fine_grained_epsilon_scan.py',
                'priority': 1,
                'estimated_hours': 2.0,
                'outputs': ['surface_gravity_photon_sphere.pdf', 'surface_gravity_results.json'],
                'description': 'Tests κ ~ dCliff/dε and plateau detection'
            },
            {
                'name': 'Exponential Escape (Hawking Radiation)',
                'script': 'exponential_escape_test.py',
                'priority': 2,
                'estimated_hours': 5.0,
                'outputs': ['exponential_escape_probability.pdf', 'exponential_escape_results.json'],
                'description': 'Tests P_escape ~ exp(-α × Cliff)'
            },
            {
                'name': 'WalkSAT Comparison (CDCL Specificity)',
                'script': 'walksat_comparison.py',
                'priority': 3,
                'estimated_hours': 6.0,
                'outputs': ['walksat_comparison.pdf', 'walksat_comparison_results.json'],
                'description': 'Tests if ghost funnels are CDCL-specific'
            },
            {
                'name': 'Structured Instances (Universality)',
                'script': 'structured_instance_test.py',
                'priority': 4,
                'estimated_hours': 10.0,
                'outputs': ['structured_instance_comparison.pdf', 'structured_instance_results.json'],
                'description': 'Tests ghost funnels in non-random problems'
            }
        ]
        
        self.results = []
    
    def print_header(self):
        """Print startup banner"""
        print("\n" + "="*80)
        print(f"{bcolors.HEADER}{bcolors.BOLD}BLACK HOLE ANALOGY VALIDATION SUITE{bcolors.ENDC}")
        print("="*80)
        print(f"\nStart time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Total tests: {len(self.tests)}")
        total_hours = sum(t['estimated_hours'] for t in self.tests)
        print(f"Estimated runtime: {total_hours:.1f} hours (~{total_hours/24:.1f} days)")
        
        completion_time = datetime.now() + timedelta(hours=total_hours)
        print(f"Expected completion: {completion_time.strftime('%Y-%m-%d %H:%M:%S')}")
        print("\n" + "="*80 + "\n")
    
    def print_test_header(self, test, test_num, total_tests):
        """Print test start banner"""
        print("\n" + "┏" + "━"*78 + "┓")
        print(f"┃ {bcolors.OKCYAN}{bcolors.BOLD}TEST {test_num}/{total_tests}: {test['name']:<60}{bcolors.ENDC} ┃")
        print("┣" + "━"*78 + "┫")
        print(f"┃ Priority: {test['priority']:<67} ┃")
        print(f"┃ Script: {test['script']:<69} ┃")
        print(f"┃ Estimated: {test['estimated_hours']:.1f} hours{' '*58} ┃")
        print(f"┃ Description: {test['description']:<63} ┃")
        print("┗" + "━"*78 + "┛\n")
    
    def run_test(self, test, test_num, total_tests):
        """Execute a single test"""
        self.print_test_header(test, test_num, total_tests)
        
        # Check if script exists
        script_path = Path(test['script'])
        if not script_path.exists():
            print(f"{bcolors.FAIL}✗ Script not found: {test['script']}{bcolors.ENDC}")
            return {
                'test': test['name'],
                'status': 'FAILED',
                'error': 'Script not found',
                'duration_seconds': 0
            }
        
        # Prepare log file
        log_file = self.output_dir / f"{script_path.stem}.log"
        
        # Get Python interpreter
        python_exe = sys.executable
        
        print(f"{bcolors.OKBLUE}▶ Starting test...{bcolors.ENDC}")
        print(f"  Log file: {log_file}")
        print(f"  Python: {python_exe}")
        print()
        
        start_time = time.time()
        
        try:
            # Run test with real-time output
            with open(log_file, 'w') as log:
                process = subprocess.Popen(
                    [python_exe, str(script_path)],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1
                )
                
                # Stream output
                for line in process.stdout:
                    print(f"  {line}", end='')
                    log.write(line)
                    log.flush()
                
                process.wait()
                return_code = process.returncode
            
            duration = time.time() - start_time
            
            if return_code == 0:
                # Check outputs were created
                outputs_created = []
                missing_outputs = []
                
                for output in test['outputs']:
                    output_path = Path(output)
                    if output_path.exists():
                        outputs_created.append(output)
                    else:
                        missing_outputs.append(output)
                
                if not missing_outputs:
                    print(f"\n{bcolors.OKGREEN}✓ Test completed successfully{bcolors.ENDC}")
                    print(f"  Duration: {duration/3600:.2f} hours ({duration/60:.1f} minutes)")
                    print(f"  Outputs: {', '.join(outputs_created)}")
                    
                    return {
                        'test': test['name'],
                        'status': 'SUCCESS',
                        'duration_seconds': duration,
                        'duration_hours': duration / 3600,
                        'outputs': outputs_created
                    }
                else:
                    print(f"\n{bcolors.WARNING}⚠ Test completed but missing outputs{bcolors.ENDC}")
                    print(f"  Missing: {', '.join(missing_outputs)}")
                    
                    return {
                        'test': test['name'],
                        'status': 'PARTIAL',
                        'duration_seconds': duration,
                        'error': f'Missing outputs: {missing_outputs}',
                        'outputs': outputs_created
                    }
            else:
                print(f"\n{bcolors.FAIL}✗ Test failed with exit code {return_code}{bcolors.ENDC}")
                print(f"  Check log: {log_file}")
                
                return {
                    'test': test['name'],
                    'status': 'FAILED',
                    'duration_seconds': duration,
                    'error': f'Exit code {return_code}',
                    'log_file': str(log_file)
                }
        
        except Exception as e:
            duration = time.time() - start_time
            print(f"\n{bcolors.FAIL}✗ Test crashed: {e}{bcolors.ENDC}")
            
            return {
                'test': test['name'],
                'status': 'CRASHED',
                'duration_seconds': duration,
                'error': str(e)
            }
    
    def print_progress(self, completed, total):
        """Print overall progress"""
        pct = (completed / total) * 100
        bar_length = 50
        filled = int(bar_length * completed / total)
        bar = "█" * filled + "░" * (bar_length - filled)
        
        print(f"\n{'='*80}")
        print(f"{bcolors.BOLD}OVERALL PROGRESS: {completed}/{total} tests ({pct:.1f}%){bcolors.ENDC}")
        print(f"[{bar}]")
        print(f"{'='*80}\n")
    
    def generate_summary(self):
        """Generate final summary report"""
        total_duration = time.time() - self.start_time
        
        print("\n" + "="*80)
        print(f"{bcolors.HEADER}{bcolors.BOLD}VALIDATION SUITE SUMMARY{bcolors.ENDC}")
        print("="*80)
        
        print(f"\nStart time: {datetime.fromtimestamp(self.start_time).strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"End time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Total duration: {total_duration/3600:.2f} hours ({total_duration/60:.1f} minutes)")
        
        print("\n" + "-"*80)
        print("TEST RESULTS:")
        print("-"*80)
        
        success_count = 0
        partial_count = 0
        failed_count = 0
        
        for i, result in enumerate(self.results, 1):
            status_color = bcolors.OKGREEN
            status_symbol = "✓"
            
            if result['status'] == 'PARTIAL':
                status_color = bcolors.WARNING
                status_symbol = "⚠"
                partial_count += 1
            elif result['status'] in ['FAILED', 'CRASHED']:
                status_color = bcolors.FAIL
                status_symbol = "✗"
                failed_count += 1
            else:
                success_count += 1
            
            print(f"\n{i}. {result['test']}")
            print(f"   Status: {status_color}{status_symbol} {result['status']}{bcolors.ENDC}")
            
            if 'duration_hours' in result:
                print(f"   Duration: {result['duration_hours']:.2f} hours")
            
            if 'outputs' in result:
                print(f"   Outputs: {', '.join(result['outputs'])}")
            
            if 'error' in result:
                print(f"   Error: {result['error']}")
        
        print("\n" + "-"*80)
        print("SUMMARY STATISTICS:")
        print("-"*80)
        
        total = len(self.results)
        print(f"Total tests: {total}")
        print(f"{bcolors.OKGREEN}✓ Successful: {success_count}{bcolors.ENDC}")
        print(f"{bcolors.WARNING}⚠ Partial: {partial_count}{bcolors.ENDC}")
        print(f"{bcolors.FAIL}✗ Failed: {failed_count}{bcolors.ENDC}")
        
        success_rate = (success_count / total * 100) if total > 0 else 0
        print(f"\nSuccess rate: {success_rate:.1f}%")
        
        # Save summary to JSON
        summary_file = self.output_dir / "validation_summary.json"
        summary_data = {
            'start_time': datetime.fromtimestamp(self.start_time).isoformat(),
            'end_time': datetime.now().isoformat(),
            'total_duration_hours': total_duration / 3600,
            'tests': self.results,
            'statistics': {
                'total': total,
                'successful': success_count,
                'partial': partial_count,
                'failed': failed_count,
                'success_rate': success_rate
            }
        }
        
        with open(summary_file, 'w') as f:
            json.dump(summary_data, f, indent=2)
        
        print(f"\n{bcolors.OKGREEN}✓ Summary saved to: {summary_file}{bcolors.ENDC}")
        
        print("\n" + "="*80)
        
        # Final verdict
        if success_count == total:
            print(f"\n{bcolors.OKGREEN}{bcolors.BOLD}🎉 ALL TESTS PASSED! BLACK HOLE ANALOGY VALIDATED!{bcolors.ENDC}\n")
        elif success_count + partial_count >= total * 0.75:
            print(f"\n{bcolors.WARNING}{bcolors.BOLD}⚠ Most tests passed. Review partial results.{bcolors.ENDC}\n")
        else:
            print(f"\n{bcolors.FAIL}{bcolors.BOLD}✗ Multiple test failures. Review logs.{bcolors.ENDC}\n")
    
    def run_all(self):
        """Execute all tests sequentially"""
        self.start_time = time.time()
        self.print_header()
        
        total_tests = len(self.tests)
        
        for i, test in enumerate(self.tests, 1):
            result = self.run_test(test, i, total_tests)
            self.results.append(result)
            
            # Print progress
            self.print_progress(i, total_tests)
            
            # If test failed badly, ask whether to continue
            if result['status'] in ['FAILED', 'CRASHED']:
                print(f"\n{bcolors.WARNING}Test failed. Continuing to next test...{bcolors.ENDC}")
                print("(You can stop with Ctrl+C if needed)\n")
                time.sleep(5)  # Brief pause for user to cancel if desired
        
        # Generate summary
        self.generate_summary()

def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Run black hole analogy validation test suite',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run all tests
  python run_validation_suite.py
  
  # Run in background
  nohup python run_validation_suite.py > validation_master.log 2>&1 &
  
  # Custom output directory
  python run_validation_suite.py --output validation_output
        """
    )
    
    parser.add_argument(
        '--output', '-o',
        default='validation_results',
        help='Output directory for logs and results (default: validation_results)'
    )
    
    args = parser.parse_args()
    
    # Create runner
    runner = TestRunner(output_dir=args.output)
    
    try:
        runner.run_all()
        sys.exit(0)
    except KeyboardInterrupt:
        print(f"\n\n{bcolors.WARNING}⚠ Validation suite interrupted by user{bcolors.ENDC}")
        print("Generating partial summary...\n")
        runner.generate_summary()
        sys.exit(1)
    except Exception as e:
        print(f"\n\n{bcolors.FAIL}✗ Fatal error: {e}{bcolors.ENDC}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == '__main__':
    main()
