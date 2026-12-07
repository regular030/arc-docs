"""Fresh-route provenance, pin/package binding and isolated-run guard tests."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import aedt_run_pb13_case as fresh
from test_aedt_run_refinement_case import FakeDesktop, FakeProject, netlist


class FreshPb13Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name) / "runs" / "rmb0123456789ab" / "Designer"
        self.folder.mkdir(parents=True)
        self.s2p = self.folder / "p74a.s2p"
        self.s2p.write_text(
            "# HZ S RI R 50\n! Port[1] = "
            + fresh.RECEIVER_NODE
            + "\n! Port[2] = "
            + fresh.DRIVER_NODE
            + "\n"
            + "\n".join(str(frequency) + " " + " ".join(["0"] * 8) for frequency in [0, 1, 5e9])
        )
        text = netlist(self.s2p).replace("ETH_TXD0_128_", "ETH_TXD1_74_")
        text = text.replace("ETH_TXD0_17_", "ETH_TXD1_18_").replace("pin_name=17", "pin_name=18")
        text = text.replace("pin_name=128", "pin_name=74")
        text = text.replace(".option maxstep=5E-11\n", "")
        text = text.replace(".TRAN 1E-11 4E-07", ".TRAN 1E-10 4E-07")
        text = text.replace("enforce_passivity=1", "enforce_passivity=0")
        self.original = self.folder / "p74a.sp"
        self.original.write_text(text)

    def config(self, candidate=False):
        case = "p74r" if candidate else "p74b"
        return {
            "fresh_source_directory": str(self.folder.parent),
            "original_netlist_path": str(self.original),
            "original_netlist_sha256": fresh.sha256(self.original),
            "s2p_path": str(self.s2p),
            "s2p_sha256": fresh.sha256(self.s2p),
            "case_stem": case,
            "output_netlist_path": str(self.folder / (case + ".sp")),
            "output_dir": str(self.folder / (case + "-output")),
            "driver_resistance_ohm": 33 if candidate else 0,
        }

    def test_refines_only_new_file_and_runs_three_correct_probe_exports(self):
        config = self.config()
        original_hash = fresh.sha256(self.original)
        result = fresh.prepare_refinement(config)
        self.assertEqual(fresh.sha256(self.original), original_hash)
        self.assertEqual(result["fresh_s2p"]["port_names"][1], fresh.DRIVER_NODE)
        project = FakeProject(self.folder, "p74b")
        summary = fresh.run_case(FakeDesktop(project), result)
        self.assertEqual(summary["fresh_driver_pin"], "74")
        self.assertEqual(len(summary["exports"]), 3)
        self.assertEqual(
            {item["role"] for item in summary["exports"]},
            {"driver_pcb_pad", "driver_before_resistor", "receiver"},
        )
        self.assertFalse(summary["old_pin128_route_reused"])
        self.assertTrue(summary["fresh_original_preserved"])
        self.assertFalse(summary["board_pass"])

    def test_33ohm_is_separate_explicit_candidate_and_preserves_source(self):
        config = self.config(True)
        result = fresh.prepare_refinement(config)
        text = Path(result["netlist_path"]).read_text()
        self.assertIn("R_DAMP n1 " + fresh.DRIVER_NODE + " 33", text)
        self.assertNotIn("R_DAMP", self.original.read_text())
        self.assertEqual(fresh.verify_netlist(text, result)["driver_resistance_ohm"], 33)

    def test_preparation_works_with_ironpython_four_argument_sub_signature(self):
        original_sub = fresh.re.sub

        def legacy_sub(pattern, replacement, text, count=0):
            return original_sub(pattern, replacement, text, count)

        with mock.patch.object(fresh.re, "sub", legacy_sub):
            result = fresh.prepare_refinement(self.config())
        self.assertIn(".option maxstep=5E-11", Path(result["netlist_path"]).read_text())

    def test_47_and_68_ohm_cases_are_separate_guarded_diagnostics(self):
        original_hash = fresh.sha256(self.original)
        for case, resistance in [("p74s", 47), ("p74t", 68)]:
            config = self.config()
            config.update(
                case_stem=case,
                driver_resistance_ohm=resistance,
                output_netlist_path=str(self.folder / (case + ".sp")),
                output_dir=str(self.folder / (case + "-output")),
            )
            result = fresh.prepare_refinement(config)
            text = Path(result["netlist_path"]).read_text()
            self.assertIn("R_DAMP n1 " + fresh.DRIVER_NODE + " " + str(resistance), text)
            self.assertEqual(
                fresh.verify_netlist(text, result)["driver_resistance_ohm"], resistance
            )
            self.assertEqual(fresh.sha256(self.original), original_hash)
            wrong = dict(config, driver_resistance_ohm=33)
            with self.assertRaisesRegex(ValueError, "Unreviewed"):
                fresh.prepare_refinement(wrong)

    def test_pin128_s2p_even_with_current_matching_hash_is_rejected(self):
        self.s2p.write_text(self.s2p.read_text().replace("ETH_TXD1_74_", "ETH_TXD0_128_"))
        with self.assertRaisesRegex(ValueError, "endpoint/order mismatch"):
            fresh.prepare_refinement(self.config())
        self.assertFalse((self.folder / "p74b.sp").exists())

    def test_old_pin_package_binding_is_not_silently_remapped(self):
        self.original.write_text(self.original.read_text().replace("pin_name=74", "pin_name=128"))
        with self.assertRaisesRegex(ValueError, "pin73/pin128 binding"):
            fresh.prepare_refinement(self.config())

    def test_old_s2p_hash_outside_fresh_path_and_existing_target_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "TXD0"):
            fresh.inspect_fresh_s2p(self.s2p, fresh.OLD_S2P_SHA256, str(self.folder.parent))
        with self.assertRaisesRegex(ValueError, "outside"):
            fresh.require_fresh_path(Path(self.temp.name) / "old-s2p.s2p", str(self.folder.parent))
        config = self.config()
        target = Path(config["output_netlist_path"])
        target.write_text("existing diagnostic must survive")
        with self.assertRaisesRegex(ValueError, "exists"):
            fresh.prepare_refinement(config)
        self.assertEqual(target.read_text(), "existing diagnostic must survive")

    def test_incomplete_or_nonfinite_touchstone_is_rejected(self):
        for replacement in ["nan", ""]:
            original = self.s2p.read_text()
            self.s2p.write_text(original.rsplit(" ", 1)[0] + " " + replacement)
            with self.assertRaises(ValueError):
                fresh.inspect_fresh_s2p(self.s2p, fresh.sha256(self.s2p), str(self.folder.parent))
            self.s2p.write_text(original)

    def test_known_pin73_txd0_network_and_implicit_source_scope_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "TXD0"):
            fresh.inspect_fresh_s2p(
                self.s2p, fresh.OLD_D0_PIN73_S2P_SHA256, str(self.folder.parent)
            )
        with self.assertRaisesRegex(ValueError, "Explicit"):
            fresh.require_fresh_path(self.original, None)
        config = self.config()
        config["fresh_source_directory"] = str(self.folder.parent) + "wrong"
        with self.assertRaisesRegex(ValueError, "isolated"):
            fresh.prepare_refinement(config)

    def test_pin73_output_and_phy17_receiver_cannot_masquerade_as_d1(self):
        source = self.original.read_text()
        for before, after in [("pin_name=74", "pin_name=73"), ("pin_name=18", "pin_name=17")]:
            with self.subTest(binding=before):
                self.original.write_text(source.replace(before, after))
                with self.assertRaises(ValueError):
                    fresh.prepare_refinement(self.config())
                self.assertFalse((self.folder / "p74b.sp").exists())
        self.original.write_text(source)

    def test_original_5ns_ui_is_derived_to_20ns_without_changing_input_files(self):
        source = self.original.read_text().replace("UI=20ns", "UI=5ns")
        self.assertIn("UI=5ns", source)
        self.original.write_text(source)
        original_hash, network_hash = fresh.sha256(self.original), fresh.sha256(self.s2p)
        result = fresh.prepare_refinement(self.config())
        derived = Path(result["netlist_path"]).read_text()
        self.assertIn("ui=20ns", derived)
        self.assertNotIn("ui=5ns", derived)
        self.assertEqual(result["stimulus_derivation"]["original_ui"], "5ns")
        self.assertTrue(result["stimulus_derivation"]["ui_changed_in_new_netlist_only"])
        self.assertEqual(fresh.sha256(self.original), original_hash)
        self.assertEqual(fresh.sha256(self.s2p), network_hash)
        self.assertEqual(fresh.verify_netlist(derived, result)["requested_maxstep_s"], 5e-11)

    def test_other_ui_is_rejected_instead_of_relaxing_20ns_derived_guard(self):
        self.original.write_text(self.original.read_text().replace("UI=20ns", "UI=10ns"))
        with self.assertRaisesRegex(ValueError, "observed 5ns or 20ns"):
            fresh.prepare_refinement(self.config())
        self.assertFalse((self.folder / "p74b.sp").exists())

    def test_generated_eye_comments_do_not_count_or_change_active_ui(self):
        actual_comment = (
            "* .EYE delay=0 run_missing_step_response=1 trise=5e-10 low=0 "
            "high=1 ui=1e-9 pd_count=-1 quick=1"
        )
        original = self.original.read_text().replace("UI=20ns", "UI=5ns")
        original = "* earlier inactive source UI=5ns\n" + original + "\n" + actual_comment
        self.original.write_text(original)
        source_hash = fresh.sha256(self.original)
        result = fresh.prepare_refinement(self.config())
        derived = Path(result["netlist_path"]).read_text()
        self.assertIn("* earlier inactive source UI=5ns", derived)
        self.assertIn(actual_comment, derived)
        source = next(r for r in fresh.records(derived) if r.startswith("AEYESOURCEEYESRC0 "))
        self.assertEqual(fresh.fields(source)["ui"], "20ns")
        self.assertEqual(fresh.sha256(self.original), source_hash)

    def test_second_active_ui_is_rejected_even_with_generated_comments(self):
        original = self.original.read_text().replace("UI=20ns", "UI=5ns")
        self.original.write_text(original + "\nANOTHER_SOURCE other UI=5ns\n* .EYE ui=1e-9")
        with self.assertRaisesRegex(ValueError, "Ambiguous active source UI"):
            fresh.prepare_refinement(self.config())
        self.assertFalse((self.folder / "p74b.sp").exists())


if __name__ == "__main__":
    unittest.main()
