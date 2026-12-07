"""Fresh15:57 source/provenance guards; synthetic APIs are not a PCB solve."""

import contextlib
import hashlib
import io
import unittest
from pathlib import Path
from unittest.mock import patch

import siwave_gui_fresh_1557_input_path as fresh
import test_siwave_gui_fresh_input_path as fixtures
from test_siwave_gui_reference import STAMP, Files, TextBuilder


class FreshMaterialDoc(fixtures.FreshDoc):
    def __init__(self, fs):
        super().__init__(fs)
        h = {}
        exec(compile(fresh.MATERIAL_HELPER_SOURCE, "reviewed_material_helper", "exec"), h)
        self.layer_material_setters = []
        self.filler_setters = []
        self.temperature = None
        self.fail_material_readback = False
        for name, _, _ in h["STACK"]:
            self.materials[name] = (
                h["INVALID_IMPORTED_DIELECTRIC"] if h["is_dielectric"](name) else "copper"
            )
            self.fills[name] = h["INVALID_IMPORTED_DIELECTRIC"]

    def ScrSetLayerMaterial(self, layer, material):
        self.layer_material_setters.append(layer)
        if self.fail_material_readback:
            return True
        return super().ScrSetLayerMaterial(layer, material)

    def ScrSetMetalLayerFillerMaterial(self, layer, material):
        self.filler_setters.append(layer)
        return super().ScrSetMetalLayerFillerMaterial(layer, material)

    def ScrSetUniformTemperature(self, value):
        self.temperature = value
        return self.mutation("uniform_temperature", None)

    def ScrSetLayerThickness(self, *args):
        raise AssertionError("Integrated prep must not change conductor thickness")


class Fresh1557InputTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(fixtures, "fresh", fresh)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.fs = Files()
        self.doc = FreshMaterialDoc(self.fs)
        self.source_hash = self.fs.digest(fresh.SOURCE_FILE)

    def execute(self):
        with (
            patch.object(fresh, "SOURCE_SHA256", self.source_hash),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            return fresh.prepare(self.doc, self.fs, TextBuilder, STAMP)

    def test_embedded_helper_exact_and_current_native_provenance_pinned(self):
        original = (Path(__file__).parent / "siwave_gui_input_path.py").read_bytes()
        self.assertEqual(original, fresh.HELPER_SOURCE.encode("ascii"))
        self.assertEqual(hashlib.sha256(original).hexdigest(), fresh.HELPER_SHA256)
        material = (Path(__file__).parent / "siwave_gui_input_materials.py").read_bytes()
        self.assertEqual(material, fresh.MATERIAL_HELPER_SOURCE.encode("ascii"))
        self.assertEqual(hashlib.sha256(material).hexdigest(), fresh.MATERIAL_HELPER_SHA256)
        self.assertTrue(fresh.SOURCE_DIRECTORY.endswith("/n688a79830e79"))
        self.assertEqual(
            fresh.SOURCE_SHA256,
            "202ab97cb197e67f6575567d67aea4c8a000f2cea9d08466aa55e2f8c7a13314",
        )

    def test_current_source_preserved_and_no_solver_or_geometry_changes(self):
        result = self.execute()
        self.assertEqual(
            result["status"], "INPUT_AND_MATERIALS_PREPARED_REQUIRES_GUI_DC_REVIEW"
        )
        self.assertFalse(result["solve_started"])
        self.assertFalse(result["board_pass"])
        self.assertEqual(self.fs.digest(fresh.SOURCE_FILE), self.source_hash)
        self.assertEqual(self.doc.mutations.count("save_as"), 3)
        self.assertEqual(len(self.doc.elements), 7)
        self.assertEqual(len(self.doc.active_rlc), 4)
        source = result["source_provenance"]
        self.assertEqual(
            source["source_odb_sha256"],
            "0e2dc43c90338ca04d2399c10538eb9e6928f913ef61ae4a39ded27dca2ee208",
        )
        self.assertEqual(
            source["source_cad_sha256"],
            "b54efa126e952547669603cf462e88872a193ddbae7a431e7a5a1c1caeecf7aa",
        )
        self.assertEqual(
            source["qualified_native_import_archive_sha256"],
            "b4de2fb1299f578cfbc070ba3f7ce140d15c6cffde51159fdc22792603a0cc7e",
        )
        self.assertFalse(source["geometry_healed_or_bridged"])
        self.assertNotEqual(result["project"], result["electrical_input_project"])
        self.assertEqual(len(self.doc.layer_material_setters), 7)
        self.assertEqual(len(self.doc.filler_setters), 6)
        self.assertEqual(self.doc.temperature, "100cel")
        self.assertFalse(result["material_preparation"]["geometry_changed"])
        self.assertFalse(result["material_preparation"]["solve_started"])

    def test_disjoint_endpoint_or_bad_hash_still_blocks(self):
        self.doc.net_states["BOARD_PWR_RAW"] = True
        with self.assertRaisesRegex(RuntimeError, "disjoint"):
            self.execute()
        self.assertEqual(self.doc.mutations, [])
        self.doc.net_states["BOARD_PWR_RAW"] = False
        self.fs.files[fresh.SOURCE_FILE] = "different source"
        with self.assertRaisesRegex(RuntimeError, "hash differs"):
            self.execute()
        self.assertEqual(self.doc.mutations, [])

    def test_missing_endpoint_still_blocks_models(self):
        del self.doc.pins[("QH1", "5")]
        with self.assertRaisesRegex(RuntimeError, "Missing or ambiguous endpoint"):
            self.execute()
        self.assertEqual(self.doc.elements, {})

    def test_false_material_readback_cannot_report_prepared(self):
        self.doc.fail_material_readback = True
        with self.assertRaisesRegex(RuntimeError, "readback failed"):
            self.execute()
        self.assertEqual(self.fs.digest(fresh.SOURCE_FILE), self.source_hash)

    def test_other_case_not_silently_used_with_battery_material_guard(self):
        with self.assertRaisesRegex(RuntimeError, "default battery12V only"):
            fresh.prepare(self.doc, self.fs, TextBuilder, STAMP, "wall_19v_cold_reference")
        self.assertEqual(self.doc.mutations, [])


if __name__ == "__main__":
    unittest.main()
