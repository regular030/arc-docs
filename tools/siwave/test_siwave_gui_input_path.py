"""Input-path reference guards; synthetic APIs do not validate solver physics."""

import contextlib
import csv
import io
import json
import unittest
from pathlib import Path

import siwave_gui_input_path as route
from test_siwave_gui_reference import STAMP, Files, NativeDoc, TextBuilder


class InputDoc(NativeDoc):
    def __init__(self, fs):
        super().__init__(fs)
        self.name = "p"
        self.directory = route.SOURCE_DIRECTORY
        fs.files[route.SOURCE_FILE] = "synthetic reviewed input baseline"
        self.elements = {}
        self.ground_nodes = {}
        self.simulation = None
        self.selection_works = True
        self.bad_pg = False
        self.corrupt_source = False
        for case in route.FACTS["cases"]:
            records = [case["source_terminals"]]
            records += [x["terminals"] for x in case["loads"] + case["resistors"]]
            for record in records:
                for ep in record.values():
                    self.pins[(ep["component"], ep["pin"])] = ep["net"]
                    self.net_states[ep["net"]] = False

    def ScrPlaceCircuitElement(self, *args):
        name, part, kind = args[:3]
        assert part == "ARC_INPUT_CHARACTERIZATION" and kind in (2, 4, 5)
        assert len(args) == 17 and args[3] == args[7] == 0
        self.mutation("source_creation")
        self.elements[name] = args
        self.port_terminals[name] = self.pins[args[5:7]], self.pins[args[9:11]]
        if kind == 2:
            self.active_rlc.append(part + " " + name)
        else:
            category = "Voltage Sources" if kind == 5 else "Current Sources"
            self.active_excitations.setdefault(category, []).append(part + " " + name)
        return True

    def ScrGetCktElemTerminalNetNames(self, name, kind, positive, negative):
        assert isinstance(positive, TextBuilder) and isinstance(negative, TextBuilder)
        assert kind == {2: "res", 4: "csource", 5: "vsource"}[self.elements[name][2]]
        p, n = self.port_terminals[name]
        positive.Append(p)
        negative.Append(n)
        return self.native_results.get("terminal_readback", 0)

    def ScrNetSetSelected(self, name, enabled):
        if self.selection_works:
            return super().ScrNetSetSelected(name, enabled)
        return None

    def ScrGetPwrGndNetNameList(self):
        return self.power_ground_nets + (["EXTRA"] if self.bad_pg else [])

    def ScrSetIdealGroundNodeInDcSimulation(self, name, kind):
        self.ground_nodes[name] = kind
        return self.native_results.get("ideal_ground", True)

    def ScrSetSimulationName(self, kind, name):
        self.simulation = kind, name
        return True

    def Save(self):
        if self.corrupt_source:
            self.fs.files[route.SOURCE_FILE] = "unintended external modification"
        return super().Save()

    def ScrRunSimulation(self, *args):
        raise AssertionError("Prepare-only input helper must not run a solver")


class InputReferenceTests(unittest.TestCase):
    def setUp(self):
        self.fs = Files()
        self.doc = InputDoc(self.fs)

    def execute(self, case_id=None):
        with contextlib.redirect_stdout(io.StringIO()):
            return route.prepare(self.doc, self.fs, TextBuilder, STAMP, case_id)

    def summary(self):
        names = [n for n in self.fs.files if n.endswith("input-case-summary.json")]
        return json.loads(self.fs.files[names[-1]])

    def test_embedded_config_matches_file(self):
        root = Path(__file__).resolve().parents[2]
        path = root / "hardware/motherboard/simulation/input-path-dcir-cases.json"
        self.assertEqual(route.FACTS, json.loads(path.read_text()))

    def test_all_endpoint_references_match_independent_saved_pin_csv(self):
        root = Path(__file__).resolve().parents[2]
        path = root / "hardware/motherboard/simulation/net-labels/pins.csv"
        with path.open(newline="") as stream:
            pins = {(r["component"], r["pin"], r["net"]) for r in csv.DictReader(stream)}
        for case in route.FACTS["cases"]:
            records = [case["source_terminals"]]
            records += [x["terminals"] for x in case["loads"] + case["resistors"]]
            for record in records:
                for ep in record.values():
                    self.assertIn((ep["component"], ep["pin"], ep["net"]), pins)

    def test_all_three_cases_prepare_four_series_elements_and_two_physical_loads(self):
        for case in route.FACTS["cases"]:
            with self.subTest(case=case["id"]):
                self.setUp()
                before = self.fs.digest(route.SOURCE_FILE)
                result = self.execute(case["id"])
                self.assertEqual(result["status"], "PREPARED_REQUIRES_GUI_REVIEW")
                self.assertFalse(result["solve_started"])
                self.assertFalse(result["board_pass"])
                self.assertTrue(result["source_preserved"])
                self.assertEqual(before, self.fs.digest(route.SOURCE_FILE))
                self.assertNotEqual(self.doc.directory, route.SOURCE_DIRECTORY)
                self.assertEqual(self.doc.selected_nets, set(case["selected_nets"]))
                self.assertEqual(set(self.doc.power_ground_nets), set(case["selected_nets"]))
                self.assertEqual(len(self.doc.active_rlc), 4)
                self.assertEqual(len(self.doc.elements), 7)
                self.assertEqual(self.doc.simulation, ("dc", "i"))
                self.assertEqual(self.doc.ground_nodes[route.SOURCE_REF], 1)
                self.assertEqual(sum(v != 0 for v in self.doc.ground_nodes.values()), 1)
                voltage = self.doc.elements[route.SOURCE_REF]
                self.assertEqual(voltage[2], 5)
                self.assertEqual(voltage[11:], (0.0, 0.0, 0.0, 0.0, case["source_voltage_v"], 0.0))
                for resistor in case["resistors"]:
                    actual = self.doc.elements[resistor["id"]]
                    self.assertEqual(actual[2], 2)
                    self.assertEqual(actual[13], resistor["resistance_ohm"])
                    self.assertEqual(actual[15], 0.0)
                for load in case["loads"]:
                    actual = self.doc.elements[load["id"]]
                    self.assertEqual(actual[2], 4)
                    self.assertEqual(
                        actual[11:], (0.0, 0.0, 50000000.0, 0.0, load["current_a"], 0.0)
                    )
                    self.assertEqual(self.doc.ground_nodes[load["id"]], 0)

    def test_cold_linearizations_and_nominal_power_equivalents_remain_explicit(self):
        reference = route.FACTS["nominal_load_reference"]
        self.assertEqual(reference["twelve_v_total_output_reference_w"], 71.0)
        for case in route.FACTS["cases"]:
            current = sum(x["current_a"] for x in case["loads"])
            self.assertAlmostEqual(
                current * case["source_voltage_v"],
                reference["total_nominal_raw_input_reference_w"],
            )
            diode = case["resistors"][1]
            data = diode["linearization"]
            self.assertAlmostEqual(
                diode["resistance_ohm"],
                max(0.0022, data["regulated_threshold_v"] / current),
            )
            self.assertFalse(case["actual_worst_case_claim"])
            self.assertFalse(case["physical_bench_test_authorization"])
        self.assertEqual(route.FACTS["battery_connector_hold"]["rated_current_a"], 2.0)
        self.assertFalse(route.FACTS["solver_ran"])

    def test_wrong_source_rejected_before_output_or_mutation(self):
        self.doc.directory += "/different"
        with self.assertRaisesRegex(RuntimeError, "reviewed empty-excitation"):
            self.execute()
        self.assertFalse(self.doc.mutations)
        self.assertFalse(self.fs.directories)

    def test_active_existing_models_block_before_save(self):
        for category in ("RLC", "Ports", "Voltage Sources", "Current Sources"):
            with self.subTest(category=category):
                self.setUp()
                if category == "RLC":
                    self.doc.active_rlc = ["unreviewed R999"]
                else:
                    self.doc.active_excitations[category] = ["unreviewed X999"]
                with self.assertRaisesRegex(RuntimeError, "Unexpected active"):
                    self.execute()
                self.assertNotIn("save_as", self.doc.mutations)

    def test_disjoint_unknown_or_missing_path_net_blocks_before_save(self):
        for value in (True, 2, None):
            with self.subTest(value=value):
                self.setUp()
                if value is None:
                    del self.doc.net_states["BOARD_PWR_RAW"]
                else:
                    self.doc.net_states["BOARD_PWR_RAW"] = value
                with self.assertRaises(RuntimeError):
                    self.execute()
                self.assertNotIn("save_as", self.doc.mutations)

    def test_ambiguous_or_changed_pin_identity_blocks_before_save(self):
        self.doc.duplicate_endpoint = True
        with self.assertRaisesRegex(RuntimeError, "ambiguous endpoint"):
            self.execute()
        self.assertNotIn("save_as", self.doc.mutations)

    def test_selection_scope_failure_blocks_before_new_elements(self):
        self.doc.selection_works = False
        self.doc.selected_nets.add("ETH_TX_P")
        with self.assertRaisesRegex(RuntimeError, "Selected-net readback differs"):
            self.execute()
        self.assertFalse(self.doc.elements)
        self.assertEqual(self.summary()["status"], "FAILED")

    def test_pg_mismatch_blocks_before_elements(self):
        self.doc.bad_pg = True
        with self.assertRaisesRegex(RuntimeError, "PG readback differs"):
            self.execute()
        self.assertFalse(self.doc.elements)

    def test_terminal_or_ground_failure_cannot_report_prepared(self):
        for key, value in (("terminal_readback", 4), ("ideal_ground", False)):
            with self.subTest(key=key):
                self.setUp()
                self.doc.native_results[key] = value
                with self.assertRaisesRegex(RuntimeError, "Native API reported"):
                    self.execute()
                self.assertEqual(self.summary()["status"], "FAILED")

    def test_source_hash_change_is_detected(self):
        self.doc.corrupt_source = True
        with self.assertRaisesRegex(RuntimeError, "Input preparation failed"):
            self.execute()
        self.assertFalse(self.summary()["source_preserved"])

    def test_unknown_case_and_reused_derivative_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "Unknown or ambiguous"):
            self.execute("not_reviewed")
        self.execute()
        with self.assertRaisesRegex(RuntimeError, "reviewed empty-excitation"):
            self.execute("wall_19v_cold_reference")


if __name__ == "__main__":
    unittest.main()
