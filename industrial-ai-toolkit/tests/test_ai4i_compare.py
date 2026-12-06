import importlib
import sys
import unittest
from pathlib import Path

BENCHMARKS = str(Path(__file__).resolve().parents[1] / "benchmarks")
sys.path.insert(0, BENCHMARKS)
try:
    benchmark = importlib.import_module("ai4i_compare")
finally:
    sys.path.remove(BENCHMARKS)


class ComparisonTests(unittest.TestCase):
    def test_features_use_only_physical_columns(self):
        row = dict.fromkeys(benchmark.FLOORS, "1.5")
        row.update(UDI="must_not_be_read", TWF="must_not_be_read")
        row[benchmark.TARGET] = "must_not_be_read"
        self.assertEqual(benchmark.features(row), [1.5] * 5)

    def test_threshold_uses_only_calibration_and_does_not_flag_ties(self):
        result = benchmark.summarize([0, 1, 0, 1], [1, 2, 10, 0], [1] * 20)
        self.assertEqual(result["threshold"], 1)
        self.assertEqual(result["confusion_matrix"], {"tp": 1, "fp": 1, "tn": 1, "fn": 1})

    def test_undefined_metrics(self):
        result = benchmark.summarize([0], [0], [1])
        self.assertIsNone(result["precision"])
        self.assertIsNone(result["recall"])

    def test_requires_finite_inputs(self):
        with self.assertRaisesRegex(ValueError, "finite"):
            benchmark.features(dict.fromkeys(benchmark.FLOORS, "NaN"))


    def test_failure_mode_report_counts_overlap_and_label_disagreement(self):
        def row(label, **bits):
            return dict(dict.fromkeys(("TWF", "HDF", "PWF", "OSF", "RNF"), 0),
                        **{benchmark.TARGET: label}, **bits)

        report = benchmark.failure_mode_report(
            [row(1, TWF=1, HDF=1), row(1, TWF=1), row(1), row(0, RNF=1)],
            [True, False, True, True],
        )
        self.assertEqual(report["modes"]["TWF"], {"labeled": 2, "detected": 1, "recall": .5})
        self.assertEqual(report["modes"]["HDF"]["detected"], 1)
        self.assertEqual(report["modes"]["unclassified"]["detected"], 1)
        self.assertIsNone(report["modes"]["RNF"]["recall"])
        self.assertEqual(report["labeled_failures_with_multiple_modes"], 1)
        self.assertEqual(report["nonfailure_labels_with_mode_indicator"], 1)
