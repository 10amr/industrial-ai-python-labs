"""CSV input, one JSON object per observation on standard output."""
import argparse
import csv
import json
import os
import re
import stat
import sys
from contextlib import contextmanager, nullcontext
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from math import isfinite
from pathlib import Path
from .detector import BaselineDetector
from .output import new_output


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


@contextmanager
def open_csv_file(path, *, label="CSV input"):
    """Pin an ordinary CSV file descriptor before identity checks or parsing."""
    path = Path(path)
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError(f"{path}: {label} must be a regular file")
    # O_NONBLOCK prevents waiting on a FIFO substituted after the precheck
    # on platforms that support it. Binary mode keeps newline handling explicit.
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError(f"{path}: {label} must be a regular file")
        stream = os.fdopen(fd, "r", encoding="utf-8-sig", newline="")
    except BaseException:
        os.close(fd)
        raise
    with stream:
        yield stream


class RecordBudget:
    """Bound decoded characters consumed by one logical CSV record."""
    def __init__(self, stream, limit, location):
        if type(limit) is not int or not 1 <= limit < sys.maxsize:
            raise ValueError("CSV record character budget must be positive and within platform range")
        self.stream = stream
        self.limit = limit
        self.location = location
        self.remaining = limit

    def reset(self):
        self.remaining = self.limit

    def __iter__(self):
        return self

    def __next__(self):
        line = self.stream.readline(self.remaining + 1)
        if not line:
            raise StopIteration
        if len(line) > self.remaining:
            raise ValueError(f"{self.location}: CSV record exceeds configured character budget")
        self.remaining -= len(line)
        return line


class HeaderContract:
    """Optional exact header-name agreement, independent of column ordering."""
    def __init__(self):
        self.expected = None

    def observe(self, headers, path):
        current = frozenset(headers)
        if self.expected is None:
            self.expected = current
        elif current != self.expected:
            missing = sorted(self.expected - current)
            extra = sorted(current - self.expected)
            raise ValueError(f"{path}: CSV header set differs from baseline "
                             f"(missing: {missing!r}; extra: {extra!r})")


def read_stream_rows(stream, path, sensors, timestamps=None, *,
                     max_record_chars=None, header_contract=None):
    lines = (RecordBudget(stream, max_record_chars, path)
             if max_record_chars is not None else stream)
    reader = csv.reader(lines, strict=True)
    try:
        headers = next(reader, [])
        if max_record_chars is not None:
            lines.reset()
        if any('\x00' in name for name in headers):
            raise ValueError(f"{path}: NUL character in CSV header")
        if (not headers or any(not name.strip() for name in headers)
                or len(set(headers)) != len(headers)):
            raise ValueError(f"{path}: missing, blank or duplicate CSV headers")
        if header_contract is not None:
            header_contract.observe(headers, path)
        missing = set(sensors).difference(headers)
        if missing:
            raise ValueError(f"{path}: required sensors missing: {', '.join(sorted(missing))}")
        if timestamps is not None and timestamps.column not in headers:
            raise ValueError(f"{path}: timestamp column missing: {timestamps.column}")
        seen = False
        for values in reader:
            if max_record_chars is not None:
                lines.reset()
            if not values:
                continue
            location = f"{path}:{reader.line_num}"
            if any("\x00" in value for value in values):
                raise ValueError(f"{location}: NUL character in CSV record")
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


def read_rows(path, sensors, timestamps=None):
    """Read an ordinary file with the legacy permissive header schema."""
    with open_csv_file(path) as stream:
        yield from read_stream_rows(stream, path, sensors, timestamps)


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
    parser.add_argument("--output", metavar="NEW_FILE",
                        help="Publish complete JSONL to a new file only after validation")
    parser.add_argument("--max-baseline-rows", type=int, metavar="ROWS",
                        help="Reject a baseline exceeding this explicit row budget")
    parser.add_argument("--max-monitoring-rows", type=int, metavar="ROWS",
                        help="Reject monitoring exceeding this explicit row budget")
    parser.add_argument("--max-csv-record-chars", type=int, metavar="CHARS",
                        help="Reject header or logical CSV records exceeding this decoded character budget")
    parser.add_argument("--match-headers", action="store_true",
                        help="Require the same CSV header names in both files (order may differ)")
    args = parser.parse_args(argv)
    try:
        floors = {}
        for item in args.sensor:
            name, floor = item.split("=", 1)
            if not name.strip() or name in floors:
                raise ValueError("Sensor names must be nonempty and unique")
            floors[name] = float(floor)
        baseline_path, input_path = Path(args.baseline), Path(args.input)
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
        if args.max_monitoring_rows is not None and args.max_monitoring_rows < 1:
            raise ValueError("Monitoring row budget must be positive")
        if (args.max_csv_record_chars is not None
                and not 1 <= args.max_csv_record_chars < sys.maxsize):
            raise ValueError("CSV record character budget must be positive and within platform range")
        contract = HeaderContract() if args.match_headers else None
        detector = BaselineDetector(floors, floors, args.threshold)
        with open_csv_file(baseline_path) as baseline_stream, open_csv_file(input_path) as monitor_stream:
            if os.path.samestat(os.fstat(baseline_stream.fileno()),
                                os.fstat(monitor_stream.fileno())):
                raise ValueError("Use separate baseline and monitoring files")
            read_options = {"max_record_chars": args.max_csv_record_chars,
                            "header_contract": contract}
            detector.fit(read_stream_rows(baseline_stream, args.baseline, floors, timestamps,
                                          **read_options),
                         max_rows=args.max_baseline_rows)
            with (new_output(args.output) if args.output is not None else
                  nullcontext(sys.stdout)) as stream:
                for index, row in enumerate(read_stream_rows(monitor_stream, args.input, floors, timestamps,
                                                             **read_options), start=1):
                    if args.max_monitoring_rows is not None and index > args.max_monitoring_rows:
                        raise ValueError("Monitoring exceeds configured row budget")
                    results = detector.score(row)
                    output = {"row": index, "anomalous": any(r.anomalous for r in results),
                              "sensors": [asdict(r) for r in results]}
                    if timestamps is not None:
                        output["timestamp"] = timestamps.last.isoformat().replace("+00:00", "Z")
                    print(json.dumps(output, allow_nan=False), file=stream)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
