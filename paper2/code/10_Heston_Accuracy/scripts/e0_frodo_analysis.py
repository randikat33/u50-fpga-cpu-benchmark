"""E0 frodo analysis: wall energy per option vs sensor energy; C1 verdicts (card vs CPU-native 48 threads)."""
import sys, os, csv, json, statistics, bisect
REPO = '/tmp/claude-0/repo/u50/paper2/code/10_Heston_Accuracy/scripts'
sys.path.insert(0, REPO)
import phase5 as P5
D = sys.argv[1]; OUT = sys.argv[2]
E0 = os.path.join(D, 'results', 'e0')
wt, ww = [], []
for r in csv.DictReader(open(os.path.join(E0, 'wall_frodo.csv'))):
    wt.append(float(r['t_unix'])); ww.append(float(r['wall_w']))
gaps = [wt[i] - wt[i-1] for i in range(1, len(wt))]
def wall(t0, t1):
    """energy (J) and mean power from 1 Hz samples: each sample holds until the next (left step)"""
    i = bisect.bisect_right(wt, t0) - 1; E = 0.0; t = t0; n = 0
    while t < t1 and i < len(wt):
        tn = min(wt[i + 1] if i + 1 < len(wt) else t1, t1)
        E += ww[max(i, 0)] * (tn - t); t = tn; i += 1; n += 1
    return E, E / (t1 - t0), n
rows = list(csv.DictReader(open(os.path.join(E0, 'e0_runlog_frodo.csv'))))
idle = {}
for r in rows:
    if r['kind'] == 'idle':
        E, P, n = wall(float(r['t_start_unix']), float(r['t_end_unix'])); idle[r['run_id']] = P
        # sensors during idle
        d = os.path.join(E0, 'frodo', r['run_id'].split('/')[1])
P_idle = statistics.median(idle.values())
res = []
for r in rows:
    if r['kind'] != 'steady': continue
    plat, cfg, tag, rep = r['run_id'].split('/')[1], None, r['run_id'].split('/')[2], r['run_id'].split('/')[3]
    sub = 'fpga_xrt/card' if plat == 'fpga_xrt' else 'native/s0_t48'
    d = os.path.join(E0, 'frodo', sub, tag, rep)
    x = P5.record(d)
    t0, t1 = float(r['t_start_unix']), float(r['t_end_unix'])
    Ew, Pw, n = wall(t0, t1)
    runs = x['runs']
    E_server = (x['E_card_J'] + x['E_cpu_server_J']) / runs       # card + both packages + both DRAM
    E_socket = ((x['E_card_J'] if plat == 'fpga_xrt' else 0) + x['E_cpu_socket_J']) / runs
    res.append(dict(plat='card' if plat == 'fpga_xrt' else 'cpu_native_48t', kernel=tag[3:], rep=int(rep[3:]), runs=runs,
                    window_s=t1 - t0, wall_samples=n, P_wall_W=Pw, P_wall_above_idle_W=Pw - P_idle, E_wall_per_run_J=Ew / runs,
                    E_server_sensor_per_run_J=E_server, E_socket_sensor_per_run_J=E_socket, P_server_sensor_W=E_server * runs / (t1 - t0),
                    wall_to_sensor=(Ew / runs) / E_server, ok=x['ok'], t_per_run_s=(t1 - t0) / runs))
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, 'e0_frodo_runs.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(res[0])); w.writeheader(); w.writerows(res)
med = {}
for k in sorted({(x['kernel'], x['plat']) for x in res}):
    xs = [x for x in res if (x['kernel'], x['plat']) == k]
    med[k] = {q: statistics.median(x[q] for x in xs) for q in ('E_wall_per_run_J', 'E_server_sensor_per_run_J', 'E_socket_sensor_per_run_J',
              'P_wall_W', 'P_wall_above_idle_W', 'P_server_sensor_W', 'wall_to_sensor', 't_per_run_s')}
    med[k]['spread_wall'] = (max(x['E_wall_per_run_J'] for x in xs) - min(x['E_wall_per_run_J'] for x in xs)) / med[k]['E_wall_per_run_J']
summ = []
for kern in sorted({k[0] for k in med}):
    c, n = med[(kern, 'card')], med[(kern, 'cpu_native_48t')]
    rw = n['E_wall_per_run_J'] / c['E_wall_per_run_J']          # > 1: card wins
    rs = n['E_server_sensor_per_run_J'] / c['E_server_sensor_per_run_J']
    rk = n['E_socket_sensor_per_run_J'] / c['E_socket_sensor_per_run_J']
    dec = 'tie at the wall' if 0.95 <= rw <= 1.05 else ('card' if rw > 1 else 'CPU')
    sens = 'card' if rs > 1 else 'CPU'
    summ.append(dict(kernel=kern, ratio_wall_cpu_over_card=rw, ratio_server_sensor=rs, ratio_socket_sensor=rk,
                     winner_wall=dec, winner_sensor_server=sens, agrees=('n/a (tie)' if dec.startswith('tie') else str(dec == sens)),
                     card_E_wall_J=c['E_wall_per_run_J'], cpu_E_wall_J=n['E_wall_per_run_J'], card_E_server_J=c['E_server_sensor_per_run_J'],
                     cpu_E_server_J=n['E_server_sensor_per_run_J'], card_P_wall_W=c['P_wall_W'], cpu_P_wall_W=n['P_wall_W'],
                     card_wall_to_sensor=c['wall_to_sensor'], cpu_wall_to_sensor=n['wall_to_sensor'],
                     card_spread=c['spread_wall'], cpu_spread=n['spread_wall']))
with open(os.path.join(OUT, 'e0_frodo_C1.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(summ[0])); w.writeheader(); w.writerows(summ)
print(f"wall samples {len(wt)}, gap median {statistics.median(gaps):.3f} s, max {max(gaps):.2f} s, gaps > 2 s: {sum(g > 2 for g in gaps)}")
print(f"idle wall: {', '.join(f'{k}: {v:.1f} W' for k, v in idle.items())}")
for s in summ:
    print(f"{s['kernel']:12s} wall cpu/card {s['ratio_wall_cpu_over_card']:.3f}  server-sensor {s['ratio_server_sensor']:.3f}  socket-sensor {s['ratio_socket_sensor']:.3f}  "
          f"-> wall: {s['winner_wall']}, sensor: {s['winner_sensor_server']}, agrees {s['agrees']}")
    print(f"             card {s['card_E_wall_J']:.1f} J wall / {s['card_E_server_J']:.1f} J sensors (P_wall {s['card_P_wall_W']:.0f} W, ratio {s['card_wall_to_sensor']:.3f}, spread {s['card_spread']*100:.1f}%); "
          f"cpu {s['cpu_E_wall_J']:.1f} / {s['cpu_E_server_J']:.1f} J (P_wall {s['cpu_P_wall_W']:.0f} W, ratio {s['cpu_wall_to_sensor']:.3f}, spread {s['cpu_spread']*100:.1f}%)")
