import hashlib
import io
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile


MODULE = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "benchmarks" / "fetch_ai4i.py")
)
MAIN = MODULE["main"]
CSV = b"example,value\n1,2\n"


def archive(data):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as bundle:
        bundle.writestr(MODULE["MEMBER"], data)
    return io.BytesIO(buffer.getvalue())


class FetchAi4iTests(unittest.TestCase):
    def run_fetch(self, target, data):
        expected = hashlib.sha256(CSV).hexdigest()
        with (
            patch.object(sys, "argv", ["fetch_ai4i.py", str(target)]),
            patch.dict(MAIN.__globals__, {"SHA256": expected}),
            patch("urllib.request.urlopen", return_value=archive(data)) as download,
            patch("sys.stdout", new_callable=io.StringIO),
            patch("sys.stderr", new_callable=io.StringIO),
        ):
            try:
                MAIN()
            except SystemExit as exc:
                return exc.code, download.call_count
            return 0, download.call_count

    def test_saves_only_verified_csv(self):
        with tempfile.TemporaryDirectory() as work:
            target = Path(work) / "data.csv"
            self.assertEqual(self.run_fetch(target, CSV), (0, 1))
            self.assertEqual(target.read_bytes(), CSV)

    def test_bad_checksum_does_not_create_output(self):
        with tempfile.TemporaryDirectory() as work:
            target = Path(work) / "data.csv"
            self.assertEqual(self.run_fetch(target, b"wrong"), (1, 1))
            self.assertFalse(target.exists())

    def test_no_overwrite_or_download_when_output_exists(self):
        with tempfile.TemporaryDirectory() as work:
            target = Path(work) / "data.csv"
            target.write_bytes(b"keep")
            self.assertEqual(self.run_fetch(target, CSV), (1, 0))
            self.assertEqual(target.read_bytes(), b"keep")
