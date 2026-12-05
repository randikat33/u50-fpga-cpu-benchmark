#!/usr/bin/env python3
"""e1_screen.py - experiment E1, CPU screen (before addendum v0.12): for candidate single-asset Heston cases,
measure each scheme's bias and variance on a grid of time steps with the float model (bit-identical to the card;
the AVX-512 code gives the same moments as the scalar code), then fix each setting with the paper's empirical rule
and compute the work ratio M = W_FT / W_QE.

Rule (fit_bias.py, protocol v0.3; paper Eq. 2): for a target eps (RMSE, a fraction of the ATM price), the coarsest
grid step whose measured |b_k| + 2 SE_k <= eps / sqrt(2) at all three strikes; pairs N = 2 sigma^2 / eps^2,
sigma^2 the largest variance of one antithetic pair average over the strikes at that step; work W = 2 N M.
Calibration per (case, scheme, steps per year), as calibrate.py: one seed per case, consecutive pair ranges, a job
stops when every strike has SE <= target_se (= smallest target / 5) or |bias| >= 10 SE.

Grid of steps per year: 2^k and 3 * 2^k (FT 1 ... 4096, QE 1 ... 192); a step is only run while it can still be
needed (the scheme's coarsest passing step for the smallest target has not been found yet).

Inputs: results/e1/candidates_e1.csv (name, T, v0, kappa, theta, eps, rho, r, ref0..ref2, puts, targets "1%;0.5%")
Output: results/e1/raw/<job>.jsonl (resumable), results/e1/screen_summary.csv (one row per case, scheme, step),
        results/e1/screen_settings.csv (one row per case, target: steps, pairs, W per scheme, M, bias check)
    python3 scripts/e1_screen.py --plan
    nohup python3 scripts/e1_screen.py --threads 94 > results/e1/e1_screen.log 2>&1 &
"""
import argparse, csv, json, math, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hqlib as H

E1 = os.path.join(H.ROOT, "results", "e1")
RAW = os.path.join(E1, "raw")
CAND = os.path.join(E1, "candidates_e1.csv")
CASES_FILE = os.path.join(E1, "cases_e1.csv")
GRID = {"ft": sorted({2 ** k for k in range(13)} | {3 * 2 ** k for k in range(11)}),
        "qe": sorted({2 ** k for k in range(8)} | {3 * 2 ** k for k in range(7)})}
MAX_PAIRS = 2 ** 32 - 2 ** 16
RESOLVE = 10.0
SEED0 = 2026500                       # case i uses seed SEED0 + i (new seeds, not used before)


def load_candidates():
    rows = list(csv.DictReader(open(CAND)))
    out = []
    for i, r in enumerate(rows):
        c = dict(name=r["name"], T=int(float(r["T"])), v0=float(r["v0"]), kappa=float(r["kappa"]), theta=float(r["theta"]),
                 eps=float(r["eps"]), rho=float(r["rho"]), r=float(r["r"]), ref=(float(r["ref0"]), float(r["ref1"]), float(r["ref2"])),
                 puts=int(r["puts"]), targets=[t.strip() for t in r["targets"].split(";")], seed=SEED0 + i, window=r.get("window", ""))
        out.append(c)
    # the C++ model reads the cases from cases_e1.csv (HQ_CASES)
    with open(CASES_FILE, "w") as f:
        f.write("name,T,v0,kappa,theta,eps,rho,r,ref0,ref1,ref2,puts\n")
        for c in out:
            f.write(f"{c['name']},{c['T']},{c['v0']!r},{c['kappa']!r},{c['theta']!r},{c['eps']!r},{c['rho']!r},{c['r']!r},"
                    f"{c['ref'][0]!r},{c['ref'][1]!r},{c['ref'][2]!r},{c['puts']}\n")
    os.environ["HQ_CASES"] = CASES_FILE
    for c in out:
        H.CASES[c["name"]] = dict(T=c["T"], r=c["r"], K=(70, 100, 140), ref=c["ref"], puts=tuple((c["puts"] >> k) & 1 for k in range(3)))
    return out


def tval(t):
    return float(t.strip("%")) / 100.0


def key(c, sc, spy):
    return f"{c['name']}_{sc}_avx512_{spy}_s{c['seed']}"


def load(c, sc, spy):
    m = H.Moments("avx512")
    a1 = 0
    p = os.path.join(RAW, key(c, sc, spy) + ".jsonl")
    if os.path.exists(p):
        for line in open(p):
            r = json.loads(line)
            assert int(r["a0"]) == a1
            m.add(r)
            a1 = int(r["a1"])
    return m, a1


def stats(c, m):
    s = m.summary(c["name"])
    disc = math.exp(-c["r"] * c["T"])
    out = []
    for k in range(3):
        se = s[f"se{k}"]
        out.append(dict(bias=s[f"bias{k}"], se=se, var_pair=(se / disc) ** 2 * (m.pairs - 1) if m.pairs > 1 else float("nan")))
    return out


def calibrate(c, sc, spy, target_se, threads, log):
    os.makedirs(RAW, exist_ok=True)
    m, a1 = load(c, sc, spy)
    steps = spy * c["T"]
    p = os.path.join(RAW, key(c, sc, spy) + ".jsonl")
    while True:
        if m.pairs >= 2 ** 16:
            st = stats(c, m)
            done = [x["se"] <= target_se or abs(x["bias"]) >= RESOLVE * x["se"] for x in st]
            if all(done) or m.pairs >= MAX_PAIRS:
                return m
            need = max(m.pairs * (x["se"] / target_se) ** 2 * 1.1 - m.pairs for x, d in zip(st, done) if not d)
            want = int(min(max(need, 2 ** 16), m.pairs))
        else:
            want = 2 ** 16 - m.pairs
        # batch sizes depend only on the moments (not on the machine's speed), so the screen gives the same pairs,
        # biases and settings on any machine and thread count (the moments are exact integer sums)
        want = int(min(want, MAX_PAIRS - a1))
        r = H.run(["--case", c["name"], "--scheme", sc, "--impl", "avx512", "--steps", steps, "--seed", c["seed"],
                   "--a0", a1, "--a1", a1 + want], threads=threads)
        with open(p, "a") as f:
            f.write(json.dumps(r) + "\n")
        m.add(r)
        a1 += want


def passes(c, st, eps):
    return all(abs(x["bias"]) + 2 * x["se"] <= eps / math.sqrt(2) for x in st)


def screen_case(c, threads, log):
    atm = c["ref"][1]
    tmin = min(tval(t) for t in c["targets"])
    target_se = tmin * atm / 5
    res = {}
    for sc in ("qe", "ft"):
        res[sc] = []
        for spy in GRID[sc]:
            m = calibrate(c, sc, spy, target_se, threads, log)
            st = stats(c, m)
            res[sc].append((spy, m, st))
            ok_min = passes(c, st, tmin * atm)
            log(f"  {c['name']} {sc} {spy:5d}/yr ({spy * c['T']} steps): pairs {m.pairs:,}, bias/eps_min "
                + " ".join(f"{abs(x['bias']) / (tmin * atm):.2f}" for x in st) + f", passes smallest target: {ok_min}")
            if ok_min:
                break
    return res


def settings(c, res):
    atm = c["ref"][1]
    rows = []
    for t in c["targets"]:
        eps = tval(t) * atm
        row = dict(case=c["name"], window=c["window"], target=t, eps=eps, T=c["T"], v0=c["v0"], kappa=c["kappa"], theta=c["theta"],
                   eps_vol=c["eps"], rho=c["rho"], r=c["r"], feller=2 * c["kappa"] * c["theta"] / c["eps"] ** 2, seed=c["seed"])
        W = {}
        for sc in ("ft", "qe"):
            hit = next(((spy, m, st) for spy, m, st in res[sc] if passes(c, st, eps)), None)
            if hit is None:
                row[f"{sc}_steps"] = ""
                continue
            spy, m, st = hit
            var = max(x["var_pair"] for x in st)
            N = int(math.ceil(2 * var / eps ** 2 / 64)) * 64
            M_ = spy * c["T"]
            W[sc] = 2.0 * N * M_
            row.update({f"{sc}_steps_per_year": spy, f"{sc}_steps": M_, f"{sc}_pairs": N, f"{sc}_W": W[sc],
                        f"{sc}_pred_rmse_over_eps": max(math.sqrt(x["bias"] ** 2 + x["var_pair"] / N) for x in st) / eps,
                        f"{sc}_calib_pairs": m.pairs})
        row["M"] = W["ft"] / W["qe"] if "ft" in W and "qe" in W else ""
        rows.append(row)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--threads", type=int, default=os.cpu_count())
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    cands = load_candidates()
    if a.only:
        cands = [c for c in cands if c["name"] in a.only.split(",")]
    if a.plan:
        for c in cands:
            print(f"{c['name']:8s} T {c['T']} v0 {c['v0']} kappa {c['kappa']} theta {c['theta']} eps {c['eps']} rho {c['rho']} r {c['r']} "
                  f"Feller {2 * c['kappa'] * c['theta'] / c['eps'] ** 2:.2f} targets {','.join(c['targets'])} window {c['window']}")
        print(f"{len(cands)} candidates")
        return
    os.makedirs(E1, exist_ok=True)
    lf = open(os.path.join(E1, "e1_screen_events.log"), "a")

    def log(s):
        line = time.strftime("%Y-%m-%d %H:%M:%S ") + s
        print(line, flush=True); lf.write(line + "\n"); lf.flush()

    log(f"E1 screen: {len(cands)} candidates, {a.threads} threads")
    allrows, summ = [], []
    for c in cands:
        t0 = time.time()
        res = screen_case(c, a.threads, log)
        rows = settings(c, res)
        allrows += rows
        for sc in res:
            for spy, m, st in res[sc]:
                summ.append(dict(case=c["name"], scheme=sc, steps_per_year=spy, steps=spy * c["T"], pairs=m.pairs, cpu_s=round(m.seconds, 1),
                                 **{f"bias{k}": st[k]["bias"] for k in range(3)}, **{f"se{k}": st[k]["se"] for k in range(3)},
                                 **{f"var_pair{k}": st[k]["var_pair"] for k in range(3)}))
        log(f"{c['name']}: " + "; ".join(f"{r['target']} M {r['M']:.2f}" if r['M'] != "" else f"{r['target']} M n/a" for r in rows)
            + f" ({time.time() - t0:.0f} s)")
        for fn, data in (("screen_settings.csv", allrows), ("screen_summary.csv", summ)):
            keys = []
            for r in data:
                keys += [k for k in r if k not in keys]
            with open(os.path.join(E1, fn), "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(data)
    log("E1 SCREEN FINISHED")


if __name__ == "__main__":
    main()
