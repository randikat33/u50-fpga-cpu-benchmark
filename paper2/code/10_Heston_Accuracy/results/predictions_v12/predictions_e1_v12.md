# Addendum v0.12, experiment E1: predicted verdicts (registered before any accelerator run on these cases)

Inputs: screen_settings.csv sha256 `1e062266539a02fb9c96ec46e4611006b7e33f80ecc20fdd750a47eaa9568bd9`; E1_energy_per_path_step.csv sha256 `10edb57c15b609a789c71fa33c13e66c139708d96cf0c842bf75b4c0c1fbf321`.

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

M: method matters more; P: platform matters more.

Called verdicts: 57 of 64. Called verdicts that disagree with at least one baseline: 23 (HE1b needs 19; a coin toss gets 19 or more with probability 0.0013).
Baselines: copy_V100 (the CCV verdict), feller (method iff Feller fails), cc_method (method for CC, else CCV).
