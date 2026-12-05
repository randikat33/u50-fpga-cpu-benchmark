#!/usr/bin/env python3
"""e2_predict_v12.py - experiment E2 of addendum v0.12: a scheduler that measures before it trusts. Written before any
E2 run. The registered v0.11 model (calib_model_v11.build on the registered v0.9 prediction; code unchanged) proposes
plans for four new batches; the plans, their predicted energies and the candidate lists are fixed here.

Batches (120 options each; options per case at 1% / 0.3% / 0.1%; new draws: book seed and class seeds below, set in
sched_model through SCHED_BOOK_SEED and SCHED_CLASS_SEED0; no option of these batches has run before):
  E2a  20 / 0 / 0   (like S)    book seed 20261205, class seeds from 20264000
  E2b  20 / 0 / 0   (like S)    book seed 20261206, class seeds from 20264100
  E2c  10 / 10 / 0  (like N3)   book seed 20261207, class seeds from 20264200
  E2d   6 / 12 / 2  (like N2)   book seed 20261208, class seeds from 20264300
Arms per batch:
  alone_gpu   every option on the V100 (its lower-energy method): the reference
  model_E     the v0.11 model's least-energy plan over the four devices (code and inputs unchanged)
  measured    measured selection. Candidates: for every non-empty set of devices, the model's least-energy plan using
              only those devices; plans are grouped by the set of devices they actually use; the 4 sets with the lowest
              predicted energy, other than the V100 alone, whose prediction is at most 1.25 x the V100 alone's, plus
              the V100 alone. Each candidate runs one pilot job (1 warm-up pass, window >= 60 s, >= 3 passes); the
              candidate with the lowest measured energy per pass is kept and runs the arm's 5 repeats.
Boundary: two servers (frodo + Supermicro sensors), energy per pass as registered (sched_model.measured_pass).
Output: results/predictions_v12/predictions_e2_v12.json and .md (+ .sha256)
    python3 scripts/e2_predict_v12.py
"""
import hashlib, itertools, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
BATCHES = {"E2a": ((20, 0, 0), 20261205, 20264000), "E2b": ((20, 0, 0), 20261206, 20264100),
           "E2c": ((10, 10, 0), 20261207, 20264200), "E2d": ((6, 12, 2), 20261208, 20264300)}
SHORT = ("E2a", "E2b")
N_CAND, CAND_MAX = 4, 1.25
SHA = lambda f: hashlib.sha256(open(f, "rb").read()).hexdigest()


def seeds(b):
    mix, bs, cs = BATCHES[b]
    os.environ["SCHED_BOOK_SEED"], os.environ["SCHED_CLASS_SEED0"] = str(bs), str(cs)
    return mix


def main():
    import sched_model as S
    import calib_model_v11 as CM
    p9 = CM.v09()
    M, cal = CM.build(p9)
    out = dict(addendum="0.12", experiment="E2", model="v0.11 (calib_model_v11.build on predictions_sched_v09.json)",
               batches={}, plans={}, predictions={}, candidates={},
               rules=dict(candidates=N_CAND, candidate_max_over_alone=CAND_MAX, pilot="1 warm-up pass, window >= 60 s, >= 3 passes",
                          arm_repeats=5, boundary="two servers, sensors (sched_model.measured_pass)"),
               hypotheses=dict(
                   HE2a="on every batch, the kept plan's energy per pass (median of 5 repeats) is at most 1.02 x the V100 alone's",
                   HE2b="on both short-option batches (E2a, E2b), the kept plan uses at most 0.95 x the V100 alone's energy per pass",
                   HE2c="the kept plan uses less energy per pass than the model-only plan (model_E) on at least 3 of the 4 batches"),
               reported=["pilot energy per batch and the number of passes after which measured selection breaks even with the V100 alone",
                         "wall energy per pass when the wall loggers run (descriptive, as E0)"])
    for b in BATCHES:
        mix = seeds(b)
        S.BOOK_SEED, S.CLASS_SEED0 = BATCHES[b][1], BATCHES[b][2]      # as sched_model reads them from the environment
        opts = S.book(mix)
        assert S.BOOK_SEED == BATCHES[b][1] and S.CLASS_SEED0 == BATCHES[b][2]
        alone = M.alone("gpu", opts)
        model = M.optimise(opts)
        best = {}
        for k in range(1, len(S.DEVICES) + 1):
            for sub in itertools.combinations(S.DEVICES, k):
                M.devices = tuple(sub)
                try:
                    p = M.optimise(opts)
                finally:
                    M.devices = S.DEVICES
                ev = M.evaluate(p, opts)
                used = tuple(d for d in S.DEVICES if ev["n"][d] > 0)
                if used not in best or ev["E"] < best[used][1]["E"] - 1e-12:
                    best[used] = (p, ev)
        Ea = M.evaluate(alone, opts)["E"]
        ranked = sorted(((u, pe) for u, pe in best.items() if u != ("gpu",)), key=lambda x: (x[1][1]["E"], x[0]))
        cands = [(u, pe) for u, pe in ranked if pe[1]["E"] <= CAND_MAX * Ea][:N_CAND]
        out["batches"][b] = dict(mix_per_case=dict(zip(("1%", "0.3%", "0.1%"), mix)), book_seed=BATCHES[b][1], class_seed0=BATCHES[b][2],
                                 options=len(opts), short=b in SHORT)
        named = {"alone_gpu": alone, "model_E": model}
        for i, (u, (p, ev)) in enumerate(cands, 1):
            named[f"cand{i}_{'+'.join(u)}"] = p
        out["candidates"][b] = ["alone_gpu"] + [k for k in named if k.startswith("cand")]
        out["candidates_excluded"] = out.get("candidates_excluded", {})
        out["candidates_excluded"][b] = [dict(devices="+".join(u), E_J=pe[1]["E"]) for u, pe in ranked if pe[1]["E"] > CAND_MAX * Ea][:6]
        for k, p in named.items():
            ev = M.evaluate(p, opts)
            out["plans"][f"{b}/{k}"] = S.plan_json(p)
            out["predictions"][f"{b}/{k}"] = dict(T_s=ev["T"], E_J=ev["E"], n=ev["n"], E_over_alone=ev["E"] / Ea)
    os.makedirs(os.path.join(S.RES, "predictions_v12"), exist_ok=True)
    jf = os.path.join(S.RES, "predictions_v12", "predictions_e2_v12.json")
    json.dump(out, open(jf, "w"), indent=1)
    L = ["# Addendum v0.12, experiment E2: plans and predicted energies (registered before any E2 run)", "",
         "| Batch | Plan | Devices used (options) | Predicted T per pass (ms) | Predicted E per pass (J) | E / V100 alone |", "|---|---|---|---|---|---|"]
    for key, v in out["predictions"].items():
        b, k = key.split("/")
        L.append(f"| {b} | {k} | {', '.join(f'{d} {n}' for d, n in v['n'].items() if n)} | {v['T_s'] * 1e3:.1f} | {v['E_J']:.2f} | {v['E_over_alone']:.3f} |")
    L += ["", "Candidates of measured selection per batch: " + "; ".join(f"{b}: {', '.join(c)}" for b, c in out["candidates"].items()), "",
          "Hypotheses: " + " ".join(f"{k}: {t}." for k, t in out["hypotheses"].items())]
    open(os.path.join(S.RES, "predictions_v12", "predictions_e2_v12.md"), "w").write("\n".join(L) + "\n")
    for f in ("predictions_e2_v12.json", "predictions_e2_v12.md"):
        p = os.path.join(S.RES, "predictions_v12", f)
        open(p + ".sha256", "w").write(f"{SHA(p)}  {f}\n")
    print("\n".join(L))
    print(f"\nprediction sha256 {SHA(jf)}")


if __name__ == "__main__":
    main()
