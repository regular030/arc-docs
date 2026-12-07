"""Fresh output case guards; fake native APIs cannot validate PCB physics."""

import ast
import contextlib
import hashlib
import io
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

import siwave_gui_fresh_1557_input_path as shared
import siwave_gui_fresh_1557_output12 as output
import test_siwave_gui_fresh_input_path as fixtures
from test_siwave_gui_fresh_1557_input_path import FreshMaterialDoc
from test_siwave_gui_reference import STAMP, Files, TextBuilder


class OutputTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(fixtures, "fresh", shared)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.fs = Files()
        self.doc = FreshMaterialDoc(self.fs)
        for ref, pin, net in (
            ("QH2", "5", "+12V"),
            ("U7", "1", "GND"),
            ("DC1", "1", "+12V"),
            ("DC1", "2", "GND"),
        ):
            self.doc.pins[(ref, pin)] = net
        self.doc.net_states["+12V"] = False
        self.source_hash = self.fs.digest(shared.SOURCE_FILE)

    def execute(self):
        original_load = output.load_helper

        def synthetic_source_hash(fs):
            result = original_load(fs)
            result["SOURCE_SHA256"] = self.source_hash
            return result

        with (
            patch.object(output, "load_helper", synthetic_source_hash),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            return output.prepare(self.doc, self.fs, TextBuilder, STAMP)

    def test_hash_pinned_common_source_is_exact(self):
        data = (Path(__file__).parent / "siwave_gui_fresh_1557_input_path.py").read_bytes()
        self.assertEqual(data, output.HELPER_SOURCE.encode("ascii"))
        self.assertEqual(hashlib.sha256(data).hexdigest(), output.HELPER_SHA256)

    def test_output_materials_prepared_without_input_path_or_geometry_models(self):
        r = self.execute()
        self.assertEqual(r["status"], "OUTPUT12_AND_MATERIALS_PREPARED_REQUIRES_GUI_DC_REVIEW")
        self.assertEqual(set(self.doc.elements), {"ARC_OUT12_VRM", "ARC_OUT12_LOAD"})
        self.assertEqual(self.doc.selected_nets, {"+12V", "GND"})
        self.assertEqual(set(self.doc.power_ground_nets), {"+12V", "GND"})
        self.assertEqual(self.doc.ground_nodes, {"ARC_OUT12_VRM": 1})
        self.assertEqual(self.doc.elements["ARC_OUT12_VRM"][5:7], ("QH2", "5"))
        self.assertEqual(self.doc.elements["ARC_OUT12_VRM"][9:11], ("U7", "1"))
        self.assertEqual(self.doc.elements["ARC_OUT12_LOAD"][5:7], ("DC1", "1"))
        self.assertEqual(self.doc.elements["ARC_OUT12_LOAD"][13], 50000000.0)
        self.assertEqual(self.doc.elements["ARC_OUT12_LOAD"][15], 5.0)
        self.assertEqual(len(self.doc.layer_material_setters), 7)
        self.assertEqual(len(self.doc.filler_setters), 6)
        self.assertEqual(len(r["material_preparation"]["before"]["fillers"]), 6)
        self.assertEqual(len(r["material_preparation"]["after"]["fillers"]), 6)
        self.assertEqual(self.doc.temperature, "100cel")
        self.assertFalse(r["solve_started"])
        self.assertFalse(r["board_pass"])
        self.assertEqual(self.fs.digest(shared.SOURCE_FILE), self.source_hash)

    def test_disjoint_missing_pin_and_unexpected_excitation_still_block(self):
        self.doc.net_states["+12V"] = True
        with self.assertRaisesRegex(RuntimeError, "Disjoint output"):
            self.execute()
        self.assertEqual(self.doc.mutations, [])
        self.doc.net_states["+12V"] = False
        del self.doc.pins[("QH2", "5")]
        with self.assertRaisesRegex(RuntimeError, "Missing or ambiguous endpoint"):
            self.execute()
        self.assertEqual(self.doc.mutations, [])

    def test_bad_material_readback_fails_without_source_mutation(self):
        self.doc.fail_material_readback = True
        with self.assertRaisesRegex(RuntimeError, "readback failed"):
            self.execute()
        self.assertEqual(self.fs.digest(shared.SOURCE_FILE), self.source_hash)

    def test_exec_is_only_in_a_module_level_closure_free_executor(self):
        for filename in (
            "siwave_gui_fresh_1557_input_path.py",
            "siwave_gui_fresh_1557_output12.py",
        ):
            tree = ast.parse((Path(__file__).parent / filename).read_text(encoding="ascii"))
            functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
            executors = []
            for function in functions:
                calls = [
                    node
                    for node in ast.walk(function)
                    if isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id == "exec"
                ]
                if calls:
                    self.assertEqual(function.name, "execute_embedded_source")
                    self.assertFalse(
                        any(
                            isinstance(
                                node,
                                (
                                    ast.FunctionDef,
                                    ast.ClassDef,
                                    ast.Lambda,
                                    ast.GeneratorExp,
                                    ast.DictComp,
                                    ast.SetComp,
                                ),
                            )
                            for child in function.body
                            for node in ast.walk(child)
                        )
                    )
                    executors.append(function)
            self.assertEqual(len(executors), 1)

    def test_actual_ansys_ironpython27_compile_when_installed(self):
        interpreter = Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/"
            "common/commonfiles/IronPython/ipy64.exe"
        )
        if not interpreter.is_file():
            self.skipTest("Native IronPython2.7 is not installed in this environment")
        paths = [
            str(Path(__file__).parent / name)
            for name in (
                "siwave_gui_fresh_1557_input_path.py",
                "siwave_gui_fresh_1557_output12.py",
            )
        ]
        code = (
            "import sys; assert sys.version_info[:2] == (2, 7); "
            "[compile(open(p, 'rb').read(), p, 'exec') for p in " + repr(paths) + "]; "
            "print('BOTH_NATIVE_IRONPYTHON27_COMPILED')"
        )
        run = subprocess.run(
            [str(interpreter), "-c", code], capture_output=True, text=True, timeout=30, check=False
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("BOTH_NATIVE_IRONPYTHON27_COMPILED", run.stdout)


if __name__ == "__main__":
    unittest.main()
