import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location(
    "ai4i_benchmark", Path(__file__).resolve().parents[1] / "benchmarks" / "ai4i.py")
benchmark = importlib.util.module_from_spec(spec)
spec.loader.exec_module(benchmark)


class BenchmarkTests(unittest.TestCase):
    def make_rows(self):
        rows = []
        for i in range(100):
            row = {sensor: 20.0 for sensor in benchmark.FLOORS}
            row.update({"UDI": str(i+1), "Machine failure": "0"})
            if i >= 90:
                row["Torque [Nm]"] = 100.0
                row["Machine failure"] = "1"
            rows.append(row)
        return rows

    def test_held_out_screening(self):
        result = benchmark.evaluate(self.make_rows())
        self.assertEqual(result["confusion_matrix"], {"tp": 10, "fp": 0, "tn": 10, "fn": 0})
        self.assertEqual(result["f1"], 1.0)
        self.assertEqual(result["split"]["test_rows"], 20)

    def test_duplicate_ids(self):
        rows = self.make_rows()
        rows[1]["UDI"] = rows[0]["UDI"]
        with self.assertRaises(ValueError):
            benchmark.evaluate(rows)

    def test_no_positive_labels(self):
        rows = self.make_rows()
        for row in rows:
            row["Machine failure"] = "0"
            row["Torque [Nm]"] = 20
        result = benchmark.evaluate(rows)
        self.assertIsNone(result["recall"])
        self.assertIsNone(result["precision"])
