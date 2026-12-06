import unittest
from industrial_ai import BaselineDetector


class DetectorTests(unittest.TestCase):
    def setUp(self):
        self.detector = BaselineDetector(["temperature", "vibration"],
                                         {"temperature": 0.1, "vibration": 0.01})
        self.rows = [{"temperature": t, "vibration": 1.0}
                     for t in [19, 20, 20, 21, 20]]

    def test_normal(self):
        self.detector.fit(self.rows)
        self.assertFalse(any(r.anomalous for r in self.detector.score(self.rows[1])))

    def test_shift_and_constant_baseline(self):
        self.detector.fit(self.rows)
        results = self.detector.score({"temperature": 30, "vibration": 1.5})
        self.assertTrue(all(r.anomalous for r in results))

    def test_invalid_values(self):
        self.detector.fit(self.rows)
        for row in [{"temperature": 20}, {"temperature": float("nan"), "vibration": 1}]:
            with self.assertRaises(ValueError):
                self.detector.score(row)

    def test_unfitted(self):
        with self.assertRaises(RuntimeError):
            self.detector.score(self.rows[0])

    def test_too_few_samples(self):
        with self.assertRaises(ValueError):
            self.detector.fit(self.rows[:4])

    def test_invalid_scale(self):
        with self.assertRaises(ValueError):
            BaselineDetector(["x"], {"x": 0})

    def test_robust_center(self):
        self.detector.fit([{"temperature": t, "vibration": 1}
                           for t in [19, 20, 20, 21, 1000]])
        self.assertFalse(self.detector.score({"temperature": 20, "vibration": 1})[0].anomalous)


if __name__ == "__main__":
    unittest.main()
