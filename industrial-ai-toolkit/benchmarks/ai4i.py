"""Reproducible retrospective anomaly-screening evaluation on UCI AI4I.

Download the original CSV from https://doi.org/10.24432/C5HS5C.
This dataset is synthetic. Results are not forecasts of future failures.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from math import ceil, isfinite
from industrial_ai import BaselineDetector

FLOORS = {
    "Air temperature [K]": 0.1,
    "Process temperature [K]": 0.1,
    "Rotational speed [rpm]": 1.0,
    "Torque [Nm]": 0.1,
    "Tool wear [min]": 1.0,
}
TARGET = "Machine failure"
MODES = ("TWF", "HDF", "PWF", "OSF", "RNF")


def failure_mode_report(rows, flags):
    """Describe alert recall on labeled failures; mode membership can overlap."""
    counts = dict.fromkeys((*MODES, "unclassified"), 0)
    detected = counts.copy()
    multiple_modes = indicator_only = 0
    for row, flag in zip(rows, flags, strict=True):
        bits = [int(row[mode]) for mode in MODES]
        if any(bit not in (0, 1) for bit in bits):
            raise ValueError("Expected binary AI4I failure mode indicators")
        active = [mode for mode, bit in zip(MODES, bits) if bit]
        if int(row[TARGET]) == 0:
            indicator_only += int(bool(active))
            continue
        multiple_modes += int(len(active) > 1)
        for group in active or ["unclassified"]:
            counts[group] += 1
            detected[group] += int(flag)
    return {
        "modes": {
            group: {"labeled": count, "detected": detected[group],
                    "recall": detected[group] / count if count else None}
            for group, count in counts.items()
        },
        "labeled_failures_with_multiple_modes": multiple_modes,
        "nonfailure_labels_with_mode_indicator": indicator_only,
    }


def evaluate(rows, *, include_failure_modes=False):
    if len(rows) < 100:
        raise ValueError("At least 100 observations required")
    rows = sorted(rows, key=lambda row: int(row["UDI"]))
    if len({int(row["UDI"]) for row in rows}) != len(rows):
        raise ValueError("Duplicate observation identifiers")
    labels = [int(row[TARGET]) for row in rows]
    if any(label not in (0, 1) for label in labels):
        raise ValueError("Expected binary machine failure labels")
    n = len(rows)
    a, b = n * 6 // 10, n * 8 // 10
    train = [row for row, y in zip(rows[:a], labels[:a]) if y == 0]
    calibration = [row for row, y in zip(rows[a:b], labels[a:b]) if y == 0]
    if len(calibration) < 20:
        raise ValueError("At least 20 healthy calibration observations required")
    model = BaselineDetector(FLOORS, FLOORS).fit(train)

    def max_score(row):
        return max(result.score for result in model.score(row))

    scores = sorted(max_score(row) for row in calibration)
    # Empirical 95th percentile, determined only from healthy calibration data.
    threshold = scores[ceil(0.95 * len(scores)) - 1]
    tp = fp = tn = fn = 0
    flags = []
    for row, y in zip(rows[b:], labels[b:]):
        flag = max_score(row) > threshold
        if include_failure_modes:
            flags.append(flag)
        tp += int(flag and y == 1)
        fp += int(flag and y == 0)
        tn += int(not flag and y == 0)
        fn += int(not flag and y == 1)

    def ratio(x, y):
        return x / y if y else None

    result = {
        "dataset": "UCI AI4I 2020 (synthetic)",
        "task": "Retrospective anomaly screening, not future failure prediction",
        "split": {"train_rows": a, "train_healthy": len(train),
                  "calibration_rows": b-a, "calibration_healthy": len(calibration),
                  "test_rows": n-b},
        "threshold": threshold, "threshold_rule": "strictly greater than healthy calibration p95",
        "confusion_matrix": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
        "precision": ratio(tp, tp+fp), "recall": ratio(tp, tp+fn),
        "false_positive_rate": ratio(fp, fp+tn),
        "f1": ratio(2*tp, 2*tp+fp+fn),
        "test_failure_prevalence": ratio(tp+fn, n-b)
    }
    if include_failure_modes:
        result["failure_modes"] = failure_mode_report(rows[b:], flags)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path)
    args = parser.parse_args()
    with args.csv_path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    result = evaluate(rows)
    result["input_sha256"] = hashlib.sha256(args.csv_path.read_bytes()).hexdigest()
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
