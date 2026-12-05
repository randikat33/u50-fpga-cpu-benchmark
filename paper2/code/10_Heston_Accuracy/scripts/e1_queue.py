#!/usr/bin/env python3
"""e1_queue.py - the E1 measurements of addendum v0.12 (after its registration): the steady state of the 32 kernels
(16 case-targets x FT and QE, the registered steps, from results/predictions_v12/predictions_e1_v12.json, sha256 checked;
pairs per run max(N, W / (2 M)) rounded up to 256, W = 1e10 path-steps on frodo and 1e11 on the GPUs, as Part B) on each platform, at the primary boundaries, with
each machine's registered harness, quietness and repeat rules unchanged, and the steady-clock protocol (>= 3 s
warm-up, timed window >= 10 s). One session per call; two sessions on different days; 5 repeats per session,
interleaved; seeds 20263100 + 100 x session + repeat.

  --machine frodo   card (build/hq_fpga_e1, --wait xrt, registered XRT ini; boundary card + socket 0) and CPU-native
                    (build/hq_native_e1, 48 threads on socket 0; boundary socket 0): phase 6's run_job
  --machine smc     V100 (build/hs_gpu_e1, blocking wait, 1245 MHz; boundary GPU + socket 1): phase 5's run_job
  --machine rtx     RTX 4070 Ti SUPER (build/hs_gpu_e1, blocking wait, locked clock of step 4B; boundary GPU +
                    package): the desktop's run_job (guard before and during each job)
The E1 binaries come from e1.mk (the registered binaries are not used or rebuilt); their sha256 are written by
scripts/e1_install.sh to build/e1_binaries.sha256 and checked here.

    python3 scripts/e1_queue.py --machine frodo --session 1 --plan
    nohup python3 scripts/e1_queue.py --machine frodo --session 1 > results/e1/e1_frodo_s1.log 2>&1 &
    python3 scripts/e1_queue.py --machine frodo --session 1 --summary
Output: results/e1/<machine>/s<k>/..., results/e1/e1_<machine>_summary_s<k>.csv, results/e1/e1_<machine>_s<k>_events.log
"""
import argparse, csv, hashlib, json, os, statistics, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RES = os.path.join(ROOT, "results")
PRED = os.path.join(RES, "predictions_v12", "predictions_e1_v12.json")
CASES = os.path.join(RES, "e1", "cases_e1.csv")
REPS, WARM_S, WINDOW_S = 5, 3.0, 10.0
SHA = lambda f: hashlib.sha256(open(f, "rb").read()).hexdigest()


STEADY = {"frodo": (1.0e10, 2 ** 31), "smc": (1.0e11, 2 ** 34), "rtx": (1.0e11, 2 ** 34)}   # path-steps per run, pair cap (as Part B)


def kernels(machine):
    """(case, target, scheme, steps, steady pairs): max(N, W / (2 M)) rounded up to 256, W and the cap as Part B's
    steady state on that machine (frodo phase 6: 1e10; GPUs phase 5: 1e11)"""
    W, cap = STEADY[machine]
    p = json.load(open(PRED))
    out = []
    for m in p["measurement"]:
        n = min(cap, max(m["pairs_setting"], int(W / (2 * m["steps"]))))
        out.append((m["case"], m["target"], m["scheme"], m["steps"], (n + 255) // 256 * 256))
    return out


def check_binaries(names):
    f = os.path.join(ROOT, "build", "e1_binaries.sha256")
    if not os.path.exists(f):
        sys.exit("build/e1_binaries.sha256 not found: run scripts/e1_install.sh first")
    reg = dict(reversed(l.split()) for l in open(f) if l.strip())
    for n in names:
        p = os.path.join(ROOT, "build", n)
        if not os.path.exists(p) or SHA(p) != reg.get(n):
            sys.exit(f"STOP: build/{n} is missing or differs from build/e1_binaries.sha256")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", choices=("frodo", "smc", "rtx"), required=True)
    ap.add_argument("--session", type=int, choices=(1, 2), required=True)
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--common", default=os.path.abspath(os.path.join(ROOT, "..", "..", "common")))
    a = ap.parse_args()
    os.environ["HQ_CASES"] = CASES                      # every program reads the E1 cases from here
    K = kernels(a.machine)
    out = os.path.join(RES, "e1", a.machine)
    jobs = []
    for rep in range(1, REPS + 1):
        seed = 20263100 + 100 * a.session + rep
        for case, target, sc, M, N in K:
            tag = f"{case}_{target.replace('%', 'pct')}_{sc}_M{M}"
            plats = [("fpga", "card", "xrt"), ("native", "s0_t48", "")] if a.machine == "frodo" else [(a.machine, "gpu", "block")]
            for impl, cfg, wait in plats:
                plat = f"{impl}_{wait}" if impl == "fpga" else impl
                jobs.append(dict(kind="ss", impl=impl, cfg=cfg, wait=wait, ini="", case=case, target=target, scheme=sc, M=M, N=N, rep=rep,
                                 seed=seed, mode="block", set="main", tag=tag, name=f"s{a.session}/{plat}/{tag}/rep{rep}"))
    done = lambda j: os.path.exists(os.path.join(out, j["name"], "DONE"))
    left = [j for j in jobs if not done(j)]
    if a.summary:
        return summary(a, jobs, out)
    if a.plan:
        print(f"E1 {a.machine} session {a.session}: {len(left)} of {len(jobs)} jobs left; about {len(left) * (WARM_S + WINDOW_S + 12) / 3600:.1f} h "
              f"(plus card design switches on frodo); prediction sha256 {SHA(PRED)[:16]}")
        return
    print(f"prediction sha256 {SHA(PRED)}")
    os.makedirs(out, exist_ok=True)
    if a.machine == "frodo":
        import phase6 as P6, phase5 as P5, cpu_measure as CM
        check_binaries(("hq_fpga_e1", "hq_native_e1"))
        P5.BIN["fpga"] = os.path.join(ROOT, "build", "hq_fpga_e1")
        P5.BIN["native"] = os.path.join(ROOT, "build", "hq_native_e1")
        P6.OUT, P6.WARM_S, P6.WINDOW_S = out, WARM_S, WINDOW_S
        cfgs = P6.configs()
        if CM.count(cfgs["s0_t48"]["cores"]) != 48:
            sys.exit("socket 0 does not have 48 hardware threads")
        logf = open(os.path.join(RES, "e1", f"e1_frodo_s{a.session}_events.log"), "a")
        log = lambda s: (print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {s}", flush=True), logf.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {s}\n"), logf.flush())
        others = CM.Others()
        tune = {"main": {"ft": 1, "qe": 1}}              # not used: no matched AVX-512 job in E1
        todo, tries = list(left), {}
        log(f"E1 frodo session {a.session}: {len(left)} of {len(jobs)} jobs left")
        while todo:
            j = todo.pop(0)
            log(f"{j['name']} ({len(todo)} left)")
            if not P6.run_job(j, cfgs, a.common, others, log, tune):
                tries[j["name"]] = tries.get(j["name"], 0) + 1
                if tries[j["name"]] < P6.MAX_TRIES:
                    todo.append(j)
        others.stop = True
    else:
        import phase5_gpu as G
        G.WARM_S, G.WINDOW_S = WARM_S, WINDOW_S
        check_binaries(("hs_gpu_e1",))
        BIN = os.path.join(ROOT, "build", "hs_gpu_e1")
        if a.machine == "smc":
            G.OUTD, G.BIN = out, BIN
            G.cmd = lambda j: [sys.executable, os.path.join(ROOT, "scripts", "gpu_run.py"), "--out", os.path.join(out, j["name"]), "--", BIN,
                               "--case", j["case"], "--scheme", j["scheme"], "--steps", str(j["M"]), "--a0", "0", "--a1", str(j["N"]),
                               "--seed", str(j["seed"]), "--sync", "block", "--timed", "--warmup-s", str(WARM_S), "--window-s", str(WINDOW_S)]
            ev = open(os.path.join(RES, "e1", f"e1_smc_s{a.session}_events.log"), "a")
            q = G.check_gpu()
            if not q.startswith("Enabled") or q.split(",")[-1].strip() != str(G.LOCK_MHZ):
                sys.exit(f"GPU state {q}: sudo nvidia-smi -pm 1; sudo nvidia-smi -lgc 1245,1245")
            G.log(ev, f"E1 Supermicro session {a.session}: {len(left)} of {len(jobs)} jobs left; GPU {q}")
            for j in left:
                G.run_job(j, ev)
        else:
            import phase5_gpu_4060 as R
            R.OUTD, R.BIN = out, BIN
            R.cmd = lambda j: [sys.executable, os.path.join(ROOT, "scripts", "gpu_run_4060.py"), "--out", os.path.join(out, j["name"]), "--", BIN,
                               "--case", j["case"], "--scheme", j["scheme"], "--steps", str(j["M"]), "--a0", "0", "--a1", str(j["N"]),
                               "--seed", str(j["seed"]), "--sync", "block", "--timed", "--warmup-s", str(WARM_S), "--window-s", str(WINDOW_S)]
            mhz = R.lock_mhz()
            evpath = os.path.join(RES, "e1", f"e1_rtx_s{a.session}_events.log")
            ev = open(evpath, "a")
            if not G.check_gpu().startswith("Enabled"):
                sys.exit("persistence mode is off: sudo nvidia-smi -pm 1")
            G.log(ev, f"E1 RTX session {a.session}: {len(left)} of {len(jobs)} jobs left; locked {mhz} MHz")
            for j in left:
                R.run_job(j, ev, mhz, evpath)
    summary(a, jobs, out)
    n = sum(1 for j in jobs if done(j))
    print(f"E1 {a.machine.upper()} SESSION {a.session} {'FINISHED' if n == len(jobs) else 'INCOMPLETE'}: {n} of {len(jobs)} jobs")


def summary(a, jobs, out):
    rows = {}
    for j in jobs:
        d = os.path.join(out, j["name"])
        if not os.path.exists(os.path.join(d, "DONE")):
            continue
        if a.machine == "frodo":
            import phase6 as P6
            r = P6.record(d)
            E = (r["E_card_J"] + r["E_cpu_socket_J"]) / r["runs"] if j["impl"] == "fpga" else r["E_cpu_socket_J"] / r["runs"]
            plat = "card" if j["impl"] == "fpga" else "cpu"
            rec = dict(E_run=E, t_run=r["t_per_run_s"], ps=r["path_steps"], ok=r["ok"], mom=r.get("mom_hash", ""))
        elif a.machine == "smc":
            import phase5_gpu as G
            r = G.record(d)
            E, plat = r["E_gpu_J"] + r["E_socket1_J"], "v100"                # GPU + socket 1 (the V100's primary boundary)
            rec = dict(E_run=E, t_run=r["t_per_run_s"], ps=r["path_steps"], ok=r["ok"], mom="")
        else:
            import phase5_gpu_4060 as R
            r = R.record(d)
            E, plat = r["E_gpu_J"] + r["E_pkg_J"], "rtx"                     # GPU + CPU package (the desktop's boundary)
            rec = dict(E_run=E, t_run=r["t_per_run_s"], ps=r["path_steps"], ok=r["ok"], mom="")
        rows.setdefault((plat, j["case"], j["target"], j["scheme"], j["M"], j["N"]), []).append(rec)
    res = []
    for (plat, case, target, sc, M, N), rs in sorted(rows.items()):
        res.append(dict(session=a.session, platform=plat, case=case, target=target, scheme=sc, steps=M, pairs=N, reps=len(rs),
                        nJ_per_path_step=statistics.median(x["E_run"] / x["ps"] * 1e9 for x in rs), t_per_run_s=statistics.median(x["t_run"] for x in rs),
                        all_ok=int(all(x["ok"] for x in rs))))
    if res:
        f = os.path.join(RES, "e1", f"e1_{a.machine}_summary_s{a.session}.csv")
        with open(f, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(res[0])); w.writeheader(); w.writerows(res)
        print(f"{len(res)} groups -> {f}")


if __name__ == "__main__":
    main()
