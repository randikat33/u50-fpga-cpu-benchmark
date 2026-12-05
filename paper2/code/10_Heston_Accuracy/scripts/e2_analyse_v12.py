#!/usr/bin/env python3
"""e2_analyse_v12.py - analysis of E2 (addendum v0.12), as registered, from results/e2_summary.csv (e2_queue.py --summary):
per batch and arm, the median over the 5 repeats of the energy per pass at the two-server sensor boundary.
HE2a: measured / alone_gpu <= 1.02 on every batch. HE2b: measured / alone_gpu <= 0.95 on E2a and E2b.
HE2c: measured < model_E on at least 3 of the 4 batches; a batch whose kept plan is model_E's plan counts as not less.
Pilot cost: the pilots' energy above the V100-alone pilot's, summed over pilots as (E_pass,c - E_pass,alone) x passes_c,
and the break-even number of passes = pilot cost / (E_alone - E_measured) when E_measured < E_alone (else none).
Output: results/analysis_e2_v12/e2.json, e2.md
"""
import csv, json, os, statistics
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RES = os.path.join(ROOT, "results")
P = json.load(open(os.path.join(RES, "predictions_v12", "predictions_e2_v12.json")))
rows = list(csv.DictReader(open(os.path.join(RES, "e2_summary.csv"))))
out = dict(batches={})
for b in P["batches"]:
    arm = {a: [float(r["E_pass_J"]) for r in rows if r["batch"] == b and r["kind"] == "arm" and r["arm"] == a] for a in ("alone_gpu", "model_E", "measured")}
    pil = {r["plan"]: r for r in rows if r["batch"] == b and r["kind"] == "pilot"}
    kept = next((r["plan"] for r in rows if r["batch"] == b and r["kind"] == "arm" and r["arm"] == "measured"), None)
    if not all(arm.values()):
        continue
    m = {a: statistics.median(v) for a, v in arm.items()}
    cost = sum((float(r["E_pass_J"]) - float(pil["alone_gpu"]["E_pass_J"])) * float(r["passes"]) for c, r in pil.items() if c != "alone_gpu") if "alone_gpu" in pil else None
    gain = m["alone_gpu"] - m["measured"]
    out["batches"][b] = dict(kept=kept, E=m, reps={a: len(v) for a, v in arm.items()}, ratio_measured_alone=m["measured"] / m["alone_gpu"],
                             ratio_model_alone=m["model_E"] / m["alone_gpu"], measured_less_than_model=(kept != "model_E" and m["measured"] < m["model_E"]),
                             pilot_cost_J=cost, break_even_passes=(cost / gain if cost is not None and gain > 0 else None))
B = out["batches"]
out["HE2a"] = dict(holds=len(B) == 4 and all(v["ratio_measured_alone"] <= 1.02 for v in B.values()))
out["HE2b"] = dict(holds=all(b in B and B[b]["ratio_measured_alone"] <= 0.95 for b in ("E2a", "E2b")))
out["HE2c"] = dict(count=sum(v["measured_less_than_model"] for v in B.values()), holds=sum(v["measured_less_than_model"] for v in B.values()) >= 3)
os.makedirs(os.path.join(RES, "analysis_e2_v12"), exist_ok=True)
json.dump(out, open(os.path.join(RES, "analysis_e2_v12", "e2.json"), "w"), indent=1)
L = ["# E2 results (addendum v0.12)", "", "| Batch | kept | alone (J/pass) | model_E | measured | measured/alone | model/alone | pilot cost (J) | break-even passes |", "|---|---|---|---|---|---|---|---|---|"]
for b, v in B.items():
    L.append(f"| {b} | {v['kept']} | {v['E']['alone_gpu']:.3f} | {v['E']['model_E']:.3f} | {v['E']['measured']:.3f} | {v['ratio_measured_alone']:.3f} | {v['ratio_model_alone']:.3f} | "
             f"{v['pilot_cost_J'] if v['pilot_cost_J'] is None else round(v['pilot_cost_J'], 1)} | {v['break_even_passes'] if v['break_even_passes'] is None else round(v['break_even_passes'])} |")
L += ["", f"HE2a {'holds' if out['HE2a']['holds'] else 'fails'}; HE2b {'holds' if out['HE2b']['holds'] else 'fails'}; HE2c {out['HE2c']['count']}/4: {'holds' if out['HE2c']['holds'] else 'fails'}"]
open(os.path.join(RES, "analysis_e2_v12", "e2.md"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
