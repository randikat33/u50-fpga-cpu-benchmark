#!/usr/bin/env python3
"""e1_analyse_v12.py - analysis of E1 (addendum v0.12), as registered:
measured e(p, m) per case-target = median over the two sessions' medians (results/e1/e1_<machine>_summary_s1/s2.csv) of
the steady energy per path-step at the primary boundary; kappa, G, best and runner-up recomputed from the measured e
for each platform set; measured verdict = method iff M > kappa G (M from the CPU screen, unchanged).
HE1a: predicted verdict = measured verdict on >= 90% of the called verdicts (results/predictions_v12/predictions_e1_v12.json).
HE1b: on the called verdicts that disagree with at least one baseline, predicted = measured on >= 80%.
HE1c: in W1, the measured CC verdict is 'platform' at every case-target.
Also reported: each baseline's accuracy on the same verdicts, predicted vs measured kappa G, the uncalled verdicts.
Output: results/analysis_e1_v12/e1.json, e1.md
    python3 scripts/e1_analyse_v12.py
"""
import csv, json, math, os, statistics, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RES = os.path.join(ROOT, "results")
P = json.load(open(os.path.join(RES, "predictions_v12", "predictions_e1_v12.json")))
SETS = {k: tuple(v) for k, v in P["platform_sets"].items()}
meas = {}
for mach in ("frodo", "smc", "rtx"):
    for s in (1, 2):
        f = os.path.join(RES, "e1", f"e1_{mach}_summary_s{s}.csv")
        if os.path.exists(f):
            for r in csv.DictReader(open(f)):
                meas.setdefault((r["platform"], r["case"], r["target"], r["scheme"]), []).append(float(r["nJ_per_path_step"]))
e = {k: statistics.median(v) for k, v in meas.items()}
nsess = {k: len(v) for k, v in meas.items()}
rows, out = [], dict(verdicts=[], missing=[])
for x in P["case_targets"]:
    for k, ps in SETS.items():
        try:
            E = {(p, m): e[(p, x["case"], x["target"], m)] for p in ps for m in ("ft", "qe")}
        except KeyError as err:
            out["missing"].append(f"{x['case']} {x['target']} {k}: {err}"); continue
        bp = min(ps, key=lambda p: E[(p, "qe")]); rp = min((p for p in ps if p != bp), key=lambda p: E[(p, "qe")])
        kap, G = E[(bp, "qe")] / E[(bp, "ft")], E[(rp, "qe")] / E[(bp, "qe")]
        v = next(v for v in P["verdicts"] if v["case"] == x["case"] and v["target"] == x["target"] and v["set"] == k)
        mv = "method" if x["M"] > kap * G else "platform"
        out["verdicts"].append(dict(case=x["case"], target=x["target"], window=x["window"], set=k, M=x["M"], kG_pred=v["kG"], kG_meas=kap * G,
                                    best_meas=bp, predicted=v["predicted"], called=v["called"], measured=mv, right=v["predicted"] == mv,
                                    baselines_right={b: bv == mv for b, bv in v["baselines"].items()}, hard=bool(v["disagrees_with"]),
                                    sessions=min(nsess.get((p, x["case"], x["target"], m), 0) for p in ps for m in ("ft", "qe"))))
V = out["verdicts"]
C = [v for v in V if v["called"]]; H = [v for v in C if v["hard"]]; W1 = [v for v in V if v["window"] == "W1" and v["set"] == "CC"]
acc = lambda L, f: (sum(f(v) for v in L), len(L))
out["HE1a"] = dict(right=acc(C, lambda v: v["right"]), need=math.ceil(0.9 * len(C)) if C else None)
out["HE1b"] = dict(right=acc(H, lambda v: v["right"]), need=math.ceil(0.8 * len(H)) if H else None)
out["HE1c"] = dict(platform=acc(W1, lambda v: v["measured"] == "platform"))
for name, L in (("called", C), ("hard", H)):
    out[f"baselines_{name}"] = {b: acc(L, lambda v, b=b: v["baselines_right"][b]) for b in ("copy_V100", "feller", "cc_method")}
out["HE1a"]["holds"] = bool(C) and out["HE1a"]["right"][0] >= out["HE1a"]["need"]
out["HE1b"]["holds"] = bool(H) and out["HE1b"]["right"][0] >= out["HE1b"]["need"]
out["HE1c"]["holds"] = bool(W1) and out["HE1c"]["platform"][0] == len(W1)
os.makedirs(os.path.join(RES, "analysis_e1_v12"), exist_ok=True)
json.dump(out, open(os.path.join(RES, "analysis_e1_v12", "e1.json"), "w"), indent=1)
L = ["# E1 results (addendum v0.12)", "", f"HE1a: {out['HE1a']['right'][0]}/{out['HE1a']['right'][1]} called verdicts right (need {out['HE1a']['need']}): {'holds' if out['HE1a']['holds'] else 'fails'}",
     f"HE1b: {out['HE1b']['right'][0]}/{out['HE1b']['right'][1]} hard verdicts right (need {out['HE1b']['need']}): {'holds' if out['HE1b']['holds'] else 'fails'}",
     f"HE1c: W1 CC measured 'platform' at {out['HE1c']['platform'][0]}/{out['HE1c']['platform'][1]}: {'holds' if out['HE1c']['holds'] else 'fails'}",
     "Baselines on the called / hard verdicts: " + "; ".join(f"{b} {out['baselines_called'][b][0]}/{out['baselines_called'][b][1]} / {out['baselines_hard'][b][0]}/{out['baselines_hard'][b][1]}" for b in out["baselines_called"]),
     "", "| Window | Case | Target | Set | M | kG pred | kG meas | predicted | called | measured | right |", "|---|---|---|---|---|---|---|---|---|---|---|"]
for v in V:
    L.append(f"| {v['window']} | {v['case']} | {v['target']} | {v['set']} | {v['M']:.2f} | {v['kG_pred']:.1f} | {v['kG_meas']:.1f} | {v['predicted']} | {int(v['called'])} | {v['measured']} | {int(v['right'])} |")
if out["missing"]:
    L += ["", "Missing: " + "; ".join(out["missing"])]
open(os.path.join(RES, "analysis_e1_v12", "e1.md"), "w").write("\n".join(L) + "\n")
print("\n".join(L[:6]))
