#!/usr/bin/env python3
"""e1_lookup.py - E1 lookup: steady-state energy per path-step (nJ) per platform, method and steps per path, from Part B's measured
runs at the primary boundaries (median over sessions):
  card       U50, registered host wait (xrt), card + socket 0           phase6_summary_s1/s2 (fpga, xrt, registered ini)
  cpu        CPU-native code, 48 threads, socket 0                       phase6_summary_s1/s2 (native, s0_t48)
  v100       V100, blocking wait, GPU + socket 1                         phase5g_summary_s1/s2 (block)
  rtx        RTX 4070 Ti SUPER, blocking wait, GPU + CPU package         phase5g4060_summary_s1/s2
Usage: python3 scripts/e1_lookup.py  (writes results/e1/E1_energy_per_path_step.csv)
Rows: 'ss' and 'set' rows of the four Heston cases with at least 1e9 path-steps per run (steady)."""
import csv, os, statistics, math, json, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
R = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "results")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "results", "e1")
pts = {}
def add(p, sc, steps, case, e):
    pts.setdefault((p, sc, steps), {}).setdefault(case, []).append(e)
for s in (1, 2):
    for r in csv.DictReader(open(os.path.join(R, f"phase6_summary_s{s}.csv"))):
        if r['case'] not in ('I', 'II', 'III', 'P1') or float(r['path_steps']) < 1e9: continue
        if r['impl'] == 'fpga' and r['wait'] == 'xrt' and r['ini'] == 'registered':
            add('card', r['scheme'], int(r['steps']), r['case'], float(r['E_socket_per_run_J']) / float(r['path_steps']) * 1e9)
        if r['impl'] == 'native' and r['cfg'] == 's0_t48':
            add('cpu', r['scheme'], int(r['steps']), r['case'], float(r['E_socket_per_run_J']) / float(r['path_steps']) * 1e9)
    for r in csv.DictReader(open(os.path.join(R, f"phase5g_summary_s{s}.csv"))):
        if r['case'] in ('I', 'II', 'III', 'P1') and r['mode'] == 'block' and float(r['path_steps']) >= 1e9:
            add('v100', r['scheme'], int(r['steps']), r['case'], float(r['E_gpu_socket_per_run_J']) / float(r['path_steps']) * 1e9)
    for r in csv.DictReader(open(os.path.join(R, f"phase5g4060_summary_s{s}.csv"))):
        if r['case'] in ('I', 'II', 'III', 'P1') and float(r['path_steps']) >= 1e9:
            add('rtx', r['scheme'], int(r['steps']), r['case'], float(r['E_gpu_pkg_per_run_J']) / float(r['path_steps']) * 1e9)
rows = []
for (p, sc, st), d in sorted(pts.items()):
    vals = [statistics.median(v) for v in d.values()]
    rows.append(dict(platform=p, scheme=sc, steps=st, nJ_per_path_step=statistics.median(vals), cases=';'.join(sorted(d)),
                     spread=(max(vals) - min(vals)) / statistics.median(vals) if len(vals) > 1 else 0.0))
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, 'E1_energy_per_path_step.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
for p in ('card', 'cpu', 'v100', 'rtx'):
    for sc in ('ft', 'qe'):
        xs = [r for r in rows if r['platform'] == p and r['scheme'] == sc]
        print(p, sc, ' '.join(f"{r['steps']}:{r['nJ_per_path_step']:.2f}" for r in xs), ' max case spread %.1f%%' % (100 * max(r['spread'] for r in xs)))
