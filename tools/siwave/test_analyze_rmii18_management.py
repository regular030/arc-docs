"""Explicit800ns/23pad and active-MDIO direction/bias guards; no solver."""

import copy
import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import analyze_rmii18_management as analysis
from test_aedt_prepare_rmii18_mdio_reverse import fixture


class ManagementAnalysisTests(unittest.TestCase):
    def test_frozen_profiles_have23nodes800ns_and_correct_mdio_board_sides(self):
        for case in ("r9m", "r9q"):
            native, nodes, paths = analysis.profile(case)
            self.assertEqual(len(nodes), 23)
            self.assertEqual(nodes[-2:], ["n1", "n2"])
            self.assertEqual({row[1] for row in paths}, set(range(9)))
            text = native.transform(fixture(), 68)
            facts = native.verify_netlist(
                text,
                {
                    "case_stem": case,
                    "driver_resistance_ohm": 68,
                    "network_path": "C:/Fixture/r9.s18p",
                },
            )
            self.assertEqual(facts["duration_s"], 8e-7)
            self.assertFalse(facts["mdio_supply_bias_verified"])
            mdio = next(row for row in paths if row[0].startswith("MDIO"))
            if case == "r9m":
                self.assertEqual(mdio[2:4], ("n2", analysis.base.native.PORTS[3]))
            else:
                self.assertEqual(mdio[2:4], (analysis.base.native.PORTS[3], "n2"))
                self.assertIn("ACTIVE_PP", mdio[0])

    def test_base_profile_and_duration_remain_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "all.csv"
            nodes = analysis.base.PAD_NODES + ["n1", "n2"]
            with path.open("w", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(["Time [ns]"] + ["V(" + n + ") [V]" for n in nodes])
                writer.writerows([[t] + [0] * 23 for t in (0, 400, 800)])
            self.assertEqual(analysis.base.read_table(path, nodes, 8e-7)[2]["samples"], 3)
            with self.assertRaises(ValueError):
                analysis.base.read_table(path, analysis.base.PAD_NODES)
            with self.assertRaisesRegex(ValueError, "400 ns"):
                analysis.base.read_table(path, nodes)
        for case in ("r9b", "r9s", "r9t", "unknown"):
            with self.assertRaises(ValueError):
                analysis.profile(case)

    def test_changed_profile_hash_is_rejected_before_use(self):
        with patch.object(analysis, "MANAGEMENT_SHA256", "0" * 64):
            with self.assertRaisesRegex(ValueError, "reviewed file"):
                analysis.profile("r9m")
        with patch.object(analysis, "REVERSE_SHA256", "0" * 64):
            with self.assertRaisesRegex(ValueError, "reviewed file"):
                analysis.profile("r9q")

    def test_public_metadata_never_promises_turnaround_or_bias_and_bad_scope_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for case in ("r9m", "r9q"):
                cfg = {"case_stem": case, "management_observation_duration_s": 8e-7}
                native, _, _ = analysis.profile(case)
                requested = native.verify_netlist(
                    native.transform(fixture(), 68),
                    {
                        "case_stem": case,
                        "driver_resistance_ohm": 68,
                        "network_path": "C:/Fixture/r9.s18p",
                    },
                )
                config = root / (case + ".json")
                config.write_text(json.dumps(cfg))
                summary = root / (case + "-summary.json")
                summary.write_text(json.dumps({"requested": requested}))
                with patch.object(
                    analysis.base, "_inspect_case", return_value=({"limitations": []}, None)
                ):
                    result, _ = analysis.inspect_case(root, config, summary)
                    self.assertFalse(result["mdio_turnaround_modelled"])
                    self.assertFalse(result["mdio_supply_or_idle_bias_qualified"])
                    self.assertEqual(result["mdio_active_reverse_modelled"], case == "r9q")
                    self.assertIn(
                        "MAC receiver side" if case == "r9q" else "MAC source side",
                        result["mdio_68ohm_location_in_this_direction"],
                    )
                    bad = copy.deepcopy(requested)
                    bad["mdio_supply_bias_verified"] = True
                    summary.write_text(json.dumps({"requested": bad}))
                    with self.assertRaisesRegex(ValueError, "bias scope"):
                        analysis.inspect_case(root, config, summary)


if __name__ == "__main__":
    unittest.main()
