"""NFD numeric validation guards, independent of the plotting libraries."""

import tempfile
import unittest
from pathlib import Path

from plot_power_nearfields import read_nfd


class NearFieldSampleTests(unittest.TestCase):
    def dataset(self, lines):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path = Path(temporary.name) / "sample.nfd"
        path.write_text("# F = 1.0000000000000000e+06Hz\n" + "\n".join(lines))
        return path

    def test_complex_cartesian_norm_uses_all_real_and_imaginary_components(self):
        path = self.dataset(["1, 0mm, 0mm, -5mm, 3, 0, 0, 4, 0, 0, 1, 0, 0, 2, 2, 0"])
        self.assertEqual(read_nfd(path), [[1, 0.0, 0.0, -5.0, 5.0, 3.0]])

    def test_nonfinite_field_is_rejected(self):
        path = self.dataset(["1, 0mm, 0mm, -5mm, nan, 0, 0, 4, 0, 0, 1, 0, 0, 2, 2, 0"])
        with self.assertRaisesRegex(ValueError, "Non-finite"):
            read_nfd(path)

    def test_wrong_coordinate_unit_is_not_silently_converted(self):
        path = self.dataset(["1, 0m, 0mm, -5mm, 3, 0, 0, 4, 0, 0, 1, 0, 0, 2, 2, 0"])
        with self.assertRaisesRegex(ValueError, "millimetre"):
            read_nfd(path)

    def test_duplicate_observation_is_not_counted_as_independent_sample(self):
        tail = ", 0mm, 0mm, -5mm, 3, 0, 0, 4, 0, 0, 1, 0, 0, 2, 2, 0"
        path = self.dataset(["1" + tail, "2" + tail])
        with self.assertRaisesRegex(ValueError, "Repeated observation"):
            read_nfd(path)


if __name__ == "__main__":
    unittest.main()
