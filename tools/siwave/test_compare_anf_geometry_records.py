"""Conservative Generic ANF record comparison must never mask changed copper."""
import unittest

import compare_anf_geometry_records as audit


EXAMPLE = """# observed-format fixture; no general ANF geometry semantics inferred
NAME `before`
UNITS 0.001 mm
B_MATERIALS
CONDUCTOR "copper" 5.8E+07 1 "vacuum" 4
E_MATERIALS
B_LAYERS
  2 `top_layer` METAL 0.035 "copper" 0
E_LAYERS
B_NEGATIVE_LAYERS
  2
E_NEGATIVE_LAYERS
B_NETS
  0 LOGIC_5V 0 1 0xff00ff 0
  1 GND 0 1 0x000000 0
E_NETS
B_PADSTACKS
  1 `pad` "copper" 1 0 0 0 0 0
    B_PADSTACK_GEOM
      2 R 1 1 0 REGULAR 0 0
    E_PADSTACK_GEOM
E_PADSTACKS
B_PAD_SHAPES 0
E_PAD_SHAPES
B_GEOMETRY
  T 0 2 2 R ~ 0
    1 2 .254
    3 2 .254
  P 0 2 4 1 0 8
    1 1
    4 1
    4 4
    1 4
    B_CUTOUTS
      P 2
        2.5 2 2 2 1
        2.5 2
    E_CUTOUTS
  V 0 2 12 1 2 2 0 (NULL) (NULL) (NULL) F
  X 0 2 2 1 2 2 0 part R74 2 F
  T 1 2 2 R ~ 0
    0 0 .254
    0 5 .254
E_GEOMETRY
"""


class AnfAuditTests(unittest.TestCase):
    def result(self, after):
        return audit.compare(audit.parse_text(EXAMPLE), audit.parse_text(after))

    def test_identical_records_ignore_project_name_and_numeric_spelling(self):
        result = self.result(EXAMPLE.replace("`before`", "`after`").replace("1 2 .254", "1.0 2E0 0.2540"))
        self.assertEqual(result["status"], "EXPORTED_GEOMETRY_RECORDS_UNCHANGED")

    def test_target_trace_move_never_claims_union_equivalence(self):
        result = self.result(EXAMPLE.replace("3 2 .254", "3.001 2 .254"))
        self.assertEqual(result["status"], "TARGET_COPPER_CHANGED_UNION_EQUIVALENCE_NOT_ESTABLISHED")
        self.assertFalse(result["complete_exported_geometry_records_unchanged"])

    def test_cutout_change_is_not_dropped(self):
        self.assertEqual(self.result(EXAMPLE.replace("2.5 2", "2.6 2"))["status"], "TARGET_COPPER_CHANGED_UNION_EQUIVALENCE_NOT_ESTABLISHED")

    def test_other_net_change_blocks_review(self):
        self.assertEqual(self.result(EXAMPLE.replace("0 5 .254", "0 6 .254"))["status"], "NON_TARGET_OR_PAD_VIA_DEFINITION_CHANGED_REVIEW_REQUIRED")

    def test_pin_net_or_via_or_padstack_changes_block(self):
        for after in (EXAMPLE.replace("X 0", "X 1"), EXAMPLE.replace("V 0 2 12", "V 0 2 10"), EXAMPLE.replace("R 1 1 0", "R 1.01 1 0")):
            with self.subTest(after=after):
                self.assertEqual(self.result(after)["status"], "NON_TARGET_OR_PAD_VIA_DEFINITION_CHANGED_REVIEW_REQUIRED")

    def test_unknown_geometry_and_unknown_net_reject(self):
        for after in (EXAMPLE.replace("  T 0", "  Q 0"), EXAMPLE.replace("T 0 2", "T 7 2")):
            with self.subTest(after=after), self.assertRaises(audit.UnsupportedAnf):
                audit.parse_text(after)

    def test_numeric_comparison_does_not_round_narrow_changes(self):
        result = self.result(EXAMPLE.replace("3 2 .254", "3.00000000000000000000000000000000000001 2 .254"))
        self.assertFalse(result["target_geometry_records_unchanged"])


if __name__ == "__main__":
    unittest.main()
