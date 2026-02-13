#!/usr/bin/env python3
"""Poll experiment status every 60s, write to poll_status.txt"""
import json, os, time, subprocess

STATUS_FILE = os.path.join(os.path.dirname(__file__), "poll_status.txt")
DECOMP_FILE = os.path.join(os.path.dirname(__file__), "decomposition_extended_results.json")
EXTRA_FILE = os.path.join(os.path.dirname(__file__), "additional_large_n_results.json")

while True:
    time.sleep(60)
    r = subprocess.run(['pgrep', '-f', 'decomposition_extended.py|additional_large_n.py'],
                       capture_output=True, text=True)
    pids = r.stdout.strip().replace('\n', ',')
    
    parts = []
    d = json.load(open(DECOMP_FILE))
    parts.append(f"decomp={list(d.keys())}")
    
    if os.path.exists(EXTRA_FILE):
        d2 = json.load(open(EXTRA_FILE))
        parts.append(f"extra={list(d2.keys())}")
    else:
        parts.append("extra=none")
    
    parts.append(f"pids={pids}")
    
    with open(STATUS_FILE, 'w') as f:
        f.write(time.strftime('%H:%M:%S') + ' ' + ' | '.join(parts) + '\n')
    
    if not pids:
        with open(STATUS_FILE, 'a') as f:
            f.write('ALL DONE\n')
        break
