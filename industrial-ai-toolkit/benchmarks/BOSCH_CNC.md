# Bosch CNC vibration: a measured-data pilot

This small experiment asks whether the existing Median/MAD detector separates
retrospectively annotated normal and anomalous machining recordings for one
machine and operation. It is not a forecast of failures, a field deployment,
or an evaluation across machines.

## Reproduce

Start in the `industrial-ai-toolkit` directory of the repository. If you
do not have a checkout, download the [verified source ZIP](https://github.com/10amr/industrial-ai-python-labs/archive/5317e1abb153adca624833bb621f0e315a22097e.zip),
extract it, and open the `industrial-ai-toolkit` folder inside
`industrial-ai-python-labs-5317e1abb153adca624833bb621f0e315a22097e`. Git is not needed for this route.
The separately published v0.1.0 wheel does not contain the benchmark.

With Python 3.12 on Linux/macOS:

```bash
python3.12 -m venv .venv-bosch
.venv-bosch/bin/python -m pip install -e . -r benchmarks/requirements-bosch-py312.txt
.venv-bosch/bin/python benchmarks/bosch_cnc.py
```

On Windows (PowerShell):

```powershell
py -3.12 -m venv .venv-bosch
.\.venv-bosch\Scripts\python.exe -m pip install -e . -r benchmarks/requirements-bosch-py312.txt
.\.venv-bosch\Scripts\python.exe benchmarks/bosch_cnc.py
```

These optional dependencies were verified on Linux x86-64 and Windows.
The toolkit itself does not depend on them.

The script downloads roughly 13 MB from the public upstream repository,
verifies each file against the pinned Git blob hash and size, rejects
duplicates, and prints a SHA-256 fingerprint of the selected files' hashes and
paths. It neither downloads the full dataset nor bundles or writes the source
recordings into this repository.

## Split and features

[Bosch Research CNC Machining](https://github.com/boschresearch/CNC_Machining/tree/d60581d6a3ab6015dcc5488c3d76112bb8e1bcb1)
attributes the recordings to Mohamed-Ali Tnani, Michael Feil, and Klaus Diepold,
[Procedia CIRP 107, pp. 131–136 (2022)](https://doi.org/10.1016/j.procir.2022.04.022).
The source data is licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/);
no upstream code is incorporated.

| Role | Period | Normal | Anomalous |
| --- | --- | ---: | ---: |
| Fit, M03/OP07 | Aug 2019 | 22 | Excluded |
| Calibrate, M03/OP07 | Feb 2020 | 14 | Excluded |
| Test, M03/OP07 | Feb 2021 | 6 | 1 |
| Test, M03/OP07 | Aug 2021 | 5 | 1 |

The periods were selected by label coverage and chronology before scoring.
Use one row per recording: center each of the three axes by its recording mean,
then take their root mean squares. Fit on healthy recordings only with a
fixed floor of 1 in the stored signal units; use the largest of the three
per-axis scores. IDs, periods and labels are not input features. Compare the
shipped 3.5 threshold (inclusive), the maximum score on healthy calibration
recordings (strictly above), and a no-alert baseline. The calibration maximum
does not guarantee a false-alert rate on later periods.

## Recorded run: 2026-12-10

Recording manifest SHA-256:
`dd6e93a1c8a42eef3bd4201a1fb199b744d92bb1e9e2c482ad519827ba6a22e2`.
Two fresh downloads produced identical JSON (SHA-256
`2a318c026d57c215b3ff986ef7e79f6f51e2cbceb435e60e74cc2bd28ddd2217`
on the recorded environment). Comparison should use the confusion counts and
input fingerprint across environments; floating-point roundoff can vary.

| Decision rule | Threshold | TP | FP | TN | FN |
| --- | ---: | ---: | ---: | ---: | ---: |
| Shipped default | 3.5 | 2 | 1 | 10 | 0 |
| Healthy calibration maximum | 11.7767 | 1 | 0 | 11 | 1 |
| No alerts | None | 0 | 0 | 11 | 2 |

A [clean Windows Server 2025/Python 3.12 run](https://github.com/10amr/industrial-ai-python-labs/actions/runs/48779577046) on December 11 matched the recording fingerprint and both nontrivial confusion matrices above. This was the same pilot, not a second dataset or an independent user reproduction. Repository maintainers can rerun the standalone Windows workflow manually in GitHub Actions.

The default found one annotated anomaly in each held-out period; its one
false alert was in August. The calibration threshold missed the August anomaly.
The sample is deliberately narrow: only two annotated anomalies from a single
machine and operation. These counts describe the selected recordings and
are not reliable estimates of sensitivity, false alerts in production,
or transfer to new processes. Do not select a deployment threshold from
this comparison. A broader test should hold out whole machines or operations
and predefine the operating point before scoring.

[Report an independent reproduction](https://github.com/10amr/industrial-ai-python-labs/issues/new?template=reproduction-feedback.md)
with the commit, operating system, Python version, recording-manifest hash,
and confusion counts for each decision rule you tried (TP, FP, TN, FN).
Partial results or mismatches are welcome. Share aggregate results only,
not workplace data.
