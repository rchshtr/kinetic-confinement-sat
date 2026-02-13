#!/usr/bin/env python3
"""Analyze K-CDCL native benchmark results."""

import json
import statistics

with open('kcdcl_native_results.json') as f:
    data = json.load(f)

for size_label, methods in data.items():
    print(f"\n{'='*70}")
    print(f"  {size_label}")
    print(f"{'='*70}")

    # Summary table
    print(f"\n  {'Method':<22s} {'Solved':>7s} {'Med Dec':>9s} {'Mean Dec':>9s}"
          f" {'Med Conf':>9s} {'Avg FD':>7s}")
    print(f"  {'─'*68}")

    baseline_med = None

    for method, entries in methods.items():
        solved = [e for e in entries if e['status'] == 'SAT']
        n_total = len(entries)
        if solved:
            decs = [e['decisions'] for e in solved]
            confs = [e['conflicts'] for e in solved]
            fds = [e.get('fixpoint_depth', 0) for e in solved]
            med = statistics.median(decs)
            mean = statistics.mean(decs)
            med_c = statistics.median(confs)
            avg_fd = statistics.mean(fds)
            if baseline_med is None:
                baseline_med = med
            ratio = med / baseline_med if baseline_med > 0 else 0
            print(f"  {method:<22s} {len(solved):>3d}/{n_total:<3d}"
                  f" {med:>9.0f} {mean:>9.0f} {med_c:>9.0f}"
                  f" {avg_fd:>7.3f}  ({ratio:.2f}x)")
        else:
            print(f"  {method:<22s}   0/{n_total:<3d}")

    # Paired comparisons for all heuristics vs VSIDS
    vs_entries = methods.get('VSIDS', [])
    if not vs_entries:
        continue

    for comp_name in methods:
        if comp_name == 'VSIDS':
            continue
        comp_entries = methods[comp_name]
        wins = ties = losses = 0
        ratios = []
        for i in range(min(len(vs_entries), len(comp_entries))):
            vs_s = vs_entries[i]['status']
            co_s = comp_entries[i]['status']
            if vs_s == 'SAT' and co_s == 'SAT':
                vd = vs_entries[i]['decisions']
                cd = comp_entries[i]['decisions']
                r = cd / vd if vd > 0 else 0
                ratios.append(r)
                if cd < vd: wins += 1
                elif cd == vd: ties += 1
                else: losses += 1
        if ratios:
            print(f"\n  {comp_name} vs VSIDS: "
                  f"{wins}W/{ties}T/{losses}L "
                  f"median_ratio={statistics.median(ratios):.3f} "
                  f"mean_ratio={statistics.mean(ratios):.3f} "
                  f"win_rate={wins/len(ratios):.0%}")

    # Also compare hybrids vs pure InverseMAB
    im_entries = methods.get('InverseMAB', [])
    if im_entries:
        for comp_name in methods:
            if not comp_name.startswith('InvMAB-VS'):
                continue
            comp_entries = methods[comp_name]
            wins = ties = losses = 0
            ratios = []
            for i in range(min(len(im_entries), len(comp_entries))):
                if im_entries[i]['status'] == 'SAT' and comp_entries[i]['status'] == 'SAT':
                    imd = im_entries[i]['decisions']
                    cd = comp_entries[i]['decisions']
                    r = cd / imd if imd > 0 else 0
                    ratios.append(r)
                    if cd < imd: wins += 1
                    elif cd == imd: ties += 1
                    else: losses += 1
            if ratios:
                print(f"  {comp_name} vs InverseMAB: "
                      f"{wins}W/{ties}T/{losses}L "
                      f"median_ratio={statistics.median(ratios):.3f} "
                      f"mean_ratio={statistics.mean(ratios):.3f}")
