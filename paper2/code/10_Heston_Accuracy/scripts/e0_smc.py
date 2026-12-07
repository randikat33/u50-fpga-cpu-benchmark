#!/usr/bin/env python3
"""e0_smc.py - experiment E0 on the GPU server (Supermicro SYS-7049A-T, Tesla V100): the V100 at the plug.

Session: 10 min idle, then 3 repeats (interleaved) of 6 steady-state jobs, then 10 min idle.
  V100 alone (build/hs_gpu, blocking wait, the registered primary mode), steady state of
    Case I  FT 20480 steps and QE 320 steps   (the Case I 0.1% settings)
    Case P1 FT 64 steps    and QE 8 steps     (the Case P1 0.1% settings)
  Co-execution, Case I FT 20480 steps, the "large" workload of addendum v0.7 (20,224,000 pairs per run):
    V100 alone (policy acc) and its time-optimal CPU split (policy static, f_cpu = 0.0213, the registered static_T)
Each job: the V100 harness unchanged (scripts/gpu_run.py: NVML + RAPL, clock locked at 1245 MHz, quietness and
throttle checks, a disturbed job set aside and repeated), steady-state pairs as phase 5, but a timed window of 120 s,
and 30 s of idle before it. The wall logger (scripts/wall_logger.py, run as root) must be running.

    python3 scripts/e0_smc.py --plan
    nohup python3 scripts/e0_smc.py > results/e0/e0_smc.log 2>&1 &
Output: results/e0/smc/<job>/..., results/e0/e0_runlog_smc.csv (UTC windows), results/e0/e0_smc_events.log
"""
import argparse, json, os, shutil, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import e0lib as L
import phase5_gpu as G

MACHINE = "smc"
WALL = os.path.join(L.E0, "wall_smc.csv")
GPU_KEYS = [("I", "ft", 20480, "0.1%"), ("I", "qe", 320, "0.1%"), ("P1", "ft", 64, "0.1%"), ("P1", "qe", 8, "0.1%")]
COEXEC = dict(case="I", scheme="ft", M=20480, N=20224000, fcpu=0.0213)


def steady_pairs():
    out = {}
    for r in G.settings():
        n = min(G.MAX_PAIRS, max(r["N"], int(G.STEADY_PATH_STEPS / (2 * r["M"]))))
        out[(r["case"], r["scheme"], r["M"])] = max(out.get((r["case"], r["scheme"], r["M"]), 0), (n + 255) // 256 * 256)
    return out


def jobs():
    sp = steady_pairs()
    out = []
    for rep in range(1, L.REPS + 1):
        seed = 20262900 + rep
        for case, sc, M, target in GPU_KEYS:
            tag = f"ss_{case}_{sc}_M{M}"
            out.append(dict(kind="ss", mode="block", case=case, scheme=sc, target="", M=M, N=sp[(case, sc, M)], rep=rep, seed=seed,
                            name=f"v100/{tag}/rep{rep}", run_id=f"smc/v100/{tag}/rep{rep}", combo=f"V100 {sc.upper()}", target_label=target, ex="gpu"))
        for pol, f in (("acc", 0.0), ("static", COEXEC["fcpu"])):
            tag = f"coexec_I_ft_M20480_{'v100_alone' if pol == 'acc' else 'split_T'}"
            out.append(dict(kind="coexec", policy=pol, fcpu=f, case="I", scheme="ft", M=COEXEC["M"], N=COEXEC["N"], rep=rep, seed=seed,
                            name=f"{tag}/rep{rep}", run_id=f"smc/{tag}/rep{rep}", target_label="large",
                            combo="V100 alone (co-execution program)" if pol == "acc" else f"V100 + socket-1 CPU, static split f_cpu={f}", ex="coexec"))
    return out


def coexec_cmd(j):
    c = [sys.executable, os.path.join(L.ROOT, "scripts", "coexec_run.py"), "--machine", "smc", "--case", j["case"], "--scheme", j["scheme"],
         "--steps", str(j["M"]), "--pairs", str(j["N"]), "--policy", j["policy"], "--fcpu", str(j["fcpu"]), "--K", "0", "--seed", str(j["seed"]),
         "--warmup-s", "3", "--window-s", str(L.WINDOW_S)]
    return [sys.executable, os.path.join(L.ROOT, "scripts", "gpu_run.py"), "--no-pin", "--out", os.path.join(G.OUTD, j["name"]), "--"] + c


def run_one(j, ev):
    """G.run_job for both kinds (the co-execution job uses its own command, same checks)"""
    if j["ex"] == "gpu":
        return G.run_job(j, ev)
    orig = G.cmd
    try:
        G.cmd = lambda jj: coexec_cmd(jj)
        return G.run_job(j, ev)
    finally:
        G.cmd = orig


def idle(which, log):
    rid = f"smc/idle_{which}"
    if rid in L.done_ids(MACHINE):
        return
    d = os.path.join(G.OUTD, f"idle_{which}")
    if os.path.exists(d):
        shutil.rmtree(d)
    log(f"idle {which}: {L.IDLE_S:.0f} s, no jobs")
    p = subprocess.run([sys.executable, os.path.join(L.ROOT, "scripts", "gpu_run.py"), "--out", d, "--", sys.executable, "-c", L.IDLE_PROG,
                        str(L.IDLE_S)], capture_output=True, text=True)
    m = L.marks_from_stdout(os.path.join(d, "stdout.log"))
    ok = int(p.returncode == 0 and "start" in m and "end" in m)
    L.runlog(MACHINE, run_id=rid, machine=MACHINE, combination="idle", kind="idle", t_start_unix=m.get("start"), t_end_unix=m.get("end"),
             ok=ok, note=f"rc {p.returncode}")
    log(f"idle {which}: {'ok' if ok else 'FAILED ' + p.stderr[-300:]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--no-wall-check", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    G.WINDOW_S, G.WARM_S = L.WINDOW_S, 3.0
    G.OUTD = os.path.join(L.E0, MACHINE)
    js = jobs()
    left = [j for j in js if j["run_id"] not in L.done_ids(MACHINE)]
    if a.plan:
        est = 2 * L.IDLE_S + len(left) * (L.SETTLE_S + 3 + L.WINDOW_S + 25)
        print(f"E0 Supermicro: {len(left)} of {len(js)} jobs left; about {est / 3600:.1f} h (with 2 x 10 min idle)")
        for j in js[:6]:
            print(f"  {j['run_id'].rsplit('/rep', 1)[0]:45s} pairs {j['N']:>12,d}  steps {j['M']}")
        for b in ("hs_gpu", "hs_coexec", "hq_native_serve"):
            print(f"  build/{b}: {'ok' if os.path.exists(os.path.join(L.ROOT, 'build', b)) else 'MISSING'}")
        try:
            print("  GPU:", G.check_gpu())
        except FileNotFoundError:
            print("  GPU: nvidia-smi not found")
        L.check_wall_logger(WALL, need=False)
        return
    q = G.check_gpu()
    parts = [x.strip() for x in q.split(",")] if q else []
    if len(parts) < 3 or parts[0] != "Enabled" or parts[2] != str(G.LOCK_MHZ):
        sys.exit(f"STOP: GPU state '{q}': run  sudo nvidia-smi -pm 1  and  sudo nvidia-smi -lgc 1245,1245  "
                 f"and set application clocks as in phase 5 (RUN_E0.md)")
    if not a.no_wall_check:
        L.check_wall_logger(WALL)
    os.makedirs(G.OUTD, exist_ok=True)
    ev = open(os.path.join(L.E0, "e0_smc_events.log"), "a")
    log = lambda s: G.log(ev, s)
    log(f"E0 Supermicro: {len(left)} of {len(js)} jobs left; GPU {q}")
    idle("start", log)
    for j in left:
        log(f"{j['run_id']}")
        if not L.wall_logger_alive(WALL) and not a.no_wall_check:
            log("the wall logger stopped: waiting for it (restart it with sudo, see RUN_E0.md)")
            while not L.wall_logger_alive(WALL):
                time.sleep(30)
        time.sleep(L.SETTLE_S)
        ok = run_one(j, ev)
        d = os.path.join(G.OUTD, j["name"])
        if ok:
            m = L.marks_from_stdout(os.path.join(d, "stdout.log"))
            meta = json.load(open(os.path.join(d, "meta.json")))
            res = L.result_values(os.path.join(d, "stdout.log"))
            if meta.get("mark_clock") == "received" or "start" not in m:
                note = "window times: harness receipt (program clock not epoch)"
                m = {"start": meta["t_start"], "end": meta["t_end"]}
            else:
                note = ""
            runs = int(float(res.get("runs", meta.get("runs") or 0)))
            L.runlog(MACHINE, run_id=j["run_id"], machine=MACHINE, combination=j["combo"], case=j["case"], target=j["target_label"],
                     scheme=j["scheme"], steps=j["M"], pairs=j["N"], repeat=j["rep"], kind=j["kind"], t_start_unix=m["start"],
                     t_end_unix=m["end"], pricing_runs=runs, options_priced=runs, ok=int(res.get("ok", "0") == "1"), note=note)
        else:
            log(f"  {j['run_id']}: not done after {G.MAX_TRIES} tries")
    idle("end", log)
    done = L.done_ids(MACHINE)
    n = sum(1 for j in js if j["run_id"] in done)
    log(f"E0 SUPERMICRO {'FINISHED' if n == len(js) else 'INCOMPLETE'}: {n} of {len(js)} jobs")


if __name__ == "__main__":
    main()
