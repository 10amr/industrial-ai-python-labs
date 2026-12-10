# Reproducible AI4I benchmark

Source: Matzka, S. (2020). AI4I 2020 Predictive Maintenance Dataset. UCI Machine Learning Repository. https://doi.org/10.24432/C5HS5C

The dataset is synthetic, not factory evidence. No dataset files are bundled.
From the toolkit directory:

```bash
python -m pip install -e .
python benchmarks/fetch_ai4i.py ai4i2020.csv
python benchmarks/ai4i.py ai4i2020.csv
```

The standard-library fetch step downloads the official UCI archive, verifies
the CSV against the recorded SHA-256, and refuses to overwrite an existing
file. Use a new output path or skip the fetch if you already have the verified
CSV. For offline use, download it from the official dataset page on another
machine and compare the SHA-256 reported by the benchmark with the one below.

The evaluator sorts by UDI and divides observations into 60% training, 20% calibration, and 20% held-out evaluation. Fit uses healthy training rows; calibrate on healthy calibration rows; evaluate against machine failure labels on the final block. Only physical input features are scored; IDs, quality type, failure indicators and target labels are excluded from model features. The threshold is chosen without held-out data.

Reported metrics: confusion matrix, precision, recall, F1, false-positive rate, and held-out class prevalence. Undefined ratios are null. The SHA-256 hash identifies the exact input.

This is retrospective anomaly screening, not prospective failure prediction. Row-order separation reduces some leakage risks but does not establish chronological generalization across machines or sites. Thresholds, unit floors, and assumptions are documented; no performance claim is made until the script has actually been run and output reviewed. Record disappointing results too. The [separate Bosch CNC pilot](BOSCH_CNC.md) tests the same detector on a small measured vibration subset; it does not reuse this synthetic dataset.

## Independent reproduction

You can start with the dependency-free Median/MAD run above; the optional
Random Forest comparison is not required. Check the CSV SHA-256 and compare
the four held-out confusion-matrix counts to the recorded run below.

[Report a matching or differing result](https://github.com/10amr/industrial-ai-python-labs/issues/new?template=reproduction-feedback.md).
Include the commit or release, OS and Python version, dataset hash, and the
four counts. Please share aggregate results only, not workplace data or
private paths. Reproducing the synthetic benchmark is not field validation.

## Recorded run: 2026-12-06

Ran the command above against the official UCI archive's `ai4i2020.csv`
(SHA-256 `dc6630cd9b1f0f853922fad78a1b6436570d3f1ec863f1dd5c4340ac56bc8a8e`).
The training and calibration blocks contained 5,745 and 1,955 healthy rows,
respectively. The held-out block contained 2,000 rows, 39 labeled failures.
The threshold was 2.750423430310116.

| Method | TP | FP | TN | FN | Precision | Recall | F1 | False positive rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Median/MAD | 9 | 75 | 1886 | 30 | 0.1071 | 0.2308 | 0.1463 | 0.0382 |
| No alerts | 0 | 0 | 1961 | 39 | undefined | 0 | 0 | 0 |

The toolkit flagged 84 records and missed 30 of the 39 labeled failures. This
result is a reproducibility baseline, not evidence that the method is useful
as a standalone alarm or that it predicts failures in advance. The data are
synthetic, sequential by observation ID, and not redistributed here.

## Supervised comparison: 2026-12-06

From the toolkit directory, using Python 3.12:

```bash
python3.12 -m venv .venv-ai4i
.venv-ai4i/bin/python -m pip install -e . -r benchmarks/requirements-ai4i-py312.txt
.venv-ai4i/bin/python benchmarks/ai4i_compare.py /path/to/ai4i2020.csv
```

The dependency list reproduces the recorded Linux x86-64 environment; the core
toolkit requires none of these additional libraries. Download the original
CSV from the [UCI dataset page](https://doi.org/10.24432/C5HS5C) (CC BY 4.0).
Check the reported SHA-256 against the baseline above.

Random Forest used the five physical measurements and training-block labels.
It did not use observation IDs, product types, failure-mode flags or target as
features. Both detectors calibrated separate cutoffs on healthy observations
only (strictly above the 95th percentile). The comparison scores the same
2,000 observations as the published baseline; no threshold is fitted to their
data. Two runs returned byte-identical JSON in the recorded environment.

| Method | TP | FP | FN | Precision | Recall | F1 | False positive rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Median/MAD | 9 | 75 | 30 | 10.71% | 23.08% | 0.1463 | 3.82% |
| Random Forest | 30 | 77 | 9 | 28.04% | 76.92% | 0.4110 | 3.93% |

Random Forest average precision was 0.6171. It detected 21 more labeled failures
with two more false alerts, but needs labeled examples while the baseline does
not. Alert thresholds match the *calibration rule*, not the exact test false
positive rate. The previously examined held-out block makes this an exploratory
comparison, not an independent confirmation. The measurements are from the
same synthetic observation as the failure labels, so this is not early-warning
or industrial field performance. Validate on new, preferably measured data
before operational use.

### Held-out failure modes

Add `--failure-modes` to the comparison command to report each original
indicator's labeled count, detected count and recall at the unchanged cutoffs.
Indicators are used only for reporting. Four labeled observations in the
held-out block had multiple flags, so per-mode counts cannot be added to get
the total. Labeled failures with no mode flag appear under `unclassified`;
mode flags on healthy labels are counted separately. Empty modes return null
recall.

| Failure mode | Labeled | Median/MAD detected | Random Forest detected |
| --- | ---: | ---: | ---: |
| Tool wear | 10 | 2 | 3 |
| Heat dissipation | 0 | 0 | 0 |
| Power | 10 | 7 | 10 |
| Overstrain | 21 | 2 | 21 |
| Random | 0 | 0 | 0 |
| Unclassified | 2 | 0 | 0 |

No heat-dissipation or random failures appeared in this block, so there is no
evidence of performance on either mode. The strongest observed gain was for
synthetic overstrain; tool-wear recall remains low. Aggregate metrics and
thresholds were identical with and without the reporting flag.
