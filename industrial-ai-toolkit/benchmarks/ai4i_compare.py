"""Exploratory supervised comparison on the original synthetic UCI AI4I CSV."""
import argparse
import csv
import hashlib
import io
import json
from math import ceil, isfinite
from pathlib import Path

from ai4i import FLOORS, TARGET, evaluate, failure_mode_report


def features(row):
    values = [float(row[name]) for name in FLOORS]
    if not all(isfinite(value) for value in values):
        raise ValueError("Expected finite physical sensor values")
    return values


def summarize(labels, scores, healthy_calibration_scores):
    if not healthy_calibration_scores:
        raise ValueError("Expected healthy calibration observations")
    if len(labels) != len(scores):
        raise ValueError("Expected aligned labels and model scores")
    calibration = sorted(healthy_calibration_scores)
    threshold = calibration[ceil(0.95 * len(calibration)) - 1]
    tp = fp = tn = fn = 0
    for label, score in zip(labels, scores):
        if score > threshold:
            if label:
                tp += 1
            else:
                fp += 1
        elif label:
            fn += 1
        else:
            tn += 1

    def ratio(a, b):
        return a / b if b else None

    return {
        "threshold": threshold,
        "confusion_matrix": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
        "precision": ratio(tp, tp + fp),
        "recall": ratio(tp, tp + fn),
        "f1": ratio(2 * tp, 2 * tp + fp + fn),
        "false_positive_rate": ratio(fp, fp + tn),
    }


def compare(rows, *, include_failure_modes=False):
    import sklearn
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.metrics import average_precision_score

    baseline = evaluate(rows, include_failure_modes=include_failure_modes)
    rows = sorted(rows, key=lambda row: int(row["UDI"]))
    a, b = len(rows) * 6 // 10, len(rows) * 8 // 10
    labels = [int(row[TARGET]) for row in rows]
    if set(labels[:a]) != {0, 1}:
        raise ValueError("Supervised comparison requires both training classes")
    model = RandomForestClassifier(
        n_estimators=200, min_samples_leaf=5, class_weight="balanced",
        random_state=42, n_jobs=1,
    )
    model.fit([features(row) for row in rows[:a]], labels[:a])
    healthy_calibration = [features(row) for row, y in zip(rows[a:b], labels[a:b]) if y == 0]
    calibration_scores = model.predict_proba(healthy_calibration)[:, 1]
    test_scores = model.predict_proba([features(row) for row in rows[b:]])[:, 1]
    random_forest = summarize(labels[b:], test_scores, list(calibration_scores))
    random_forest["average_precision"] = (
        float(average_precision_score(labels[b:], test_scores)) if any(labels[b:]) else None
    )
    result = {
        "dataset": "UCI AI4I 2020 (synthetic)",
        "task": "Retrospective screening; exploratory reuse of the baseline test block",
        "features": list(FLOORS),
        "threshold_rule": "strictly greater than each model's healthy calibration p95",
        "split": baseline["split"],
        "test_failure_prevalence": baseline["test_failure_prevalence"],
        "median_mad": {k: baseline[k] for k in (
            "threshold", "confusion_matrix", "precision", "recall", "f1", "false_positive_rate"
        )},
        "random_forest": random_forest,
        "scikit_learn": sklearn.__version__,
        "random_state": 42,
    }
    if include_failure_modes:
        result["median_mad"]["failure_modes"] = baseline["failure_modes"]
        result["random_forest"]["failure_modes"] = failure_mode_report(
            rows[b:], test_scores > random_forest["threshold"]
        )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--failure-modes", action="store_true", help="Report held-out recall by mode")
    args = parser.parse_args()
    path = args.csv_path
    raw = path.read_bytes()
    try:
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")))
        result = compare(rows, include_failure_modes=args.failure_modes)
    except (ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))
    result["input_sha256"] = hashlib.sha256(raw).hexdigest()
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
