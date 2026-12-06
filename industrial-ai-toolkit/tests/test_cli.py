import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class CliTests(unittest.TestCase):
    def run_cli(self, monitoring, baseline="temp,tag\n20,a\n20,b\n20,c\n20,d\n20,e\n"):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            healthy = root / "healthy.csv"
            current = root / "monitoring.csv"
            healthy.write_text(baseline, encoding="utf-8")
            current.write_text(monitoring, encoding="utf-8")
            return subprocess.run(
                [sys.executable, "-m", "industrial_ai.cli",
                 "--baseline", str(healthy), "--input", str(current),
                 "--sensor", "temp=0.1"],
                capture_output=True, text=True, check=False,
            )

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


if __name__ == "__main__":
    unittest.main()
