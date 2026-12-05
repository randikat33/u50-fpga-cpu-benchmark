#!/usr/bin/env python3
"""e2_queue.py - the E2 runs of addendum v0.12 (after its registration), on frodo; the Supermicro's v0.9 agent must be
running. Plans and candidates: results/predictions_v12/predictions_e2_v12.json (sha256 printed and checked against
its .sha256). The per-job procedure, quietness, repeat rules and GPU clock check are v0.11's (sched_queue_v11t.py),
unchanged: sched_run.py inside common/run_measured.py on all of frodo's CPUs, 1 warm-up pass, a window of at least
60 s and 3 passes, after the quietness wait and 20 s idle; a job is repeated (up to 5 tries) if frodo's or the
Supermicro's other users used > 1 core on average or > 4 in any second, if the GPU's median SM clock was not
1245 +- 12.5 MHz, or if any option's run was not ok. Energy per pass at the two-server sensor boundary
(sched_model.measured_pass).

Per batch (E2a, E2b, E2c, E2d, in this order):
  1. pilots: every candidate of measured selection once (in the registered order); the kept plan is the candidate with
     the lowest measured energy per pass (ties: the first in the order). Written to results/e2/<batch>/kept.json.
  2. arms: 5 repeats of alone_gpu, model_E and the kept plan ("measured"), the arm order rotated by the repeat.
The batch's options, seeds and composition are passed to sched_run.py through SCHED_BOOK, SCHED_BOOK_SEED and
SCHED_CLASS_SEED0 (sched_model.book).
    python3 scripts/e2_queue.py --agent 10.8.100.5 --plan
    nohup python3 scripts/e2_queue.py --agent 10.8.100.5 > results/e2/e2.log 2>&1 &          (all batches)
    nohup python3 scripts/e2_queue.py --agent 10.8.100.5 --batches E2a,E2b > results/e2/e2.log 2>&1 &   (a part)
    python3 scripts/e2_queue.py --summary
Output: results/e2/<batch>/pilot/<plan>/..., results/e2/<batch>/rep<k>/<arm>/..., results/e2_summary.csv, results/e2_events.log
"""
import argparse, csv, hashlib, json, os, shutil, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sched_model as S
import sched_queue_v11t as Q

ROOT, RES = S.ROOT, S.RES
PRED = os.path.join(RES, "predictions_v12", "predictions_e2_v12.json")
BASE = os.path.join(RES, "e2")
REPS, MAX_TRIES, SETTLE_S = 5, 5, 20.0
ARMS = ("alone_gpu", "model_E", "measured")
SHA = lambda f: hashlib.sha256(open(f, "rb").read()).hexdigest()


def set_batch(pred, b):
    x = pred["batches"][b]
    mix = (x["mix_per_case"]["1%"], x["mix_per_case"]["0.3%"], x["mix_per_case"]["0.1%"])
    os.environ["SCHED_BOOK"] = ",".join(str(v) for v in mix)
    os.environ["SCHED_BOOK_SEED"], os.environ["SCHED_CLASS_SEED0"] = str(x["book_seed"]), str(x["class_seed0"])
    S.BOOK_SEED, S.CLASS_SEED0 = x["book_seed"], x["class_seed0"]
    return mix


def kept(b):
    f = os.path.join(BASE, b, "kept.json")
    return json.load(open(f))["kept"] if os.path.exists(f) else None


def run(a, pred, b, name, d, plan_key, others, log, cc, CM):
    """one job (v0.11's procedure); returns the record or None"""
    mix = set_batch(pred, b)
    os.makedirs(d, exist_ok=True)
    pf = d + ".plan.json"
    json.dump(dict(policy=plan_key, book=b, mix=list(mix), job=name, plan=pred["plans"][f"{b}/{plan_key}"]), open(pf, "w"), indent=1)
    cmd = ["taskset", "-c", str(cc), sys.executable, os.path.join(ROOT, "scripts", "sched_run.py"), "--plan", pf, "--agent", a.agent, "--out", d,
           "--window-s", "60", "--min-passes", "3"]
    for t in range(1, MAX_TRIES + 1):
        CM.wait_quiet(others, log)
        time.sleep(SETTLE_S)
        if os.path.isdir(d):
            shutil.rmtree(d)
        t0 = time.time()
        pr = subprocess.run([sys.executable, os.path.join(a.common, "run_measured.py"), "--out", d, "--timeout", "3600", "--label", f"E2 {name}",
                             "--start-marker", "^MARK start", "--end-marker", "^MARK end", "--cores", f"0-{os.cpu_count() - 1}", "--node", "0,1", "--"] + cmd,
                            capture_output=True, text=True)
        t1 = time.time()
        mean, peak = others.stats(t0, t1)
        if os.path.isdir(d):
            json.dump(dict(frodo_others_mean=mean, frodo_others_peak=peak, t0=t0, t1=t1, try_=t, batch=b, plan=plan_key), open(os.path.join(d, "contamination.json"), "w"))
        why = ""
        if not os.path.exists(os.path.join(d, "DONE")) or not os.path.exists(os.path.join(d, "sched_result.json")):
            why = f"failed (rc {pr.returncode}) {pr.stderr.strip()[-300:]}"
        else:
            x = Q.record(d)
            if mean > CM.BUSY_MEAN or peak > CM.BUSY_PEAK:
                why = f"frodo others {mean:.2f} cores (peak {peak:.1f})"
            elif x["smc_other_mean"] > CM.BUSY_MEAN or x["smc_other_max"] > CM.BUSY_PEAK:
                why = f"Supermicro others {x['smc_other_mean']:.2f} cores (peak {x['smc_other_max']:.1f})"
            elif any(v[0] == "gpu" for v in pred["plans"][f"{b}/{plan_key}"].values()) and abs((x["sm_mhz"] or 0) - 1245) > 12.5:
                why = f"GPU clock {x['sm_mhz']} MHz"
            elif not x["ok"]:
                why = "an option's run was not ok"
        if not why:
            p = pred["predictions"][f"{b}/{plan_key}"]
            log(f"{name}: {x['passes']} passes, T {x['T_pass_s'] * 1e3:.1f} ms, E {x['E_pass_J']:.2f} J per pass "
                f"(predicted {p['T_s'] * 1e3:.1f} ms, {p['E_J']:.2f} J), error max {x['err_max_over_eps']:.2f} eps")
            return x
        log(f"{name}: try {t} set aside: {why}")
        if os.path.exists(os.path.join(d, "DONE")):
            os.remove(os.path.join(d, "DONE"))
        time.sleep(10)
    return None


def plan_of(b, arm):
    return arm if arm != "measured" else kept(b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", default="10.8.100.5")
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--batches", default="E2a,E2b,E2c,E2d")
    ap.add_argument("--common", default=os.path.abspath(os.path.join(ROOT, "..", "..", "common")))
    a = ap.parse_args()
    pred = json.load(open(PRED))
    sha = SHA(PRED)
    reg = open(PRED + ".sha256").read().split()[0]
    if sha != reg or pred.get("addendum") != "0.12":
        sys.exit(f"{PRED} is not the registered v0.12 E2 prediction ({sha[:16]} vs {reg[:16]})")
    batches = [b for b in a.batches.split(",") if b in pred["batches"]]
    if a.summary:
        return summary(pred)
    pil = [(b, c) for b in batches for c in pred["candidates"][b]]
    arms = [(b, r, arm) for b in batches for r in range(1, REPS + 1) for arm in ARMS[(r - 1) % 3:] + ARMS[:(r - 1) % 3]]
    pdir = lambda b, c: os.path.join(BASE, b, "pilot", c)
    adir = lambda b, r, arm: os.path.join(BASE, b, f"rep{r}", arm)
    if a.plan:
        left = [x for x in pil if not os.path.exists(os.path.join(pdir(*x), "DONE"))] + [x for x in arms if not os.path.exists(os.path.join(adir(*x), "DONE"))]
        est = sum(15 + SETTLE_S + 60 + 3 * 0.1 for _ in left)
        print(f"E2: {len(left)} of {len(pil) + len(arms)} jobs left (pilots {len(pil)}, arm repeats {len(arms)}); about {est / 3600:.1f} h; "
              f"prediction sha256 {sha}")
        for b in batches:
            print(f"  {b}: candidates {', '.join(pred['candidates'][b])}; kept {kept(b) or '(after the pilots)'}")
        return
    import cpu_measure as CM
    for f in ("run_measured.py", "power_monitor.py", "xrt_timing.ini"):
        if not os.path.exists(os.path.join(a.common, f)):
            sys.exit(f"{f} not found in {a.common}")
    os.makedirs(BASE, exist_ok=True)
    ev = open(os.path.join(RES, "e2_events.log"), "a")

    def log(s):
        line = time.strftime("%Y-%m-%d %H:%M:%S ") + s
        print(line, flush=True); ev.write(line + "\n"); ev.flush()

    log(f"E2: batches {', '.join(batches)}; prediction sha256 {sha}")
    others = CM.Others()
    cc = Q.coordinator_cpu()
    for b in batches:
        # 1. pilots
        res = {}
        for c in pred["candidates"][b]:
            d = pdir(b, c)
            if os.path.exists(os.path.join(d, "DONE")):
                set_batch(pred, b); res[c] = Q.record(d)
            else:
                x = run(a, pred, b, f"{b} pilot {c}", d, c, others, log, cc, CM)
                if x is None:
                    log(f"STOP: pilot {b} {c} could not be run; measured selection needs every pilot"); sys.exit(2)
                res[c] = x
        if not kept(b):
            k = min(pred["candidates"][b], key=lambda c: (res[c]["E_pass_J"], pred["candidates"][b].index(c)))
            json.dump(dict(batch=b, kept=k, pilots={c: dict(E_pass_J=v["E_pass_J"], T_pass_s=v["T_pass_s"], passes=v["passes"], E_frodo_J=v["E_frodo_J"],
                                                          E_smc_J=v["E_smc_J"]) for c, v in res.items()}),
                      open(os.path.join(BASE, b, "kept.json"), "w"), indent=1)
            log(f"{b}: kept {k} (pilot energies per pass: " + ", ".join(f"{c} {v['E_pass_J']:.2f} J" for c, v in res.items()) + ")")
        # 2. arms
        for bb, r, arm in arms:
            if bb != b or os.path.exists(os.path.join(adir(b, r, arm), "DONE")):
                continue
            if run(a, pred, b, f"{b} rep{r} {arm} ({plan_of(b, arm)})", adir(b, r, arm), plan_of(b, arm), others, log, cc, CM) is None:
                log(f"{b} rep{r} {arm}: not done after {MAX_TRIES} tries")
    others.stop = True
    summary(pred)
    n = sum(1 for x in arms if os.path.exists(os.path.join(adir(*x), "DONE")))
    log(f"E2 {'FINISHED' if n == len(arms) else 'INCOMPLETE'}: {n} of {len(arms)} arm jobs")


def summary(pred):
    rows = []
    for b in pred["batches"]:
        k = kept(b)
        pdir = os.path.join(BASE, b, "pilot")
        if os.path.isdir(pdir):
            for c in pred["candidates"][b]:
                d = os.path.join(pdir, c)
                if os.path.exists(os.path.join(d, "DONE")):
                    set_batch(pred, b); x = Q.record(d); x.pop("res")
                    rows.append(dict(batch=b, kind="pilot", rep=0, arm="", plan=c, kept=int(c == k), E_pred_J=pred["predictions"][f"{b}/{c}"]["E_J"], **x))
        for r in range(1, REPS + 1):
            for arm in ARMS:
                d = os.path.join(BASE, b, f"rep{r}", arm)
                if os.path.exists(os.path.join(d, "DONE")):
                    set_batch(pred, b); x = Q.record(d); x.pop("res")
                    p = plan_of(b, arm)
                    rows.append(dict(batch=b, kind="arm", rep=r, arm=arm, plan=p, kept=int(p == k), E_pred_J=pred["predictions"][f"{b}/{p}"]["E_J"], **x))
    if rows:
        f = os.path.join(RES, "e2_summary.csv")
        with open(f, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
        print(f"{len(rows)} jobs -> {f}")


if __name__ == "__main__":
    main()
