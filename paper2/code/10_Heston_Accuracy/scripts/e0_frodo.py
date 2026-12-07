#!/usr/bin/env python3
"""e0_frodo.py - experiment E0 on frodo (Lenovo SR650 V2, Alveo U50): the card and the CPU-native code at the plug.

Session: 10 min idle, then 3 repeats (interleaved) of 8 steady-state jobs, then 10 min idle.
  card  (registered host wait, --wait xrt)          CPU-native, 48 threads on socket 0 (s0_t48)
  Case I  QE, 320 steps   (the Case I 0.1% setting's kernel and time step)
  Case P1 QE, 8 steps     (Case P1 0.1%)
  Case I  FT, 20480 steps (Case I 0.1%, the near tie)
  Case A  CV, 250 steps   (Asian option with the control variate, 0.1%)
Each job: phase 6's harness unchanged (common/run_measured.py: RAPL 10 Hz, card rails, markers, pinning; quietness
guard; a disturbed job is set aside and repeated), steady-state pairs as phase 6, but a timed window of 120 s, and 30 s
of idle before it. The wall logger (scripts/wall_logger.py, run as root) must be running: it is the E0 measurement.

    python3 scripts/e0_frodo.py --plan
    nohup python3 scripts/e0_frodo.py > results/e0/e0_frodo.log 2>&1 &
Output: results/e0/frodo/<job>/..., results/e0/e0_runlog_frodo.csv (UTC windows), results/e0/e0_frodo_events.log
"""
import argparse, json, os, shutil, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import e0lib as L
import phase6 as P6
import cpu_measure as CM
import cpu_measure_s as CMS

MACHINE = "frodo"
WALL = os.path.join(L.E0, "wall_frodo.csv")
KEYS = [("main", "I", "qe", 320, "0.1%"), ("main", "P1", "qe", 8, "0.1%"), ("main", "I", "ft", 20480, "0.1%"),
        ("sec", "A", "cv", 250, "0.1%")]
PLATS = [("fpga", "card", "xrt"), ("native", "s0_t48", "")]


def jobs():
    sets = {s: P6.caseset(s) for s in ("main", "sec")}
    out = []
    for rep in range(1, L.REPS + 1):
        seed = 20262900 + rep                       # new seeds for E0 (not used before)
        for s, case, sc, M, target in KEYS:
            keys = sets[s][2]
            N = keys[(case, sc, M)]
            for impl, cfg, wait in PLATS:
                plat = f"{impl}_{wait}" if wait else impl
                tag = f"ss_{case}_{sc}_M{M}"
                out.append(dict(kind="ss", impl=impl, cfg=cfg, case=case, scheme=sc, target="", M=M, N=N, tag=tag, set=s,
                                rep=rep, seed=seed, wait=wait, ini="", name=f"{plat}/{cfg}/{tag}/rep{rep}",
                                run_id=f"frodo/{plat}/{tag}/rep{rep}", combo=f"{'card' if impl == 'fpga' else 'cpu_native_48t'} {sc.upper()}",
                                target_label=target))
    return out


def idle(which, common, log):
    rid = f"frodo/idle_{which}"
    if rid in L.done_ids(MACHINE):
        return
    d = os.path.join(L.E0, MACHINE, f"idle_{which}")
    if os.path.exists(d):
        shutil.rmtree(d)
    log(f"idle {which}: {L.IDLE_S:.0f} s, no jobs")
    p = subprocess.run([sys.executable, os.path.join(common, "run_measured.py"), "--out", d, "--timeout", "3600", "--label", rid,
                        "--start-marker", "^MARK start", "--end-marker", "^MARK end", "--cores", "0", "--node", "0", "--",
                        sys.executable, "-c", L.IDLE_PROG, str(L.IDLE_S)], capture_output=True, text=True)
    m = L.marks_from_stdout(os.path.join(d, "stdout.log"))
    ok = int(p.returncode == 0 and "start" in m and "end" in m)
    L.runlog(MACHINE, run_id=rid, machine=MACHINE, combination="idle", kind="idle", t_start_unix=m.get("start"), t_end_unix=m.get("end"),
             ok=ok, note=f"rc {p.returncode}")
    log(f"idle {which}: {'ok' if ok else 'FAILED ' + p.stderr[-300:]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--no-wall-check", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--common", default=os.path.abspath(os.path.join(L.ROOT, "..", "..", "common")))
    a = ap.parse_args()
    P6.WINDOW_S, P6.WARM_S = L.WINDOW_S, 3.0
    P6.OUT = os.path.join(L.E0, MACHINE)
    js = jobs()
    left = [j for j in js if j["run_id"] not in L.done_ids(MACHINE)]
    if a.plan:
        est = 2 * L.IDLE_S + len(left) * (L.SETTLE_S + 3 + L.WINDOW_S + 15)
        print(f"E0 frodo: {len(left)} of {len(js)} jobs left; about {est / 3600:.1f} h (with 2 x 10 min idle)")
        for j in js[:len(KEYS) * len(PLATS)]:
            print(f"  {j['run_id'].rsplit('/rep', 1)[0]:40s} pairs {j['N']:>12,d}  steps {j['M']}")
        L.check_wall_logger(WALL, need=False)
        return
    for f in ("run_measured.py", "power_monitor.py", "xrt_timing.ini"):
        if not os.path.exists(os.path.join(a.common, f)):
            sys.exit(f"{f} not found in {a.common}")
    if not a.no_wall_check:
        L.check_wall_logger(WALL)
    cfgs = P6.configs()
    if CM.count(cfgs["s0_t48"]["cores"]) != 48:
        sys.exit(f"socket 0 has {CM.count(cfgs['s0_t48']['cores'])} hardware threads, not 48")
    tune = {"main": CM.tuning(), "sec": CMS.tuning()}
    log = L.Logger(os.path.join(L.E0, "e0_frodo_events.log"))
    others = CM.Others()
    log(f"E0 frodo: {len(left)} of {len(js)} jobs left")
    idle("start", a.common, log)
    todo, tries = list(left), {}
    while todo:
        j = todo.pop(0)
        log(f"{j['run_id']} ({len(todo)} left)")
        if not L.wall_logger_alive(WALL) and not a.no_wall_check:
            log("the wall logger stopped: waiting for it (restart it with sudo, see RUN_E0.md)")
            while not L.wall_logger_alive(WALL):
                time.sleep(30)
        time.sleep(L.SETTLE_S)
        ok = P6.run_job(j, cfgs, a.common, others, log, tune)
        d = os.path.join(P6.OUT, j["name"])
        if ok:
            r = P6.record(d)
            meta = json.load(open(os.path.join(d, "meta.json")))
            L.runlog(MACHINE, run_id=j["run_id"], machine=MACHINE, combination=j["combo"], case=j["case"], target=j["target_label"],
                     scheme=j["scheme"], steps=j["M"], pairs=j["N"], repeat=j["rep"], kind="steady",
                     t_start_unix=meta["t_start_marker"], t_end_unix=meta["t_end_marker"], pricing_runs=r["runs"],
                     options_priced=r["runs"], ok=int(bool(r["ok"])), note=f"wait {j['wait'] or '-'}, cfg {j['cfg']}")
        else:
            tries[j["run_id"]] = tries.get(j["run_id"], 0) + 1
            if tries[j["run_id"]] < P6.MAX_TRIES:
                todo.append(j)
            else:
                log(f"  {j['run_id']}: given up after {P6.MAX_TRIES} tries")
    idle("end", a.common, log)
    others.stop = True
    done = L.done_ids(MACHINE)
    n = sum(1 for j in js if j["run_id"] in done)
    log(f"E0 FRODO {'FINISHED' if n == len(js) else 'INCOMPLETE'}: {n} of {len(js)} jobs")


if __name__ == "__main__":
    main()
