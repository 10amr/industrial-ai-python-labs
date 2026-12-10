import hashlib
import io
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch


BOSCH = runpy.run_path(str(Path(__file__).resolve().parents[1] / "benchmarks" / "bosch_cnc.py"))
SELECT = BOSCH["selected_recordings"]
DOWNLOAD = BOSCH["download"]


class BoschPilotTests(unittest.TestCase):
    def test_selects_pinned_periods_and_fails_closed_on_missing_recording(self):
        rows = [
            {"path": f"data/M03/OP07/{label}/M03_{period}_OP07_{i:03}.h5"}
            for (period, label), count in BOSCH["COUNTS"].items()
            for i in range(count)
        ]
        rows += [
            {"path": "data/M03/OP07/bad/M03_Aug_2019_OP07_999.h5"},
            {"path": "data/M03/OP07/good/M03_Aug_2020_OP07_999.h5"},
            {"path": "data/M02/OP07/good/M02_Aug_2019_OP07_999.h5"},
        ]
        self.assertEqual(len(SELECT(rows)), 49)
        with self.assertRaisesRegex(ValueError, "inventory"):
            SELECT(rows[1:])
        with self.assertRaisesRegex(ValueError, "inventory"):
            SELECT(rows[1:] + [rows[1]])

    def test_requires_matching_git_blob_and_size(self):
        payload = b"example"
        sha = hashlib.sha1(f"blob {len(payload)}\0".encode() + payload).hexdigest()
        entry = {"path": "fixture.h5", "size": len(payload), "sha": sha}
        with patch.dict(DOWNLOAD.__globals__, {"urlopen": lambda *a, **k: io.BytesIO(payload)}):
            self.assertEqual(DOWNLOAD(entry), payload)
            with self.assertRaisesRegex(ValueError, "blob verification"):
                DOWNLOAD({**entry, "sha": "0"*40})
            with self.assertRaisesRegex(ValueError, "blob verification"):
                DOWNLOAD({**entry, "size": len(payload) + 1})

    def test_period_accounting_threshold_boundary_and_healthy_calibration(self):
        fit, calibration, test_a, test_b = BOSCH["PERIODS"]

        def row(period, label, value):
            return period, label, dict.fromkeys(BOSCH["FLOORS"], value)

        rows = [row(fit, "good", 10)] * 5 + [row(fit, "bad", 200)]
        rows += [row(calibration, "good", 12), row(calibration, "bad", 200)]
        rows += [row(test_a, "bad", 13.5), row(test_a, "good", 10), row(test_b, "good", 12)]
        result = BOSCH["evaluate"](rows)
        self.assertEqual(result["default"]["total"], {"tp": 1, "fp": 0, "tn": 2, "fn": 0})
        self.assertEqual(result["healthy_calibration_max"]["threshold"], 2)
        self.assertEqual(result["no_alerts"]["total"], {"tp": 0, "fp": 0, "tn": 2, "fn": 1})
        self.assertEqual(result["default"]["by_period"][test_b]["tn"], 1)


if __name__ == "__main__":
    unittest.main()
