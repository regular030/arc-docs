"""Cross-file matches preserve every leg/multiplicity and reject false profiles."""

import subprocess
import unittest
from pathlib import Path

import match_native_mdi_z0_dec8 as match

RAW = 'UNIT "ohm"\n' + (
    '0 0.01053404 -0.173856904 "top_layer" 0.01056386 -0.17388586 '
    '"top_layer" 2 74.626699005395466 ETH_RX_N None DN\n'
)


def flagged():
    return {
        "csv_row": 2,
        "net": "ETH_RX_N",
        "layer": "top_layer",
        "start_mm": [10.53404, -173.856904],
        "end_mm": [10.56386, -173.88586],
        "impedance_ohm": 74.6267,
    }


class MatchTests(unittest.TestCase):
    def test_actual_dp_and_dn_records_match_their_explicit_leg_suffixes(self):
        positive = RAW.splitlines(True)[1].replace("ETH_RX_N", "ETH_RX_P").replace(" DN", " DP")
        native = match.hotspot_candidates(RAW + positive, ("ETH_RX_N", "ETH_RX_P"))
        flags = [flagged(), dict(flagged(), csv_row=3, net="ETH_RX_P")]
        result = match.match_records(flags, native)
        self.assertEqual(result["differential_tag_counts"], {"DP": 1, "DN": 1})
        self.assertEqual(result["matched_distinct_differential_rows"], 2)
        self.assertTrue(result["dp_positive_dn_negative_suffixes_verified"])
        with self.assertRaisesRegex(ValueError, "leg suffix"):
            match.hotspot_candidates(RAW.replace(" DN", " DP"), ("ETH_RX_N",))

    def test_empirical_dn_units_and_no_complete_profile_claim(self):
        native = match.hotspot_candidates(RAW, ("ETH_RX_N",))
        result = match.match_records([flagged()], native)
        self.assertTrue(result["differential_and_flagged_csv_are_same_record_multiset"])
        self.assertEqual(result["matched_distinct_differential_rows"], 1)
        self.assertFalse(result["complete_normal_and_flagged_profile_proven"])
        reverse = dict(flagged(), start_mm=flagged()["end_mm"], end_mm=flagged()["start_mm"])
        self.assertTrue(
            match.match_records([reverse], native)["matches"][0]["endpoint_order_reversed"]
        )

    def test_duplicate_leg_rows_are_not_collapsed_or_double_used(self):
        native = match.hotspot_candidates(RAW, ("ETH_RX_N",))
        with self.assertRaisesRegex(ValueError, "No unused"):
            match.match_records([flagged(), dict(flagged(), csv_row=3)], native)
        native = match.hotspot_candidates(RAW + RAW.splitlines(True)[1], ("ETH_RX_N",))
        value = match.match_records([flagged(), dict(flagged(), csv_row=3)], native)
        self.assertEqual(value["matched_distinct_differential_rows"], 2)
        self.assertEqual(len(set(r["native_line"] for r in value["matches"])), 2)

    def test_wrong_scale_leg_layer_value_and_nonfinite_rejected(self):
        native = match.hotspot_candidates(RAW, ("ETH_RX_N",))
        for change in (
            {"net": "ETH_RX_P"},
            {"layer": "inner_layer2"},
            {"start_mm": [0.01053404, -0.173856904]},
            {"impedance_ohm": 42.0},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                match.match_records([dict(flagged(), **change)], native)
        with self.assertRaisesRegex(ValueError, "Nonfinite"):
            match.hotspot_candidates(RAW.replace("74.626699005395466", "nan"), ("ETH_RX_N",))

    def test_untagged_values_and_unmatched_dn_are_not_flagged_profile_extrema(self):
        plain = (
            RAW.splitlines(True)[1]
            .replace("74.626699005395466", "41.744102406282387")
            .replace(" DN", "")
        )
        normal = RAW.splitlines(True)[1].replace("74.626699005395466", "100.0")
        native = match.hotspot_candidates(RAW + plain + normal, ("ETH_RX_N",))
        value = match.match_records([flagged()], native)
        self.assertEqual(value["untagged_rows_not_interpreted_as_differential"], 1)
        self.assertEqual(value["unmatched_differential_rows"], 1)
        self.assertFalse(value["differential_and_flagged_csv_are_same_record_multiset"])

    def test_actual_ironpython_executes_parser_and_match(self):
        ipy = Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.exists():
            self.skipTest("Ansys IronPython absent")
        path = str(Path(match.__file__).resolve()).replace("\\", "/")
        code = (
            "n={};p=" + repr(path) + ';exec(compile(open(p).read(),p,"exec"),n);'
            'h=n["hotspot_candidates"](' + repr(RAW) + ',("ETH_RX_N",));'
            'r=n["match_records"]([' + repr(flagged()) + "],h);"
            'assert r["matched_distinct_differential_rows"]==1;print("IP27_MATCH_PASS")'
        )
        result = subprocess.run([str(ipy), "-c", code], capture_output=True, check=True, text=True)
        self.assertIn("IP27_MATCH_PASS", result.stdout)


if __name__ == "__main__":
    unittest.main()
