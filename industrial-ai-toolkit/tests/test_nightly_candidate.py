import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from industrial_ai.detector import BaselineDetector, finite_median
from industrial_ai.output import new_output


class NewOutputTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.base = self.root / "healthy.csv"
        self.monitor = self.root / "monitor.csv"
        self.dest = self.root / "result.jsonl"
        self.base.write_text("temp\n20\n20\n20\n20\n20\n")
        self.monitor.write_text("temp\n20\n21\n")

    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "industrial_ai.cli",
            "--baseline", str(self.base), "--input", str(self.monitor),
            "--sensor", "temp=0.1", *args], capture_output=True, text=True)

    def test_complete_and_legacy_identical(self):
        legacy = self.run_cli()
        atomic = self.run_cli("--output", str(self.dest))
        self.assertEqual(atomic.returncode, 0, atomic.stderr)
        self.assertEqual(atomic.stdout, "")
        self.assertEqual(self.dest.read_text(), legacy.stdout)
        self.assertEqual([json.loads(r)["anomalous"] for r in legacy.stdout.splitlines()], [False, True])
        self.assertFalse(list(self.root.glob(".industrial-ai-*")))

    def test_late_error_leaves_no_file(self):
        self.monitor.write_text("temp\n20\nNaN\n")
        result = self.run_cli("--output",str(self.dest))
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertFalse(self.dest.exists())
        self.assertEqual(result.stdout, "")
        self.assertFalse(list(self.root.glob(".industrial-ai-*")))
        self.assertEqual(len(self.run_cli().stdout.splitlines()), 1)

    def test_refuses_existing_input_and_symlink(self):
        self.dest.write_text("keep")
        for path in (self.base, self.monitor, self.dest):
            before = path.read_bytes()
            r = self.run_cli("--output", str(path))
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertEqual(path.read_bytes(), before)
        link = self.root / "dangling"
        try:
            link.symlink_to(self.root / "nonexistent")
        except OSError:
            self.skipTest("symlinks unavailable")
        self.assertEqual(self.run_cli("--output",str(link)).returncode,2)
        self.assertTrue(link.is_symlink())
        self.assertFalse((self.root / "nonexistent").exists())

    def test_concurrent_destination_creation(self):
        with self.assertRaises(FileExistsError):
            with new_output(self.dest) as stream:
                stream.write("complete\n")
                self.dest.write_text("other writer")
        self.assertEqual(self.dest.read_text(),"other writer")
        self.assertFalse(list(self.root.glob(".industrial-ai-*")))

    def test_row_budget_cli(self):
        self.assertEqual(self.run_cli("--max-baseline-rows","5").returncode,0)
        self.base.write_text("temp\n20\n20\n20\n20\n20\n20\n")
        for value in ("5","4","0","-1"):
            r=self.run_cli("--max-baseline-rows",value,"--output",str(self.dest))
            self.assertEqual(r.returncode,2,r.stderr)
            self.assertFalse(self.dest.exists())


class ModelStateTests(unittest.TestCase):
    def detector(self):
        return BaselineDetector(["x"], {"x":0.1})

    def test_failed_refit_invalidates(self):
        for bad in ([{"x":0}]*4, [{"x":float("nan")}]*5):
            d=self.detector().fit([{"x":20}]*5)
            with self.assertRaises(ValueError):
                d.fit(bad)
            with self.assertRaises(RuntimeError):
                d.score({"x":20})
            d.fit([{"x":20}]*5)
            self.assertFalse(d.score({"x":20})[0].anomalous)

    def test_row_budget_stops_consumption(self):
        consumed=[]
        def rows():
            for i in range(100):
                consumed.append(i)
                yield {"x":20}
        d=self.detector()
        with self.assertRaisesRegex(ValueError,"row budget"):
            d.fit(rows(),max_rows=5)
        self.assertEqual(len(consumed),6)
        with self.assertRaises(RuntimeError):
            d.score({"x":20})

    def test_large_finite_median(self):
        for val in (1e308,-1e308):
            self.assertEqual(finite_median([val]*6),val)
            self.assertFalse(self.detector().fit([{"x":val}]*6).score({"x":val})[0].anomalous)
        self.assertEqual(finite_median([1,2]),1.5)
        self.assertEqual(finite_median([1,2,3]),2)
        with self.assertRaises(ValueError):
            self.detector().fit([{"x":10**1000}]*5)


if __name__ == "__main__":
    unittest.main()
