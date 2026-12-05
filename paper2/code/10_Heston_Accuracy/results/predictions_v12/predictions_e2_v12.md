# Addendum v0.12, experiment E2: plans and predicted energies (registered before any E2 run)

| Batch | Plan | Devices used (options) | Predicted T per pass (ms) | Predicted E per pass (J) | E / V100 alone |
|---|---|---|---|---|---|
| E2a | alone_gpu | gpu 120 | 18.9 | 4.27 | 1.000 |
| E2a | model_E | card 20, fcpu 20, gpu 80 | 12.9 | 3.28 | 0.768 |
| E2a | cand1_card+fcpu+gpu | card 20, fcpu 20, gpu 80 | 12.9 | 3.28 | 0.768 |
| E2a | cand2_fcpu+gpu | fcpu 20, gpu 100 | 15.4 | 3.69 | 0.865 |
| E2a | cand3_card+gpu | card 20, gpu 100 | 15.4 | 3.80 | 0.890 |
| E2b | alone_gpu | gpu 120 | 18.9 | 4.27 | 1.000 |
| E2b | model_E | card 20, fcpu 20, gpu 80 | 12.9 | 3.28 | 0.768 |
| E2b | cand1_card+fcpu+gpu | card 20, fcpu 20, gpu 80 | 12.9 | 3.28 | 0.768 |
| E2b | cand2_fcpu+gpu | fcpu 20, gpu 100 | 15.4 | 3.69 | 0.865 |
| E2b | cand3_card+gpu | card 20, gpu 100 | 15.4 | 3.80 | 0.890 |
| E2c | alone_gpu | gpu 120 | 31.1 | 7.77 | 1.000 |
| E2c | model_E | fcpu 20, gpu 100 | 27.5 | 7.15 | 0.920 |
| E2c | cand1_fcpu+gpu | fcpu 20, gpu 100 | 27.5 | 7.15 | 0.920 |
| E2c | cand2_card+gpu | card 20, gpu 100 | 27.5 | 7.49 | 0.964 |
| E2c | cand3_gpu+scpu | gpu 100, scpu 20 | 27.5 | 7.75 | 0.997 |
| E2d | alone_gpu | gpu 120 | 106.8 | 27.36 | 1.000 |
| E2d | model_E | fcpu 20, gpu 100 | 103.1 | 26.75 | 0.978 |
| E2d | cand1_fcpu+gpu | fcpu 20, gpu 100 | 103.1 | 26.75 | 0.978 |
| E2d | cand2_gpu+scpu | gpu 100, scpu 20 | 103.1 | 27.34 | 0.999 |

Candidates of measured selection per batch: E2a: alone_gpu, cand1_card+fcpu+gpu, cand2_fcpu+gpu, cand3_card+gpu; E2b: alone_gpu, cand1_card+fcpu+gpu, cand2_fcpu+gpu, cand3_card+gpu; E2c: alone_gpu, cand1_fcpu+gpu, cand2_card+gpu, cand3_gpu+scpu; E2d: alone_gpu, cand1_fcpu+gpu, cand2_gpu+scpu

Hypotheses: HE2a: on every batch, the kept plan's energy per pass (median of 5 repeats) is at most 1.02 x the V100 alone's. HE2b: on both short-option batches (E2a, E2b), the kept plan uses at most 0.95 x the V100 alone's energy per pass. HE2c: the kept plan uses less energy per pass than the model-only plan (model_E) on at least 3 of the 4 batches.
