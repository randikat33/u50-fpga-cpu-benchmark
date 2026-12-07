#!/usr/bin/env python3
"""e2_wall_v12.py - E2 (addendum v0.12) at the wall plug: exploratory, not registered (as E0's wall comparisons).
Per job of results/e2_summary.csv: mean wall power of frodo and the Supermicro (results/e2/wall_frodo.csv,
results/e2/wall_smc.csv; BMC DCMI at 1 Hz) over the job's measurement window (sched_result.json t_start..t_end),
times the time per pass. Needs the raw job folders (results/e2/<batch>/..., from e2_runs_v12.tar.xz).
A job needs wall samples for >= 80% of its window on both servers, else it has none.
Output: results/analysis_e2_v12/e2_wall_per_job.csv and a table on stdout.
    python3 scripts/e2_wall_v12.py
"""
import bisect, csv, json, os, statistics as st
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
R = os.path.join(ROOT, "results")


def wall(f):
    t, w = [], []
    for line in open(f):
        p = line.strip().split(",")
        try:
            t.append(float(p[0])); w.append(float(p[1]))
        except (ValueError, IndexError):
            pass
    return t, w


def mean_in(W, a, b):
    t, w = W
    v = w[bisect.bisect_left(t, a):bisect.bisect_right(t, b)]
    return sum(v) / len(v) if len(v) >= 0.8 * (b - a) else None


def main():
    WF, WS = wall(os.path.join(R, "e2", "wall_frodo.csv")), wall(os.path.join(R, "e2", "wall_smc.csv"))
    out = []
    for r in csv.DictReader(open(os.path.join(R, "e2_summary.csv"))):
        d = os.path.join(R, "e2", r["batch"], "pilot", r["plan"]) if r["kind"] == "pilot" else os.path.join(R, "e2", r["batch"], f"rep{r['rep']}", r["arm"])
        s = json.load(open(os.path.join(d, "sched_result.json")))
        pf, ps = mean_in(WF, s["t_start"], s["t_end"]), mean_in(WS, s["t_start"], s["t_end"])
        out.append(dict(r, dir=os.path.relpath(d, ROOT), t_start=s["t_start"], t_end=s["t_end"], P_wall_frodo_W=pf, P_wall_smc_W=ps,
                        E_wall_pass_J=(pf + ps) * float(r["T_pass_s"]) if pf and ps else None))
    od = os.path.join(R, "analysis_e2_v12"); os.makedirs(od, exist_ok=True)
    with open(os.path.join(od, "e2_wall_per_job.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
    print("batch | arm: sensor J/pass | wall J/pass (medians over the 5 repeats)")
    for b in sorted({x["batch"] for x in out}):
        m = {}
        for arm in ("alone_gpu", "model_E", "measured"):
            xs = [x for x in out if x["batch"] == b and x["kind"] == "arm" and x["arm"] == arm]
            m[arm] = (st.median(float(x["E_pass_J"]) for x in xs), st.median(x["E_wall_pass_J"] for x in xs))
        print(b, " ".join(f"{a} {s:.3f}|{wv:.2f}" for a, (s, wv) in m.items()),
              f"measured/alone wall {m['measured'][1] / m['alone_gpu'][1]:.3f}, model_E/alone wall {m['model_E'][1] / m['alone_gpu'][1]:.3f}")


if __name__ == "__main__":
    main()
