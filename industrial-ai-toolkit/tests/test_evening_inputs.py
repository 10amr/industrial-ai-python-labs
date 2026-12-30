import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from industrial_ai.cli import main
from industrial_ai.detector import BaselineDetector


class Inputs(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.base = self.root / "healthy.csv"
        self.monitor = self.root / "monitor.csv"
        self.dest = self.root / "out.jsonl"
        self.base.write_bytes(b"x,note\n" + b"20,ok\n" * 5)
        self.monitor.write_bytes(b"x,note\n20,ok\n21,ok\n")
        self.args = ["--baseline", str(self.base), "--input", str(self.monitor),
                     "--sensor", "x=0.1"]

    def run_cli(self, *extra):
        return subprocess.run([sys.executable, "-m", "industrial_ai.cli",
                               *self.args, *extra], capture_output=True, text=True,
                              timeout=5)

    def direct(self, *extra):
        err, out = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            rc = main([*self.args, *extra])
        return rc, out.getvalue(), err.getvalue()

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO test requires mkfifo")
    def test_fifo_inputs_reject_without_blocking(self):
        for path in (self.base, self.monitor):
            with self.subTest(path=path):
                data = path.read_bytes()
                path.unlink()
                try:
                    os.mkfifo(path)
                    r = self.run_cli("--output", str(self.dest))
                    self.assertEqual(r.returncode, 2, r.stderr)
                    self.assertIn("regular file", r.stderr)
                    self.assertFalse(self.dest.exists())
                finally:
                    path.unlink()
                    path.write_bytes(data)

    def test_directory_input_rejects(self):
        self.monitor.unlink()
        self.monitor.mkdir()
        r = self.run_cli("--output", str(self.dest))
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("regular file", r.stderr)
        self.assertFalse(self.dest.exists())

    def test_identity_checked_on_open_descriptors(self):
        # Simulate the input path being redirected to the baseline when opened,
        # after a successful path stat. The actual open descriptors must match.
        real_open = os.open
        def redirected(path, flags, *args, **kwargs):
            if Path(path) == self.monitor:
                path = self.base
            return real_open(path, flags, *args, **kwargs)
        with patch("industrial_ai.cli.os.open", side_effect=redirected):
            rc, out, err = self.direct("--output", str(self.dest))
        self.assertEqual(rc, 2)
        self.assertIn("separate baseline and monitoring", err)
        self.assertEqual(out, "")
        self.assertFalse(self.dest.exists())

    @unittest.skipUnless(os.name == "posix", "POSIX open-file replacement test")
    def test_monitor_open_descriptor_stays_pinned(self):
        replacement = self.root / "replacement.csv"
        replacement.write_bytes(b"x,note\n99,replacement\n")
        old_fit = BaselineDetector.fit
        def replace_and_fit(detector, rows, **kwargs):
            os.replace(replacement, self.monitor)
            return old_fit(detector, rows, **kwargs)
        with patch.object(BaselineDetector, "fit", replace_and_fit):
            rc, out, err = self.direct()
        self.assertEqual(rc, 0, err)
        values = [json.loads(line)["sensors"][0]["value"] for line in out.splitlines()]
        self.assertEqual(values, [20, 21])
        self.assertIn(b"99", self.monitor.read_bytes())

    @unittest.skipUnless(os.name == "posix" and hasattr(os, "mkfifo"), "POSIX FIFO test")
    def test_descriptor_check_rejects_fifo_substitution(self):
        fifo = self.root / "replacement-fifo"
        os.mkfifo(fifo)
        real_open = os.open
        def redirected(path, flags, *args, **kwargs):
            if Path(path) == self.monitor:
                self.assertTrue(flags & os.O_NONBLOCK)
                path = fifo
            return real_open(path, flags, *args, **kwargs)
        with patch("industrial_ai.cli.os.open", side_effect=redirected):
            rc, out, err = self.direct("--output", str(self.dest))
        self.assertEqual(rc, 2)
        self.assertIn("regular file", err)
        self.assertFalse(self.dest.exists())

    def test_record_budget_exact_multiline_unicode(self):
        record = '20,"я\nб"\n'
        self.monitor.write_bytes(("x,note\n" + record).encode("utf-8"))
        count = len(record)
        self.assertGreater(len(record.encode("utf-8")), count)
        r = self.run_cli("--max-csv-record-chars", str(count))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(r.stdout.splitlines()), 1)
        r = self.run_cli("--max-csv-record-chars", str(count - 1),
                         "--output", str(self.dest))
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("character budget", r.stderr)
        self.assertFalse(self.dest.exists())

    def test_record_budget_header_and_late_record(self):
        r = self.run_cli("--max-csv-record-chars", "6")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("character budget", r.stderr)
        self.assertEqual(r.stdout, "")
        self.monitor.write_bytes(b"x,note\n20,ok\n21," + b"a" * 10000 + b"\n")
        r = self.run_cli("--max-csv-record-chars", "8")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertEqual(len(r.stdout.splitlines()), 1)
        r = self.run_cli("--max-csv-record-chars", "8", "--output", str(self.dest))
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertFalse(self.dest.exists())
        self.assertEqual(list(self.root.glob(".industrial-ai-*")), [])
        r = self.run_cli("--max-csv-record-chars", "0")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("positive", r.stderr)
        r = self.run_cli("--max-csv-record-chars", str(sys.maxsize))
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("platform range", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_record_budget_crlf_final_no_newline(self):
        self.base.write_bytes(b"x,note\r\n" + b"20,ok\r\n" * 5)
        self.monitor.write_bytes(b"x,note\r\n20,ok")
        r = self.run_cli("--max-csv-record-chars", "8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(r.stdout.splitlines()), 1)
        r = self.run_cli("--max-csv-record-chars", "7")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("character budget", r.stderr)

    def test_nul_header_rejected_even_when_unselected(self):
        for path in (self.base, self.monitor):
            with self.subTest(path=path):
                original = path.read_bytes()
                path.write_bytes(original.replace(b"x,note", b"x,no\x00te"))
                try:
                    r = self.run_cli("--output", str(self.dest))
                    self.assertEqual(r.returncode, 2, r.stderr)
                    # Python 3.10 rejects NUL in csv.reader before our field checks.
                    self.assertRegex(r.stderr, r"NUL character in CSV header|malformed CSV: line contains NUL")
                    self.assertFalse(self.dest.exists())
                finally:
                    path.write_bytes(original)

    def test_nul_in_late_unselected_multiline_field_is_atomic(self):
        self.monitor.write_bytes(b'x,note\n20,ok\n21,"line\nwith\x00nul"\n')
        for extra in ((), ("--max-csv-record-chars", "128")):
            with self.subTest(extra=extra):
                r = self.run_cli(*extra)
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertRegex(r.stderr, r"NUL character in CSV record|malformed CSV: line contains NUL")
                self.assertEqual(len(r.stdout.splitlines()), 1)
                r = self.run_cli(*extra, "--output", str(self.dest))
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertFalse(self.dest.exists())
                self.assertEqual(list(self.root.glob(".industrial-ai-*")), [])

    def test_matching_headers_permit_reordered_columns(self):
        self.monitor.write_bytes(b"note,x\nok,20\nok,21\n")
        strict = self.run_cli("--match-headers")
        ordinary = self.run_cli()
        self.assertEqual(strict.returncode, 0, strict.stderr)
        self.assertEqual(strict.stdout, ordinary.stdout)

    def test_header_drift_is_opt_in_atomic(self):
        for header, data in [("x,other", "20,ok"), ("x", "20"),
                             ("x,note,extra", "20,ok,1")]:
            with self.subTest(header=header):
                self.monitor.write_text(header + "\n" + data + "\n")
                ordinary = self.run_cli()
                self.assertEqual(ordinary.returncode, 0, ordinary.stderr)
                r = self.run_cli("--match-headers", "--output", str(self.dest))
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertIn("header set differs", r.stderr)
                self.assertFalse(self.dest.exists())
                self.assertEqual(r.stdout, "")


if __name__ == "__main__":
    unittest.main()
