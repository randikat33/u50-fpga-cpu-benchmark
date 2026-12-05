#!/usr/bin/env python3
"""e1_predict_v12.py - experiment E1 of addendum v0.12: choose the 16 new case-targets from the CPU screen and predict,
before any accelerator run on them, Proposition 2's verdict for four platform sets.

Inputs (all measured before v0.12; nothing measured on a new case with a card or GPU):
  results/e1/screen_settings.csv        the CPU screen (e1_screen.py; sha256 1e062266...): M, steps and pairs per target
  results/e1/E1_energy_per_path_step.csv  steady energy per path-step of Part B (e1_lookup.py), per platform, method, steps
Proposition 2 (paper Sect. 6.4; as predict_gpu_4070tis.prop2): for a platform set, e(p, m) at the method's own steps
(log-log interpolation in steps between measured points, none outside the measured range); best = least e with QE,
runner-up = next; kappa = e_best,QE / e_best,FT; G = e_runner,QE / e_best,QE. The method matters more than the
platform iff M > kappa G; the verdict is called iff M / (kappa G) lies outside [0.8, 1.25].
Platform sets: CC card + CPU-native; CCV card + CPU-native + V100; CCR card + CPU-native + RTX; VR V100 + RTX.

Selection (deterministic; each candidate case used at most once; windows filled in the order W3, W4, W2, W1):
  eligible  every e of the four platforms and both methods is inside the measured range
  W3 (7)    CCR called "platform" and CCV margin > 1 ("method"): the V100 set and the RTX set disagree.
            Rank by CCV margin, descending (per case its best target)
  W4 (2)    all four sets called "method". Rank by the smallest margin, descending
  W2 (3)    CC called "method", CCV and CCR called "platform". Rank by the smallest |ln margin| over the four, descending
  W1 (4)    CC called "platform". Rank by M, descending (closest to the planned M of 1.5-3)
Baselines the rule must beat (registered with the verdicts):
  copy_V100   the CCV verdict, for every set
  feller      "method" iff the Feller condition fails (2 kappa theta < eps^2)
  cc_method   "method" for CC (card against CPU); for the other sets, the CCV verdict
Output: results/predictions_v12/predictions_e1_v12.json and .md (+ .sha256)
    python3 scripts/e1_predict_v12.py
"""
import csv, hashlib, json, math, os, sys
from math import comb

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RES = os.path.join(ROOT, "results")
SCREEN = os.path.join(RES, "e1", "screen_settings.csv")
LOOKUP = os.path.join(RES, "e1", "E1_energy_per_path_step.csv")
OUT = os.path.join(RES, "predictions_v12")
SETS = {"CC": ("card", "cpu"), "CCV": ("card", "cpu", "v100"), "CCR": ("card", "cpu", "rtx"), "VR": ("v100", "rtx")}
CALL = 1.25
QUOTA = (("W3", 7), ("W4", 2), ("W2", 3), ("W1", 4))
SHA = lambda f: hashlib.sha256(open(f, "rb").read()).hexdigest()


def lookup():
    tab = {}
    for r in csv.DictReader(open(LOOKUP)):
        tab.setdefault((r["platform"], r["scheme"]), []).append((int(r["steps"]), float(r["nJ_per_path_step"])))
    return {k: sorted(v) for k, v in tab.items()}


def e_at(tab, p, sc, steps):
    xs = tab[(p, sc)]
    if steps < xs[0][0] or steps > xs[-1][0]:
        return None
    for (s0, e0), (s1, e1) in zip(xs, xs[1:]):
        if s0 <= steps <= s1:
            a = (math.log(steps) - math.log(s0)) / (math.log(s1) - math.log(s0))
            return math.exp(math.log(e0) + a * (math.log(e1) - math.log(e0)))
    return xs[-1][1] if steps == xs[-1][0] else None


def evaluate(tab, row):
    M = float(row["M"]); sf, sq = int(row["ft_steps"]), int(row["qe_steps"])
    out = dict(case=row["case"], target=row["target"], M=M, ft_steps=sf, qe_steps=sq, ft_pairs=int(row["ft_pairs"]), qe_pairs=int(row["qe_pairs"]),
               feller_ratio=float(row["feller"]), T=int(row["T"]), sets={})
    for k, ps in SETS.items():
        E = {(p, m): e_at(tab, p, m, sf if m == "ft" else sq) for p in ps for m in ("ft", "qe")}
        if any(v is None for v in E.values()):
            return None
        bp = min(ps, key=lambda p: E[(p, "qe")])
        rp = min((p for p in ps if p != bp), key=lambda p: E[(p, "qe")])
        kap, G = E[(bp, "qe")] / E[(bp, "ft")], E[(rp, "qe")] / E[(bp, "qe")]
        mg = M / (kap * G)
        out["sets"][k] = dict(best=bp, runner_up=rp, kappa=kap, G=G, kG=kap * G, margin=mg, verdict="method" if mg > 1 else "platform",
                              called=not (1 / CALL <= mg <= CALL), e_nJ={f"{p}_{m}": E[(p, m)] for (p, m) in E})
    return out


def window_ok(w, x):
    s = x["sets"]
    c = lambda k, v: s[k]["called"] and s[k]["verdict"] == v
    if w == "W3":
        return c("CCR", "platform") and s["CCV"]["margin"] > 1
    if w == "W4":
        return all(c(k, "method") for k in SETS)
    if w == "W2":
        return c("CC", "method") and c("CCV", "platform") and c("CCR", "platform")
    if w == "W1":
        return c("CC", "platform")


def rank(w, x):
    s = x["sets"]
    if w == "W3":
        return s["CCV"]["margin"]
    if w == "W4":
        return min(v["margin"] for v in s.values())
    if w == "W2":
        return min(abs(math.log(v["margin"])) for v in s.values())
    return x["M"]


def main():
    tab = lookup()
    rows = [r for r in csv.DictReader(open(SCREEN)) if r.get("M")]
    ev = [x for x in (evaluate(tab, r) for r in rows) if x]
    chosen, used = [], set()
    for w, n in QUOTA:
        best = {}
        for x in ev:
            if x["case"] in used or not window_ok(w, x):
                continue
            if x["case"] not in best or rank(w, x) > rank(w, best[x["case"]]):
                best[x["case"]] = x
        pick = sorted(best.values(), key=lambda x: (-rank(w, x), x["case"]))[:n]
        if len(pick) < n:
            sys.exit(f"window {w}: only {len(pick)} of {n} case-targets")
        for x in pick:
            x["window"] = w
            used.add(x["case"])
            chosen.append(x)
    # verdicts, baselines, disagreements
    verdicts = []
    for x in chosen:
        for k, s in x["sets"].items():
            base = dict(copy_V100=x["sets"]["CCV"]["verdict"], feller="method" if x["feller_ratio"] < 1 else "platform",
                        cc_method="method" if k == "CC" else x["sets"]["CCV"]["verdict"])
            verdicts.append(dict(case=x["case"], target=x["target"], window=x["window"], set=k, M=x["M"], kG=s["kG"], margin=s["margin"],
                                 predicted=s["verdict"], called=s["called"], baselines=base,
                                 disagrees_with=[b for b, v in base.items() if v != s["verdict"]]))
    called = [v for v in verdicts if v["called"]]
    hard = [v for v in called if v["disagrees_with"]]
    n_hard = len(hard)
    k_need = math.ceil(0.8 * n_hard)
    p_coin = sum(comb(n_hard, j) for j in range(k_need, n_hard + 1)) / 2 ** n_hard if n_hard else float("nan")
    # the 32 kernels to measure (steady pairs per machine: scripts/e1_queue.py, as Part B)
    meas = [dict(case=x["case"], target=x["target"], scheme=m, steps=x[f"{m}_steps"], pairs_setting=x[f"{m}_pairs"]) for x in chosen for m in ("ft", "qe")]
    pred = dict(addendum="0.12", experiment="E1", inputs_sha256={"screen_settings.csv": SHA(SCREEN), "E1_energy_per_path_step.csv": SHA(LOOKUP)},
                call_band=[1 / CALL, CALL], platform_sets={k: list(v) for k, v in SETS.items()}, case_targets=chosen, verdicts=verdicts,
                measurement=meas,
                hypotheses=dict(
                    HE1a=dict(text="Proposition 2 is right on at least 90% of the called verdicts over the four platform sets",
                              called=len(called), need=math.ceil(0.9 * len(called))),
                    HE1b=dict(text="on the called verdicts that disagree with at least one baseline, the rule is right on at least 80%",
                              n=n_hard, need=k_need, p_value_coin=p_coin),
                    HE1c=dict(text="in W1 the card-CPU (CC) verdict is 'platform' at every case-target",
                              n=sum(1 for x in chosen if x["window"] == "W1"))))
    os.makedirs(OUT, exist_ok=True)
    jf = os.path.join(OUT, "predictions_e1_v12.json")
    json.dump(pred, open(jf, "w"), indent=1)
    L = ["# Addendum v0.12, experiment E1: predicted verdicts (registered before any accelerator run on these cases)", "",
         f"Inputs: screen_settings.csv sha256 `{SHA(SCREEN)}`; E1_energy_per_path_step.csv sha256 `{SHA(LOOKUP)}`.", "",
         "| Window | Case | Target | T | Feller | M | FT steps | QE steps | CC kG | CCV kG | CCR kG | VR kG | CC | CCV | CCR | VR |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for x in chosen:
        s = x["sets"]
        f = lambda k: f"{s[k]['verdict'][0].upper()}{'' if s[k]['called'] else ' (not called)'}"
        L.append(f"| {x['window']} | {x['case']} | {x['target']} | {x['T']} | {x['feller_ratio']:.2f} | {x['M']:.2f} | {x['ft_steps']} | {x['qe_steps']} | "
                 + " | ".join(f"{s[k]['kG']:.1f}" for k in SETS) + " | " + " | ".join(f(k) for k in SETS) + " |")
    L += ["", "M: method matters more; P: platform matters more.", "",
          f"Called verdicts: {len(called)} of {len(verdicts)}. Called verdicts that disagree with at least one baseline: {n_hard} "
          f"(HE1b needs {k_need}; a coin toss gets {k_need} or more with probability {p_coin:.4f}).",
          "Baselines: copy_V100 (the CCV verdict), feller (method iff Feller fails), cc_method (method for CC, else CCV)."]
    open(os.path.join(OUT, "predictions_e1_v12.md"), "w").write("\n".join(L) + "\n")
    for f in ("predictions_e1_v12.json", "predictions_e1_v12.md"):
        p = os.path.join(OUT, f)
        open(p + ".sha256", "w").write(f"{SHA(p)}  {f}\n")
    print("\n".join(L))
    print(f"\nprediction sha256 {SHA(jf)}")


if __name__ == "__main__":
    main()
