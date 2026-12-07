#!/usr/bin/env python3
"""e0_rtx.py - experiment E0 on the RTX 4070 Ti SUPER desktop: the RTX card at the plug (a plug-in energy meter).

The desktop has no BMC, so wall power comes from a plug-in meter between the wall socket and the desktop's power cord.
Session: 10 min idle, then 3 repeats (interleaved) of the steady state of Case I QE 320 steps and Case P1 QE 8 steps
(the Case I 0.1% and P1 0.1% settings), then 10 min idle. The desktop harness is unchanged (scripts/gpu_run_4060.py,
locked clock of step 4B, scripts/guard.py before and during each job, binary sha256 of step 4A).

Two ways to read the meter (choose with --meter):
  log     the meter logs by itself (smart plug with an app, or a meter with PC logging): export its log afterwards
          as CSV with UTC time and watts; windows are 120 s, as on the servers.
  manual  a meter with a kWh (energy) display: the script stops before and after every window and asks you to type
          the kWh reading; windows are 600 s so that the meter's 0.001 kWh step stays below 1-2% of the energy.
    python3 scripts/e0_rtx.py --meter manual --plan
    python3 scripts/e0_rtx.py --meter manual            (in a terminal you stay at: it asks for readings)
    nohup python3 scripts/e0_rtx.py --meter log > results/e0/e0_rtx.log 2>&1 &
Output: results/e0/rtx/<job>/..., results/e0/e0_runlog_rtx.csv (UTC windows), results/e0/e0_rtx_meter_manual.csv
"""
import argparse, csv, hashlib, json, os, shutil, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import e0lib as L
import phase5_gpu as G
import phase5_gpu_4060 as R

MACHINE = "rtx"
KEYS = [("I", "qe", 320, "0.1%"), ("P1", "qe", 8, "0.1%")]
MANUAL = os.path.join(L.E0, "e0_rtx_meter_manual.csv")


def jobs():
    sp = {}
    for r in G.settings():
        n = min(G.MAX_PAIRS, max(r["N"], int(G.STEADY_PATH_STEPS / (2 * r["M"]))))
        sp[(r["case"], r["scheme"], r["M"])] = max(sp.get((r["case"], r["scheme"], r["M"]), 0), (n + 255) // 256 * 256)
    out = []
    for rep in range(1, L.REPS + 1):
        for case, sc, M, target in KEYS:
            tag = f"ss_{case}_{sc}_M{M}"
            out.append(dict(kind="ss", mode="block", case=case, scheme=sc, target="", M=M, N=sp[(case, sc, M)], rep=rep, seed=20262900 + rep,
                            name=f"rtx/{tag}/rep{rep}", run_id=f"rtx/rtx/{tag}/rep{rep}", target_label=target))
    return out


def ask_kwh(what):
    while True:
        s = input(f"  type the meter's kWh reading {what}, then Enter: ").strip().replace(",", ".")
        try:
            return float(s)
        except ValueError:
            print("  a number, please (for example 12.345)")


def manual_row(run_id, which, kwh):
    new = not os.path.exists(MANUAL)
    with open(MANUAL, "a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["run_id", "which", "t_unix", "utc", "kwh"])
        t = time.time()
        w.writerow([run_id, which, f"{t:.3f}", L.utc(t), kwh])


def idle(which, meter, log):
    rid = f"rtx/idle_{which}"
    if rid in L.done_ids(MACHINE):
        return
    d = os.path.join(R.OUTD, f"idle_{which}")
    if os.path.exists(d):
        shutil.rmtree(d)
    log(f"idle {which}: {L.IDLE_S:.0f} s, no jobs")
    if meter == "manual":
        manual_row(rid, "before", ask_kwh("NOW (before the idle window)"))
    p = subprocess.run([sys.executable, os.path.join(L.ROOT, "scripts", "gpu_run_4060.py"), "--out", d, "--", sys.executable, "-c", L.IDLE_PROG,
                        str(L.IDLE_S)], capture_output=True, text=True)
    if meter == "manual":
        manual_row(rid, "after", ask_kwh("NOW (after the idle window)"))
    m = L.marks_from_stdout(os.path.join(d, "stdout.log"))
    ok = int(p.returncode == 0 and "start" in m and "end" in m)
    L.runlog(MACHINE, run_id=rid, machine=MACHINE, combination="idle", kind="idle", t_start_unix=m.get("start"), t_end_unix=m.get("end"),
             ok=ok, note=f"meter {meter}")
    log(f"idle {which}: {'ok' if ok else 'FAILED ' + p.stderr[-300:]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--meter", choices=("log", "manual"), required=True)
    ap.add_argument("--plan", action="store_true")
    a = ap.parse_args()
    G.WARM_S = 3.0
    G.WINDOW_S = 600.0 if a.meter == "manual" else L.WINDOW_S
    R.OUTD = os.path.join(L.E0, MACHINE)
    js = jobs()
    left = [j for j in js if j["run_id"] not in L.done_ids(MACHINE)]
    mhz = R.lock_mhz()
    sha = hashlib.sha256(open(R.BIN, "rb").read()).hexdigest() if os.path.exists(R.BIN) else ""
    reg = open(R.SHA_FILE).read().split()[0] if os.path.exists(R.SHA_FILE) else None
    if a.plan:
        est = 2 * L.IDLE_S + len(left) * (L.SETTLE_S + 70 + G.WINDOW_S)
        print(f"E0 RTX ({a.meter} meter): {len(left)} of {len(js)} jobs left; about {est / 3600:.1f} h; windows {G.WINDOW_S:.0f} s; locked clock {mhz} MHz")
        print("GPU:", G.check_gpu(), "| binary", "matches step 4A" if reg and sha == reg else "DOES NOT MATCH step 4A")
        return
    if not reg or sha != reg:
        sys.exit("STOP: build/hs_gpu is not the step 4A binary (sha256 differs)")
    os.makedirs(R.OUTD, exist_ok=True)
    evpath = os.path.join(L.E0, "e0_rtx_events.log")
    ev = open(evpath, "a")
    log = lambda s: G.log(ev, s)
    q = G.check_gpu()
    if not q.startswith("Enabled"):
        sys.exit("STOP: persistence mode is off (sudo nvidia-smi -pm 1)")
    log(f"E0 RTX ({a.meter} meter): {len(left)} of {len(js)} jobs left; GPU {q}; locked {mhz} MHz")
    idle("start", a.meter, log)
    for j in left:
        log(j["run_id"])
        time.sleep(L.SETTLE_S)
        if a.meter == "manual":
            manual_row(j["run_id"], "before", ask_kwh("NOW (the run starts right after)"))
        ok = R.run_job(j, ev, mhz, evpath)
        if a.meter == "manual":
            manual_row(j["run_id"], "after", ask_kwh("NOW (the run has ended)"))
        d = os.path.join(R.OUTD, j["name"])
        if ok:
            m = L.marks_from_stdout(os.path.join(d, "stdout.log"))
            res = L.result_values(os.path.join(d, "stdout.log"))
            runs = int(float(res.get("runs", 0)))
            L.runlog(MACHINE, run_id=j["run_id"], machine=MACHINE, combination=f"RTX {j['scheme'].upper()}", case=j["case"], target=j["target_label"],
                     scheme=j["scheme"], steps=j["M"], pairs=j["N"], repeat=j["rep"], kind="steady", t_start_unix=m.get("start"),
                     t_end_unix=m.get("end"), pricing_runs=runs, options_priced=runs, ok=int(res.get("ok", "0") == "1"),
                     note=f"meter {a.meter}; manual readings bracket the whole job incl. warm-up" if a.meter == "manual" else "meter log")
    idle("end", a.meter, log)
    done = L.done_ids(MACHINE)
    n = sum(1 for j in js if j["run_id"] in done)
    log(f"E0 RTX {'FINISHED' if n == len(js) else 'INCOMPLETE'}: {n} of {len(js)} jobs")


if __name__ == "__main__":
    main()
