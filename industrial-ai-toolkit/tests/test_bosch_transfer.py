from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch


BENCHMARKS = Path(__file__).resolve().parents[1] / "benchmarks"
with patch.object(sys, "path", [str(BENCHMARKS), *sys.path]):
    TRANSFER = runpy.run_path(str(BENCHMARKS / "bosch_cnc_transfer.py"))


class BoschTransferTests(unittest.TestCase):
    def test_selects_two_campaigns_and_rejects_duplicate_paths(self):
        rows = [
            {"path": f"data/M01/OP07/{label}/M01_{period}_OP07_{i:03}.h5"}
            for (period, label), count in TRANSFER["TEST_COUNTS"].items()
            for i in range(count)
        ]
        select = TRANSFER["held_out_rows"]
        self.assertEqual(len(select(rows + [
            {"path": "data/M01/OP07/good/M01_Aug_2019_OP07_000.h5"},
            {"path": "data/M03/OP07/good/M03_Aug_2021_OP07_000.h5"},
        ])), 20)
        with self.assertRaisesRegex(ValueError, "inventory"):
            select([rows[1], *rows[1:]])

    def test_m01_never_changes_fit_or_calibration(self):
        fit, calibration, test_a, test_b = TRANSFER["PERIODS"]

        def row(period, label, value):
            return period, label, dict.fromkeys(("rms_x", "rms_y", "rms_z"), value)

        reference = [row(fit, "good", 10)] * 5 + [
            row(calibration, "good", 12),
            row(test_a, "bad", 13.5), row(test_b, "good", 200),
        ]
        holdout = [row(test_a, "good", 10), row(test_b, "bad", 100), row(test_b, "good", 13)]
        compare = TRANSFER["compare"]
        results = compare(reference, holdout)
        self.assertEqual(results["M01"]["healthy_calibration_max"]["threshold"], 2)
        self.assertEqual(results["M01"]["default"]["total"], {"tp": 1, "fp": 0, "tn": 2, "fn": 0})
        self.assertEqual(results["M01"]["healthy_calibration_max"]["total"], {"tp": 1, "fp": 1, "tn": 1, "fn": 0})
        with self.assertRaisesRegex(ValueError, "test only"):
            compare(reference, holdout + [row(calibration, "good", 100)])


if __name__ == "__main__":
    unittest.main()
