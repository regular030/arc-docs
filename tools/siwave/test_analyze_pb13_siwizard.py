"""Parser/provenance guards and diagnostic math, without Ansys or a solver."""

import copy
import csv
import json
import tempfile
import unittest
from pathlib import Path

import analyze_pb13_siwizard as analysis
from test_aedt_run_refinement_case import GOOD_LOG, netlist


def summary():
    return {
        "case": "p74b",
        "status": "NATIVE_TRANSIENT_AND_EXPORTS_COMPLETED_NO_ACCEPTANCE",
        "fresh_driver_pin": "74",
        "old_txd0_route_reused": False,
        "signal_net": "ETH_TXD1",
        "old_pin128_route_reused": False,
        "source_netlist_preserved": True,
        "source_s2p_preserved": True,
        "fresh_original_preserved": True,
        "s2p_sha256": "1" * 64,
        "requested": {"driver_resistance_ohm": 0, "requested_maxstep_s": 5e-11},
        "native_log": {
            "simulation_succeeded": True,
            "fit_passive": True,
            "actual_maxstep_s": 5e-11,
        },
        "exports": [{"role": role, "file": "p74b-" + role + ".csv"} for role in analysis.ROLES],
    }


class FreshAnalysisTests(unittest.TestCase):
    def test_completed_summary_requires_fresh_pin_and_native_actual_settings(self):
        analysis.validate_summary(summary(), "p74b")
        mutations = [
            lambda s: s.update(fresh_driver_pin="128"),
            lambda s: s.update(old_pin128_route_reused=True),
            lambda s: s.update(source_s2p_preserved=False),
            lambda s: s["native_log"].update(fit_passive=False),
            lambda s: s["native_log"].update(actual_maxstep_s=1.5e-9),
            lambda s: s.update(s2p_sha256=analysis.native.OLD_S2P_SHA256),
        ]
        for mutate in mutations:
            value = copy.deepcopy(summary())
            mutate(value)
            with self.assertRaises(ValueError):
                analysis.validate_summary(value, "p74b")

    def test_missing_duplicate_or_path_bearing_exports_are_rejected(self):
        for exports in [
            summary()["exports"][:-1],
            [summary()["exports"][0]] * 3,
            [{"role": role, "file": "../p74b-" + role + ".csv"} for role in analysis.ROLES],
        ]:
            value = summary()
            value["exports"] = exports
            with self.assertRaises(ValueError):
                analysis.validate_summary(value, "p74b")

    def test_first_edge_math_does_not_assume_phase_delay_or_receiver_limits(self):
        value = analysis.first_edge([0, 1e-9, 2e-9, 3e-9], [0, 0, 3.3, 3.3], True)
        self.assertTrue(value["available"])
        self.assertAlmostEqual(value["duration_10_90_s"], 0.8e-9)
        self.assertAlmostEqual(value["midpoint_s"], 1.5e-9)
        self.assertFalse(value["receiver_acceptance"])
        falling = analysis.first_edge([0, 1e-9, 2e-9], [3.3, 3.3, 0], False)
        self.assertAlmostEqual(falling["duration_10_90_s"], 0.8e-9)

    def test_flat_waveform_is_recorded_without_inventing_an_edge_or_pass(self):
        result = analysis.first_edge([0, 1e-9, 2e-9], [3.3, 3.3, 3.3], True)
        self.assertFalse(result["available"])
        self.assertFalse(result["receiver_acceptance"])

    def test_actual_asset_hashes_and_export_columns_are_checked_end_to_end(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            s2p = root / "p74a.s2p"
            s2p.write_text(
                "# HZ S RI R 50\n! Port[1] = "
                + analysis.native.RECEIVER_NODE
                + "\n! Port[2] = "
                + analysis.native.DRIVER_NODE
                + "\n"
                + "\n".join(str(t) + " " + " ".join(["0"] * 8) for t in [0, 1, 5e9])
            )
            text = netlist(s2p).replace("ETH_TXD0_128_", "ETH_TXD1_74_")
            text = text.replace("pin_name=128", "pin_name=74")
            text = text.replace("ETH_TXD0_17_", "ETH_TXD1_18_")
            text = text.replace("pin_name=17", "pin_name=18")
            refined = root / "p74b.sp"
            original = root / "p74a.sp"
            refined.write_text(text)
            original.write_text(
                text.replace("enforce_passivity=1", "enforce_passivity=0")
                .replace("UI=20ns", "UI=5ns")
            )
            log = root / "native.cir.log"
            log.write_text(GOOD_LOG)
            value = summary()
            value.update(
                netlist_sha256=analysis.native.sha256(refined),
                fresh_original_netlist_sha256=analysis.native.sha256(original),
                s2p_sha256=analysis.native.sha256(s2p),
                native_log_sha256=analysis.native.sha256(log),
            )
            for export in value["exports"]:
                path = root / export["file"]
                with path.open("w", newline="") as stream:
                    writer = csv.writer(stream)
                    writer.writerow(["Time [ns]", "V(" + analysis.ROLES[export["role"]] + ") [V]"])
                    writer.writerows(
                        [[0, 3.3], [20, 3.3], [21, 0], [40, 0], [41, 3.3], [400, 3.3]]
                    )
                export.update(analysis.metrics.file_identity(path))
            record = root / "p74b-run-summary.json"
            record.write_text(json.dumps(value))
            result, waves = analysis.analyze(root, record)
            self.assertFalse(result["board_pass"])
            self.assertEqual(len(waves["p74b"][0]), 6)
            derivation = result["cases"]["p74b"]["stimulus_derivation"]
            self.assertEqual(derivation["original_ui"], "5ns")
            self.assertEqual(derivation["derived_ui"], "20ns")
            self.assertTrue(derivation["ui_changed_in_new_netlist_only"])
            (root / value["exports"][0]["file"]).write_text("tampered CSV")
            with self.assertRaisesRegex(ValueError, "native recorded export"):
                analysis.analyze(root, record)


if __name__ == "__main__":
    unittest.main()
