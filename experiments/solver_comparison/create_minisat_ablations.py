#!/usr/bin/env python3
"""
PRIORITY 1: CREATE MINISAT SOURCE-LEVEL ABLATION VARIANTS

CRITICAL GAP: Current "ablation" tests different PySAT solvers (not real ablation!)

THIS IS THE MAKE-OR-BREAK EXPERIMENT:
- Without it: Can only claim "CDCL shows cliff" (70% publication-ready)
- With it: Can claim "CDCL shows cliff BECAUSE OF X feature" (98% ready)

WHAT THIS CREATES:
4 variants from same MiniSat source (controlled feature isolation):

1. DPLL-Base: Backtracking only, no learning, random order, no restarts
2. DPLL+L: Add clause learning (but keep random order, no restarts)
3. DPLL+V: Add VSIDS heuristic (learning + VSIDS, but no restarts)
4. CDCL-Full: Full CDCL (learning + VSIDS + restarts)

APPROACH:
- Modify minisat/core/Solver.cc for each variant
- Create 4 separate directories (minisat-dpll-base, minisat-dpll-l, etc.)
- Build 4 executables
- All will run on same instances (controlled comparison)

EXPECTED OUTCOME:
- If learning alone causes cliff → Learning is culprit
- If need learning+VSIDS → VSIDS interaction is culprit
- If need all three → Emergent from full interaction
"""

import os
import shutil
import subprocess
from pathlib import Path

class MinisatAblationBuilder:
    """Build 4 MiniSat variants for feature ablation"""
    
    def __init__(self, base_path: str):
        self.base_path = Path(base_path)
        self.source_dir = self.base_path / "minisat-source"
        
        # Variant configurations
        self.variants = {
            'dpll-base': {
                'learning': False,
                'vsids': False,
                'restarts': False,
                'desc': 'DPLL baseline: backtracking only, random order'
            },
            'dpll-l': {
                'learning': True,
                'vsids': False,
                'restarts': False,
                'desc': 'DPLL + Learning: clause learning, but random order'
            },
            'dpll-v': {
                'learning': True,
                'vsids': True,
                'restarts': False,
                'desc': 'DPLL + Learning + VSIDS: no restarts yet'
            },
            'cdcl-full': {
                'learning': True,
                'vsids': True,
                'restarts': True,
                'desc': 'Full CDCL: all features enabled'
            }
        }
    
    def create_variant(self, variant_name: str, config: dict):
        """
        Create one MiniSat variant with specified features
        
        METHODOLOGY:
        1. Copy entire MiniSat source to new directory
        2. Modify Solver.cc to enable/disable features
        3. Build executable
        """
        print(f"\nCreating variant: {variant_name}")
        print(f"  {config['desc']}")
        print(f"  Learning: {config['learning']}")
        print(f"  VSIDS: {config['vsids']}")
        print(f"  Restarts: {config['restarts']}")
        
        # Create variant directory
        variant_dir = self.base_path / f"minisat-{variant_name}"
        if variant_dir.exists():
            print(f"  Removing existing {variant_dir}")
            shutil.rmtree(variant_dir)
        
        print(f"  Copying source to {variant_dir}")
        shutil.copytree(self.source_dir, variant_dir)
        
        # Modify Solver.cc
        solver_cc = variant_dir / "minisat" / "core" / "Solver.cc"
        self._modify_solver(solver_cc, config)
        
        print(f"  ✓ Created {variant_name}")
        return variant_dir
    
    def _modify_solver(self, solver_file: Path, config: dict):
        """
        Modify Solver.cc to enable/disable CDCL features
        
        KEY MODIFICATIONS:
        
        1. LEARNING (conflict clause learning):
           - In analyze(): Disable learned clause creation
           - In search(): Disable learnt  clause reduction
        
        2. VSIDS (Variable State Independent Decaying Sum):
           - In newDecisionLevel(): Use random instead of pickBranchLit()
           - Disable activity bumping
        
        3. RESTARTS:
           - In search(): Disable luby restart logic
           - Set nof_conflicts = infinity
        """
        print(f"    Modifying {solver_file.name}")
        
        with open(solver_file, 'r') as f:
            lines = f.readlines()
        
        modified_lines = []
        in_analyze = False
        in_search = False
        in_pickBranchLit = False
        
        for i, line in enumerate(lines):
            # Track which function we're in
            if 'void Solver::analyze' in line:
                in_analyze = True
            elif 'lbool Solver::search' in line:
                in_search = True
            elif 'Lit Solver::pickBranchLit' in line:
                in_pickBranchLit = True
            
            # End of function (heuristic: closing brace at column 0)
            if line.strip() == '}' and (in_analyze or in_search or in_pickBranchLit):
                in_analyze = False
                in_search = False
                in_pickBranchLit = False
            
            # MODIFICATION 1: Disable learning
            if not config['learning']:
                # In analyze(): Skip learned clause creation
                if in_analyze and 'ca.alloc(out_learnt' in line:
                    modified_lines.append(f"        // ABLATION: Learning disabled\n")
                    modified_lines.append(f"        // {line}")
                    continue
                
                # In search(): Skip clause reduction
                if in_search and 'reduceDB' in line:
                    modified_lines.append(f"        // ABLATION: Learning disabled, no clause reduction\n")
                    modified_lines.append(f"        // {line}")
                    continue
            
            # MODIFICATION 2: Disable VSIDS (use random variable order)
            if not config['vsids']:
                # In pickBranchLit(): Return random instead of max activity
                if in_pickBranchLit and 'activity[' in line:
                    modified_lines.append(f"    // ABLATION: VSIDS disabled, using random order\n")
                    modified_lines.append(f"    return mkLit(rand() % nVars(), rand() % 2 == 0);\n")
                    modified_lines.append(f"    // {line}")
                    continue
                
                # Skip activity bumping
                if 'varBumpActivity' in line or 'varDecayActivity' in line:
                    modified_lines.append(f"    // ABLATION: VSIDS disabled\n")
                    modified_lines.append(f"    // {line}")
                    continue
            
            # MODIFICATION 3: Disable restarts
            if not config['restarts']:
                # In search(): Disable luby restarts
                if in_search and 'luby(' in line:
                    modified_lines.append(f"        // ABLATION: Restarts disabled\n")
                    modified_lines.append(f"        // {line}")
                    # Set conflict limit to very high number
                    modified_lines.append(f"        int nof_conflicts = 1000000000;  // ABLATION: No restarts\n")
                    continue
                
                # Skip restart check
                if in_search and 'conflicts >= nof_conflicts' in line:
                    modified_lines.append(f"        // ABLATION: Restarts disabled\n")
                    modified_lines.append(f"        // {line}")
                    continue
            
            # Keep original line
            modified_lines.append(line)
        
        # Write modified file
        with open(solver_file, 'w') as f:
            f.writelines(modified_lines)
        
        print(f"    ✓ Modified with ablations")
    
    def build_variant(self, variant_dir: Path, variant_name: str):
        """
        Build MiniSat variant executable
        
        Uses standard MiniSat Makefile
        """
        print(f"\n  Building {variant_name}...")
        
        # Clean first
        subprocess.run(['make', 'clean'], cwd=variant_dir, 
                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        
        # Build
        result = subprocess.run(['make'], cwd=variant_dir,
                               capture_output=True, text=True)
        
        if result.returncode == 0:
            # Check if executable created
            exe_path = variant_dir / "minisat"
            if not exe_path.exists():
                # Try alternative build output
                exe_path = variant_dir / "build" / "release" / "bin" / "minisat"
            
            if exe_path.exists():
                print(f"  ✓ Built successfully: {exe_path}")
                return exe_path
            else:
                print(f"  ✗ Build succeeded but executable not found")
                print(f"     Expected: {exe_path}")
                return None
        else:
            print(f"  ✗ Build failed:")
            print(f"     {result.stderr[:200]}")
            return None
    
    def create_all_variants(self):
        """Create and build all 4 variants"""
        print("=" * 70)
        print("CREATING MINISAT ABLATION VARIANTS")
        print("Source-level feature isolation for make-or-break experiment")
        print("=" * 70)
        
        executables = {}
        
        for variant_name, config in self.variants.items():
            # Create variant
            variant_dir = self.create_variant(variant_name, config)
            
            # Build variant
            exe_path = self.build_variant(variant_dir, variant_name)
            
            if exe_path:
                executables[variant_name] = exe_path
        
        print("\n" + "=" * 70)
        print(f"SUMMARY: Created {len(executables)}/4 variants")
        print("=" * 70)
        
        for name, path in executables.items():
            config = self.variants[name]
            print(f"\n{name}:")
            print(f"  {config['desc']}")
            print(f"  Executable: {path}")
        
        if len(executables) < 4:
            print("\n⚠ WARNING: Not all variants built successfully")
            print("  Some builds may have failed - check messages above")
        else:
            print("\n✓ All 4 variants ready for ablation testing!")
            print("\nNext step: Run ablation experiments with run_minisat_ablation.py")
        
        return executables


def main():
    """Entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Create MiniSat source-level ablation variants (Priority 1)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
PRIORITY 1: THE MAKE-OR-BREAK EXPERIMENT

Current gap: PySAT "ablation" tests different solvers (not feature isolation)
Solution: Modify MiniSat source to create 4 controlled variants

This creates 4 variants from same MiniSat source:
1. dpll-base: No learning, random order, no restarts (baseline)
2. dpll-l: Add learning only (isolate learning effect)
3. dpll-v: Add VSIDS (isolate VSIDS effect)  
4. cdcl-full: Add restarts (full CDCL)

Will answer: Which CDCL features cause the epsilon cliff?

Example:
  python create_minisat_ablations.py --base-path /path/to/figures
        """
    )
    
    parser.add_argument('--base-path', type=str,
                       default='/Users/rchshtr/Work/entelec-paper/papers/sat/figures',
                       help='Base path containing minisat-source/')
    
    args = parser.parse_args()
    
    builder = MinisatAblationBuilder(args.base_path)
    executables = builder.create_all_variants()
    
    # Save executable paths for next script
    import json
    exe_info = {name: str(path) for name, path in executables.items()}
    output_file = Path(args.base_path) / "minisat_ablation_executables.json"
    with open(output_file, 'w') as f:
        json.dump(exe_info, f, indent=2)
    
    print(f"\n✓ Executable paths saved to {output_file}")


if __name__ == '__main__':
    main()
