# Bosch CNC OP07: transfer from M03 to M01

This exploratory retrospective check keeps the [original M03 pilot](BOSCH_CNC.md)
intact and asks how its fixed decision rules behave on another machine running
the same documented operation. Fit on 22 healthy M03 recordings (Aug 2019)
and calibrate on 14 healthy M03 recordings (Feb 2020). Score the original M03
test set for comparison and hold out all M01/OP07 recordings in the same two
test campaigns. Do not select or tune a decision rule on M01.

| Test machine | Campaign | Normal | Annotated anomalous |
| --- | --- | ---: | ---: |
| M03 | Feb 2021 | 6 | 1 |
| M03 | Aug 2021 | 5 | 1 |
| M01 | Feb 2021 | 15 | 0 |
| M01 | Aug 2021 | 3 | 2 |

From the `industrial-ai-toolkit` directory of a source checkout containing
this file, follow the Python 3.12 environment and optional dependency setup in
the original pilot. Then run:

```bash
.venv-bosch/bin/python benchmarks/bosch_cnc_transfer.py
```

The script verifies upstream sizes and Git blob hashes, checks finite
three-axis samples using the pilot's existing feature extractor, rejects
byte-identical recordings across both machines, and confirms that the
M03 fingerprint matches the recorded pilot. Distinct files do not establish
independent tooling, acquisition runs, or sampling conditions. February M01
has no positive examples, so sensitivity for that campaign is undefined.
Counts are per recording; they do not estimate false alerts per operating
hour, prediction lead time, or performance in production.

Data: [Bosch Research CNC Machining](https://github.com/boschresearch/CNC_Machining/tree/d60581d6a3ab6015dcc5488c3d76112bb8e1bcb1),
Mohamed-Ali Tnani, Michael Feil, and Klaus Diepold,
[Procedia CIRP 107, pp. 131–136 (2022)](https://doi.org/10.1016/j.procir.2022.04.022),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The recordings are
downloaded for the run, not bundled or changed.

## Recorded Linux run: 2026-12-18

M01 manifest SHA-256:
`94184f4b81f0a0b938f119d1f01732dbcedb27c201a935251994b6f976063338`.

| Rule | M03 TP / FP / TN / FN | M01 TP / FP / TN / FN |
| --- | --- | --- |
| Default, score ≥ 3.5 | 2 / 1 / 10 / 0 | 2 / 18 / 0 / 0 |
| Above M03 healthy calibration maximum (≈11.7767) | 1 / 0 / 11 / 1 | 2 / 0 / 18 / 0 |
| No alerts | 0 / 0 / 11 / 2 | 0 / 0 / 18 / 2 |

The shipped default flagged every M01 recording, including all 18 annotated
normal recordings (15 in February, 3 in August). The fixed M03 calibration
maximum produced no false alerts and detected both August positives on M01,
but missed one of two positives on M03. Two positives on the held-out machine
are not enough to recommend a production threshold.
