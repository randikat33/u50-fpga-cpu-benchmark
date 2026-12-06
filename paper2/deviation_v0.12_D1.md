# Addendum v0.12, deviation D1: the E1 RTX sessions run on a second, identical desktop (csetuf13)

Date: 6 December 2026. This note is committed **before any E1 run on csetuf13**. E1 runs already done on other machines when it was committed: session 1 on frodo (card and CPU-native, 320 of 320 jobs) and on the Supermicro (V100, 160 of 160 jobs).

## What changes

The registered RTX platform is the RTX 4070 Ti SUPER in csetuf04 (10.8.100.18), with an i7-13700 host. Its boundary is GPU + CPU package, and its Part B values are in the E1 lookup.

On 6 December csetuf04 was not quiet, and the registered guard (scripts/guard.py) paused the E1 RTX session before its first job, so no E1 job ran on csetuf04. The reasons:
- another user's login (a tmux session open since 3 December);
- another user's Kubernetes cluster in a container (kind, `idp-control-plane`);
- about 0.5 cores of other processes.

These belong to other people and were not stopped.

The two E1 RTX sessions therefore run on **csetuf13 (10.8.100.27)**. It has the same GPU model (RTX 4070 Ti SUPER, 285 W limit) and the same CPU (13th Gen Intel Core i7-13700, one socket).

| | csetuf04 (registered) | csetuf13 (stand-in) |
|---|---|---|
| GPU | RTX 4070 Ti SUPER | RTX 4070 Ti SUPER, UUID GPU-f82c6825-b07a-785d-2af9-d3dba0c3a800, VBIOS 95.03.45.80.26 |
| CPU | i7-13700 | i7-13700 |
| Driver | 580.196.07 | **595.112.07** |
| hs_gpu (registered Part B binary) | d994d172… | same file, copied (sha256 check OK) |
| hs_gpu_e1 | bb0b8fac… | same file, copied (`E1 INSTALL OK`, sha256 bb0b8fac…) |
| Python NVML | nvidia-ml-py | nvidia-ml-py 13.615.71 (installed 6 Dec) |

Everything else is unchanged:
- the code;
- the clock (locked at 2340 MHz);
- the blocking wait, the boundary and the guard;
- the queue (`e1_queue.py --machine rtx`);
- the seeds, the repeats, and two sessions on different days.

On csetuf13, five service containers (redis, redis-insight, mongodb, neo4j and open-webui) were stopped by the account holder for the measurements, and their restart policy was set to "no".

## Check that csetuf13 can stand in (done before this commit, after the acceptance rule was stated)

**The rule** was stated on 6 December before the run, but committed only here, after it. It is applied to the 29 steady-state runs of the registered Part B RTX queue:
- csetuf13's steady energy per path-step at GPU + package, divided by the mean of csetuf04's sessions 1 and 2, must have a median within **0.97–1.03**;
- no key may be outside **0.90–1.10**.

**The run:** `scripts/phase5_gpu_4060.py --session 3` on csetuf13, 6 December 2026, finishing 19:37 local time.
- 145 of 145 jobs; all ok; SM 2340 MHz; throttle 0.
- One guard pause of 67 s (fwupd), then resumed.

**Result: passes.**
- Ratio median **1.0173**, range 0.9696–1.0498; 0 of 29 keys outside 0.90–1.10.
- At GPU only: median 1.0151 (range 0.962–1.052).
- Time per run: ratio 1.0000 (0.9997–1.0001).
- For scale, csetuf04's own session 2 / session 1 has median 1.0014 and range 0.989–1.020.

**Files** (results/e1/rtx_standin_csetuf13/):

| File | SHA-256 |
|---|---|
| phase5g4060_summary_s3.csv | ce87e3c968d8897f9d236589a58d222a6eb83a64d9eb69fdc3b604f1127989e4 |
| phase5g4060_s3_events.log | 027657fbccc03df79a4c7b3d5d475929b377febb4c439753a4cc003bcd6ffb05 |
| comparison_csetuf13_vs_csetuf04.csv | 9eae128bfa604c2363315694078b46ebb3713fd8dd127e84241502e791e91012 |
| host_info_csetuf13.txt | 1203bca6f09a12fc71de64e757b0f47eb0bcd56e8a969ada75e5aec0fd2f744e |

## Analysis (fixed now, before any E1 RTX data)

1. **Primary:** E1 is analysed as registered (scripts/e1_analyse_v12.py), with csetuf13's E1 sessions as the platform "rtx".
2. **Sensitivity:** csetuf13's E1 energies are divided by **1.0173**, the median ratio above, which puts them on csetuf04's scale. The analysis is repeated. Any verdict that changes is reported.
3. The paper states this deviation, the driver difference and the comparison.

## Other events on 6 December (no data affected)

- **Supermicro:** the first start of E1 session 1 stopped at its state check before any job. The V100's application clock was 1065 MHz, not the default 1245. It was reset (`nvidia-smi -ac 877,1245`, then `-lgc 1245,1245`), and the session then ran 160 of 160 jobs at 1245 MHz.
- **csetuf04:** the E1 RTX session was started and stopped while the guard was still paused (0 jobs). The GPU clock was reset afterwards.
