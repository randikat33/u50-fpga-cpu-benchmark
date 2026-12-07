"""E0 Supermicro analysis: V100 wall vs sensors, C3 (V100 alone vs time-optimal split), C2 (V100 vs card, per path-step,
each machine's whole wall)."""
import sys, os, csv, json, statistics, bisect, re
sys.path.insert(0, '/tmp/claude-0/repo/u50/paper2/code/10_Heston_Accuracy/scripts')
import phase5 as P5
SMC, FRODO, OUT = sys.argv[1:4]
def wallload(f):
    t, w = [], []
    for line in open(f):                      # header optional (the Supermicro file has none)
        a = line.strip().split(',')
        try:
            tt, vv = float(a[0]), float(a[1])
        except (ValueError, IndexError):
            continue
        if t and tt <= t[-1]:
            continue
        t.append(tt); w.append(vv)
    return t, w
def wall(T, Wv, t0, t1):
    i = bisect.bisect_right(T, t0) - 1; E = 0.0; t = t0
    while t < t1 and i < len(T):
        tn = min(T[i + 1] if i + 1 < len(T) else t1, t1); E += Wv[max(i, 0)] * (tn - t); t = tn; i += 1
    return E
ts, ws = wallload(os.path.join(SMC, 'results/e0/wall_smc.csv'))
g = [ts[i] - ts[i-1] for i in range(1, len(ts))]
print(f"Supermicro wall: {len(ts)} samples, gap median {statistics.median(g):.3f} s, max {max(g):.2f}, gaps>2s {sum(x > 2 for x in g)}")
rows = list(csv.DictReader(open(os.path.join(SMC, 'results/e0/e0_runlog_smc.csv'))))
idle = [wall(ts, ws, float(r['t_start_unix']), float(r['t_end_unix'])) / (float(r['t_end_unix']) - float(r['t_start_unix'])) for r in rows if r['kind'] == 'idle']
print('Supermicro idle wall W:', [round(x, 1) for x in idle])
res = []
for r in rows:
    if r['kind'] == 'idle': continue
    parts = r['run_id'].split('/'); d = os.path.join(SMC, 'results/e0/smc', *parts[1:])
    m = json.load(open(os.path.join(d, 'meta.json')))
    out = open(os.path.join(d, 'stdout.log')).read()
    R = dict(re.findall(r'^RESULT (\w+)=(\S+)', out, re.M))
    runs = int(float(R['runs']))
    t0, t1 = float(r['t_start_unix']), float(r['t_end_unix'])
    Ew = wall(ts, ws, t0, t1)
    E = m['E_J']; Es = E['gpu'] + E['pkg0'] + E['dram0'] + E['pkg1'] + E['dram1']
    ps = float(R.get('path_steps', 'nan'))
    if r['kind'] == 'coexec':
        ps = 2.0 * int(r['pairs']) * int(r['steps'])
    res.append(dict(job='/'.join(parts[1:-1]), kind=r['kind'], rep=r['repeat'], runs=runs, window_s=t1 - t0, path_steps_per_run=ps,
                    P_wall_W=Ew / (t1 - t0), P_sensor_server_W=Es / (t1 - t0), E_wall_per_run_J=Ew / runs, E_sensor_server_per_run_J=Es / runs,
                    E_sensor_gpu_socket1_per_run_J=(E['gpu'] + E['pkg1'] + E['dram1']) / runs, t_per_run_s=(t1 - t0) / runs,
                    nJ_wall_per_ps=Ew / runs / ps * 1e9, nJ_sensor_server_per_ps=Es / runs / ps * 1e9, wall_to_sensor=Ew / Es))
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, 'e0_smc_runs.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(res[0])); w.writeheader(); w.writerows(res)
x = [q['P_sensor_server_W'] for q in res]; y = [q['P_wall_W'] for q in res]
mx, my = sum(x) / len(x), sum(y) / len(y); b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sum((a - mx) ** 2 for a in x); a0 = my - b * mx
rr = [c - (a0 + b * v) for v, c in zip(x, y)]
print(f"fit P_wall = {a0:.1f} + {b:.3f} * P_sensor(GPU + both sockets); residual SD {statistics.pstdev(rr):.1f} W, max {max(map(abs, rr)):.1f} W")
med = {}
for j in sorted({q['job'] for q in res}):
    xs = [q for q in res if q['job'] == j]
    med[j] = {k: statistics.median(q[k] for q in xs) for k in ('P_wall_W', 'P_sensor_server_W', 'E_wall_per_run_J', 'E_sensor_server_per_run_J',
              'nJ_wall_per_ps', 'nJ_sensor_server_per_ps', 'wall_to_sensor', 't_per_run_s')}
    med[j]['spread'] = (max(q['E_wall_per_run_J'] for q in xs) - min(q['E_wall_per_run_J'] for q in xs)) / med[j]['E_wall_per_run_J']
    print(f"  {j:38s} wall {med[j]['P_wall_W']:.0f} W, sensors {med[j]['P_sensor_server_W']:.0f} W, {med[j]['nJ_wall_per_ps']:.3f} nJ/ps wall, "
          f"{med[j]['nJ_sensor_server_per_ps']:.3f} sensors, t/run {med[j]['t_per_run_s']:.3f} s, spread {med[j]['spread']*100:.1f}%")
# C3
a, s = med['coexec_I_ft_M20480_v100_alone'], med['coexec_I_ft_M20480_split_T']
c3 = dict(comparison='C3 V100 alone vs split_T (I FT large)', ratio_wall=s['E_wall_per_run_J'] / a['E_wall_per_run_J'],
          ratio_sensor=s['E_sensor_server_per_run_J'] / a['E_sensor_server_per_run_J'], t_ratio=s['t_per_run_s'] / a['t_per_run_s'])
print(f"C3 split/alone energy: wall {c3['ratio_wall']:.3f}, sensors {c3['ratio_sensor']:.3f}; time {c3['t_ratio']:.3f}")
# C2 V100 vs card, per path-step, whole wall of each machine
fr = list(csv.DictReader(open(os.path.join(FRODO, 'e0_frodo_runs.csv'))))
c2 = []
for kern, vjob in (('I_qe_M320', 'v100/ss_I_qe_M320'), ('P1_qe_M8', 'v100/ss_P1_qe_M8'), ('I_ft_M20480', 'v100/ss_I_ft_M20480')):
    cards = [q for q in fr if q['kernel'] == kern and q['plat'] == 'card']
    # path-steps per run on the card: recompute from the frodo job folders' records
    nj_w, nj_s = [], []
    for q in cards:
        d = os.path.join(sys.argv[4], 'results/e0/frodo/fpga_xrt/card', 'ss_' + kern, f"rep{q['rep']}")
        rec = P5.record(d); ps = rec['path_steps']
        nj_w.append(float(q['E_wall_per_run_J']) / ps * 1e9); nj_s.append(float(q['E_server_sensor_per_run_J']) / ps * 1e9)
    cw, cs = statistics.median(nj_w), statistics.median(nj_s)
    v = med[vjob]
    rw, rs = cw / v['nJ_wall_per_ps'], cs / v['nJ_sensor_server_per_ps']
    dec = 'tie' if 0.95 <= rw <= 1.05 else ('V100' if rw > 1 else 'card')
    c2.append(dict(kernel=kern, card_nJ_wall=cw, v100_nJ_wall=v['nJ_wall_per_ps'], card_nJ_sensor=cs, v100_nJ_sensor=v['nJ_sensor_server_per_ps'],
                   ratio_card_over_v100_wall=rw, ratio_card_over_v100_sensor=rs, winner_wall=dec, winner_sensor='V100' if rs > 1 else 'card'))
    print(f"C2 {kern}: card/V100 per path-step: wall {rw:.2f} ({cw:.3f} vs {v['nJ_wall_per_ps']:.3f} nJ), sensors {rs:.2f} -> {dec} / {'V100' if rs > 1 else 'card'}")
with open(os.path.join(OUT, 'e0_C2_C3.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(c2[0])); w.writeheader(); w.writerows(c2)
json.dump(dict(C3=c3, fit=dict(a=a0, b=b), idle_wall=idle), open(os.path.join(OUT, 'e0_smc_summary.json'), 'w'), indent=1)
