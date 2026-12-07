"""Material-only wrapper guards; synthetic APIs do not validate solver physics."""

import contextlib
import io
import json
import unittest

import siwave_gui_input_materials as materials
import siwave_gui_reference as reference
from test_siwave_gui_input_path import InputDoc
from test_siwave_gui_reference import STAMP, Files, TextBuilder


class MaterialFiles(Files):
    def read_json(self, path):
        return json.loads(self.files[path])


class MaterialDoc(InputDoc):
    def __init__(self, fs):
        super().__init__(fs)
        self.directory = materials.SOURCE_DIRECTORY
        fs.files[materials.SOURCE_FILE] = "synthetic prepared input case"
        fs.files[materials.SOURCE_REPORT] = json.dumps(
            {
                "status": "PREPARED_REQUIRES_GUI_REVIEW",
                "case_id": materials.CASE_ID,
                "solve_started": False,
                "board_pass": False,
                "source_preserved": True,
                "original_pristine_source_preserved": True,
                "source_provenance": {
                    "original_pristine_sha256": materials.ORIGINAL_PRISTINE_SHA256
                },
                "limitations": ["Artificial fixed-current characterization"],
            }
        )
        while len(self.net_states) < 209:
            self.net_states["SYNTHETIC_%03d" % len(self.net_states)] = False
        self.selected_nets = set(materials.NETS)
        self.power_ground_nets = sorted(materials.NETS)
        self.active_rlc = [
            "ARC_INPUT_CHARACTERIZATION " + row[0] for row in materials.MODELS if row[1] == "res"
        ]
        self.active_excitations = {
            "Voltage Sources": ["ARC_INPUT_CHARACTERIZATION ARC_IN_SOURCE"],
            "Current Sources": [
                "ARC_INPUT_CHARACTERIZATION ARC_IN_12V_INPUT",
                "ARC_INPUT_CHARACTERIZATION ARC_IN_5V_INPUT",
            ],
        }
        types = {"res": 2, "vsource": 5, "csource": 4}
        for name, kind, pnet, nnet in materials.MODELS:
            self.elements[name] = (None, None, types[kind])
            self.port_terminals[name] = pnet, nnet
        for name, _, _ in materials.STACK:
            self.materials[name] = (
                materials.INVALID_IMPORTED_DIELECTRIC
                if materials.is_dielectric(name)
                else "copper"
            )
            self.fills[name] = materials.INVALID_IMPORTED_DIELECTRIC
        self.layers_set = []
        self.fillers_set = []
        self.temperature = None
        self.fail_material_readback = False
        self.change_conductor = False
        self.corrupt_saved_source = False

    def ScrSetLayerMaterial(self, layer, material):
        self.layers_set.append(layer)
        if self.fail_material_readback:
            return True
        return super().ScrSetLayerMaterial(layer, material)

    def ScrSetMetalLayerFillerMaterial(self, layer, material):
        self.fillers_set.append(layer)
        if self.change_conductor:
            self.materials[layer] = "unexpected conductor"
        return super().ScrSetMetalLayerFillerMaterial(layer, material)

    def ScrSetUniformTemperature(self, value):
        self.temperature = value
        return self.mutation("uniform_temperature", None)

    def Save(self):
        if self.corrupt_saved_source:
            self.fs.files[materials.SOURCE_FILE] = "unintended source mutation"
        return super().Save()

    def ScrBooleanUnite(self, *args):
        raise AssertionError("Material-only script must not unite geometry")

    def ScrActivateCktElem(self, *args):
        raise AssertionError("Material-only script must not change model activation")

    def ScrSetLayerThickness(self, *args):
        raise AssertionError("Material-only script must not change stack geometry")


class InputMaterialTests(unittest.TestCase):
    def setUp(self):
        self.fs = MaterialFiles()
        self.doc = MaterialDoc(self.fs)

    def execute(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return materials.prepare(self.doc, self.fs, TextBuilder, STAMP)

    def test_prior_reference_values_and_stack_are_unchanged(self):
        self.assertEqual(materials.DK, reference.DK)
        self.assertEqual(list(materials.STACK), reference.STACKUP)

    def test_only_dielectric_and_fillers_set_models_geometry_source_preserved(self):
        source_hash = self.fs.digest(materials.SOURCE_FILE)
        values = dict(self.doc.elements)
        result = self.execute()
        self.assertEqual(result["status"], "MATERIALS_PREPARED_REQUIRES_GUI_DC_REVIEW")
        self.assertEqual(self.doc.mutations.count("save_as"), 1)
        self.assertEqual(len(self.doc.layers_set), 7)
        self.assertTrue(all(materials.is_dielectric(name) for name in self.doc.layers_set))
        self.assertEqual(len(self.doc.fillers_set), 6)
        self.assertTrue(all(not materials.is_dielectric(name) for name in self.doc.fillers_set))
        self.assertEqual(values, self.doc.elements)
        self.assertEqual(self.fs.digest(materials.SOURCE_FILE), source_hash)
        self.assertTrue(result["source_preserved"])
        self.assertEqual(self.doc.temperature, "100cel")
        self.assertFalse(result["actual_temperature_and_sigma_verified"])
        self.assertFalse(result["solve_started"])
        self.assertFalse(result["board_pass"])

    def test_wrong_path_bad_provenance_disjoint_stack_or_extra_model_blocks(self):
        for variant in ("path", "provenance", "disjoint", "stack", "extra", "selected"):
            with self.subTest(variant=variant):
                self.setUp()
                if variant == "path":
                    self.doc.directory += "/wrong"
                elif variant == "provenance":
                    prior = self.fs.read_json(materials.SOURCE_REPORT)
                    prior["source_provenance"]["original_pristine_sha256"] = "bad"
                    self.fs.files[materials.SOURCE_REPORT] = json.dumps(prior)
                elif variant == "disjoint":
                    self.doc.net_states["BOARD_PWR_RAW"] = True
                elif variant == "stack":
                    self.doc.layers["top_layer"] = 35
                elif variant == "extra":
                    self.doc.active_rlc.append("unintended R1")
                else:
                    self.doc.selected_nets.add("DUMMY")
                with self.assertRaises(RuntimeError):
                    self.execute()
                self.assertEqual(self.doc.mutations, [])

    def test_wrong_terminal_net_rejected_before_save_as(self):
        self.doc.port_terminals["ARC_IN_SOURCE"] = "VBAT", "LV_RUN_RAW"
        with self.assertRaisesRegex(RuntimeError, "terminal binding"):
            self.execute()
        self.assertEqual(self.doc.mutations, [])

    def test_false_material_setter_and_conductor_change_rejected(self):
        for variant in ("readback", "conductor"):
            with self.subTest(variant=variant):
                self.setUp()
                if variant == "readback":
                    self.doc.fail_material_readback = True
                else:
                    self.doc.change_conductor = True
                with self.assertRaises(RuntimeError):
                    self.execute()

    def test_official_temperature_none_return_contract_not_boolean(self):
        self.doc.native_results["uniform_temperature"] = 0
        with self.assertRaisesRegex(RuntimeError, "temperature return"):
            self.execute()

    def test_source_hash_mutation_fails(self):
        self.doc.corrupt_saved_source = True
        with self.assertRaisesRegex(RuntimeError, "source file changed"):
            self.execute()

    def test_existing_reference_materials_are_edited_only_as_dielectrics(self):
        self.doc.native_results["add_material"] = 2
        result = self.execute()
        self.assertEqual(result["status"], "MATERIALS_PREPARED_REQUIRES_GUI_DC_REVIEW")
        self.assertEqual(self.doc.mutations.count("edit_material"), 4)


if __name__ == "__main__":
    unittest.main()
