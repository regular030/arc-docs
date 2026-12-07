import unittest

import audit_latest_input_contacts as audit


def polygon(points):
    return {"type": "polygon", "points": points, "layer": "top_layer"}


class GeometryContactTests(unittest.TestCase):
    def test_concave_notch_is_not_filled_by_bounding_box(self):
        shape = polygon([(0, 0), (4, 0), (4, 1), (1, 1), (1, 4), (0, 4)])
        pad = {"type": "rect", "box": (2, 2, 3, 3), "layer": "top_layer"}
        self.assertFalse(audit.inside((2.5, 2.5), shape["points"]))
        self.assertGreater(audit.gap(shape, pad), 0)

    def test_capsule_radius_makes_real_contact(self):
        shape = polygon([(0, 0), (1, 0), (1, 1), (0, 1)])
        track = {
            "type": "capsule",
            "a": (1.125, 0.25),
            "b": (1.125, 0.75),
            "radius": 0.125,
            "layer": "top_layer",
        }
        self.assertEqual(audit.gap(shape, track), 0)
        track["radius"] = 0.124
        self.assertGreater(audit.gap(shape, track), 0)

    def test_polygon_bridge_joins_only_when_present(self):
        left = {"type": "rect", "box": (0, 0, 1, 1), "layer": "top_layer"}
        right = {"type": "rect", "box": (2, 0, 3, 1), "layer": "top_layer"}
        bridge = polygon([(0.5, 0.2), (2.5, 0.2), (2.5, 0.8), (0.5, 0.8)])
        self.assertEqual(len(audit.connected_groups([left, right])), 2)
        self.assertEqual(len(audit.connected_groups([left, right, bridge])), 1)

    def test_cross_layer_overlap_is_not_contact(self):
        first = polygon([(0, 0), (1, 0), (1, 1), (0, 1)])
        second = dict(first, layer="bottom_layer")
        self.assertEqual(len(audit.connected_groups([first, second])), 2)

    def test_rejects_self_intersection_and_holes(self):
        invalid = {
            "layerId": 1,
            "fillStyle": "SOLID",
            "path": [[0, 0, "L", 2, 2, 0, 2, 2, 0, 0, 0]],
        }
        with self.assertRaisesRegex(ValueError, "Self-intersecting"):
            audit.polygon_from_fill(invalid)
        invalid["path"].append([0, 0, "L", 1, 0, 1, 1, 0, 0])
        with self.assertRaisesRegex(ValueError, "holes"):
            audit.polygon_from_fill(invalid)

    def test_pad_comparison_retains_duplicate_physical_pin_instances(self):
        pads = [
            {"pin": "Q4.8", "type": "rect", "box": (0, 0, 1, 1)},
            {"pin": "Q4.8", "type": "rect", "box": (0, 2, 1, 3)},
        ]
        self.assertEqual(audit.pad_comparison_error(pads, list(reversed(pads))), 0)
        with self.assertRaisesRegex(ValueError, "multiplicity"):
            audit.pad_comparison_error(pads, pads[:1])


if __name__ == "__main__":
    unittest.main()
