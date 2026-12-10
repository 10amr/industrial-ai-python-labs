"""Small retrospective vibration screening pilot on Bosch CNC machining data."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import PurePosixPath
import re
from urllib.request import urlopen

from industrial_ai import BaselineDetector

COMMIT = "d60581d6a3ab6015dcc5488c3d76112bb8e1bcb1"
TREE = "2d76c91b0a260f7d42ad55093ba29d0d76b027bd"
REPO = "boschresearch/CNC_Machining"
PREFIX = "data/M03/OP07/"
PERIODS = ("Aug_2019", "Feb_2020", "Feb_2021", "Aug_2021")
COUNTS = {
    ("Aug_2019", "good"): 22, ("Feb_2020", "good"): 14,
    ("Feb_2021", "good"): 6, ("Feb_2021", "bad"): 1,
    ("Aug_2021", "good"): 5, ("Aug_2021", "bad"): 1,
}
FLOORS = {f"rms_{axis}": 1.0 for axis in "xyz"}


def selected_recordings(entries):
    """Select the fixed pilot and check completeness before loading data."""
    selected = []
    counts = Counter()
    for entry in entries:
        path = entry["path"]
        if not path.startswith(PREFIX) or not path.endswith(".h5"):
            continue
        _, _, _, label, name = PurePosixPath(path).parts
        match = re.fullmatch(r"M03_([A-Za-z]{3}_[0-9]{4})_OP07_[0-9]+\.h5", name)
        if not match or label not in {"good", "bad"}:
            raise ValueError(f"Unexpected recording path: {path}")
        period = match[1]
        if period not in PERIODS or (period in PERIODS[:2] and label != "good"):
            continue
        counts[period, label] += 1
        selected.append((entry, period, label))
    if counts != COUNTS or len({entry["path"] for entry, _, _ in selected}) != sum(COUNTS.values()):
        raise ValueError(f"Unexpected Bosch pilot inventory: {counts}")
    return sorted(selected, key=lambda row: row[0]["path"])


def download(entry):
    url = f"https://raw.githubusercontent.com/{REPO}/{COMMIT}/{entry['path']}"
    size = entry["size"]
    if not 0 < size < 2_000_000:
        raise ValueError(f"Unexpected recording size: {size}")
    with urlopen(url, timeout=40) as response:
        payload = response.read(size + 1)
    git_blob = hashlib.sha1(f"blob {len(payload)}\0".encode() + payload).hexdigest()
    if len(payload) != size or git_blob != entry["sha"]:
        raise ValueError(f"Recording failed pinned blob verification: {entry['path']}")
    return payload


def rms_features(payload):
    import h5py
    import numpy as np

    with h5py.File(io.BytesIO(payload), "r") as stream:
        samples = stream["vibration_data"][...]
    if samples.ndim != 2 or samples.shape[1] != 3 or samples.shape[0] < 2:
        raise ValueError("Expected vibration_data as a nonempty samples-by-three matrix")
    if not np.isfinite(samples).all():
        raise ValueError("Vibration data contain non-finite values")
    centered = samples.astype(np.float64) - samples.mean(axis=0, dtype=np.float64)
    values = np.sqrt(np.mean(centered**2, axis=0))
    if not np.isfinite(values).all():
        raise ValueError("Non-finite centered RMS")
    return dict(zip(FLOORS, map(float, values), strict=True))


def evaluate(recordings):
    """Use one score per recording, keeping fit, calibration and test disjoint."""
    model = BaselineDetector(FLOORS, FLOORS).fit(
        [features for period, label, features in recordings if period == PERIODS[0] and label == "good"]
    )

    def score(features):
        return max(channel.score for channel in model.score(features))

    healthy_calibration = [score(features) for period, label, features in recordings
                           if period == PERIODS[1] and label == "good"]
    test = [(period, label, score(features)) for period, label, features in recordings if period in PERIODS[2:]]
    thresholds = {"default": 3.5, "healthy_calibration_max": max(healthy_calibration), "no_alerts": None}
    result = {}
    for method, threshold in thresholds.items():
        by_period = {period: dict.fromkeys(("tp", "fp", "tn", "fn"), 0) for period in PERIODS[2:]}
        for period, label, value in test:
            flagged = value >= threshold if method == "default" else threshold is not None and value > threshold
            key = ("tp" if flagged else "fn") if label == "bad" else ("fp" if flagged else "tn")
            by_period[period][key] += 1
        totals = {key: sum(row[key] for row in by_period.values()) for key in ("tp", "fp", "tn", "fn")}
        result[method] = {"threshold": threshold, "total": totals, "by_period": by_period}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    with urlopen(f"https://api.github.com/repos/{REPO}/git/trees/{TREE}?recursive=1", timeout=40) as response:
        tree = json.load(response)
    if tree.get("sha") != TREE or tree.get("truncated"):
        raise ValueError("Could not verify complete pinned Git tree")
    rows = selected_recordings(tree["tree"])
    with ThreadPoolExecutor(max_workers=8) as pool:
        payloads = list(pool.map(download, (entry for entry, _, _ in rows)))
    hashes = [hashlib.sha256(payload).hexdigest() for payload in payloads]
    if len(set(hashes)) != len(rows):
        raise ValueError("Duplicate recording bytes")
    fingerprint = hashlib.sha256(
        "".join(f"{digest}  {entry['path']}\n" for (entry, _, _), digest in zip(rows, hashes, strict=True)).encode()
    ).hexdigest()
    recordings = [(period, label, rms_features(payload))
                  for (_, period, label), payload in zip(rows, payloads, strict=True)]
    print(json.dumps({
        "upstream_commit": COMMIT, "machine": "M03", "operation": "OP07",
        "recordings": len(rows), "recording_manifest_sha256": fingerprint,
        "results": evaluate(recordings),
    }, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
