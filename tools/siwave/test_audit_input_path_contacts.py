"""Analytic contact-distance checks and exact source-snapshot coverage."""

import unittest

import audit_input_path_contacts as audit


def rect(x1, y1, x2, y2):
    return {"type": "rect", "box": (x1, y1, x2, y2), "layer": "top"}


def capsule(a, b, radius):
    return {"type": "capsule", "a": a, "b": b, "radius": radius, "layer": "top"}


class ContactGeometryTests(unittest.TestCase):
    def test_disjoint_rectangles_have_exact_three_four_five_corner_gap(self):
        self.assertEqual(audit.gap(rect(0, 0, 1, 1), rect(4, 5, 6, 7)), 5.0)

    def test_crossing_segments_overlap_without_matching_endpoints(self):
        a = capsule((-1, 0), (1, 0), 0.1)
        b = capsule((0, -1), (0, 1), 0.1)
        self.assertAlmostEqual(audit.gap(a, b), -0.2)

    def test_parallel_round_tracks_use_edge_gap(self):
        a = capsule((0, 0), (2, 0), 0.2)
        b = capsule((0, 1), (2, 1), 0.3)
        self.assertAlmostEqual(audit.gap(a, b), 0.5)

    def test_round_trace_end_can_overlap_pad_without_center_equality(self):
        a = capsule((0, 0), (1.1, 0), 0.2)
        self.assertLess(audit.gap(a, rect(1.2, -0.5, 2.2, 0.5)), 0)

    def test_bounding_box_overlap_alone_is_not_a_true_contact(self):
        a = capsule((0, 0), (2, 2), 0.05)
        b = rect(0.1, 1.5, 0.3, 1.8)
        self.assertEqual(audit.box_distance(audit.box(a), audit.box(b)), 0)
        self.assertGreater(audit.gap(a, b), 0.7)

    def test_different_layers_never_join_by_xy(self):
        a, b = rect(0, 0, 1, 1), rect(0, 0, 1, 1)
        b["layer"] = "bottom"
        self.assertEqual(len(audit.connected_groups([a, b])), 2)

    def test_one_micrometre_sensitivity_does_not_snap_coordinates(self):
        a, b = rect(0, 0, 1, 1), rect(1.0005, 0, 2, 1)
        self.assertEqual(len(audit.connected_groups([a, b])), 2)
        self.assertEqual(len(audit.connected_groups([a, b], tolerance=0.001)), 1)
        self.assertEqual(b["box"][0], 1.0005)

    def test_reviewed_archive_contains_no_hidden_lv_run_plane_or_drill(self):
        shapes, counts, digest = audit.read_geometry(audit.ARCHIVE)
        self.assertEqual(digest, audit.EXPECTED_SHA256)
        self.assertEqual(len(shapes), 59)
        self.assertEqual({o["layer"] for o in shapes}, {"top_layer"})
        self.assertEqual(sum(o["raw"].startswith("P ") for o in shapes), 29)
        self.assertEqual(sum(o["raw"].startswith("L ") for o in shapes), 30)
        self.assertFalse(any(k[0] == "H" or k[2] == "S" for k in counts))
        self.assertEqual(len(audit.connected_groups(shapes)), 10)
        self.assertEqual(len(audit.connected_groups(shapes, tolerance=0.001)), 10)
        self.assertEqual(len(audit.connected_groups(shapes, bounding_boxes=True)), 10)


if __name__ == "__main__":
    unittest.main()
