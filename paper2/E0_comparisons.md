# Paper 2, experiment E0 (wall-power check): comparisons fixed before any E0 run

Written on 4 December 2026, before any E0 measurement. Commit this file to the repository and note the commit hash and
push time before the first E0 session. E0 is a check of registered results, not a new hypothesis test; it changes no
registered result.

## What is measured
Wall power once a second from each server's BMC (`ipmitool dcmi power reading`, scripts/wall_logger.py) and, for the
RTX desktop, from a plug-in meter. Steady-state windows of at least 120 s (two-server plans: 300 s), 3 repeats, 30 s of
idle before each job, 10 minutes of idle at the start and the end of each session. The sensor boundaries (card rails,
RAPL, NVML) are recorded in the same windows by the unchanged harnesses.

## Quantities (per combination, median of 3 repeats)
- Wall energy per option = mean wall power in the window x window length / pricing runs in the window
  (two-server plans: frodo's wall plus the Supermicro's wall, per pass).
- Wall power above idle = mean wall power in the window minus the median idle wall power of the same session.
- Wall-to-boundary ratio = wall energy / energy at the paper's widest sensor boundary of the same machine
  (frodo: card + both packages + both DRAM; Supermicro: GPU + both packages + both DRAM; RTX: GPU + package).

## Comparisons (winner = lower energy per option)
| # | Comparison | Machine(s) | Kernels |
|---|---|---|---|
| C1 | card vs CPU-native code, 48 threads | frodo | I QE 320, P1 QE 8, I FT 20480 (near tie), A CV 250 |
| C2 | V100 vs card | Supermicro vs frodo (each machine's whole wall) | I QE 320, P1 QE 8, I FT 20480 |
| C3 | V100 alone vs V100 + time-optimal CPU split (f_cpu = 0.0213) | Supermicro | I FT 20480, 20,224,000 pairs |
| C4 | each plan vs the V100 alone, per pass (both servers' wall) | frodo + Supermicro | book S: v0.11 plan, v0.9 plan; book N3: v0.11 plan |
| C5 | RTX vs V100 and RTX vs card (each machine's whole wall) | RTX desktop | I QE 320, P1 QE 8 |

At the wall each machine is charged as a whole, so the sensor-side winner it is compared with is the winner at the
paper's widest sensor boundary of the same machine(s).

## Decision rule
- The meter's uncertainty is taken as 5% of a ratio (BMC readings are about one-second averages good to a few per cent).
- A comparison is **decided at the wall** when its wall energy ratio lies outside 0.95 to 1.05; otherwise it is a
  **tie at the wall** and is reported as such.
- **E0 agrees** if every comparison decided at the wall has the same winner as at the sensor boundary.
  A comparison decided at the wall with the other winner is reported as a reversal, with its margin.
- The near tie (C1, I FT) is expected to be a tie at the wall; it is reported, not scored.
- Nothing in E0 changes a registered result; disagreements are reported in the paper's limitations.
