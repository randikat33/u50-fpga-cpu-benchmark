# Paper 2: results of addendum v0.12 (E0, E1, E2)

This commit adds the measurements and analyses of the experiments registered in addendum v0.12, together with the E0 wall-power check. The code paths below are relative to `paper2/code/10_Heston_Accuracy/`.

**Registration**

| What | GitHub commit | Zenodo |
|---|---|---|
| Protocol v0.12 | bd5c746c51ef1ebe3b6164bfb4a1811a7865ccd8, 2026-12-05T09:01:12Z | version 9 of the registrations record, 10.5281/zenodo.24857882 |
| Deviation D1 (csetuf13 as the RTX platform) | bd6d66474e8e7b3e26f4b85b8ee283d822c0c34f, 2026-12-06T14:23:51Z, before any E1 run on csetuf13 | — |

Hashes:
- protocol_v0.12.md: 6c1b8b5ac491548f…
- predictions_e1_v12.json: fa3477a1f40b0664…
- predictions_e2_v12.json: 9c54dc143c22863b…

## E1: Proposition 2 (method or platform, M > κG) on 16 new case-targets

**Runs.** Two sessions on different days on three machines. In each session every one of the 32 kernels ran 5 times per platform.

| Machine | Platforms | Session 1 | Session 2 |
|---|---|---|---|
| frodo | card, CPU-native | 2026-12-06 07:15–09:25 UTC | 2026-12-06 18:45–20:54 UTC (7 Dec 00:15–02:24 IST) |
| Supermicro | V100 | 2026-12-06 12:50 IST | 2026-12-07 11:21 IST |
| csetuf13 | RTX 4070 Ti SUPER, deviation D1 | 2026-12-06 19:55–20:47 IST | 2026-12-07 11:22–13:12 IST |

All 320 + 160 + 160 jobs per session were ok.

**Analysis:** scripts/e1_analyse_v12.py, as registered (sha256 7b7b45a4…). Outputs: results/analysis_e1_v12/e1.md and e1.json.

| Hypothesis | Result | Verdict |
|---|---|---|
| HE1a | 57 of 57 called verdicts right (needs 52) | **holds** |
| HE1b | 23 of 23 called verdicts that disagree with a baseline right (needs 19; a coin toss gets this with p = 0.0013) | **holds** |
| HE1c | W1 card–CPU verdict "platform" at 4 of 4 | **holds** |

**Baselines** (called / hard verdicts):

| Baseline | Called | Hard |
|---|---|---|
| copy_V100 | 44/57 | 10/23 |
| feller | 44/57 | 10/23 |
| cc_method | 43/57 | 9/23 |

**Other results**
- The 7 uncalled verdicts all went the predicted way.
- Measured against predicted κG: median 0.991, range 0.862–1.284.

**Sensitivity (D1, fixed before the E1 RTX runs).** csetuf13's energies were divided by 1.0173, its median ratio against csetuf04. No verdict changes. Output: results/analysis_e1_v12/sensitivity_rtx_scaled/.

**Session agreement** (session 2 / session 1 energy per path-step, 32 keys):

| Platform | Median | Range |
|---|---|---|
| card | 0.998 | 0.951–1.007 |
| CPU | 1.000 | 0.997–1.005 |
| V100 | 0.997 | 0.995–0.999 |
| RTX | 0.987 | 0.970–0.998 |

**Files**
- results/e1/e1_<machine>_summary_s<k>.csv, _s<k>_events.log, _s<k>.log;
- e1_binaries_<machine>.sha256;
- e1_runs_v12.tar.xz (every job folder);
- e1_s2_sameday_not_used.tar.xz (see the deviations).

## E2: measured plan selection on four new 120-option batches

**Run.** frodo with the Supermicro agent, 2026-12-07 07:51–09:58 UTC: 15 pilots and 60 arm jobs, no repeats.

**Analysis:** scripts/e2_analyse_v12.py, as registered (sha256 f078553e…). Outputs: results/analysis_e2_v12/e2.md and e2.json.

Energy per pass at the two-server sensor boundary, median of 5 repeats:

| Batch | Kept plan | alone_gpu | model_E | measured | measured/alone |
|---|---|---|---|---|---|
| E2a | card+gpu | 4.402 J | 4.757 J | 3.705 J | 0.842 |
| E2b | card+gpu | 4.398 J | 4.847 J | 3.683 J | 0.837 |
| E2c | card+gpu | 7.887 J | 8.326 J | 7.246 J | 0.919 |
| E2d | alone_gpu | 28.345 J | 28.362 J | 28.368 J | 1.001 |

**Hypotheses**
- **HE2a holds:** measured/alone ≤ 1.02 on every batch.
- **HE2b holds:** measured/alone ≤ 0.95 on E2a and E2b.
- **HE2c holds:** measured < model_E on 3 of 4 batches.

**Pilot cost against alone:** E2a 3250 J (break-even 4663 passes), E2b 2310 J (3227 passes), E2c −1807 J (the pilots used less energy than alone), E2d 348 J (no gain).

**At the wall plug** (exploratory, not registered; scripts/e2_wall_v12.py; results/analysis_e2_v12/e2_wall_summary.md and e2_wall_per_job.csv):
- measured/alone is 0.830, 0.823, 0.908 and 1.000.
- model_E/alone is 0.934, 0.953, 1.037 and 0.988.
- Wall data is missing for the E2a alone_gpu pilot only.

**Files**
- results/e2_summary.csv and results/e2_events.log;
- results/e2/e2.log, wall_frodo.csv, wall_smc.csv, sched_agent_e2.log;
- results/e2/<batch>/kept.json and rep<k>/*.plan.json;
- e2_runs_v12.tar.xz.part-* (every job folder, split into 4 parts of up to 45 MB; `cat e2_runs_v12.tar.xz.part-* > e2_runs_v12.tar.xz`, SHA-256 14f25ed211505f9c0d44eac1498858185ca963e2eeae7fb8074ec6bbf0e34310; unpack it in results/ before running scripts/e2_wall_v12.py).

## E0: wall-power check (4–5 December 2026; exploratory)

The comparisons were written in E0_comparisons.md before the runs, but committed only in bd5c746, after them (see the deviations).

**Fits of wall power against sensor power:**
- frodo: P_wall = 122.1 + 1.069 P_sensor (SD 1.8 W);
- Supermicro: P_wall = 92.2 + 1.064 P_sensor (SD 0.2 W).

**Comparisons decided at the wall** (rule: outside 0.95–1.05): 10 comparisons, of which 8 agree with the sensor boundary and 2 reverse.
- Card vs CPU on P1 QE: CPU/card is 0.912 at the wall and 1.135 at the sensors.
- Book S, v0.11 model_E vs V100 alone: 0.946 at the wall and 1.090 at the sensors.

There is also 1 tie at the wall: book N3 model_E, 1.031. The RTX comparison (C5) was not run, because there is no meter.

**Files:**
- results/analysis_e0/ (E0_summary_all_comparisons.csv and the per-part tables);
- scripts/e0_*.py and e0lib.py (the run kit, SHA-256 12cdc34d…) and the e0_*_analysis.py scripts;
- results/e0/e0_raw_v12.tar.xz (all raw E0 data as uploaded).

## Deviations and events

1. **D1: the RTX platform is csetuf13, not csetuf04.** csetuf04 was not quiet (another user's login, another user's Kubernetes container, about 0.5 cores of load), and no E1 job ran there. csetuf13 has the same GPU and CPU models but a different driver (595.112.07 against 580.196.07). It was checked against csetuf04's Part B steady runs before use: median 1.0173, range 0.970–1.050, which passes the stated 0.97–1.03 / 0.90–1.10 rule. The rule was stated before that run but committed after it. See paper2/deviation_v0.12_D1.md.
2. **Same-day session 2 runs, set aside unseen.** The session 2 runs below started on 6 December local time, the same day as session 1. Under a rule fixed before any session 2 number was looked at, they were set aside and session 2 was rerun in full on 7 December:
   - frodo, partial: started 17:34 UTC, 165 jobs;
   - Supermicro: 23:05–23:52 IST;
   - csetuf13: 23:05–23:57 IST.

   They are kept, not used, in e1_s2_sameday_not_used.tar.xz.
3. **Supermicro application clock.** At the first start of E1 session 1, the V100's application clock was 1065 MHz, set by someone else. The queue's state check stopped before any job; the clock was reset to 1245 MHz.
4. **frodo hang.** frodo hung after E1 session 2 had finished and was restarted through its BMC. No run was affected, and E2 then ran normally on the card.
5. **Guard pauses on csetuf13, session 2.** The account holder's own login paused the run twice: 51 min, then 6 min with one job set aside and redone. All jobs were run quiet.
6. **The RTX session 1 events log** starts with 4 guard-pause lines from the aborted attempt on csetuf04 (0 jobs), copied over with the project folder. csetuf13's part starts at 2026-12-06 19:55:17.
7. **E2 wall logger on frodo** started about 2 min late, after a sudo prompt in the background. The E2a alone_gpu pilot has no wall data. The sensor measure, which is the registered one, is complete.
8. **E0_comparisons.md** was in the E0 kit before the E0 runs, but was first committed to GitHub in bd5c746, after them.
9. **csetuf13 services.** Five service containers on csetuf13 (redis, redis-insight, mongodb, neo4j, open-webui) were stopped by the account holder for the RTX runs, with their restart policy set to "no".

## Checksums
paper2/RESULTS_CHECKSUMS_v12.sha256 lists the SHA-256 of every file in this commit.
