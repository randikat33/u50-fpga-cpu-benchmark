"""E0 C4: each two-server plan vs the V100 alone, energy per pass at the wall (frodo wall + Supermicro wall) and at
the sensors (the registered per-pass energy, from the run log note)."""
import sys, os, csv, re, statistics, bisect, json
FR, SMC, OUT = sys.argv[1:4]
def wallload(f):
    t, w = [], []
    for line in open(f):
        a = line.strip().split(',')
        try: tt, vv = float(a[0]), float(a[1])
        except (ValueError, IndexError): continue
        if t and tt <= t[-1]: continue
        t.append(tt); w.append(vv)
    return t, w
def wall(T, Wv, t0, t1):
    i = bisect.bisect_right(T, t0) - 1; E = 0.0; t = t0; n = 0
    while t < t1 and i < len(T):
        tn = min(T[i + 1] if i + 1 < len(T) else t1, t1); E += Wv[max(i, 0)] * (tn - t); t = tn; i += 1; n += 1
    return E, n
tf, wf = wallload(os.path.join(FR, 'results/e0/wall_frodo.csv'))
tsm, wsm = wallload(os.path.join(SMC, 'results/e0/wall_smc.csv'))
rows = list(csv.DictReader(open(os.path.join(FR, 'results/e0/e0_runlog_sched.csv'))))
res = []
for r in rows:
    t0, t1 = float(r['t_start_unix']), float(r['t_end_unix'])
    Ef, nf = wall(tf, wf, t0, t1); Es, ns = wall(tsm, wsm, t0, t1)
    p = int(r['pricing_runs'])
    m = re.search(r'pass ([0-9.]+) ms, E ([0-9.]+) J', r['note'])
    _, book, pol, rep = r['run_id'].split('/')
    res.append(dict(book=book, policy=pol, rep=int(rep[3:]), passes=p, window_s=t1 - t0, T_pass_ms=float(m.group(1)),
                    E_pass_sensor_J=float(m.group(2)), E_pass_wall_J=(Ef + Es) / p, E_pass_wall_frodo_J=Ef / p, E_pass_wall_smc_J=Es / p,
                    P_wall_frodo_W=Ef / (t1 - t0), P_wall_smc_W=Es / (t1 - t0), samples_frodo=nf, samples_smc=ns))
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, 'e0_plans_runs.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(res[0])); w.writeheader(); w.writerows(res)
med = {}
for k in sorted({(q['book'], q['policy']) for q in res}):
    xs = [q for q in res if (q['book'], q['policy']) == k]
    med[k] = {c: statistics.median(q[c] for q in xs) for c in ('E_pass_wall_J', 'E_pass_sensor_J', 'T_pass_ms', 'P_wall_frodo_W', 'P_wall_smc_W')}
    med[k]['spread'] = (max(q['E_pass_wall_J'] for q in xs) - min(q['E_pass_wall_J'] for q in xs)) / med[k]['E_pass_wall_J']
    print(f"{k[0]:3s} {k[1]:10s} wall {med[k]['E_pass_wall_J']:.2f} J/pass (frodo {med[k]['P_wall_frodo_W']:.0f} W, smc {med[k]['P_wall_smc_W']:.0f} W), "
          f"sensors {med[k]['E_pass_sensor_J']:.2f} J, T {med[k]['T_pass_ms']:.1f} ms, spread {med[k]['spread']*100:.1f}%")
c4 = []
for b, p in (('S', 'model_E'), ('S', 'plan_v09'), ('N3', 'model_E')):
    a, x = med[(b, 'alone_gpu')], med[(b, p)]
    rw, rs = x['E_pass_wall_J'] / a['E_pass_wall_J'], x['E_pass_sensor_J'] / a['E_pass_sensor_J']
    dw = 'tie at the wall' if 0.95 <= rw <= 1.05 else ('plan' if rw < 1 else 'V100 alone')
    ds = 'plan' if rs < 1 else 'V100 alone'
    c4.append(dict(book=b, plan=p, ratio_plan_over_alone_wall=rw, ratio_plan_over_alone_sensor=rs, time_ratio=x['T_pass_ms'] / a['T_pass_ms'],
                   winner_wall=dw, winner_sensor=ds, agrees='n/a (tie)' if dw.startswith('tie') else str(dw == ds)))
    print(f"C4 {b} {p}: plan/alone energy wall {rw:.3f}, sensors {rs:.3f}, time {x['T_pass_ms'] / a['T_pass_ms']:.3f} -> wall: {dw}, sensors: {ds}")
with open(os.path.join(OUT, 'e0_C4.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(c4[0])); w.writeheader(); w.writerows(c4)
