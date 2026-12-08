"""Fetch the exact UCI CSV used in the published synthetic benchmark."""

import argparse
import hashlib
import io
from pathlib import Path
import urllib.request
import zipfile


URL = "https://archive.ics.uci.edu/static/public/601/ai4i%2B2020%2Bpredictive%2Bmaintenance%2Bdataset.zip"
MEMBER = "ai4i2020.csv"
SHA256 = "dc6630cd9b1f0f853922fad78a1b6436570d3f1ec863f1dd5c4340ac56bc8a8e"
MAX_BYTES = 2 * 1024 * 1024


def verified_csv(archive):
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        with bundle.open(MEMBER) as source:
            data = source.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES or hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("CSV does not match the published benchmark SHA-256")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new CSV path (will not overwrite)")
    args = parser.parse_args()
    try:
        if args.output.exists():
            raise FileExistsError(f"refusing to overwrite {args.output}")
        with urllib.request.urlopen(URL, timeout=30) as response:
            archive = response.read(MAX_BYTES + 1)
        if len(archive) > MAX_BYTES:
            raise ValueError("UCI archive exceeds the expected size limit")
        data = verified_csv(archive)
        with args.output.open("xb") as target:
            target.write(data)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"Could not fetch AI4I: {exc}\n")
    print(f"Verified SHA-256 {SHA256}: {args.output}")


if __name__ == "__main__":
    main()
