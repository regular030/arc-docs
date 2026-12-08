"""Nine-path provenance, units, propagation/clock math and ambiguity guards."""

import copy
import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import analyze_rmii18_case as analysis
from test_aedt_run_refinement_case import GOOD_LOG
from test_aedt_run_rmii18_case import original


def ramped_square(t, ui_ns, delay_ns=0, high=3.3):
    ui = ui_ns * 1e-9
    phase = (t - (1 + delay_ns) * 1e-9) % (2 * ui)
    ramp = 0.2e-9
    if phase < ramp:
        return high * phase / ramp
    if phase < ui:
        return high
    if phase < ui + ramp:
        return high * (1 - (phase - ui) / ramp)
    return 0


class NinePathAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_physical_receiver_directions_and_source_resistors_use_downloaded_r9_mapping(self):
        paths = {r[0]: r for r in analysis.PATHS}
        self.assertEqual(
            paths["RXD0"][2:4], ("_9N3022_8_LAN8742AI-CZ-TR_U9", "ETH_RXD0_44_STM32H723ZGT6_U1")
        )
        self.assertEqual(
            paths["RXD1"][2:4], ("_9N2975_7_LAN8742AI-CZ-TR_U9", "ETH_RXD1_45_STM32H723ZGT6_U1")
        )
        self.assertEqual(
            paths["REF_CLK"][2:4],
            ("_9N2035_14_LAN8742AI-CZ-TR_U9", "ETH_REF_CLK_35_STM32H723ZGT6_U1"),
        )
        self.assertEqual([paths[x][2] for x in ("TXD0", "TXD1", "TX_EN")], ["n3", "n4", "n5"])
        self.assertEqual({r[1] for r in analysis.PATHS}, set(range(9)))

    def test_unique_thresholds_and_analytic_half_ns_external_pad_delay(self):
        time = [i * 0.1e-9 for i in range(4001)]
        control = [ramped_square(t, 20, high=1) for t in time]
        driver = [ramped_square(t, 20, 0.2) for t in time]
        receiver = [ramped_square(t, 20, 0.7) for t in time]
        result = analysis.path_diagnostics(time, control, driver, receiver, 20)
        self.assertTrue(result["events"])
        for event in result["events"]:
            self.assertTrue(event["propagation_available"])
            self.assertAlmostEqual(event["external_pad_to_pad_50_delay_s"], 0.5e-9, places=18)
            self.assertAlmostEqual(event["receiver"]["duration_10_90_s"], 0.16e-9, places=18)
            self.assertFalse(event["negative_delay_diagnostic"])
        self.assertFalse(result["internal_mac_or_phy_tco_modelled"])
        self.assertFalse(result["clock_relative_setup_hold_computed"])

    def test_recrossing_does_not_pick_convenient_midpoint_or_claim_delay(self):
        time = [t * 1e-9 for t in (0, 1, 2, 3, 4, 5, 6, 12)]
        driver = [0, 0, 3.3, 3.3, 3.3, 3.3, 3.3, 3.3]
        receiver = [0, 0, 3.3, 0, 3.3, 3.3, 3.3, 3.3]
        control = [0, 0, 1, 1, 1, 1, 1, 1]
        result = analysis.path_diagnostics(time, control, driver, receiver, 20)
        event = result["events"][0]
        self.assertEqual(event["receiver"]["crossing_counts"]["50"], 2)
        self.assertFalse(event["propagation_available"])
        self.assertIsNone(event["receiver"]["midpoint_s"])
        self.assertNotIn("external_pad_to_pad_50_delay_s", event)

    def test_clock20ns50percent_at_pad_and_1v_control_has_explicit_threshold(self):
        time = [i * 0.1e-9 for i in range(4001)]
        pad = [ramped_square(t, 10, 0.7) for t in time]
        logic = [ramped_square(t, 10, high=1) for t in time]
        for voltage, threshold in ((pad, 1.65), (logic, 0.5)):
            result = analysis.clock_statistics(time, voltage, threshold)
            self.assertTrue(result["available"])
            self.assertAlmostEqual(result["period_min_s"], 20e-9, places=18)
            self.assertAlmostEqual(result["period_max_s"], 20e-9, places=18)
            self.assertAlmostEqual(result["duty_min_fraction"], 0.5, places=12)
            self.assertAlmostEqual(result["frequency_max_hz"], 50e6, places=5)
            self.assertFalse(result["clock_acceptance"])
        unavailable = analysis.clock_statistics(time, [0] * len(time))
        self.assertFalse(unavailable["available"])
        self.assertIsNone(unavailable["period_min_s"])

    def test_settling_uses_last_violation_and_does_not_extrapolate_partial_edge(self):
        time = [t * 1e-9 for t in (0, 1, 2, 3, 4, 5, 8, 12)]
        result = analysis.settling(time, [0, 0, 3.3, 3.6, 3.3, 3.4, 3.3, 3.3], 1.5e-9, True, 10e-9)
        self.assertAlmostEqual(result["sampled_settling_time_s"], 4e-9)
        self.assertFalse(result["receiver_acceptance"])
        self.assertFalse(analysis.settling(time, [0] * 8, 8e-9, True, 10e-9)["available"])

    def write_table(self, path, nodes, unit="ns"):
        with path.open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["Time [" + unit + "]"] + ["V(" + n + ") [V]" for n in nodes])
            scale = {"s": 1, "ns": 1e9, "ps": 1e12}[unit]
            for i in range(4001):
                t = i * 0.1e-9
                values = {n: 0 for n in nodes}
                for _, index, driver, receiver, ui in analysis.PATHS:
                    if driver in values:
                        values[driver] = ramped_square(t, ui, 0.2)
                    if receiver in values:
                        values[receiver] = ramped_square(t, ui, 0.7)
                    control = analysis.CONTROL_NODES[index]
                    if control in values:
                        values[control] = ramped_square(t, ui, high=1)
                # Three named TX copper ports are after the optional ideal resistor.
                for a, b in [
                    ("n3", analysis.native.PORTS[9]),
                    ("n4", analysis.native.PORTS[11]),
                    ("n5", analysis.native.PORTS[13]),
                ]:
                    if a in values and b in values:
                        values[b] = values[a]
                writer.writerow([t * scale] + [values[n] for n in nodes])

    def test_csv_units_nodes_finite_and_strict_time_guards(self):
        path = self.root / "waves.csv"
        self.write_table(path, ["single"], unit="ps")
        time, _, facts = analysis.read_table(path, ["single"])
        self.assertEqual(facts["time_unit"], "ps")
        self.assertAlmostEqual(time[-1], 4e-7)
        good = path.read_text()
        for bad in [
            good.replace("Time [ps]", "Time [unknown]"),
            good.replace("V(single) [V]", "V(WRONG) [V]"),
            good.replace("0.0,0", "0.0,NaN", 1),
        ]:
            path.write_text(bad)
            with self.assertRaises(ValueError):
                analysis.read_table(path, ["single"])

    def test_explicit_native_millivolts_convert_once_without_amplitude_guessing(self):
        path = self.root / "controls.csv"
        path.write_text("Time [ns],V(eyesrc_driver0) [mV]\n0,999.95\n200,0\n400,999.95\n")
        _, values, facts = analysis.read_table(path, ["eyesrc_driver0"])
        self.assertAlmostEqual(values["eyesrc_driver0"][0], 0.99995)
        self.assertEqual(facts["native_voltage_units_by_node"]["eyesrc_driver0"], "mV")
        path.write_text(path.read_text().replace("[mV]", "[uV]"))
        with self.assertRaisesRegex(ValueError, "unit-labeled"):
            analysis.read_table(path, ["eyesrc_driver0"])

    def fixture(self):
        network = self.root / "r9.s18p"
        network.write_bytes(b"coupled-network-fixture")
        source = self.root / "r9.sp"
        source.write_bytes(original(str(network)).encode())
        derived = self.root / "r9b.sp"
        derived.write_bytes(analysis.native.transform(source.read_text(), 0).encode())
        known = {
            "r9.sp": analysis.native.sha256(source),
            "r9.s18p": analysis.native.sha256(network),
        }
        for name in [
            "0000_Siwizard_Sim.cfg",
            "corrected-rmii.ce",
            "rmii-resistor-correction-preparation.json",
            "rmii-batch-preparation.json",
        ]:
            p = self.root / name
            p.write_text("pinned ancillary fixture " + name)
            known[name] = analysis.native.sha256(p)
        for obj, key, value in [
            (analysis.native, "SP_SHA256", known["r9.sp"]),
            (analysis.native, "NETWORK_SHA256", known["r9.s18p"]),
            (analysis.native, "SOURCE_FILES", known),
        ]:
            p = patch.object(obj, key, value)
            p.start()
            self.addCleanup(p.stop)
        cfg = {
            "case_stem": "r9b",
            "driver_resistance_ohm": 0,
            "expected_maxstep_s": 5e-11,
            "network_path": str(network),
            "netlist_path": str(derived),
            "netlist_sha256": analysis.native.sha256(derived),
            "network_sha256": known["r9.s18p"],
            "original_netlist_sha256": known["r9.sp"],
            "stimulus_derivation": {"fixture": "explicit shape-only"},
            "vendor_model_file_hashes": {
                "C:/Fixture/lan8742i.ibs": analysis.native.LAN_SHA256,
                "C:/Fixture/stm32h723_730_733_lqfp144.ibs": "f" * 64,
            },
        }
        config = self.root / "r9b.sp.preparation.json"
        config.write_text(json.dumps(cfg))
        log = self.root / "actual.cir.log"
        log.write_text(GOOD_LOG)
        summary = {
            "case": "r9b",
            "status": "NATIVE_TRANSIENT_AND_EXPORTS_COMPLETED_NO_ACCEPTANCE",
            "logical_signals": 9,
            "network_ports": 18,
            "old_pin128_route_reused": False,
            "old_two_port_channel_reused": False,
            "all_coupled_ports_preserved": True,
            "existing_series_resistors_already_embedded_in_channel": True,
            "internal_mac_tco_implemented": False,
            "firmware_slew_verified": False,
            "board_pass": False,
            "netlist_sha256": cfg["netlist_sha256"],
            "network_sha256": cfg["network_sha256"],
            "fresh_original_netlist_sha256": cfg["original_netlist_sha256"],
            "stimulus_derivation": cfg["stimulus_derivation"],
            "driver_model": "io8_ft_fs_3v3",
            "requested": analysis.native.verify_netlist(derived.read_text(), cfg),
            "native_log": analysis.native.parse_log(GOOD_LOG, 5e-11),
            "native_log_sha256": analysis.native.sha256(log),
            "exports": [],
        }
        for k in (
            "source_netlist_preserved",
            "source_network_preserved",
            "fresh_original_preserved",
            "all_six_extraction_sources_preserved",
            "vendor_model_files_preserved",
        ):
            summary[k] = True
        for role, nodes in [
            ("all_pads", analysis.PAD_NODES),
            ("logic_controls", analysis.CONTROL_NODES),
        ]:
            p = self.root / ("r9b-" + role + ".csv")
            self.write_table(p, nodes)
            summary["exports"].append(
                {"role": role, "file": p.name, **analysis.metrics.file_identity(p)}
            )
        result = self.root / "r9b-run-summary.json"
        result.write_text(json.dumps(summary))
        return config, result

    def test_end_to_end_18bindings9paths_and_clock_have_no_fake_tco_or_pass(self):
        config, summary = self.fixture()
        result, _ = analysis.inspect_case(self.root, config, summary)
        self.assertEqual(len(result["paths"]), 9)
        self.assertEqual(len(result["verified_ibis_bindings_in_generated_order"]), 18)
        self.assertFalse(result["timing_pass"])
        self.assertIsNone(result["conditional_datasheet_budget"]["measured_setup_hold_slack_ns"])
        self.assertTrue(result["clock"]["mcu_input_pad"]["available"])
        self.assertAlmostEqual(
            result["paths"]["RXD0"]["propagation_summary"]["rising"]["delay_min_s"],
            0.5e-9,
            places=18,
        )
        self.assertNotIn("C:/Fixture", json.dumps(result))

    def test_actual_export_tamper_and_unrecorded_source_or_model_changes_fail(self):
        config, summary = self.fixture()
        value = json.loads(summary.read_text())
        value["all_six_extraction_sources_preserved"] = False
        summary.write_text(json.dumps(value))
        with self.assertRaisesRegex(ValueError, "Incomplete or wrong"):
            analysis.inspect_case(self.root, config, summary)
        value["all_six_extraction_sources_preserved"] = True
        summary.write_text(json.dumps(value))
        csv_path = self.root / value["exports"][0]["file"]
        original_csv = csv_path.read_bytes()
        csv_path.write_text("changed")
        with self.assertRaisesRegex(ValueError, "CSV hash/size"):
            analysis.inspect_case(self.root, config, summary)
        csv_path.write_bytes(original_csv)
        derived = self.root / "r9b.sp"
        derived.write_text(derived.read_text().replace("pin_name=73", "pin_name=128"))
        cfg = json.loads(config.read_text())
        cfg["netlist_sha256"] = analysis.native.sha256(derived)
        config.write_text(json.dumps(cfg))
        value["netlist_sha256"] = cfg["netlist_sha256"]
        summary.write_text(json.dumps(value))
        with self.assertRaisesRegex(ValueError, "reviewed transform"):
            analysis.inspect_case(self.root, config, summary)

    def test_comparison_requires_same_source_packages_and_measures_only_shape_shift(self):
        config, summary = self.fixture()
        base, _ = analysis.inspect_case(self.root, config, summary)
        cases = {case: copy.deepcopy(base) for case in ("r9b", "r9s", "r9t")}
        for case, resistance in (("r9b", 0), ("r9s", 47), ("r9t", 68)):
            cases[case]["case"] = case
            cases[case]["ideal_tx_source_resistance_ohm"] = resistance
        event = next(
            e for e in cases["r9t"]["paths"]["TX_EN"]["events"] if e["direction"] == "rising"
        )
        event["receiver"]["midpoint_s"] += 0.25e-9
        compared = analysis.compare_cases(cases)
        self.assertAlmostEqual(
            compared["paths"]["TX_EN"]["receiver_crossing_shape_shifts"][
                "rising_68_minus_47_control_relative_midpoint_s"
            ],
            0.25e-9,
            places=18,
        )
        self.assertFalse(compared["internal_tco_or_clock_relative_setup_hold_inferred"])
        cases["r9s"]["verified_ibis_bindings_in_generated_order"][0]["pkg_selector"] = "0"
        with self.assertRaisesRegex(ValueError, "channel/buffer/package"):
            analysis.compare_cases(cases)


if __name__ == "__main__":
    unittest.main()
