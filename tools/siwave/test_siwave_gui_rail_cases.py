"""Native binding/scope guards plus comparison to independently validated case data."""

import contextlib
import io
import json
import unittest
from pathlib import Path

import siwave_gui_rail_cases as rail
from test_siwave_gui_reference import STAMP, Files, NativeDoc, TextBuilder


class RailDoc(NativeDoc):
    def __init__(self, fs):
        super().__init__(fs)
        self.name = "p"
        self.directory = rail.SOURCE_DIRECTORY
        fs.files[rail.SOURCE_FILE] = "synthetic reviewed empty-excitation source"
        for record in list(rail.EMBEDDED_FACTS["sources"].values()) + list(
            rail.EMBEDDED_FACTS["targets"].values()
        ):
            for endpoint in record.values():
                self.pins[(endpoint["component"], endpoint["pin"])] = endpoint["net"]
                self.net_states[endpoint["net"]] = False
        self.elements = {}
        self.ground_node = None
        self.simulation = None
        self.bad_pg_readback = False
        self.corrupt_source_on_save = False

    def ScrPlaceCircuitElement(self, *args):
        name, _, type_id = args[:3]
        assert type_id in (4, 5) and len(args) == 17
        self.mutation("source_creation")
        self.elements[name] = args
        self.port_terminals[name] = self.pins[(args[5], args[6])], self.pins[(args[9], args[10])]
        category = "Voltage Sources" if type_id == 5 else "Current Sources"
        self.active_excitations.setdefault(category, []).append(
            "ARC_RAIL_CHARACTERIZATION " + name
        )
        return True

    def ScrGetCktElemTerminalNetNames(self, name, kind, positive, negative):
        assert isinstance(positive, TextBuilder) and isinstance(negative, TextBuilder)
        assert kind == ("vsource" if name == rail.SOURCE_REF else "csource")
        p, n = self.port_terminals[name]
        positive.Append(p)
        negative.Append(n)
        return self.native_results.get("terminal_readback", 0)

    def ScrSetIdealGroundNodeInDcSimulation(self, source, terminal):
        self.ground_node = source, terminal
        return self.native_results.get("ideal_ground", True)

    def ScrSetSimulationName(self, kind, name):
        self.simulation = kind, name
        return True

    def ScrGetPwrGndNetNameList(self):
        return self.power_ground_nets + (["UNEXPECTED"] if self.bad_pg_readback else [])

    def Save(self):
        if self.corrupt_source_on_save:
            self.fs.files[rail.SOURCE_FILE] = "unexpected external source mutation"
        return super().Save()

    def ScrRunSimulation(self, *args):
        raise AssertionError("Prepare-only script must not solve")


class RailPreparationTests(unittest.TestCase):
    def setUp(self):
        self.fs = Files()
        self.doc = RailDoc(self.fs)

    def execute(self, case_id=rail.DEFAULT_CASE_ID):
        with contextlib.redirect_stdout(io.StringIO()):
            return rail.prepare(self.doc, self.fs, TextBuilder, STAMP, case_id)

    def summary(self):
        names = [name for name in self.fs.files if name.endswith("rail-case-summary.json")]
        return json.loads(self.fs.files[names[-1]])

    def test_embedded_facts_exactly_match_reviewed_json(self):
        config = Path(__file__).resolve().parents[2] / (
            "hardware/motherboard/simulation/rail-characterization-cases.json"
        )
        self.assertEqual(rail.EMBEDDED_FACTS, json.loads(config.read_text()))

    def test_each_case_prepares_new_copy_with_correct_native_source_loads_and_scope(self):
        for case in rail.EMBEDDED_FACTS["cases"]:
            with self.subTest(case=case["id"]):
                self.setUp()
                source_hash = self.fs.digest(rail.SOURCE_FILE)
                result = self.execute(case["id"])
                self.assertEqual(result["status"], "PREPARED_REQUIRES_GUI_REVIEW")
                self.assertFalse(result["solve_started"])
                self.assertFalse(result["board_pass"])
                self.assertIsNone(result["temperature_c"])
                self.assertEqual(self.fs.digest(rail.SOURCE_FILE), source_hash)
                self.assertNotEqual(self.doc.directory, rail.SOURCE_DIRECTORY)
                self.assertEqual(set(self.doc.power_ground_nets), {case["rail"], "GND"})
                self.assertEqual(self.doc.selected_nets, {case["rail"], "GND"})
                self.assertEqual(self.doc.ground_node, (rail.SOURCE_REF, 1))
                self.assertEqual(self.doc.simulation, ("dc", "r"))
                voltage = self.doc.elements[rail.SOURCE_REF]
                source = rail.EMBEDDED_FACTS["sources"][case["source_id"]]
                self.assertEqual(voltage[2], 5)
                self.assertEqual(
                    voltage[5:7], (source["positive"]["component"], source["positive"]["pin"])
                )
                self.assertEqual(
                    voltage[9:11], (source["negative"]["component"], source["negative"]["pin"])
                )
                self.assertEqual(voltage[11:], (0.0, 0.0, 0.0, 0.0, case["voltage_v"], 0.0))
                self.assertEqual(len(result["current_loads"]), len(case["loads"]))
                for number, load in enumerate(case["loads"], 1):
                    actual = self.doc.elements["ARC_RAIL_L%02d" % number]
                    target = rail.EMBEDDED_FACTS["targets"][load["target_id"]]
                    self.assertEqual(actual[2], 4)
                    self.assertEqual(
                        actual[5:7], (target["positive"]["component"], target["positive"]["pin"])
                    )
                    self.assertEqual(
                        actual[9:11], (target["negative"]["component"], target["negative"]["pin"])
                    )
                    self.assertEqual(
                        actual[11:], (0.0, 0.0, 50000000.0, 0.0, load["current_a"], 0.0)
                    )

    def test_unknown_case_rejected_without_creating_output(self):
        with self.assertRaisesRegex(RuntimeError, "Unknown or ambiguous case"):
            self.execute("pretend_worst_case")
        self.assertFalse(self.fs.directories)
        self.assertFalse(self.doc.mutations)

    def test_unreviewed_active_source_rejected(self):
        self.doc.directory = rail.RUNS + "/different"
        with self.assertRaisesRegex(RuntimeError, "reviewed i0824a"):
            self.execute()
        self.assertFalse(self.fs.directories)

    def test_any_existing_excitations_or_rlc_block_before_save(self):
        for category in ("Ports", "Voltage Sources", "Current Sources", "RLC"):
            with self.subTest(category=category):
                self.setUp()
                if category == "RLC":
                    self.doc.active_rlc = ["unreviewed model R999"]
                else:
                    self.doc.active_excitations[category] = ["unreviewed source X999"]
                with self.assertRaisesRegex(RuntimeError, "Unexpected active"):
                    self.execute()
                self.assertNotIn("save_as", self.doc.mutations)

    def test_disjoint_rail_rejected_before_creating_sources(self):
        self.doc.net_states["LOGIC_3V3"] = True
        with self.assertRaisesRegex(RuntimeError, "DC path net is disjoint"):
            self.execute()
        self.assertFalse(self.doc.elements)

    def test_ambiguous_pin_is_rejected_before_save(self):
        self.doc.duplicate_endpoint = True
        with self.assertRaisesRegex(RuntimeError, "ambiguous endpoint"):
            self.execute()
        self.assertNotIn("save_as", self.doc.mutations)

    def test_incorrect_pg_readback_does_not_report_prepared(self):
        self.doc.bad_pg_readback = True
        with self.assertRaisesRegex(RuntimeError, "classification readback differs"):
            self.execute()
        self.assertFalse(self.doc.elements)
        self.assertEqual(self.summary()["status"], "FAILED")

    def test_ideal_ground_failure_does_not_report_prepared(self):
        self.doc.native_results["ideal_ground"] = False
        with self.assertRaisesRegex(RuntimeError, "Native API reported failure"):
            self.execute()
        self.assertEqual(self.summary()["status"], "FAILED")

    def test_original_source_integrity_rechecked_after_mutations(self):
        self.doc.corrupt_source_on_save = True
        with self.assertRaisesRegex(RuntimeError, "Preparation did not complete"):
            self.execute()
        self.assertEqual(self.summary()["error"], "Reviewed source file changed")

    def test_source_must_be_reopened_instead_of_reusing_another_case_derivative(self):
        self.execute()
        with self.assertRaisesRegex(RuntimeError, "reviewed i0824a"):
            self.execute("3v3_cn2_1a")


if __name__ == "__main__":
    unittest.main()
