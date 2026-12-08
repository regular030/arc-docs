import math
import unittest

from audit_ethernet_route_geometry import (
    SAGITTA_MM,
    arc_points,
    ground_status,
    parallel_window,
    parse_surface,
)


class EthernetGeometryTests(unittest.TestCase):
    def test_parallel_gap_and_overlap_ignore_direction(self):
        p = ("top", (0, 0), (10, 0), 0.2)
        n = ("top", (8, 0.5), (3, 0.5), 0.2)
        result = parallel_window(p, n)
        self.assertAlmostEqual(result["edge_gap_mm"], 0.3)
        self.assertAlmostEqual(result["overlap_mm"], 5)

    def test_wrong_layer_nonparallel_and_no_overlap_are_not_pair_gaps(self):
        p = ("top", (0, 0), (10, 0), 0.2)
        for n in (
            ("bottom", (0, 0.5), (10, 0.5), 0.2),
            ("top", (0, 0.5), (10, 1), 0.2),
            ("top", (11, 0.5), (12, 0.5), 0.2),
        ):
            self.assertIsNone(parallel_window(p, n))

    def test_arc_direction_endpoint_and_chord_error_bound(self):
        for clockwise, end in ((False, (0, 1)), (True, (0, -1))):
            points = [(1, 0)] + arc_points((1, 0), end, (0, 0), clockwise)
            self.assertEqual(points[-1], end)
            self.assertTrue(
                all(p[1] <= 0 for p in points) if clockwise else all(p[1] >= 0 for p in points)
            )
            for a, b in zip(points, points[1:]):
                midpoint = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                self.assertLessEqual(1 - math.hypot(*midpoint), SAGITTA_MM + 1e-14)

    def test_ground_island_hole_and_boundary_are_distinguished(self):
        surface = parse_surface(
            [
                "S P 2",
                "OB 0 0 I",
                "OS 10 0",
                "OS 10 10",
                "OS 0 10",
                "OE",
                "OB 4 4 H",
                "OS 6 4",
                "OS 6 6",
                "OS 4 6",
                "OE",
                "SE",
            ]
        )
        self.assertEqual(ground_status((1, 1), [surface]), "on_main_gnd_surface")
        self.assertEqual(ground_status((5, 5), [surface]), "not_on_main_gnd_surface")
        self.assertEqual(ground_status((20, 20), [surface]), "not_on_main_gnd_surface")
        self.assertEqual(ground_status((4, 5), [surface]), "boundary_uncertain")

    def test_unsupported_negative_surface_stops_before_coverage_claim(self):
        with self.assertRaisesRegex(ValueError, "Negative surface"):
            parse_surface(["S N 0", "OB 0 0 I", "OS 1 0", "OS 0 1", "OE", "SE"])


if __name__ == "__main__":
    unittest.main()
