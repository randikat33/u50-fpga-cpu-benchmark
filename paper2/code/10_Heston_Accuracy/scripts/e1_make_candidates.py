#!/usr/bin/env python3
"""e1_make_candidates.py - write results/e1/candidates_e1.csv from a parameter list: reference prices by two
semi-closed forms (scripts/heston_ref.py, must agree to 1e-7), and per strike the payoff form (call or put) with the
smaller variance of a pair average, from a pilot of 2^18 pairs with QE at 8 steps per year (protocol v0.4 rule).
    python3 scripts/e1_make_candidates.py params.csv      (columns: name,window,targets,T,v0,kappa,theta,eps,rho,r)"""
import csv, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import heston_ref as R
import hqlib as H
E1 = os.path.join(H.ROOT, "results", "e1")
os.makedirs(E1, exist_ok=True)
rows = list(csv.DictReader(open(sys.argv[1])))
tmp = os.path.join(E1, "cases_pilot.csv")
out = []
for r in rows:
    p = [float(r[k]) for k in ("T", "v0", "kappa", "theta", "eps", "rho", "r")]
    pr = R.prices(*p)
    bad = max(abs(a - b) for a, b in pr)
    if bad > 1e-7:
        sys.exit(f"{r['name']}: the two reference forms differ by {bad:.1e}")
    ref = [a for a, b in pr]
    var = {}
    for puts in (0, 7):
        with open(tmp, "w") as f:
            f.write("name,T,v0,kappa,theta,eps,rho,r,ref0,ref1,ref2,puts\n")
            f.write(f"{r['name']},{int(p[0])},{p[1]},{p[2]},{p[3]},{p[4]},{p[5]},{p[6]},{ref[0]},{ref[1]},{ref[2]},{puts}\n")
        os.environ["HQ_CASES"] = tmp
        H.CASES[r["name"]] = dict(T=int(p[0]), r=p[6], K=(70, 100, 140), ref=tuple(ref), puts=tuple((puts >> k) & 1 for k in range(3)))
        res = H.run(["--case", r["name"], "--scheme", "qe", "--impl", "avx512", "--steps", 8 * int(p[0]), "--seed", 2026499, "--a0", 0, "--a1", 2 ** 18])
        m = H.Moments("avx512"); m.add(res)
        s = m.summary(r["name"])
        disc = math.exp(-p[6] * p[0])
        var[puts] = [(s[f"se{k}"] / disc) ** 2 * (m.pairs - 1) for k in range(3)]
    puts = sum((1 << k) for k in range(3) if var[7][k] < var[0][k])
    out.append(dict(name=r["name"], T=int(p[0]), v0=p[1], kappa=p[2], theta=p[3], eps=p[4], rho=p[5], r=p[6],
                    ref0=f"{ref[0]:.8f}", ref1=f"{ref[1]:.8f}", ref2=f"{ref[2]:.8f}", puts=puts, targets=r["targets"], window=r["window"],
                    feller=round(2 * p[2] * p[3] / p[4] ** 2, 3), sd_call=";".join(f"{math.sqrt(v):.2f}" for v in var[0]),
                    sd_put=";".join(f"{math.sqrt(v):.2f}" for v in var[7]), ref_AB_maxdiff=f"{bad:.1e}"))
    print(out[-1]["name"], "refs", out[-1]["ref0"], out[-1]["ref1"], out[-1]["ref2"], "puts", puts, "Feller", out[-1]["feller"], flush=True)
os.remove(tmp)
with open(os.path.join(E1, "candidates_e1.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
print(f"{len(out)} candidates -> results/e1/candidates_e1.csv")
