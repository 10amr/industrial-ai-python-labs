import contextlib
import errno
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from industrial_ai.cli import main
from industrial_ai.detector import BaselineDetector


class FaultTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.base = self.root / "healthy.csv"
        self.monitor = self.root / "monitor.csv"
        self.dest = self.root / "out.jsonl"
        self.base.write_text("temp\n20\n20\n20\n20\n20\n")
        self.monitor.write_text("temp\n20\n21\n")
        self.args = ["--baseline",str(self.base),"--input",str(self.monitor),
                     "--sensor","temp=0.1"]
    def direct(self,*extra):
        err,out=io.StringIO(),io.StringIO()
        with contextlib.redirect_stderr(err),contextlib.redirect_stdout(out):
            rc=main([*self.args,*extra])
        return rc,out.getvalue(),err.getvalue()
    def test_post_publish_cleanup_failure_is_warning(self):
        with patch("industrial_ai.output.Path.unlink",
                   side_effect=PermissionError(errno.EACCES,"injected cleanup")):
            rc,out,err=self.direct("--output",str(self.dest))
        self.assertEqual(rc,0)
        self.assertEqual(out,"")
        self.assertIn("Warning:",err)
        self.assertEqual(len(self.dest.read_text().splitlines()),2)
        self.assertEqual(len(list(self.root.glob(".industrial-ai-*"))),1)
    def test_prepublication_failure_preserves_cause(self):
        with patch("industrial_ai.output.os.link",
                   side_effect=OSError(errno.ENOTSUP,"injected link")), patch(
                   "industrial_ai.output.Path.unlink",
                   side_effect=PermissionError(errno.EACCES,"injected cleanup")):
            rc,out,err=self.direct("--output", str(self.dest))
        self.assertEqual(rc,2)
        self.assertEqual(out,"")
        self.assertIn("injected link",err)
        self.assertIn("Warning:",err)
        self.assertFalse(self.dest.exists())
    def test_monitoring_budget_cli(self):
        def run(*extra):
            return subprocess.run([sys.executable,"-m","industrial_ai.cli",*self.args,*extra],
                                  capture_output=True,text=True)
        exact=run("--max-monitoring-rows","2")
        self.assertEqual(exact.returncode,0,exact.stderr)
        self.assertEqual(len(exact.stdout.splitlines()),2)
        legacy=run("--max-monitoring-rows","1")
        self.assertEqual(legacy.returncode,2)
        self.assertEqual(len(legacy.stdout.splitlines()),1)
        for limit in ("0","-1","1"):
            r=run("--max-monitoring-rows",limit,"--output",str(self.dest))
            self.assertEqual(r.returncode,2,r.stderr)
            self.assertEqual(r.stdout,"")
            self.assertFalse(self.dest.exists())
        self.assertEqual(run("--max-monitoring-rows","2","--output",str(self.dest)).returncode,0)
        self.assertEqual(self.dest.read_text(),exact.stdout)


class NumericTests(unittest.TestCase):
    def test_invalid_api_configuration(self):
        for names,floors,threshold in (
            ([" "],{" ":1},3.5), ([4],{4:1},3.5), (["x"],{"x":None},3.5),
            (["x"],{"x":10**1000},3.5), (["x"],{"x":1},None),
            (["x"],{"x":1},10**1000)):
            with self.subTest(names=names,threshold=type(threshold)),self.assertRaises(ValueError):
                BaselineDetector(names,floors,threshold)
    def test_finite_ratio_when_subtraction_overflows(self):
        for sign in (-1,1):
            d=BaselineDetector(["x"],{"x":1e308},threshold=2.0)
            d.fit([{"x":sign*1e308}]*5)
            r=d.score({"x":-sign*1e308})[0]
            self.assertEqual(r.score,2)
            self.assertTrue(r.anomalous)
            d=BaselineDetector(["x"],{"x":0.1}).fit([{"x":sign*1e308}]*5)
            with self.assertRaises(ValueError):
                d.score({"x":-sign*1e308})
    def test_real_cli_extreme_score(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            b,m=p/"b.csv",p/"m.csv"
            b.write_text("x\n"+"-1e308\n"*5)
            m.write_text("x\n1e308\n")
            r=subprocess.run([sys.executable,"-m","industrial_ai.cli","--baseline",str(b),
                "--input",str(m),"--sensor","x=1e308","--threshold","2"],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertEqual(json.loads(r.stdout)["sensors"][0]["score"],2)
if __name__=="__main__": unittest.main()
