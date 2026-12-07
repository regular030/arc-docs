"""Synthetic native-binding and fail-closed tests; no EM physics validation."""

import contextlib
import io
import json
import unittest

import siwave_gui_nearfield as nf
from test_siwave_gui_reference import STAMP, Files, NativeDoc, TextBuilder


class NearFieldDoc(NativeDoc):
    def __init__(self, fs):
        super().__init__(fs)
        self.name = "p"
        self.directory = nf.SOURCE_DIRECTORY
        fs.files[nf.SOURCE_FILE] = "synthetic completed SYZ project"
        for name, _, material, metal in nf.STACK:
            target = self.fills if metal else self.materials
            target[name] = "ARC_PRELIM_REF_" + material + "_DF0"
        self.active_excitations["Ports"] = list(nf.PORTS)
        self.port_terminals.update((name, ("ETH_TX_P", "ETH_TX_N")) for name in nf.PORTS)
        self.created_elements = {}
        self.nf_sweeps = []
        self.nf_values = {}

    def ScrGetDesignBoundingBox(self, units, output):
        assert units == "mm" and isinstance(output, list)
        output[:] = [0.0, -200.0, 0.0, 50.0, 0.0, 1.538351]
        return True

    def ScrActivateCktElem(self, name, kind, enabled):
        assert kind == "port" and not enabled
        result = self.mutation("deactivate_port", 0)
        if result == 0:
            self.active_excitations["Ports"].remove(name)
        return result

    def ScrPlaceCircuitElement(self, *args):
        self.mutation("add_element")
        name, _, kind = args[:3]
        assert len(args) == 17 and kind in (2, 5)
        assert args[3] == args[7] == 0
        self.created_elements[name] = args
        positive = self.pins[(args[5], args[6])]
        negative = self.pins[(args[9], args[10])]
        self.port_terminals[name] = positive, negative
        if kind == 5:
            self.active_excitations["Voltage Sources"] = ["ARC_NORMALIZED_NF " + name]
        else:
            self.active_rlc.append("ARC_NORMALIZED_NF " + name)
        return True

    def ScrGetCktElemTerminalNetNames(self, name, kind, positive, negative):
        assert isinstance(positive, TextBuilder) and isinstance(negative, TextBuilder)
        expected = (
            "vsource" if name == nf.SOURCE_REF else ("res" if name == nf.LOAD_REF else "port")
        )
        assert kind == expected
        p, n = self.port_terminals[name]
        positive.Append(p)
        negative.Append(n)
        return self.native_results.get("terminal_readback", 0)

    def ScrClearAllSweeps(self, kind):
        assert kind == "nf"
        self.nf_sweeps.clear()
        return True

    def ScrAppendSweep(self, kind, minimum, maximum, points, logarithmic):
        assert kind == "nf" and minimum == maximum and points == 1 and not logarithmic
        self.nf_sweeps.append(minimum)
        return self.mutation("nf_sweep")

    def ScrSetSimulationName(self, kind, name):
        assert (kind, name) == ("nf", "n")
        return True

    def ScrSetNearFieldSurfaceOffset(self, *offsets):
        self.nf_values["offsets"] = offsets
        return self.mutation("nf_offsets")

    def ScrSetNearFieldSamplePointSpacing(self, spacing):
        self.nf_values["edge"] = spacing
        return True

    def ScrSetNearFieldMeshingFrequencyPoints(self, points):
        self.nf_values["mesh_frequencies"] = points
        return self.native_results.get("nf_mesh_points", 1)

    def ScrSetNearFieldExportDataPath(self, value):
        assert "/" not in value and value.endswith(chr(92) + "n.and")
        self.nf_values["export"] = value
        return True

    def ScrRunSimulation(self, *args):
        raise AssertionError("Prepare-only workflow must not start a solver")


class NearFieldPreparationTests(unittest.TestCase):
    def setUp(self):
        self.fs = Files()
        self.doc = NearFieldDoc(self.fs)

    def execute(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return nf.prepare(self.doc, self.fs, TextBuilder, STAMP)

    def summary(self):
        name = next(path for path in self.fs.files if path.endswith("nearfield-summary.json"))
        return json.loads(self.fs.files[name])

    def test_prepares_derivative_but_does_not_claim_solve_or_emissions(self):
        original = self.fs.digest(nf.SOURCE_FILE)
        summary = self.execute()
        self.assertEqual(summary["status"], "PREPARED_REQUIRES_GUI_REVIEW")
        self.assertFalse(summary["solve_started"])
        self.assertFalse(summary["board_pass"])
        self.assertEqual(summary["adaptive_settings"]["status"], "REQUIRES_GUI_RECORD")
        self.assertIsNone(summary["adaptive_settings"]["minimum_passes"])
        self.assertNotEqual(nf.normalized(self.doc.directory), nf.normalized(nf.SOURCE_DIRECTORY))
        self.assertEqual(original, self.fs.digest(nf.SOURCE_FILE))
        self.assertIn("Use sources defined in the project", summary["gui_steps_required"][0])

    def test_source_and_load_use_verified_numeric_parameter_positions(self):
        self.execute()
        source = self.doc.created_elements[nf.SOURCE_REF]
        load = self.doc.created_elements[nf.LOAD_REF]
        self.assertEqual(source[2], 5)
        self.assertEqual(source[11:], (0.0, 0.0, 0.0, 0.0, 1.0, 0.0))
        self.assertEqual(source[5:7], ("U9", "21"))
        self.assertEqual(source[9:11], ("U9", "20"))
        self.assertEqual(load[2], 2)
        self.assertEqual(load[11:], (0.0, 0.0, 100.0, 0.0, 0.0, 0.0))
        self.assertEqual(load[5:7], ("U10", "1"))
        self.assertEqual(load[9:11], ("U10", "3"))
        self.assertEqual(self.doc.active_excitations["Ports"], [])

    def test_observation_frequencies_and_absolute_faces_derive_from_bbox(self):
        summary = self.execute()
        self.assertEqual(self.doc.nf_sweeps, list(nf.FREQUENCIES))
        self.assertEqual(self.doc.nf_values["offsets"], (5.0,) * 6)
        self.assertEqual(self.doc.nf_values["edge"], 2.0)
        self.assertAlmostEqual(summary["reviewed_model"]["top_observation_z_m"], 0.006538351)
        self.assertAlmostEqual(summary["reviewed_model"]["bottom_observation_z_m"], -0.005)

    def test_manual_edge_radio_and_verification_limits_remain_explicit(self):
        summary = self.execute()
        self.assertEqual(summary["observation_mesh_edge_selection"],
                         "REQUIRES_GUI_SELECT_MANUAL")
        self.assertTrue(any("Select Manual Maximum Edge Length radio" in step
                            for step in summary["gui_steps_required"]))
        self.assertIn("numeric Dk/Df were not independently queried",
                      summary["reviewed_model"]["material_verification_limit"])
        self.assertIn("complete selected-net set not queried",
                      summary["reviewed_model"]["net_selection_verification_limit"])

    def test_wrong_source_rejected_without_derivative(self):
        self.doc.directory += "/other"
        with self.assertRaisesRegex(RuntimeError, "reviewed completed"):
            self.execute()
        self.assertEqual(self.doc.mutations, [])
        self.assertEqual(self.fs.directories, set())

    def test_changed_stackup_blocks_before_save_as(self):
        self.doc.layers["top_layer"] *= 1000
        with self.assertRaisesRegex(RuntimeError, "thickness differs"):
            self.execute()
        self.assertEqual(self.doc.mutations, [])

    def test_material_name_change_blocks_before_save_as(self):
        self.doc.materials["top_solder_mask_layer"] = "bad zero-Dk material"
        with self.assertRaisesRegex(RuntimeError, "material name differs"):
            self.execute()
        self.assertEqual(self.doc.mutations, [])

    def test_extra_active_passive_blocks_before_save_as(self):
        self.doc.active_rlc = ["Unexpected R1"]
        with self.assertRaisesRegex(RuntimeError, "Unexpected active components"):
            self.execute()
        self.assertEqual(self.doc.mutations, [])

    def test_wrong_existing_port_net_blocks_before_save_as(self):
        self.doc.port_terminals[nf.PORTS[1]] = "ETH_TX_P", "GND"
        with self.assertRaisesRegex(RuntimeError, "Existing reviewed port"):
            self.execute()
        self.assertEqual(self.doc.mutations, [])

    def test_failed_deactivation_prevents_source_and_load(self):
        self.doc.native_results["deactivate_port"] = 3
        with self.assertRaises(RuntimeError):
            self.execute()
        self.assertEqual(self.doc.created_elements, {})

    def test_new_source_terminal_readback_mismatch_blocks_configuration(self):
        original = self.doc.ScrGetCktElemTerminalNetNames

        def wrong(name, kind, positive, negative):
            result = original(name, kind, positive, negative)
            if name == nf.SOURCE_REF:
                negative.value = "GND"
            return result

        self.doc.ScrGetCktElemTerminalNetNames = wrong
        with self.assertRaisesRegex(RuntimeError, "New element terminal"):
            self.execute()
        self.assertEqual(self.doc.nf_sweeps, [])

    def test_integer_one_mesh_success_is_not_zero_success(self):
        self.doc.native_results["nf_mesh_points"] = 0
        with self.assertRaisesRegex(RuntimeError, "observation-mesh"):
            self.execute()
        self.assertEqual(self.summary()["status"], "FAILED")

    def test_source_file_change_cannot_claim_prepared(self):
        original = self.doc.Save

        def changed():
            self.fs.files[nf.SOURCE_FILE] += " externally changed"
            return original()

        self.doc.Save = changed
        with self.assertRaisesRegex(RuntimeError, "Preparation did not complete"):
            self.execute()
        self.assertEqual(self.summary()["status"], "FAILED")
        self.assertEqual(self.summary()["error"], "Reviewed source file changed")


if __name__ == "__main__":
    unittest.main()
