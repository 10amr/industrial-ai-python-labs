"""Validate the candidate JSONL output contract without refitting a model."""
import argparse
import json
import sys
from math import isfinite

from .cli import TimestampOrder, open_csv_file


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def _no_constant(_):
    raise ValueError("nonfinite JSON constant")


def _number(value):
    if type(value) not in (int, float):
        return False
    try:
        return isfinite(value)
    except OverflowError:
        return False


def _bounded_lines(stream, limit):
    """Read no more than limit + 1 decoded characters per JSONL line."""
    if type(limit) is not int or not 1 <= limit < sys.maxsize:
        raise ValueError("JSONL line character budget must be positive and within platform range")
    line_number = 0
    while True:
        line = stream.readline(limit + 1)
        if not line:
            return
        line_number += 1
        if len(line) > limit:
            raise ValueError(f"JSONL line {line_number}: exceeds configured character budget")
        yield line


def validate_records(stream, *, expected_rows=None, threshold=None, max_line_chars=None):
    """Check structure/order/flag consistency, not truth or data coverage.

    Supply a known independent expected_rows value to detect truncation.
    Supply the exact threshold used by the scoring run to additionally check
    per-sensor flag consistency. Neither can be inferred from output alone.
    An optional max_line_chars bounds decoded characters per physical line,
    including any line terminator; the stream must support bounded readline.
    """
    if expected_rows is not None and (type(expected_rows) is not int or expected_rows < 1):
        raise ValueError("Expected rows must be a positive integer")
    if threshold is not None and (not _number(threshold) or threshold <= 0):
        raise ValueError("Threshold must be finite and positive")

    names = None
    timestamped = None
    order = TimestampOrder("timestamp")
    count = flagged = 0
    lines = stream if max_line_chars is None else _bounded_lines(stream, max_line_chars)
    for line_number, line in enumerate(lines, start=1):
        location = f"JSONL line {line_number}"
        try:
            obj = json.loads(line, object_pairs_hook=_unique_pairs, parse_constant=_no_constant)
            if not isinstance(obj, dict):
                raise ValueError("expected one JSON object")
            keys = {"row", "anomalous", "sensors"}
            with_time = "timestamp" in obj
            if with_time:
                keys.add("timestamp")
            if set(obj) != keys:
                raise ValueError("unexpected or missing row fields")
            if type(obj["row"]) is not int or obj["row"] != line_number:
                raise ValueError("row numbers must start at 1 and increase by 1")
            if type(obj["anomalous"]) is not bool:
                raise ValueError("overall flag must be boolean")
            if timestamped is not None and with_time != timestamped:
                raise ValueError("timestamp field must appear consistently")
            timestamped = with_time
            if with_time:
                value = obj["timestamp"]
                if not isinstance(value, str) or not value.endswith("Z"):
                    raise ValueError("timestamp must use explicit UTC Z")
                order.observe(value, location)
            readings = obj["sensors"]
            if not isinstance(readings, list) or not readings:
                raise ValueError("expected a nonempty sensor list")
            current = []
            seen_names = set()
            row_flags = []
            for reading in readings:
                if not isinstance(reading, dict) or set(reading) != {"sensor", "value", "score", "anomalous"}:
                    raise ValueError("unexpected or missing sensor fields")
                sensor = reading["sensor"]
                if not isinstance(sensor, str) or not sensor.strip() or sensor in seen_names:
                    raise ValueError("sensor names must be distinct nonblank strings")
                current.append(sensor)
                seen_names.add(sensor)
                if not _number(reading["value"]) or not _number(reading["score"]) or reading["score"] < 0:
                    raise ValueError("value and nonnegative score must be finite numbers")
                flag = reading["anomalous"]
                if type(flag) is not bool:
                    raise ValueError("sensor flag must be boolean")
                if threshold is not None and flag != (reading["score"] >= threshold):
                    raise ValueError("sensor flag disagrees with supplied threshold")
                row_flags.append(flag)
            if names is not None and names != current:
                raise ValueError("sensor sequence changed")
            names = current
            if obj["anomalous"] != any(row_flags):
                raise ValueError("overall flag disagrees with sensor flags")
            if expected_rows is not None and line_number > expected_rows:
                raise ValueError("more rows than expected")
            count = line_number
            flagged += int(obj["anomalous"])
        except (ValueError, RecursionError) as exc:
            raise ValueError(f"{location}: {exc}") from exc
    if not count:
        raise ValueError("no JSONL observations")
    if expected_rows is not None and count != expected_rows:
        raise ValueError(f"expected {expected_rows} rows, found {count}")
    return {"rows": count, "anomalous_rows": flagged, "sensors": names,
            "timestamped": timestamped, "expected_rows_checked": expected_rows is not None,
            "threshold_checked": threshold is not None}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="JSONL file produced by the toolkit")
    parser.add_argument("--expected-rows", type=int, help="Independently known exact row count")
    parser.add_argument("--threshold", type=float, help="Exact score threshold used for this run")
    parser.add_argument("--max-jsonl-line-chars", type=int, metavar="CHARS",
                        help="Reject lines exceeding this decoded character budget")
    args = parser.parse_args(argv)
    try:
        with open_csv_file(args.input, label="JSONL input") as stream:
            result = validate_records(stream, expected_rows=args.expected_rows, threshold=args.threshold,
                                      max_line_chars=args.max_jsonl_line_chars)
        print(json.dumps(result, allow_nan=False))
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
