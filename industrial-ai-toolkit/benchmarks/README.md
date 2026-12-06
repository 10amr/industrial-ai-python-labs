# Reproducible AI4I benchmark

Source: Matzka, S. (2020). AI4I 2020 Predictive Maintenance Dataset. UCI Machine Learning Repository. https://doi.org/10.24432/C5HS5C

Download the original ai4i2020.csv from the official dataset page. The dataset is synthetic, not factory evidence. No dataset files are bundled.

From the toolkit directory:
```bash
python -m pip install -e .
python benchmarks/ai4i.py /path/to/ai4i2020.csv
```

The evaluator sorts by UDI and divides observations into 60% training, 20% calibration, and 20% held-out evaluation. Fit uses healthy training rows; calibrate on healthy calibration rows; evaluate against machine failure labels on the final block. Only physical input features are scored; IDs, quality type, failure indicators and target labels are excluded from model features. The threshold is chosen without held-out data.

Reported metrics: confusion matrix, precision, recall, F1, false-positive rate, and held-out class prevalence. Undefined ratios are null. The SHA-256 hash identifies the exact input.

This is retrospective anomaly screening, not prospective failure prediction. Row-order separation reduces some leakage risks but does not establish chronological generalization across machines or sites. Thresholds, unit floors, and assumptions are documented; no performance claim is made until the script has actually been run and output reviewed. Record disappointing results too. Future work: compare against a no-alert baseline, stratify by failure mode, and evaluate on independent measured data.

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
