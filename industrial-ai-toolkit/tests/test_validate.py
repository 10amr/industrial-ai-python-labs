import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from industrial_ai.validate import validate_records


def row(n=1, score=0.0, flagged=False, timestamp=None):
    value = {"row": n, "anomalous": flagged,
             "sensors": [{"sensor": "temp", "value": 20.0, "score": score,
                          "anomalous": flagged}]}
    if timestamp is not None:
        value["timestamp"] = timestamp
    return value


def stream(*items):
    return io.StringIO("".join(json.dumps(item) + "\n" for item in items))


class ValidateTests(unittest.TestCase):
    def test_normal_and_timed_contract(self):
        result = validate_records(stream(row(), row(2, 3.5, True)),
                                  expected_rows=2, threshold=3.5)
        self.assertEqual(result["rows"], 2)
        self.assertEqual(result["anomalous_rows"], 1)
        self.assertTrue(result["expected_rows_checked"])
        self.assertTrue(result["threshold_checked"])
        self.assertTrue(validate_records(stream(
            row(timestamp="2026-01-01T10:00:00Z"),
            row(2, timestamp="2026-01-01T10:00:00.000001Z")))["timestamped"])

    def test_detects_partial_and_excess_with_known_count(self):
        self.assertFalse(validate_records(stream(row()))["expected_rows_checked"])
        for n in (1, 3):
            with self.assertRaises(ValueError):
                validate_records(stream(row(), row(2)), expected_rows=n)

    def test_malformed_and_duplicate_keys_nonfinite(self):
        for text in ('{"row":1,"row":1}', '{"row":NaN}', '{"row":', "", "\n"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                validate_records(io.StringIO(text))

    def test_invalid_row_sensor_flags_and_numbers(self):
        cases = []
        bad = row(); bad["row"] = True; cases.append(bad)
        bad = row(); bad["row"] = 2; cases.append(bad)
        bad = row(); bad["anomalous"] = True; cases.append(bad)
        bad = row(); bad["sensors"] = []; cases.append(bad)
        bad = row(); bad["sensors"].append(copy.deepcopy(bad["sensors"][0])); cases.append(bad)
        bad = row(); bad["sensors"][0]["score"] = -1; cases.append(bad)
        bad = row(); bad["sensors"][0]["value"] = False; cases.append(bad)
        bad = row(); bad["sensors"][0]["score"] = float("inf"); cases.append(bad)
        bad = row(); bad["sensors"][0]["anomalous"] = 1; cases.append(bad)
        bad = row(); bad["extra"] = "unexpected"; cases.append(bad)
        for obj in cases:
            with self.subTest(obj=obj), self.assertRaises(ValueError):
                validate_records(stream(obj))
        with self.assertRaisesRegex(ValueError, "threshold"):
            validate_records(stream(row(score=3.5, flagged=False)), threshold=3.5)

    def test_changed_sensor_sequence_and_timestamp_policy(self):
        bad = row(2); bad["sensors"][0]["sensor"] = "vibration"
        with self.assertRaisesRegex(ValueError, "sensor sequence"):
            validate_records(stream(row(), bad))
        with self.assertRaisesRegex(ValueError, "consistently"):
            validate_records(stream(row(), row(2, timestamp="2026-01-01T10:00:00Z")))
        with self.assertRaisesRegex(ValueError, "UTC Z"):
            validate_records(stream(row(timestamp="2026-01-01T15:00:00+05:00")))
        with self.assertRaisesRegex(ValueError, "increase strictly"):
            validate_records(stream(row(timestamp="2026-01-01T10:00:00Z"),
                                    row(2, timestamp="2026-01-01T10:00:00Z")))

    def test_actual_scoring_and_validator_cli(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "scores.jsonl"
            r = subprocess.run([sys.executable, "-m", "industrial_ai.cli",
                "--baseline", str(root / "examples/healthy.csv"),
                "--input", str(root / "examples/monitoring.csv"),
                "--sensor", "temperature=0.1", "--sensor", "vibration=0.01",
                "--output", str(out)], capture_output=True, text=True, timeout=5)
            self.assertEqual(r.returncode, 0, r.stderr)
            cmd = [sys.executable, "-m", "industrial_ai.validate", "--input", str(out),
                   "--expected-rows", "4", "--threshold", "3.5"]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads(r.stdout)["anomalous_rows"], 2)
            out.write_text("\n".join(out.read_text().splitlines()[:3]) + "\n")
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertEqual(r.stdout, "")


if __name__ == "__main__":
    unittest.main()
