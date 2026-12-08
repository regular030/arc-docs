import unittest

import verify_d8f_local_waveforms as verification


class FullRecordComparisonTests(unittest.TestCase):
    def stats(self):
        return {
            "numeric_comparisons": 0,
            "exact_scalar_comparisons": 0,
            "maximum_absolute_numeric_difference": 0.0,
        }

    def test_nested_records_compare_all_numbers_counts_and_scope_flags(self):
        expected = {"time": [0.0, 8e-7], "events": 39, "timing_pass": False, "missing": None}
        stats = self.stats()
        verification.compare(dict(expected), expected, "path", stats)
        self.assertEqual(stats["numeric_comparisons"], 2)
        self.assertEqual(stats["exact_scalar_comparisons"], 3)
        self.assertEqual(stats["maximum_absolute_numeric_difference"], 0)

    def test_mismatched_numeric_threshold_or_event_shape_rejected(self):
        expected = {"min_v": -0.31, "events": [1, 2], "timing_pass": False}
        for changed in (
            dict(expected, min_v=-0.30),
            dict(expected, events=[1]),
            dict(expected, timing_pass=0),
            dict(expected, extra=True),
            dict(expected, min_v=float("nan")),
        ):
            with self.assertRaises(ValueError):
                verification.compare(changed, expected, "path", self.stats())


if __name__ == "__main__":
    unittest.main()
