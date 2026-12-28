import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class CliTests(unittest.TestCase):
    def run_cli(self, monitoring, baseline="temp,tag\n20,a\n20,b\n20,c\n20,d\n20,e\n",
                extra=()):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            healthy = root / "healthy.csv"
            current = root / "monitoring.csv"
            healthy.write_text(baseline, encoding="utf-8")
            current.write_text(monitoring, encoding="utf-8")
            return subprocess.run(
                [sys.executable, "-m", "industrial_ai.cli",
                 "--baseline", str(healthy), "--input", str(current),
                 "--sensor", "temp=0.1", *extra],
                capture_output=True, text=True, check=False,
            )

    def test_rejects_hardlinked_baseline_and_monitoring(self):
        with tempfile.TemporaryDirectory() as work:
            healthy = Path(work) / "healthy.csv"
            current = Path(work) / "monitoring.csv"
            healthy.write_text("temp\n20\n20\n20\n20\n20\n", encoding="utf-8")
            try:
                os.link(healthy, current)
            except OSError as exc:
                self.skipTest(f"hard links unavailable in test filesystem: {exc}")
            command = [sys.executable, "-m", "industrial_ai.cli",
                       "--baseline", str(healthy), "--input", str(current),
                       "--sensor", "temp=0.1"]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertIn("Use separate baseline and monitoring files", result.stderr)
            # Distinct files can legitimately have identical sensor values.
            current.unlink()
            current.write_bytes(healthy.read_bytes())
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(result.stdout.splitlines()), 5)

    def test_path_aliases_and_missing_files(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            healthy = root / "healthy.csv"
            healthy.write_text("temp\n20\n20\n20\n20\n20\n", encoding="utf-8")
            aliases = [healthy, root / "." / healthy.name]
            link = root / "symlink.csv"
            try:
                link.symlink_to(healthy.name)
            except OSError:
                pass  # Some Windows hosts restrict symlink creation.
            else:
                aliases.append(link)
            for alias in aliases:
                with self.subTest(alias=alias):
                    result = subprocess.run(
                        [sys.executable, "-m", "industrial_ai.cli",
                         "--baseline", str(healthy), "--input", str(alias),
                         "--sensor", "temp=0.1"], capture_output=True, text=True)
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("Use separate baseline and monitoring files", result.stderr)
            missing = root / "missing.csv"
            loop = root / "loop.csv"
            invalid = [missing]
            try:
                loop.symlink_to(loop.name)
            except OSError:
                pass
            else:
                invalid.append(loop)
            for path in invalid:
                with self.subTest(path=path):
                    result = subprocess.run(
                        [sys.executable, "-m", "industrial_ai.cli",
                         "--baseline", str(healthy), "--input", str(path),
                         "--sensor", "temp=0.1"], capture_output=True, text=True)
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("Error:", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)

    def test_valid_multiline_metadata(self):
        result = self.run_cli('temp,tag\n20,"one\ntwo"\n21,other\n')
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual([(r["row"], r["anomalous"]) for r in rows],
                         [(1, False), (2, True)])

    def test_rejects_long_and_short_records(self):
        for row in ("20,x,extra", "20"):
            with self.subTest(row=row):
                result = self.run_cli(f"temp,tag\n{row}\n")
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn("monitoring.csv:2:", result.stderr)
                self.assertIn("expected 2 fields", result.stderr)

    def test_rejects_bad_quoting(self):
        result = self.run_cli('temp,tag\n20,"unclosed\n')
        self.assertEqual(result.returncode, 2)
        self.assertIn("malformed CSV", result.stderr)

    def test_rejects_blank_header(self):
        result = self.run_cli("temp, \n20,x\n")
        self.assertEqual(result.returncode, 2)
        self.assertIn("blank or duplicate", result.stderr)

    def test_rejects_header_only(self):
        result = self.run_cli("temp,tag\n")
        self.assertEqual(result.returncode, 2)
        self.assertIn("no observation rows", result.stderr)

    def test_reports_line_for_invalid_sensor(self):
        result = self.run_cli('temp,tag\n20,"one\ntwo"\nabc,x\n')
        self.assertEqual(result.returncode, 2)
        self.assertIn("monitoring.csv:4:", result.stderr)
        self.assertIn("Missing or invalid sensor: temp", result.stderr)

    def test_reports_baseline_line_for_invalid_sensor(self):
        result = self.run_cli("temp,tag\n20,x\n", baseline="temp,tag\nNaN,x\n")
        self.assertEqual(result.returncode, 2)
        self.assertIn("healthy.csv:2:", result.stderr)
        self.assertIn("Non-finite sensor value: temp", result.stderr)


    def run_timed(self, *timestamps, baseline_times=None, extra=()):
        if baseline_times is None:
            baseline_times = [f"2026-01-01T10:00:0{i}Z" for i in range(5)]
        baseline = "temp,ts\n" + "".join(f"20,{stamp}\n" for stamp in baseline_times)
        monitoring = "temp,ts\n" + "".join(f"21,{stamp}\n" for stamp in timestamps)
        return self.run_cli(monitoring, baseline, ("--timestamp-column", "ts", *extra))

    def test_timestamps_are_normalized_without_changing_scores(self):
        result = self.run_timed("2026-01-01T11:00:05+01:00", "2026-01-01T10:00:05.001Z",
                                "2026-01-01T10:00:05.12345Z")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual([r["timestamp"] for r in rows],
                         ["2026-01-01T10:00:05Z", "2026-01-01T10:00:05.001000Z",
                          "2026-01-01T10:00:05.123450Z"])
        self.assertTrue(all(r["anomalous"] for r in rows))
        legacy = self.run_cli("temp,tag\n21,a\n")
        self.assertNotIn("timestamp", json.loads(legacy.stdout))

    def test_timestamp_overlap_uses_instants_not_text(self):
        for stamp in ("2026-01-01T11:00:04+01:00", "2026-01-01T10:00:03Z"):
            with self.subTest(stamp=stamp):
                result = self.run_timed(stamp)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn("monitoring.csv:2:", result.stderr)
                self.assertIn("timestamps must increase strictly", result.stderr)

    def test_timestamp_regression_within_each_file(self):
        for result, location in (
            (self.run_timed("2026-01-01T10:00:05Z", "2026-01-01T10:00:04Z"),
             "monitoring.csv:3:"),
            (self.run_timed("2026-01-01T10:00:05Z",
                            baseline_times=["2026-01-01T10:00:03Z", "2026-01-01T10:00:02Z"]),
             "healthy.csv:3:"),
        ):
            with self.subTest(location=location):
                self.assertEqual(result.returncode, 2)
                self.assertIn(location, result.stderr)
                self.assertIn("timestamps must increase strictly", result.stderr)

    def test_timestamp_rejects_missing_naive_and_invalid_values(self):
        for stamp in ("", "2026-01-01T10:00:05", "2026-02-30T10:00:05Z",
                      "2026-01-01T10:00:05-00:00", "2026-01-01T10:00:05+01:60",
                      "0001-01-01T00:00:00+01:00"):
            with self.subTest(stamp=stamp):
                result = self.run_timed(stamp)
                self.assertEqual(result.returncode, 2)
                self.assertIn("invalid timestamp", result.stderr)

    def test_timestamp_requires_column_in_both_files(self):
        good = "temp,ts\n" + "".join(f"20,2026-01-01T10:00:0{i}Z\n" for i in range(5))
        bad = "temp,tag\n20,a\n"
        for baseline, monitoring, name in ((good, bad, "monitoring.csv"),
                                           (bad, good, "healthy.csv")):
            with self.subTest(name=name):
                result = self.run_cli(monitoring, baseline, ("--timestamp-column", "ts"))
                self.assertEqual(result.returncode, 2)
                self.assertIn(f"{name}: timestamp column missing: ts", result.stderr)

    def test_explicit_gap_boundaries_and_partial_output(self):
        result = self.run_timed("2026-01-01T11:00:05+01:00",
                                "2026-01-01T10:00:06.000001Z",
                                extra=("--max-gap-seconds", "1.000000"))
        self.assertEqual(result.returncode, 2)
        self.assertEqual(len(result.stdout.splitlines()), 1)
        self.assertEqual(json.loads(result.stdout)["timestamp"], "2026-01-01T10:00:05Z")
        self.assertIn("monitoring.csv:3:", result.stderr)
        self.assertIn("exceeds --max-gap-seconds limit", result.stderr)

    def test_explicit_gap_applies_in_baseline_and_between_files(self):
        for result, location in (
            (self.run_timed("2026-01-01T10:00:06Z", extra=("--max-gap-seconds", "1")),
             "monitoring.csv:2:"),
            (self.run_timed("2026-01-01T10:00:05Z",
                            baseline_times=["2026-01-01T10:00:00Z", "2026-01-01T10:00:02Z"],
                            extra=("--max-gap-seconds", "1")), "healthy.csv:3:"),
        ):
            with self.subTest(location=location):
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn(location, result.stderr)
                self.assertIn("exceeds --max-gap-seconds limit", result.stderr)

    def test_explicit_gap_requires_timestamp_and_positive_decimal(self):
        result = self.run_cli("temp,tag\n21,a\n", extra=("--max-gap-seconds", "1"))
        self.assertEqual(result.returncode, 2)
        self.assertIn("requires --timestamp-column", result.stderr)
        for limit in ("0", "0.000000", "-1", "nan", "inf", "1e-3", "0.0000001", "9" * 50):
            with self.subTest(limit=limit):
                result = self.run_timed("2026-01-01T10:00:05Z",
                                        extra=("--max-gap-seconds", limit))
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn("--max-gap-seconds", result.stderr)

    def test_default_does_not_infer_a_maximum_gap(self):
        result = self.run_timed("2026-01-02T10:00:05Z")
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
