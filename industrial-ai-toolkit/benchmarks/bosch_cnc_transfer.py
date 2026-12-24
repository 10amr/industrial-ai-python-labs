"""Exploratory Bosch OP07 machine holdout; no refit or retuning on M01."""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import re
from urllib.request import urlopen

from bosch_cnc import (
    COMMIT, PERIODS, REPO, TREE, download, evaluate, rms_features, selected_recordings,
)

PREFIX = "data/M01/OP07/"
TEST_COUNTS = {("Feb_2021", "good"): 15, ("Aug_2021", "good"): 3, ("Aug_2021", "bad"): 2}
REFERENCE_HASH = "dd6e93a1c8a42eef3bd4201a1fb199b744d92bb1e9e2c482ad519827ba6a22e2"


def held_out_rows(entries):
    """Select all M01 OP07 recordings in the two original test campaigns."""
    rows = []
    for entry in entries:
        path = entry["path"]
        if not path.startswith(PREFIX) or not path.endswith(".h5"):
            continue
        match = re.fullmatch(r"data/M01/OP07/(good|bad)/M01_([A-Za-z]{3}_[0-9]{4})_OP07_[0-9]+\.h5", path)
        if not match:
            raise ValueError(f"Unexpected M01 recording path: {path}")
        label, period = match.groups()
        if period in PERIODS[2:]:
            rows.append((entry, period, label))
    counts = Counter((period, label) for _, period, label in rows)
    if counts != TEST_COUNTS or len({entry["path"] for entry, _, _ in rows}) != len(rows):
        raise ValueError(f"Unexpected M01 inventory: {counts}")
    return sorted(rows, key=lambda row: row[0]["path"])


def manifest(rows, hashes):
    return hashlib.sha256(
        "".join(f"{digest}  {entry['path']}\n" for (entry, _, _), digest in zip(rows, hashes, strict=True)).encode()
    ).hexdigest()


def compare(reference, holdout):
    """Score M01 using only M03 for fit and calibration."""
    if any(period not in PERIODS[2:] for period, _, _ in holdout):
        raise ValueError("M01 data must be test only")
    m03 = evaluate(reference)
    m01 = evaluate([row for row in reference if row[0] in PERIODS[:2]] + holdout)
    if any(m03[method]["threshold"] != m01[method]["threshold"] for method in m03):
        raise ValueError("Decision rules changed between machines")
    return {"M03": m03, "M01": m01}


def main():
    ArgumentParser(description=__doc__).parse_args()
    with urlopen(f"https://api.github.com/repos/{REPO}/git/trees/{TREE}?recursive=1", timeout=40) as response:
        tree = json.load(response)
    if tree.get("sha") != TREE or tree.get("truncated"):
        raise ValueError("Could not verify complete pinned Git tree")
    reference = selected_recordings(tree["tree"])
    holdout = held_out_rows(tree["tree"])
    rows = reference + holdout
    if len({entry["sha"] for entry, _, _ in rows}) != len(rows):
        raise ValueError("Duplicate pinned Git blob across selected recordings")
    with ThreadPoolExecutor(max_workers=8) as pool:
        payloads = list(pool.map(download, (entry for entry, _, _ in rows)))
    hashes = [hashlib.sha256(payload).hexdigest() for payload in payloads]
    if len(set(hashes)) != len(rows):
        raise ValueError("Duplicate recording bytes")
    split = len(reference)
    reference_hash = manifest(reference, hashes[:split])
    if reference_hash != REFERENCE_HASH:
        raise ValueError("M03 inputs do not match the recorded pilot")
    features = [(period, label, rms_features(payload))
                for (_, period, label), payload in zip(rows, payloads, strict=True)]
    print(json.dumps({
        "upstream_commit": COMMIT, "operation": "OP07", "fit_machine": "M03",
        "recordings": {"M03": split, "M01": len(holdout)},
        "recording_manifest_sha256": {"M03": reference_hash, "M01": manifest(holdout, hashes[split:])},
        "results": compare(features[:split], features[split:]),
    }, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
