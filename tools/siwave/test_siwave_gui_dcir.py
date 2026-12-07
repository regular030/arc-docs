"""Synthetic native API guards; these tests do not validate DC solver physics."""

import contextlib
import io
import json
import unittest

import siwave_gui_dcir as dc
from test_siwave_gui_reference import STAMP, Files, NativeDoc, TextBuilder


class DcDoc(NativeDoc):
    def __init__(self, fs):
        super().__init__(fs)
        self.name = "p"
        self.directory = dc.SOURCE_DIRECTORY
        fs.files[dc.SOURCE_FILE] = "synthetic DC source project"
        self.active_excitations["Ports"] = list(dc.PORTS)
        self.port_terminals.update((name, ("ETH_TX_P", "ETH_TX_N")) for name in dc.PORTS)
        self.pins.update(
            {("C27", "2"): "+12V", ("C27", "1"): "GND", ("DC1", "1"): "+12V", ("DC1", "2"): "GND"}
        )
        self.elements = {}
        self.ground_node = None
        self.simulation = None

    def ScrActivateCktElem(self, name, kind, enabled):
        assert kind == "port" and not enabled
        self.active_excitations["Ports"].remove(name)
        return 0

    def ScrPlaceCircuitElement(self, *args):
        name, _, type_id = args[:3]
        assert type_id in (4, 5) and len(args) == 17
        self.mutation("source_creation")
        self.elements[name] = args
        self.port_terminals[name] = self.pins[(args[5], args[6])], self.pins[(args[9], args[10])]
        category = "Voltage Sources" if type_id == 5 else "Current Sources"
        self.active_excitations[category] = ["ARC_DC_CHARACTERIZATION " + name]
        return True

    def ScrGetCktElemTerminalNetNames(self, name, kind, positive, negative):
        assert isinstance(positive, TextBuilder) and isinstance(negative, TextBuilder)
        expected = (
            "vsource" if name == dc.SOURCE_REF else ("csource" if name == dc.LOAD_REF else "port")
        )
        assert kind == expected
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

    def ScrRunSimulation(self, *args):
        raise AssertionError("Prepare-only script must never start a solver")


class DcPreparationTests(unittest.TestCase):
    def setUp(self):
        self.fs = Files()
        self.doc = DcDoc(self.fs)

    def execute(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return dc.prepare(self.doc, self.fs, TextBuilder, STAMP)

    def summary(self):
        names = [name for name in self.fs.files if name.endswith("dcir-summary.json")]
        return json.loads(self.fs.files[names[-1]])

    def test_prepares_separate_model_and_keeps_source_and_scope_explicit(self):
        source = self.fs.digest(dc.SOURCE_FILE)
        result = self.execute()
        self.assertEqual(self.fs.digest(dc.SOURCE_FILE), source)
        self.assertNotEqual(self.doc.directory, dc.SOURCE_DIRECTORY)
        self.assertEqual(result["status"], "PREPARED_REQUIRES_GUI_REVIEW")
        self.assertFalse(result["solve_started"])
        self.assertFalse(result["board_pass"])
        self.assertIn("not measured or verified worst-case", result["load_status"])
        self.assertIsNone(result["temperature_c"])
        self.assertEqual(
            result["conductivity_status"], "REQUIRES_GUI_VERIFY_MATERIAL_AND_TEMPERATURE"
        )
        self.assertEqual(set(self.doc.selected_nets), {"+12V", "GND"})
        self.assertEqual(set(self.doc.power_ground_nets), {"+12V", "GND"})
        self.assertEqual(self.doc.ground_node, (dc.SOURCE_REF, 1))
        self.assertEqual(self.doc.simulation, ("dc", "d"))

    def test_current_load_is_positive_to_negative_with_nonzero_parallel_resistance(self):
        self.execute()
        voltage = self.doc.elements[dc.SOURCE_REF]
        current = self.doc.elements[dc.LOAD_REF]
        self.assertEqual(voltage[2], 5)
        self.assertEqual(voltage[4:7], ("actual-part-C27", "C27", "2"))
        self.assertEqual(voltage[8:11], ("actual-part-C27", "C27", "1"))
        self.assertEqual(voltage[11:], (0.0, 0.0, 0.0, 0.0, 12.0, 0.0))
        self.assertEqual(current[2], 4)
        self.assertEqual(current[4:7], ("actual-part-DC1", "DC1", "1"))
        self.assertEqual(current[8:11], ("actual-part-DC1", "DC1", "2"))
        self.assertEqual(current[11:], (0.0, 0.0, 50000000.0, 0.0, 5.0, 0.0))

    def test_reviewed_empty_excitation_derivative_is_accepted_and_preserved(self):
        self.doc.directory = dc.RUNS + "/i0824a"
        source = self.doc.directory + "/p.siw"
        self.fs.files[source] = "synthetic reviewed empty-excitation source"
        self.doc.active_excitations["Ports"] = []
        before = self.fs.digest(source)
        result = self.execute()
        self.assertEqual(result["source"], source)
        self.assertEqual(self.fs.digest(source), before)
        self.assertEqual(result["status"], "PREPARED_REQUIRES_GUI_REVIEW")

    def test_wrong_active_source_rejected_without_model_mutation(self):
        self.doc.directory += "/unreviewed"
        with self.assertRaisesRegex(RuntimeError, "reviewed t0740a"):
            self.execute()
        self.assertFalse(self.doc.mutations)
        self.assertFalse(self.fs.directories)

    def test_disjoint_power_path_rejected_before_save_or_excitation(self):
        self.doc.net_states["+12V"] = True
        with self.assertRaisesRegex(RuntimeError, "DC path net is disjoint"):
            self.execute()
        self.assertFalse(self.doc.elements)
        self.assertNotIn("save_as", self.doc.mutations)
        self.assertEqual(self.summary()["status"], "FAILED")

    def test_unknown_global_ground_state_does_not_pass_as_false(self):
        self.doc.net_states["GND"] = 2
        with self.assertRaisesRegex(RuntimeError, "Invalid native boolean"):
            self.execute()
        self.assertFalse(self.doc.elements)

    def test_ambiguous_pin_readback_rejected_before_save(self):
        self.doc.duplicate_endpoint = True
        with self.assertRaisesRegex(RuntimeError, "ambiguous endpoint"):
            self.execute()
        self.assertNotIn("save_as", self.doc.mutations)

    def test_changed_copper_thickness_rejected_before_model_mutation(self):
        self.doc.layers["top_layer"] = 35.0012
        with self.assertRaisesRegex(RuntimeError, "Layer thickness differs"):
            self.execute()
        self.assertFalse(self.doc.elements)

    def test_active_unreviewed_passive_model_rejected(self):
        self.doc.active_rlc = ["unknown resistor R999"]
        with self.assertRaisesRegex(RuntimeError, "Unexpected active RLC"):
            self.execute()
        self.assertFalse(self.doc.elements)

    def test_ideal_ground_failure_does_not_report_prepared(self):
        self.doc.native_results["ideal_ground"] = False
        with self.assertRaisesRegex(RuntimeError, "Native API reported failure"):
            self.execute()
        self.assertEqual(self.summary()["status"], "FAILED")

    def test_existing_derivative_folder_not_overwritten(self):
        self.execute()
        self.doc.name = "p"
        self.doc.directory = dc.SOURCE_DIRECTORY
        with self.assertRaisesRegex(RuntimeError, "existing DCIR folder"):
            self.execute()


if __name__ == "__main__":
    unittest.main()
