import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from industrial_ai.validate import validate_records


def observation(n):
    return json.dumps({"row": n, "anomalous": False, "sensors": [
        {"sensor": "حرارة", "value": 20.0, "score": 0.0, "anomalous": False}
    ]}, ensure_ascii=False)


class BoundedStream(io.StringIO):
    def __init__(self, value):
        super().__init__(value)
        self.read_sizes = []

    def __iter__(self):
        raise AssertionError("unbounded iteration")

    def readline(self, size=-1):
        if size < 1:
            raise AssertionError("unbounded readline")
        self.read_sizes.append(size)
        return super().readline(size)


class ValidatorBudgetTests(unittest.TestCase):
    def test_exact_unicode_crlf_and_eof_boundaries(self):
        for suffix in ("\r\n", "\n", ""):
            with self.subTest(suffix=suffix):
                line = observation(1) + suffix
                cap = len(line)
                source = BoundedStream(line)
                self.assertEqual(validate_records(source, max_line_chars=cap)["rows"], 1)
                self.assertEqual(source.read_sizes, [cap + 1, cap + 1])
                with self.assertRaisesRegex(ValueError, "line 1.*budget"):
                    validate_records(BoundedStream(line), max_line_chars=cap - 1)

    def test_large_late_line_bound_before_parsing(self):
        good = observation(1) + "\n"
        source = BoundedStream(good + "x" * 1000000)
        cap = len(good)
        with self.assertRaisesRegex(ValueError, "line 2.*budget"):
            validate_records(source, max_line_chars=cap)
        self.assertEqual(source.tell(), len(good) + cap + 1)
        self.assertEqual(source.read_sizes, [cap + 1, cap + 1])

    def test_bad_limit_rejected_and_default_preserved(self):
        for limit in (False, 0, -1, 1.5, sys.maxsize):
            with self.subTest(limit=limit), self.assertRaisesRegex(ValueError, "budget"):
                validate_records(io.StringIO(observation(1)), max_line_chars=limit)
        self.assertEqual(validate_records(io.StringIO(observation(1)))["rows"], 1)

    def test_actual_cli_success_and_no_summary_on_late_rejection(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "scores.jsonl"
            lines = [observation(1) + "\r\n", observation(2)]
            cap = max(map(len, lines))
            path.write_bytes("".join(lines).encode("utf-8"))
            cmd = [sys.executable, "-m", "industrial_ai.validate", "--input", str(path),
                   "--expected-rows", "2", "--max-jsonl-line-chars", str(cap)]
            ok = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertEqual(json.loads(ok.stdout)["rows"], 2)
            path.write_bytes((lines[0] + lines[1] + " " * cap).encode("utf-8"))
            bad = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            self.assertEqual(bad.returncode, 2, bad.stderr)
            self.assertEqual(bad.stdout, "")
            self.assertIn("JSONL line 2", bad.stderr)
            self.assertIn("budget", bad.stderr)
