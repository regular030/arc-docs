"""Reject ambiguous values/terminals; test the observed escaped-ohm import evidence."""

import copy
import math
import unittest
from unittest.mock import patch

import audit_ethernet_resistor_import as audit


def ce_row(ref="R21", value="3.3E-05", positive="2(R21)"):
    return "\tNO\t\tPART\t{}\t{}\t0\t0\tA\tB\t{}\t1({})\t\n".format(ref, value, positive, ref)


def ce_text(row=None):
    return (
        "Capacitors\n\tignored\nResistors\n\tActive\tRefDes\n"
        + (row or ce_row())
        + "Voltage Probes\n"
    )


class ResistorAuditTests(unittest.TestCase):
    def test_complete_unit_token_decoding_preserves_kilo_vs_bare_ohm(self):
        for token, expected in (
            ("33\u03a9", 33),
            ("33_u03a9", 33),
            ("10k_u03a9", 10000),
            ("49.9ohm", 49.9),
            ("1.5k\u03a9", 1500),
            ("20m\u03a9", 0.02),
        ):
            self.assertEqual(audit.resistance(token), expected)
        for token in ("33_u03a9junk", "33u", "nanohm", "0ohm", "-10ohm", "33"):
            with self.assertRaises(ValueError):
                audit.resistance(token)

    def test_native_ce_preserves_values_and_activation_without_scaling(self):
        row = audit.native_resistors(ce_text())["R21"]
        self.assertEqual(row["resistance_ohm"], 0.000033)
        self.assertFalse(row["active_in_exported_derivative"])
        self.assertEqual(row["positive"], {"pin": "2", "net": "A"})
        self.assertEqual(row["negative"], {"pin": "1", "net": "B"})

    def test_native_ce_rejects_duplicates_wrong_ref_and_nonfinite_values(self):
        for text in (
            ce_text(ce_row() + ce_row()),
            ce_text(ce_row(positive="2(R30)")),
            ce_text(ce_row(value="NaN")),
            ce_text(ce_row(value="-1")),
            "Voltage Sources\n",
        ):
            with self.assertRaises(ValueError):
                audit.native_resistors(text)

    def test_odb_value_is_read_exactly_and_pads_are_joined_by_net_index(self):
        component = (
            "CMP19 0 0 0 N R21 PART\n"  # Deliberately ignored unknown tag.
            "CMP 19 0 0 0 N R21 PART\n"
            "PRP Value '33_u03a9'\n"
            "TOP 0 0 0 0 N 1 36 2\n"
            "TOP 1 0 0 0 N 0 13 1\n"
        )
        row = audit.odb_components(component, "NET B\nNET A\n")["R21"]
        self.assertEqual(row["encoded_value"], "33_u03a9")
        self.assertEqual(row["pins"], {"2": "A", "1": "B"})
        for bad in (
            component + "PRP Value '10_u03a9'\n",
            component + "TOP 1 0 0 0 N 0 13 1\n",
            component.replace("N 1 36", "N 9 36"),
        ):
            with self.assertRaises(ValueError):
                audit.odb_components(bad, "NET B\nNET A\n")

    def test_comparison_requires_exact_cad_odb_and_native_endpoints(self):
        c = {"R21": {"value": "33\u03a9", "part": "PART", "pins": {"1": "B", "2": "A"}}}
        o = {"R21": {"part": "PART", "encoded_value": "33_u03a9", "pins": {"1": "B", "2": "A"}}}
        n = audit.native_resistors(ce_text())
        with patch.object(audit, "REFS", ("R21",)), patch.object(audit, "ROLES", ("series",)):
            row = audit.compare(c, o, n)[0]
            self.assertEqual(row["status"], "MISMATCH")
            self.assertTrue(math.isclose(row["native_to_intended_ratio"], 1e-6))
            for key in ("cad_value", "odb_pins", "native_pins", "part"):
                cc, oo, nn = copy.deepcopy((c, o, n))
                if key == "cad_value":
                    cc["R21"]["value"] = "10ohm"
                elif key == "odb_pins":
                    oo["R21"]["pins"]["1"] = "OTHER"
                elif key == "native_pins":
                    nn["R21"]["positive"]["net"] = "OTHER"
                else:
                    oo["R21"]["part"] = "OTHER"
                with self.assertRaises(ValueError):
                    audit.compare(cc, oo, nn)

    def test_only_documented_native_net_alias_is_allowed(self):
        c = {"R38": {"value": "75ohm", "part": "PART", "pins": {"1": "RJ7/8", "2": "A"}}}
        o = {
            "R38": {"part": "PART", "encoded_value": "75_u03a9", "pins": {"1": "RJ7/8", "2": "A"}}
        }
        n = audit.native_resistors(
            ce_text(ce_row("R38", "7.5e-5", "2(R38)").replace("\tB\t", "\tRJ7_8\t"))
        )
        with patch.object(audit, "REFS", ("R38",)), patch.object(audit, "ROLES", ("branch",)):
            self.assertEqual(audit.compare(c, o, n)[0]["status"], "MISMATCH")
            n["R38"]["negative"]["net"] = "RJ7-8"
            with self.assertRaises(ValueError):
                audit.compare(c, o, n)


if __name__ == "__main__":
    unittest.main()
