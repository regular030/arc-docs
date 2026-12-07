"""Combined-output native setup guards with synthetic data; no physics validation."""

import ast
import contextlib
import copy
import io
import json
import unittest
from pathlib import Path

import siwave_gui_combined_outputs as combined
import siwave_gui_rail_cases as rail
from test_siwave_gui_reference import STAMP, Files, TextBuilder
from test_siwave_gui_source_sensitivity import SensitivityDoc


class CombinedDoc(SensitivityDoc):
    def __init__(self, fs):
        super().__init__(fs)
        endpoints = [
            ("QH2", "5", "+12V"),
            ("U7", "1", "GND"),
            ("L2", "2", "LOGIC_5V"),
            ("R41", "2", "GND"),
            ("DC1", "1", "+12V"),
            ("DC1", "2", "GND"),
            ("U29", "1", "+12V"),
            ("L3", "1", "LOGIC_3V3"),
            ("L3", "2", "ETH_3V3A"),
        ]
        for ref, pin, net in endpoints:
            self.pins[(ref, pin)] = net
            self.net_states[net] = False
        for net in combined.UNEXCITED_NETS:
            self.net_states[net] = False
        self.native_parts = {"U29": "TPSM863253RDXR", "L3": "BLM21PG221SN1D"}
        self.corrupt_layers_on_save = False
        self.bad_combined_pg = False
        self.selection_writes = []
        self.selection_reads = []

    def ScrNetIsSelected(self, name):
        if hasattr(self, "selection_reads"):
            self.selection_reads.append(name)
        return super().ScrNetIsSelected(name)

    def ScrNetSetSelected(self, name, enabled):
        if hasattr(self, "selection_writes"):
            self.selection_writes.append((name, enabled))
        if self.native_results.get("ignore_selection_write", False):
            return None
        return super().ScrNetSetSelected(name, enabled)

    def ScrGetPinsOnNet(self, net, part, ref, pins, parts, refs):
        if ref not in getattr(self, "native_parts", {}):
            return super().ScrGetPinsOnNet(net, part, ref, pins, parts, refs)
        self.assert_plain_lists(pins, parts, refs)
        actual = self.native_parts[ref]
        matches = [
            pin
            for (r, pin), value in self.pins.items()
            if r == ref and value == net and part in ("ANY", actual)
        ]
        if self.duplicate_endpoint:
            matches *= 2
        pins[:] = matches
        parts[:] = [actual] * len(matches)
        refs[:] = [ref] * len(matches)
        return True

    def ScrPlaceCircuitElement(self, *args):
        name, _, type_id = args[:3]
        assert type_id in (2, 4, 5) and len(args) == 17
        self.mutation("source_creation")
        self.placements.append(args)
        self.elements[name] = args
        self.port_terminals[name] = self.pins[(args[5], args[6])], self.pins[(args[9], args[10])]
        if type_id == 2:
            self.active_rlc.append("ARC_RAIL_CHARACTERIZATION " + name)
        else:
            category = "Voltage Sources" if type_id == 5 else "Current Sources"
            self.active_excitations.setdefault(category, []).append(
                "ARC_RAIL_CHARACTERIZATION " + name
            )
        return self.native_results.get("source_creation", True)

    def ScrGetCktElemTerminalNetNames(self, name, kind, positive, negative):
        assert isinstance(positive, TextBuilder) and isinstance(negative, TextBuilder)
        expected_kind = {2: "res", 4: "csource", 5: "vsource"}[self.elements[name][2]]
        assert kind == expected_kind
        p, n = self.port_terminals[name]
        positive.Append(p)
        negative.Append(n)
        return self.native_results.get("terminal_readback", 0)

    def ScrActivateCktElem(self, name, kind, enabled):
        assert (name, kind, enabled) == (combined.OLD_SOURCE, "vsource", False)
        self.operation_events.append(("deactivate", name, enabled))
        self.mutation("deactivate_old_vrm")
        self.active_excitations["Voltage Sources"] = []
        return self.native_results.get("deactivate_old_vrm", 0)

    def ScrSetPowerGroundNets(self, names, append):
        result = super().ScrSetPowerGroundNets(names, append)
        if getattr(self, "bad_combined_pg", False):
            self.power_ground_nets.append("VBAT")
        return result

    def Save(self):
        result = super().Save()
        if getattr(self, "corrupt_layers_on_save", False):
            self.layers[rail.STACK[0][0]] += 0.01
        return result


class CombinedOutputsTests(unittest.TestCase):
    def setUp(self):
        self.fs = Files()
        self.doc = CombinedDoc(self.fs)

    def execute(self, helper=None):
        with contextlib.redirect_stdout(io.StringIO()):
            return combined.prepare(
                self.doc, self.fs, TextBuilder, STAMP, helper if helper is not None else vars(rail)
            )

    def summary(self):
        paths = [p for p in self.fs.files if p.endswith("combined-output-summary.json")]
        return json.loads(self.fs.files[paths[-1]])

    def alter_prior(self, change):
        prior = json.loads(self.fs.files[combined.PRIOR_REPORT])
        change(prior)
        self.fs.files[combined.PRIOR_REPORT] = json.dumps(prior)

    def test_prepare_preserves_baseline_and_loads_with_one_absolute_reference(self):
        original_elements = copy.deepcopy(self.doc.elements)
        original_hash = self.fs.digest(combined.SOURCE_FILE)
        result = self.execute()
        self.assertEqual(result["status"], "PREPARED_REQUIRES_GUI_REVIEW")
        self.assertFalse(result["solve_started"])
        self.assertFalse(result["board_pass"])
        self.assertFalse(result["baseline_solution_valid_for_new_case"])
        self.assertEqual(self.doc.solutions, {"r"})
        self.assertEqual(self.doc.simulation, ("dc", "c"))
        self.assertEqual(self.fs.digest(combined.SOURCE_FILE), original_hash)
        self.assertNotEqual(self.doc.directory, combined.SOURCE_DIR)
        for ref, args in original_elements.items():
            self.assertEqual(self.doc.elements[ref], args)
        self.assertEqual(len(self.doc.placements), 8)
        self.assertEqual(len(rail.active_refs(self.doc, "Current Sources")), 18)
        self.assertEqual(len(rail.active_refs(self.doc, "Voltage Sources")), 3)
        self.assertEqual(rail.active_refs(self.doc, "RLC"), [combined.BEAD_REF])
        self.assertEqual(
            {r for r, node in self.doc.ground_nodes.items() if node == 1}, {"ARC_C_V12"}
        )
        self.assertEqual(self.doc.ground_nodes[combined.OLD_SOURCE], 0)
        self.assertTrue(
            all(node == 0 for r, node in self.doc.ground_nodes.items() if r != "ARC_C_V12")
        )
        self.assertEqual(set(self.doc.power_ground_nets), combined.SELECTED_NETS)
        self.assertEqual(self.doc.selected_nets, combined.SELECTED_NETS)
        self.assertTrue(set(combined.UNEXCITED_NETS).isdisjoint(self.doc.selected_nets))
        self.assertEqual(
            set(self.doc.mutations),
            {
                "save_as",
                "deactivate_old_vrm",
                "source_creation",
                "power_ground",
                "net_selection",
                "save",
            },
        )

    def test_exact_new_voltage_current_and_bead_native_arguments(self):
        self.execute()
        for ref, volts, net, pr, pp, nr, np in combined.SOURCES:
            args = self.doc.elements[ref]
            self.assertEqual(args[2], 5)
            self.assertEqual(args[5:7], (pr, pp))
            self.assertEqual(args[9:11], (nr, np))
            self.assertEqual(args[11:], (0.0, 0.0, 0.0, 0.0, volts, 0.0))
            self.assertEqual(self.doc.port_terminals[ref], (net, "GND"))
        for ref, net, pr, pp, nr, np, amps in (combined.JETSON, combined.U29_INPUT):
            args = self.doc.elements[ref]
            self.assertEqual(args[2], 4)
            self.assertEqual(args[5:7], (pr, pp))
            self.assertEqual(args[9:11], (nr, np))
            self.assertEqual(args[11:], (0.0, 0.0, 50000000.0, 0.0, amps, 0.0))
        bead = self.doc.elements[combined.BEAD_REF]
        self.assertEqual(bead[2], 2)
        self.assertEqual(bead[5:7], ("L3", "1"))
        self.assertEqual(bead[9:11], ("L3", "2"))
        self.assertEqual(bead[11:], (0.0, 0.0, 0.045, 0.0, 0.0, 0.0))

    def test_old_reference_cleared_while_active_and_all_ground_targets_are_active(self):
        self.execute()
        events = self.doc.operation_events
        self.assertLess(
            events.index(("ground", combined.OLD_SOURCE, 0, True)),
            events.index(("deactivate", combined.OLD_SOURCE, False)),
        )
        self.assertTrue(all(event[3] for event in events if event[0] == "ground"))

    def test_failed_old_reference_clear_keeps_old_source_active_and_adds_nothing(self):
        self.doc.native_results["ideal_ground"] = False
        with self.assertRaises(RuntimeError):
            self.execute()
        self.assertEqual(rail.active_refs(self.doc, "Voltage Sources"), [combined.OLD_SOURCE])
        self.assertEqual(self.doc.ground_nodes[combined.OLD_SOURCE], 1)
        self.assertFalse(self.doc.placements)

    def test_prepared_records_match_independently_reviewed_config(self):
        result = self.execute()
        path = Path(__file__).resolve().parents[2] / (
            "hardware/motherboard/simulation/combined-output-dcir-case.json"
        )
        config = json.loads(path.read_text())
        self.assertEqual(set(config["selected_nets"]), combined.SELECTED_NETS)
        self.assertEqual(set(config["power_ground_nets"]), combined.SELECTED_NETS)

        def expected_tuple(row, value_key):
            p, n = row["terminals"]["positive"], row["terminals"]["negative"]
            return p["component"], p["pin"], n["component"], n["pin"], row[value_key]

        def actual_tuple(row):
            return (
                row["positive"]["reference"],
                row["positive"]["pin"],
                row["negative"]["reference"],
                row["negative"]["pin"],
                row["magnitude"],
            )

        self.assertEqual(
            {expected_tuple(r, "voltage_v") for r in config["voltage_sources"]},
            {actual_tuple(r) for r in result["voltage_sources"]},
        )
        actual = result["baseline_loads_retained"] + result["new_current_loads"]
        expected = sorted(expected_tuple(r, "current_a") for r in config["current_loads"])
        observed = sorted(actual_tuple(r) for r in actual)
        self.assertEqual([r[:4] for r in expected], [r[:4] for r in observed])
        for wanted, got in zip(expected, observed):
            self.assertAlmostEqual(wanted[-1], got[-1], places=12)
        self.assertEqual(len(config["explicit_added_resistors"]), 1)
        self.assertEqual(config["explicit_added_resistors"][0]["resistance_ohm"], 0.045)
        self.assertAlmostEqual(
            result["u29_input_equivalent"]["constant_current_a"], 9.9 / 0.9 / 12, places=14
        )

    def test_bad_or_missing_completed_dc_evidence_blocks_before_mutation(self):
        for variant in ("status", "log", "load", "duplicate", "source", "nan", "count", "error"):
            with self.subTest(variant=variant):
                self.setUp()
                if variant == "status":
                    self.alter_prior(lambda p: p.update(completed=False))
                elif variant == "log":
                    self.fs.files[combined.DC_LOG] = "DC simulation failed"
                elif variant == "load":
                    self.fs.files[combined.LOAD_TABLE] = self.fs.files[
                        combined.LOAD_TABLE
                    ].replace("3.25", "3.10", 1)
                elif variant == "duplicate":
                    self.fs.files[combined.LOAD_TABLE] += "\nARC_RAIL_L01\t0\t3.25"
                elif variant == "source":
                    del self.fs.files[combined.SOURCE_TABLE]
                elif variant == "nan":
                    self.alter_prior(lambda p: p.update(final_error_percent=float("nan")))
                elif variant == "error":
                    self.alter_prior(lambda p: p.update(final_error_percent=0.500001))
                else:
                    self.alter_prior(lambda p: p["load_voltages_v"].pop("ARC_RAIL_L14"))
                with self.assertRaises(RuntimeError):
                    self.execute()
                self.assertFalse(self.doc.mutations)

    def test_baseline_physical_provenance_or_extra_model_blocks(self):
        for variant in ("old_source", "current", "extra_current", "passive", "port"):
            with self.subTest(variant=variant):
                self.setUp()
                if variant == "old_source":
                    self.alter_prior(lambda p: p["voltage_source"]["negative"].update(pin="4"))
                elif variant == "current":
                    self.alter_prior(lambda p: p["current_loads"][0].update(magnitude=1))
                elif variant == "extra_current":
                    self.doc.active_excitations["Current Sources"].append("extra X")
                elif variant == "passive":
                    self.doc.active_rlc.append("extra R")
                else:
                    self.doc.active_excitations["Ports"] = ["extra P"]
                with self.assertRaises(RuntimeError):
                    self.execute()
                self.assertFalse(self.doc.mutations)

    def test_disjoint_or_wrong_endpoint_or_wrong_l3_part_blocks(self):
        for variant in ("disjoint", "endpoint", "bead", "u29"):
            with self.subTest(variant=variant):
                self.setUp()
                if variant == "disjoint":
                    self.doc.net_states["ETH_3V3A"] = True
                elif variant == "endpoint":
                    self.doc.pins[("QH2", "5")] = "GND"
                elif variant == "bead":
                    self.doc.native_parts["L3"] = "wrong"
                else:
                    self.doc.native_parts["U29"] = "wrong"
                with self.assertRaises(RuntimeError):
                    self.execute()
                self.assertFalse(self.doc.mutations)

    def test_failed_native_creation_ground_or_pg_never_reports_prepared(self):
        for variant in ("source_creation", "ideal_ground", "pg"):
            with self.subTest(variant=variant):
                self.setUp()
                if variant == "pg":
                    self.doc.bad_combined_pg = True
                else:
                    self.doc.native_results[variant] = False
                with self.assertRaises(RuntimeError):
                    self.execute()
                self.assertEqual(self.summary()["status"], "FAILED")

    def test_original_baseline_hash_rechecked_after_save(self):
        self.doc.corrupt_baseline = True
        with self.assertRaisesRegex(RuntimeError, "Preparation did not complete"):
            self.execute()
        self.assertEqual(self.summary()["error"], "Baseline source file changed")

    def test_derivative_cannot_be_reused_as_source(self):
        self.execute()
        self.doc.mutations.clear()
        with self.assertRaisesRegex(RuntimeError, "Open solved"):
            self.execute()
        self.assertFalse(self.doc.mutations)

    def test_empty_reopened_selection_is_recorded_and_restored_only_in_derivative(self):
        self.doc.selected_nets = set()
        original_hash = self.fs.digest(combined.SOURCE_FILE)
        result = self.execute()
        self.assertEqual(result["baseline_current_selection"], [])
        self.assertEqual(self.doc.selected_nets, combined.SELECTED_NETS)
        self.assertNotEqual(self.doc.directory, combined.SOURCE_DIR)
        self.assertLess(
            self.doc.mutations.index("save_as"), self.doc.mutations.index("net_selection")
        )
        self.assertEqual(self.fs.digest(combined.SOURCE_FILE), original_hash)
        self.assertEqual(len(self.doc.selection_writes), 5)
        self.assertEqual(len(self.doc.selection_reads), 2 * len(self.doc.net_states))

    def test_existing_baseline_selection_only_writes_three_changed_states(self):
        result = self.execute()
        changed = combined.SELECTED_NETS - {"LOGIC_3V3", "GND"}
        self.assertEqual(set(self.doc.selection_writes), {(name, True) for name in changed})
        self.assertEqual(len(self.doc.selection_writes), 3)
        self.assertEqual(len(self.doc.selection_reads), 2 * len(self.doc.net_states))
        self.assertEqual(set(result["final_selected_net_readback"]), combined.SELECTED_NETS)

    def test_ignored_native_selection_write_is_detected_by_full_readback(self):
        self.doc.selected_nets = set()
        self.doc.native_results["ignore_selection_write"] = True
        with self.assertRaisesRegex(RuntimeError, "Combined selected nets differ"):
            self.execute()
        self.assertEqual(self.summary()["status"], "FAILED")

    def test_partial_extra_or_dummy_baseline_selection_rejected_before_mutation(self):
        for selected in ({"LOGIC_3V3"}, {"GND"}, {"LOGIC_3V3", "GND", "+12V"}, {"DUMMY"}):
            with self.subTest(selected=selected):
                self.setUp()
                self.doc.selected_nets = selected
                with self.assertRaises(RuntimeError):
                    self.execute()
                self.assertFalse(self.doc.mutations)

    def test_loader_requires_exact_helper_hash_before_execution(self):
        class Rejected:
            def read_verified(self, name, digest):
                self.request = name, digest
                raise RuntimeError("Pinned helper SHA256 mismatch")

        fs = Rejected()
        with self.assertRaisesRegex(RuntimeError, "SHA256 mismatch"):
            combined.load_helper(fs)
        self.assertEqual(fs.request, (combined.HELPER_FILE, combined.HELPER_SHA256))

    def test_script_contains_no_solver_or_copper_healing_calls(self):
        tree = ast.parse(Path(combined.__file__).read_text())
        names = {
            n.func.attr
            for n in ast.walk(tree)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
        }
        self.assertTrue(
            names.isdisjoint(
                {
                    "ScrRunSimulation",
                    "ScrRunSyzParameterSimulation",
                    "IsSolutionDataAvailable",
                    "ScrNetSeparate",
                    "ScrDrawTrace",
                    "ScrDrawPolygon",
                    "ScrDrawResistor",
                }
            )
        )


if __name__ == "__main__":
    unittest.main()
