# Paper 2 protocol, addendum v0.12: a demanding test of Proposition 2 (E1) and a scheduler that measures before it trusts (E2)

**Authors:** Randika T. P. G. Pathiranage, Dasuni Hewawasam (University of Moratuwa)
**Date:** 5 December 2026
**Registers:** before any accelerator run on the E1 cases and before any E2 run. It goes on GitHub (this file, the code, the screen data and the two prediction files, with SHA-256) and as a new version (v9) of the Zenodo record "Paper 2: registered protocols and predictions". Nothing registered earlier changes.

**Predictions:**
- E1: `results/predictions_v12/predictions_e1_v12.json`, SHA-256 `fa3477a1f40b06645bcc76a57120b51d45fea19e279745a55cb0252d25aeabf6`.
- E2: `results/predictions_v12/predictions_e2_v12.json`, SHA-256 `9c54dc143c22863b9fd33dcfb5e1557fb6bf60b90b40ff17b20247ff0e189c73`.

---

## 1. Why

The paper has two weaknesses that this addendum tests.

- **The test of Proposition 2 (method or platform, M > κG) on the RTX card was not demanding.** No measured case had a work ratio M between the V100 set's threshold (κG ≈ 17–22) and the RTX set's (≈ 30–37). The RTX set's verdicts therefore equalled the V100 set's in all 18 pairs, and copying the V100 would have scored as well as the rule. E1 places new cases in that window and in the region below every threshold, where the rule gives verdicts that no copying rule or simple heuristic gives.
- **No scheduler beat the V100 alone (v0.9–v0.11).** The chosen mixed plans were the worst predicted, because the model's errors grew with the predicted saving. E2 tests the obvious fix: let the model propose a few plans, measure each briefly, and keep the measured best.

## 2. What was measured before this registration (disclosed)

### 2.1 E0, the wall-power check (4 December 2026)
E0 was descriptive and changes no registered result. Its comparisons and decision rule were written down before it ran (`E0_comparisons.md`).
- **Runs:**
  - frodo: card and CPU-native, 24 jobs;
  - the Supermicro: the V100 and its CPU split, 18 jobs;
  - both servers: the registered v0.9 and v0.11 plans on books S and N3, 15 jobs.
- **Results:** 8 comparisons kept their winner at the wall, 2 reversed and 1 was a tie at the wall.
  - Reversal 1: card vs CPU-native on P1 QE.
  - Reversal 2: the v0.11 plan vs the V100 alone on book S, borderline at 0.946.
  - Tie: the v0.11 plan on N3.
- **Wall vs sensors:** frodo 122 W + 1.07 × sensors; the Supermicro 92 W + 1.06 × sensors.
- **Relation to this addendum:** E0 used only registered cases and books, no E1 case and no E2 batch. Its S and N3 runs were seen before E2 was designed (§4.4).

### 2.2 The E1 CPU screen (5 December 2026)
The screen ran on the CPU only: the float model, bit-identical to the card (`scripts/e1_screen.py`), on 33 candidate cases. No card or GPU run of any candidate case exists.

It ran first in the authors' sandbox and then on frodo (5 Dec, finished 07:36 UTC). The two runs gave byte-identical results: `results/e1/screen_settings.csv` SHA-256 `1e062266539a02fb9c96ec46e4611006b7e33f80ecc20fdd750a47eaa9568bd9`. The moments are exact integer sums and the batch sizes do not depend on the machine.

### 2.3 Lookups used for the predictions
The E1 lookup is `results/e1/E1_energy_per_path_step.csv`, SHA-256 `10edb57c15b609a789c71fa33c13e66c139708d96cf0c842bf75b4c0c1fbf321`, built by `scripts/e1_lookup.py` from Part B's registered steady-state results:
- phase 6 sessions 1–2 (card; CPU-native, 48 threads);
- phase 5 GPU sessions 1–2 (V100, block);
- the RTX sessions 1–2.

The E2 plans come from the registered v0.11 model, with its code and inputs unchanged.

## 3. E1: a demanding test of Proposition 2

### 3.1 New cases and the screen
**Cases.** All are single-asset European calls under Heston: S0 = 100, strikes 70, 100, 140, with integer maturity T. Each strike is priced from its call or put payoff, whichever had the smaller pair variance in a QE pilot of 2^18 pairs at 8 steps per year (the v0.4 rule).

**Reference prices** come from two semi-closed forms:
- Heston's two-probability form with the "little trap" characteristic function;
- Lewis's single integral.

They agree to < 1e-7 for every candidate (`scripts/heston_ref.py`), and reproduce Cases I, II, III and P1 to ≤ 5e-7. Parameters and references are in `results/e1/candidates_e1.csv` (SHA-256 `18d04428…`).

**Screen.** For each case, scheme and step on the grid 2^k ∪ 3·2^k steps per year (FT 1–4096, QE 1–192), the float model (AVX-512 code, identical moments to the scalar model) runs consecutive pair ranges of one seed per case (2026500 + index). It runs until every strike has SE ≤ (smallest target × ATM price) / 5 or |bias| ≥ 10 SE.

**Settings** use the paper's empirical rule, as `fit_bias.py`:
- the coarsest grid step with |b_k| + 2 SE_k ≤ ε/√2 at all three strikes;
- N = 2σ²/ε², where σ² is the largest variance of one antithetic pair average;
- W = 2 N M.

The work ratio is M = W_FT / W_QE. The rule reproduces the registered P1 settings: steps 8/16/64 and 1/4/8; M 8.69/4.29/8.21 against the registered 8.70/4.28/8.21.

**Grid.** The finer grid 3·2^k is added to the registered 2^k grid. With 2^k alone, M takes values near powers of two, which cannot fall in the window 18–28.

### 3.2 Proposition 2 and the thresholds
As in the paper (Section 6.4; `predict_gpu_4070tis.prop2`), for a platform set:
- e(p, m) is the steady energy per path-step at the method's own steps, at the primary boundary:
  - card: card + socket 0, registered host wait;
  - CPU-native: 48 threads, socket 0;
  - V100: GPU + socket 1, block;
  - RTX: GPU + package.
- The best platform is the one with the least e with QE; the runner-up is the next.
- κ = e_best,QE / e_best,FT; G = e_runner,QE / e_best,QE.
- **The method matters more than the platform iff M > κG.**
- A verdict is **called** iff M/κG lies outside [0.8, 1.25].

**Platform sets:**
- CC: card + CPU-native;
- CCV: card + CPU-native + V100;
- CCR: card + CPU-native + RTX;
- VR: V100 + RTX.

**Prediction.** e is predicted from the lookup at the case-target's steps, by log-log interpolation between measured steps. A case-target is eligible only if all eight e lie inside the measured range (FT 8–30720 steps, RTX FT up to 20480; QE 1–320). M is fixed by the screen.

### 3.3 Selection of the 16 case-targets (deterministic; `scripts/e1_predict_v12.py`)
Each candidate case is used at most once. Windows are filled in the order W3, W4, W2, W1:

| Window | n | Condition | Ranking (per case its best target) |
|---|---|---|---|
| W3 | 7 | CCR called "platform" and CCV margin > 1 | CCV margin, descending |
| W4 | 2 | all four sets called "method" | smallest margin, descending |
| W2 | 3 | CC called "method"; CCV and CCR called "platform" | smallest \|ln margin\|, descending |
| W1 | 4 | CC called "platform" | M, descending |

The selected case-targets and their predicted verdicts:

| Window | Case | Target | T | Feller | M | FT steps | QE steps | CC kG | CCV kG | CCR kG | VR kG | CC | CCV | CCR | VR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| W3 | D5 | 1% | 3 | 0.12 | 29.55 | 192 | 6 | 3.2 | 22.0 | 37.5 | 3.7 | M | M | P | M |
| W3 | D4 | 0.3% | 4 | 0.22 | 26.27 | 384 | 16 | 3.7 | 19.8 | 33.7 | 3.6 | M | M | P | M |
| W3 | D7 | 0.4% | 3 | 0.27 | 25.09 | 288 | 12 | 3.4 | 20.4 | 34.7 | 3.5 | M | M (not called) | P | M |
| W3 | D6 | 0.4% | 5 | 0.17 | 23.77 | 480 | 20 | 3.9 | 19.3 | 32.9 | 3.6 | M | M (not called) | P | M |
| W3 | B4 | 0.3% | 3 | 0.28 | 24.96 | 192 | 9 | 3.2 | 21.0 | 35.7 | 3.5 | M | M (not called) | P | M |
| W3 | D1 | 0.7% | 4 | 0.20 | 25.08 | 192 | 8 | 3.1 | 21.3 | 36.2 | 3.5 | M | M (not called) | P | M |
| W3 | D8 | 1% | 4 | 0.16 | 24.98 | 192 | 8 | 3.1 | 21.3 | 36.2 | 3.5 | M | M (not called) | P | M |
| W4 | C3 | 0.5% | 6 | 0.04 | 95.47 | 4608 | 48 | 3.7 | 17.5 | 30.4 | 3.4 | M | M | M | M |
| W4 | C1 | 0.5% | 5 | 0.04 | 86.13 | 2560 | 30 | 3.9 | 18.6 | 31.9 | 3.5 | M | M | M | M |
| W2 | B5 | 0.5% | 2 | 0.55 | 8.46 | 48 | 6 | 3.2 | 20.9 | 34.0 | 3.4 | M | P | P | M |
| W2 | B7 | 1% | 5 | 0.18 | 10.85 | 160 | 15 | 3.7 | 19.8 | 33.6 | 3.5 | M | P | P | M |
| W2 | B3 | 1% | 5 | 0.20 | 12.48 | 120 | 10 | 3.3 | 20.5 | 34.8 | 3.5 | M | P | P | M |
| W1 | A1 | 0.5% | 1 | 4.00 | 2.69 | 8 | 3 | 3.4 | 20.3 | 21.8 | 2.3 | P | P | P | M (not called) |
| W1 | A4 | 0.5% | 2 | 4.00 | 2.13 | 8 | 4 | 3.0 | 17.6 | 18.9 | 1.8 | P | P | P | M (not called) |
| W1 | E2 | 0.4% | 3 | 2.56 | 1.38 | 12 | 12 | 3.2 | 16.7 | 20.8 | 2.1 | P | P | P | P |
| W1 | E6 | 0.4% | 3 | 3.00 | 1.22 | 9 | 9 | 2.8 | 16.3 | 18.3 | 1.8 | P | P | P | P |

M: method matters more; P: platform matters more. Margins and κ, G per set are in the prediction file.

The W3 window is narrow: κG_CCR / κG_CCV ≈ 1.65. Five of the seven W3 CCV verdicts are therefore not called; the RTX set's "platform" verdicts are all called.

### 3.4 Baselines
For every verdict, three baselines are registered:
- **copy_V100:** the CCV verdict, for every set;
- **feller:** "method" iff the Feller condition fails;
- **cc_method:** "method" for CC; the CCV verdict for the other sets.

### 3.5 Hypotheses
- **HE1a.** Proposition 2 is right on at least 90% of the called verdicts over the four platform sets: 57 called, so at least 52 must be right.
- **HE1b (the demanding part).** On the called verdicts that disagree with at least one baseline (23), the rule is right on at least 80% (19). A rule no better than a coin toss gets 19 or more of 23 right with probability 0.0013.
- **HE1c.** In W1 the card-CPU (CC) verdict is "platform" at all four case-targets: the platform matters more even between the card and the CPU, a verdict the study has never seen.

**Descriptive:**
- predicted vs measured κG per set;
- the seven uncalled verdicts;
- each baseline's accuracy on the same verdicts.

### 3.6 Measurement
The 32 kernels (16 case-targets × FT and QE, at the registered steps) run on four platforms: frodo card, frodo CPU-native (48 threads), V100, RTX.

**Protocol (each machine's registered harness, unchanged):**
- steady clock: ≥ 3 s warm-up, timed window ≥ 10 s;
- 5 repeats per session, interleaved; two sessions on different days per machine;
- seeds 20263100 + 100·session + repeat;
- quietness and repeat rules as Part B;
- pairs per run max(N, W/(2M)), rounded up to 256, with W = 1e10 path-steps on frodo and 1e11 on the GPUs (as Part B's steady states).

`scripts/e1_queue.py` runs one machine and session per call.

**Separate E1 binaries.** These are built with `e1.mk` from the same sources and flags: `hq_fpga_e1`, `hq_native_e1`, and `hs_gpu_e1` (sm_70 for the V100, sm_89 for the RTX). The only source change is the case table:
- `common/hq_model.hpp`, SHA-256 e9ded4f8…, was f2724824…;
- `gpu/hs_gpu_host.hpp`, SHA-256 447f2e59…, was 7e030bab….

Both can read the E1 cases from `results/e1/cases_e1.csv`. The registered cases are unchanged and never read from the file. The registered binaries are not rebuilt; frodo's `hq_cpu` was rebuilt for the screen, with identical moments for all registered cases.

**Card kernels are unchanged:** they take the case's parameters at run time.

`scripts/e1_install.sh` checks, before any timed run:
1. the E1 binaries give the registered binaries' results on P1, FT and QE (card moments, CPU-native prices, GPU prices);
2. on every E1 kernel, the card's moments equal the CPU float model's, bit for bit (65,536 pairs);
3. every E1 kernel runs on the GPUs with ok = 1.

### 3.7 Analysis (`scripts/e1_analyse_v12.py`)
- Measured e per platform, method and case-target is the median of the two sessions' medians.
- κ, G, the best platform and the runner-up are recomputed from the measured e. The measured verdict is "method" iff M > κG_measured.
- HE1a–HE1c are scored on the registered called verdicts.
- If a machine cannot run its two sessions, its verdicts are reported as not tested and are not counted.

## 4. E2: a scheduler that measures before it trusts

### 4.1 Batches
There are four new batches of 120 options. Options per case are at 1% / 0.3% / 0.1%, for the six cases. Each batch has its own book seed and class seeds, passed to `sched_model.book` through `SCHED_BOOK_SEED` and `SCHED_CLASS_SEED0` (the only change to `sched_model.py`; unset means the registered seeds):

| Batch | Composition | Book seed | Class seeds from |
|---|---|---|---|
| E2a | 20 / 0 / 0 (like S) | 20261205 | 20264000 |
| E2b | 20 / 0 / 0 (like S) | 20261206 | 20264100 |
| E2c | 10 / 10 / 0 (like N3) | 20261207 | 20264200 |
| E2d | 6 / 12 / 2 (like N2) | 20261208 | 20264300 |

The compositions repeat those of books S, N3 and N2, so the model proposes the same plans as for those books. What is new is the draws and the measured selection.

### 4.2 Arms
- **alone_gpu:** every option on the V100.
- **model_E:** the v0.11 model's least-energy plan, with code and inputs unchanged.
- **measured:** measured selection.
  - Candidates: for every non-empty set of devices, the model's least-energy plan using only those devices. Plans are grouped by the devices they actually use. The 4 groups with the lowest predicted energy are taken, excluding the V100 alone and any group predicted above 1.25 × the V100 alone's energy; the V100 alone is added.
  - Each candidate runs one pilot job, in the registered order. The candidate with the lowest measured energy per pass is kept (ties go to the first) and runs the arm's repeats.

Candidates per batch:
- E2a and E2b: V100 alone; card + frodo CPU + V100 (= model_E); frodo CPU + V100; card + V100.
- E2c: V100 alone; frodo CPU + V100 (= model_E); card + V100; V100 + Supermicro CPU.
- E2d: V100 alone; frodo CPU + V100 (= model_E); V100 + Supermicro CPU.

Plans and predicted energies are in the prediction file.

### 4.3 Procedure (`scripts/e2_queue.py`, on frodo; the v0.9 agent on the Supermicro)
The per-job procedure is v0.11's (`sched_queue_v11t.py`), unchanged:
- `sched_run.py` inside `common/run_measured.py`, with 1 warm-up pass and a window of at least 60 s and 3 passes;
- before each job, the quietness wait and 20 s of idle;
- a job is repeated, up to 5 tries, on other users' load, a GPU clock off 1245 ± 12.5 MHz, or a failed option.

**Per batch:**
1. the pilots;
2. 5 repeats of the three arms, with the arm order rotated by the repeat.

Energy per pass is measured at the two-server sensor boundary (`sched_model.measured_pass`). If the wall loggers run (as in E0), wall energy is reported as descriptive.

### 4.4 What was seen before (disclosed)
- v0.11 measured book S: model_E 4.84 J and plan_v09 3.89 J against the V100 alone's 4.44 J. On N3, model_E used 5% more than the V100 alone. E0 repeated these.
- The plan of v0.9 is not a candidate here. The candidates come only from the v0.11 model, as designed before E0.

### 4.5 Hypotheses
- **HE2a.** On every batch, the kept plan's energy per pass (median of 5 repeats) is at most 1.02 × the V100 alone's: it never loses by more than noise.
- **HE2b.** On both short-option batches (E2a, E2b), the kept plan uses at most 0.95 × the V100 alone's energy.
- **HE2c.** The kept plan uses less energy than the model-only plan on at least 3 of the 4 batches. A batch whose kept plan is model_E's own plan counts as not less.

**Reported:**
- the pilots' energy above the V100-alone pilot;
- the number of passes after which measured selection breaks even with the V100 alone;
- the model's prediction error on every candidate.

**Not run (dropped from the plan):** the optional model with pairwise co-run terms (arm 4, HE2d).

### 4.6 Analysis
`scripts/e2_analyse_v12.py` scores HE2a–HE2c from `results/e2_summary.csv` as defined above.

## 5. Changes and deviations from earlier versions
1. **`common/hq_model.hpp` and `gpu/hs_gpu_host.hpp`** can read further cases from a file. The registered cases are unchanged, as checked (§3.6).
2. **`scripts/sched_model.py`** can take its book seed and class seeds from the environment; unset, nothing changes.
3. **New scripts:**
   - heston_ref.py, e1_make_candidates.py, e1_screen.py, e1_check.sh;
   - e1_lookup.py, e1_predict_v12.py, e1_install.sh, e1_queue.py, e1_analyse_v12.py;
   - e2_predict_v12.py, e2_queue.py, e2_analyse_v12.py;
   - e1.mk.
4. **The grid 3·2^k** is used for the E1 cases only. The registered cases keep their settings.

## 6. Code and inputs registered
See `protocol_v0.12_code.sha256` (one SHA-256 per file) and the GitHub commit.
