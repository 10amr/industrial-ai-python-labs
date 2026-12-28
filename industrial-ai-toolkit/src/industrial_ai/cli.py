"""CSV input, one JSON object per observation on standard output."""
import argparse
import csv
import json
import re
import sys
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from math import isfinite
from pathlib import Path
from .detector import BaselineDetector


_TIMESTAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.([0-9]{1,6}))?(Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


def parse_max_gap(text):
    """Parse a positive decimal duration with the precision of the timestamps."""
    match = re.fullmatch(r"([0-9]+)(?:\.([0-9]{1,6}))?", text)
    if match is None:
        raise ValueError("--max-gap-seconds must be a positive decimal with up to six fractional digits")
    seconds, fraction = match.groups()
    try:
        duration = timedelta(seconds=int(seconds),
                             microseconds=int((fraction or "").ljust(6, "0")))
    except (ValueError, OverflowError) as exc:
        raise ValueError("--max-gap-seconds is too large") from exc
    if not duration:
        raise ValueError("--max-gap-seconds must be greater than zero")
    return duration


class TimestampOrder:
    """Track one chronological stream across the baseline/input boundary."""

    def __init__(self, column, max_gap=None):
        self.column = column
        self.max_gap = max_gap
        self.last = None

    def observe(self, text, location):
        try:
            match = _TIMESTAMP.fullmatch(text)
            if match is None or match[2] == "-00:00":
                raise ValueError
            # Normalize variants that Python 3.10's fromisoformat does not parse.
            fraction = "." + match[1].ljust(6, "0") if match[1] else ""
            offset = "+00:00" if match[2] == "Z" else match[2]
            value = datetime.fromisoformat(text[:19] + fraction + offset).astimezone(
                timezone.utc
            )
        except (ValueError, OverflowError) as exc:
            raise ValueError(
                f"{location}: invalid timestamp in {self.column!r}; "
                "expected ISO 8601 date/time with an explicit UTC offset"
            ) from exc
        if self.last is not None and value <= self.last:
            raise ValueError(
                f"{location}: timestamps must increase strictly across "
                "baseline and monitoring rows"
            )
        if (self.last is not None and self.max_gap is not None
                and value - self.last > self.max_gap):
            raise ValueError(
                f"{location}: timestamp gap {value - self.last} exceeds "
                f"--max-gap-seconds limit ({self.max_gap}); no observations were filled"
            )
        self.last = value


def read_rows(path, sensors, timestamps=None):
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
            if timestamps is not None and timestamps.column not in headers:
                raise ValueError(f"{path}: timestamp column missing: {timestamps.column}")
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
                if timestamps is not None:
                    timestamps.observe(row[timestamps.column], location)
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
    parser.add_argument("--timestamp-column", metavar="COLUMN",
                        help="Require strictly increasing, timezone-aware timestamps")
    parser.add_argument("--max-gap-seconds", metavar="SECONDS",
                        help="Reject larger consecutive gaps in a continuous timestamped stream")
    args = parser.parse_args(argv)
    try:
        floors = {}
        for item in args.sensor:
            name, floor = item.split("=", 1)
            if not name or name in floors:
                raise ValueError("Sensor names must be nonempty and unique")
            floors[name] = float(floor)
        baseline_path, input_path = Path(args.baseline), Path(args.input)
        if baseline_path.samefile(input_path):
            raise ValueError("Use separate baseline and monitoring files")
        max_gap = None
        if args.max_gap_seconds is not None:
            if args.timestamp_column is None:
                raise ValueError("--max-gap-seconds requires --timestamp-column")
            max_gap = parse_max_gap(args.max_gap_seconds)
        timestamps = None
        if args.timestamp_column is not None:
            if not args.timestamp_column.strip() or args.timestamp_column in floors:
                raise ValueError("Timestamp column must be nonblank and distinct from sensors")
            timestamps = TimestampOrder(args.timestamp_column, max_gap)
        detector = BaselineDetector(floors, floors, args.threshold)
        detector.fit(read_rows(args.baseline, floors, timestamps))
        for index, row in enumerate(read_rows(args.input, floors, timestamps), start=1):
            results = detector.score(row)
            output = {"row": index, "anomalous": any(r.anomalous for r in results),
                      "sensors": [asdict(r) for r in results]}
            if timestamps is not None:
                output["timestamp"] = timestamps.last.isoformat().replace("+00:00", "Z")
            print(json.dumps(output, allow_nan=False))
    except (OSError, ValueError, csv.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
