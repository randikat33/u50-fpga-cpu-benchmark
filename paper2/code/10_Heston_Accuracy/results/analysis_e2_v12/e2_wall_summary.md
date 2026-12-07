# E2 at the wall plug (exploratory, as in E0)

Wall power: BMC DCMI, 1 Hz, on both servers (frodo results/e2/wall_frodo.csv, Supermicro results/e2/wall_smc.csv). Per job: mean wall power of both servers over the job's measurement window (sched_result t_start to t_end) x time per pass. Registered measure stays the two-server sensor boundary.
Missing: E2a pilot alone_gpu (frodo's wall logger started ~2 min late). All 60 arm jobs have wall data.

| Batch | kept (sensor pilots) | alone J/pass (sensor / wall) | model_E | measured | measured/alone sensor / wall | model_E/alone sensor / wall |
|---|---|---|---|---|---|---|
| E2a | card+gpu | 4.402 / 9.02 | 4.757 / 8.43 | 3.705 / 7.48 | 0.842 / 0.830 | 1.081 / 0.934 |
| E2b | card+gpu | 4.398 / 9.02 | 4.847 / 8.59 | 3.683 / 7.42 | 0.837 / 0.823 | 1.102 / 0.953 |
| E2c | card+gpu | 7.887 / 15.35 | 8.326 / 15.92 | 7.246 / 13.93 | 0.919 / 0.908 | 1.056 / 1.037 |
| E2d | alone_gpu | 28.345 / 53.53 | 28.362 / 52.90 | 28.368 / 53.51 | 1.001 / 1.000 | 1.001 / 0.988 |

At the wall the same HE2a-c conditions hold (measured/alone <= 1.02 everywhere, <= 0.95 on E2a and E2b; measured < model_E on E2a-c).
Differences: the wall's fixed overhead favours faster plans, so model_E is below alone at the wall on E2a, E2b and E2d (above at the sensors); and selecting pilots at the wall would keep gpu+scpu on E2c (13.59 vs 13.95 J) and E2d (52.83 vs 53.24 J) instead of card+gpu / alone.
