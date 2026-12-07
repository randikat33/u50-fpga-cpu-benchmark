#!/usr/bin/env python3
"""e0_sched.py - experiment E0, part 4: the two-server plans at the plug (run on frodo; the Supermicro's v0.9 agent
must be running, and the wall loggers must run on BOTH servers).

Jobs (3 repeats, the order of the plans rotated by the repeat), the registered plans of addendum v0.11
(results/predictions_sched_v11/predictions_sched_v11.json, sha256 printed), unchanged:
  book S  : V100 alone (alone_gpu), the v0.11 plan (model_E), the v0.9 plan (plan_v09, its 14% saving)
  book N3 : V100 alone (alone_gpu), the v0.11 plan (model_E)
Per job: v0.11's procedure (sched_run.py inside common/run_measured.py, quietness and repeat rules, GPU clock check)
with a window of at least 300 s and 3 passes, after 30 s of idle.

    python3 scripts/e0_sched.py --agent 10.8.100.5 --plan
    nohup python3 scripts/e0_sched.py --agent 10.8.100.5 > results/e0/e0_sched.log 2>&1 &
Output: results/e0/sched/<book>/rep<k>/<policy>/..., results/e0/e0_runlog_sched.csv, results/e0/e0_sched_events.log
"""
import argparse, hashlib, json, os, shutil, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import e0lib as L
import sched_queue_v11t as Q

MACHINE = "sched"
WALL = os.path.join(L.E0, "wall_frodo.csv")
JOBS = [("S", "alone_gpu"), ("S", "model_E"), ("S", "plan_v09"), ("N3", "alone_gpu"), ("N3", "model_E")]
NAMES = {"alone_gpu": "V100 alone", "model_E": "v0.11 plan (model_E)", "plan_v09": "v0.9 plan"}


def order(r):
    out = []
    for b in ("S", "N3"):
        ps = [p for bb, p in JOBS if bb == b]
        k = (r - 1) % len(ps)
        out += [(b, p) for p in ps[k:] + ps[:k]]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", default="10.8.100.5")
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--no-wall-check", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--common", default=os.path.abspath(os.path.join(L.ROOT, "..", "..", "common")))
    a = ap.parse_args()
    pred = json.load(open(Q.PRED))
    sha = hashlib.sha256(open(Q.PRED, "rb").read()).hexdigest()
    if str(pred.get("version", "")) != "0.11":
        sys.exit(f"{Q.PRED} is not the v0.11 prediction")
    base = os.path.join(L.E0, "sched")
    jobs = [(r, b, p) for r in range(1, L.REPS + 1) for b, p in order(r)]
    rid = lambda r, b, p: f"sched/{b}/{p}/rep{r}"
    left = [j for j in jobs if rid(*j) not in L.done_ids(MACHINE)]
    if a.plan:
        est = sum(15 + L.SETTLE_S + L.SCHED_WINDOW_S + 3 * pred["predictions"][f"{b}/{p}"]["T_s"] for r, b, p in left)
        print(f"E0 plans: {len(left)} of {len(jobs)} jobs left; about {est / 3600:.1f} h; v0.11 prediction sha256 {sha}")
        L.check_wall_logger(WALL, need=False)
        print("Also check on the Supermicro: tail -3 results/e0/wall_smc.csv (its wall logger must be running too)")
        return
    import cpu_measure as CM
    for f in ("run_measured.py", "power_monitor.py", "xrt_timing.ini"):
        if not os.path.exists(os.path.join(a.common, f)):
            sys.exit(f"{f} not found in {a.common}")
    if not a.no_wall_check:
        L.check_wall_logger(WALL)
    log = L.Logger(os.path.join(L.E0, "e0_sched_events.log"))
    log(f"E0 plans: {len(left)} of {len(jobs)} jobs left; v0.11 prediction sha256 {sha}; remember the Supermicro wall logger")
    others = CM.Others()
    cc = Q.coordinator_cpu()
    for r, b, p in left:
        Q.set_book(b)
        d = os.path.join(base, b, f"rep{r}", p)
        os.makedirs(d, exist_ok=True)
        pj = dict(policy=p, book=b, mix=list(Q.BOOKS[b]), rep=r, plan=pred["plans"][f"{b}/{p}"])
        pf = os.path.join(base, b, f"rep{r}", f"{p}.plan.json")
        json.dump(pj, open(pf, "w"), indent=1)
        cmd = ["taskset", "-c", str(cc), sys.executable, os.path.join(L.ROOT, "scripts", "sched_run.py"), "--plan", pf, "--agent", a.agent,
               "--out", d, "--window-s", str(L.SCHED_WINDOW_S), "--min-passes", "3"]
        ok = False
        for t in range(1, Q.MAX_TRIES + 1):
            CM.wait_quiet(others, log)
            time.sleep(L.SETTLE_S)
            if os.path.isdir(d):
                shutil.rmtree(d)
            t0 = time.time()
            pr = subprocess.run([sys.executable, os.path.join(a.common, "run_measured.py"), "--out", d, "--timeout", "7200",
                                 "--label", f"E0 {b} rep{r} {p}", "--start-marker", "^MARK start", "--end-marker", "^MARK end",
                                 "--cores", f"0-{os.cpu_count() - 1}", "--node", "0,1", "--"] + cmd, capture_output=True, text=True)
            t1 = time.time()
            mean, peak = others.stats(t0, t1)
            why = ""
            if not os.path.exists(os.path.join(d, "DONE")) or not os.path.exists(os.path.join(d, "sched_result.json")):
                why = f"failed (rc {pr.returncode}) {pr.stderr.strip()[-300:]}"
            else:
                x = Q.record(d)
                if mean > CM.BUSY_MEAN or peak > CM.BUSY_PEAK:
                    why = f"frodo others {mean:.2f} cores (peak {peak:.1f})"
                elif x["smc_other_mean"] > CM.BUSY_MEAN or x["smc_other_max"] > CM.BUSY_PEAK:
                    why = f"Supermicro others {x['smc_other_mean']:.2f} cores (peak {x['smc_other_max']:.1f})"
                elif abs((x["sm_mhz"] or 0) - 1245) > 12.5:
                    why = f"GPU clock {x['sm_mhz']} MHz"
                elif not x["ok"]:
                    why = "an option's run was not ok"
            if not why:
                meta = json.load(open(os.path.join(d, "meta.json")))
                opts = sum(len(pp["options"]) for pp in x["res"]["passes"])
                L.runlog(MACHINE, run_id=rid(r, b, p), machine="frodo+smc", combination=NAMES[p], case=f"book {b}", target="",
                         repeat=r, kind="plan", t_start_unix=meta["t_start_marker"], t_end_unix=meta["t_end_marker"],
                         pricing_runs=x["passes"], options_priced=opts, ok=1, note=f"pass {x['T_pass_s'] * 1e3:.1f} ms, E {x['E_pass_J']:.2f} J per pass (sensors)")
                log(f"{b} rep{r} {p}: {x['passes']} passes, T {x['T_pass_s'] * 1e3:.1f} ms, E {x['E_pass_J']:.2f} J per pass (sensors)")
                ok = True
                break
            log(f"{b} rep{r} {p}: try {t} set aside: {why}")
            if os.path.exists(os.path.join(d, "DONE")):
                os.remove(os.path.join(d, "DONE"))
            time.sleep(10)
        if not ok:
            log(f"{b} rep{r} {p}: not done after {Q.MAX_TRIES} tries")
    others.stop = True
    done = L.done_ids(MACHINE)
    n = sum(1 for j in jobs if rid(*j) in done)
    log(f"E0 PLANS {'FINISHED' if n == len(jobs) else 'INCOMPLETE'}: {n} of {len(jobs)} jobs")


if __name__ == "__main__":
    main()
