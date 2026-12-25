# Bilcapture

A research prototype for following bilirubin trends in Gilbert syndrome with blue and green light, plus the study of when averaging readings stops helping.

> **Design and simulation only.** No board has been built, there is no firmware for Rev C yet, and nothing has been tested on tissue or people. Not a medical device. Do not use it on people: the LEDs need an eye-safety assessment (IEC 62471) first.

![Model error for eight averaged scans versus persistent blue/green imbalance, against a single unshifted scan.](docs/optical-mismatch.svg)

*Source: [saved optical sweep](simulation/analysis/main_study.json). The dashed reference is one scan with **no** mismatch, not one scan at the shifted ratio.*

## The idea
Bilirubin is yellow, so it absorbs blue light and leaves green almost alone. The ratio of blue to green light coming back follows bilirubin, and anything that dims both colours cancels out.

Averaging readings removes random noise, but not a lasting change in the blue/green balance. For `k` averaged readings the gain is gone, on average over calibrations, once the balance has shifted by

```
|ln(1 + mismatch)| = noise of one reading x sqrt(1 - 1/k)
```

In our model that is about 1.4 % for 8 readings. The slope that turns the ratio into mg/dL is not needed.

![Break-even plot](simulation/figures/fig_breakeven.png)

## What is here

![CAD render of the unbuilt Rev C board, top view](docs/board_top.png)

| Folder | Contents |
|---|---|
| `hardware/rev_c` | Full instrument board, 70 x 45 mm, 4 layers: USB-C, Li-ion charging and protection, ESP32-C3, blue and green LED drivers, colour sensor. KiCad 10 |
| `hardware/rev_b` | Passive sensor board without LEDs, and its bench fixture |
| `firmware/rev_b_raw_counts` | Raw-count firmware for Rev B, a PC-side checker, and tests that need no hardware |
| `simulation` | The main study, a second program written separately to check it, results and plots |

![Rev C circuit](docs/circuit.png)

## Run the simulation
```
python3 simulation/analysis/main_study.py
uv run --no-project --with numpy python simulation/analysis/independent_check.py
uv run --no-project --with numpy --with matplotlib python simulation/figures/make_results.py
```

The Rev B raw-count acquisition and host checks can also be exercised without hardware: `sh firmware/rev_b_raw_counts/tests/run_offline.sh` (requires a C++17 compiler and Python 3). The script uses synthetic inputs and is separate from the optical model; passing it does not establish measurement accuracy, eye safety or clinical performance.

## Status
| Item | State |
|---|---|
| Break-even rule, checked with two programs | done |
| Rev B and Rev C boards drawn, 0 rule errors in KiCad | done |
| Boards built | not yet |
| Rev C firmware | not yet |
| Bench measurement of noise and mismatch | not yet |

## Authors
Aarav Chouksey, Ankur Beohar, Devansh Joshi and Divyarth Jain, Department of ECE, VIT Bhopal University.

This repository preserves the history of the [original collaborative project](https://github.com/divyarthjain/bilcapture). All four authors retain credit for the study.

No licence has been chosen yet, so all rights are reserved. Parts of `hardware/*/lib` and the `.pretty` folders come from the KiCad libraries (CC-BY-SA 4.0 with the KiCad library exception).
