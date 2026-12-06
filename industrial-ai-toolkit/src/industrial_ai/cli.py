"""CSV input, one JSON object per observation on standard output."""
import argparse
import csv
import json
import sys
from dataclasses import asdict
from math import isfinite
from pathlib import Path
from .detector import BaselineDetector


def read_rows(path, sensors):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        try:
            headers = next(reader, [])
            if (not headers or any(not name.strip() for name in headers)
                    or len(set(headers)) != len(headers)):
                raise ValueError(f"{path}: missing, blank or duplicate CSV headers")
            missing = set(sensors).difference(headers)
            if missing:
                raise ValueError(f"{path}: required sensors missing: {', '.join(sorted(missing))}")
            seen = False
            for values in reader:
                if not values:
                    continue
                location = f"{path}:{reader.line_num}"
                if len(values) != len(headers):
                    raise ValueError(f"{location}: expected {len(headers)} fields, got {len(values)}")
                row = dict(zip(headers, values))
                readings = {}
                for sensor in sensors:
                    try:
                        value = float(row[sensor])
                    except ValueError as exc:
                        raise ValueError(f"{location}: Missing or invalid sensor: {sensor}") from exc
                    if not isfinite(value):
                        raise ValueError(f"{location}: Non-finite sensor value: {sensor}")
                    readings[sensor] = value
                seen = True
                yield readings
            if not seen:
                raise ValueError(f"{path}: no observation rows")
        except csv.Error as exc:
            raise ValueError(f"{path}:{reader.line_num}: malformed CSV: {exc}") from exc


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, help="Known healthy CSV")
    parser.add_argument("--input", required=True, help="Separate monitoring CSV")
    parser.add_argument("--sensor", action="append", required=True,
                        metavar="COLUMN=FLOOR", help="Repeat for each sensor")
    parser.add_argument("--threshold", type=float, default=3.5)
    args = parser.parse_args(argv)
    try:
        floors = {}
        for item in args.sensor:
            name, floor = item.split("=", 1)
            if not name or name in floors:
                raise ValueError("Sensor names must be nonempty and unique")
            floors[name] = float(floor)
        if Path(args.baseline).resolve() == Path(args.input).resolve():
            raise ValueError("Use separate baseline and monitoring files")
        detector = BaselineDetector(floors, floors, args.threshold)
        detector.fit(read_rows(args.baseline, floors))
        for index, row in enumerate(read_rows(args.input, floors), start=1):
            results = detector.score(row)
            print(json.dumps({"row": index, "anomalous": any(r.anomalous for r in results),
                              "sensors": [asdict(r) for r in results]}, allow_nan=False))
    except (OSError, ValueError, csv.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
