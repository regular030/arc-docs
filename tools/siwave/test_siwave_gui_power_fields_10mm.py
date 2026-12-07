"""Native preparation guards; synthetic APIs do not validate power fields."""

import contextlib
import io
import json
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

import siwave_gui_fresh_1557_input_path as fresh
import siwave_gui_power_fields_10mm as field
import test_siwave_gui_fresh_input_path as fixtures
from test_siwave_gui_fresh_1557_input_path import FreshMaterialDoc
from test_siwave_gui_reference import STAMP, Files, TextBuilder


class FieldDoc(FreshMaterialDoc):
    def __init__(self, fs):
        super().__init__(fs)
        self.nf_options = {}
        for row in field.VRMS + field.LOADS:
            self.pins[(row[2], row[3])] = row[1]
            self.pins[(row[4], row[5])] = "GND"
            self.net_states[row[1]] = False
        for net, ref, pin in (
            (field.BEAD[1], field.BEAD[2], field.BEAD[3]),
            (field.BEAD[4], field.BEAD[5], field.BEAD[6]),
        ):
            self.pins[(ref, pin)] = net
            self.net_states[net] = False
        # Preserve the exact independent census size when adding synthetic endpoints.
        while len(self.net_states) > 209:
            del self.net_states[next(k for k in self.net_states if k.startswith("SYNTHETIC_"))]

    def ScrPlaceCircuitElement(self, *args):
        name, part, kind = args[:3]
        assert part == "ARC_POWER_FIELD_10MM" and kind in (2, 4, 5)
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

    def nf(self, key, value):
        self.nf_options[key] = value
        return self.native_results.get(key, True)

    def ScrSetNumCpusToUse(self, number):
        self.nf_options["cpu"] = number
        return None

    def ScrSetHpcLicenseType(self, value):
        return self.nf("hpc", value)

    def ScrSetSIwaveSolverMemLimit(self, number, unit):
        return self.nf("memory", (number, unit))

    def ScrClearAllSweeps(self, kind):
        return self.nf("clear", kind)

    def ScrAppendSweep(self, *args):
        return self.nf("sweep", args)

    def ScrSetNearFieldSurfaceOffset(self, *args):
        return self.nf("offset", args)

    def ScrSetNearFieldSamplePointSpacing(self, value):
        return self.nf("edge", value)

    def ScrSetNearFieldMeshingFrequencyPoints(self, values):
        return self.nf("mesh_frequency", values)

    def ScrSetNearFieldSolverOptions(self, *args):
        return self.nf("passes", args)

    def ScrSetNearFieldExportDataPath(self, value):
        return self.nf("export", value)


class PowerFieldTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(fixtures, "fresh", fresh)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.fs = Files()
        self.doc = FieldDoc(self.fs)
        self.source_hash = self.fs.digest(field.SOURCE_FILE)

    def execute(self):
        with patch.object(field, "SOURCE_SHA256", self.source_hash):
            with contextlib.redirect_stdout(io.StringIO()):
                return field.prepare(self.doc, self.fs, TextBuilder, STAMP)

    def test_loads_and_pins_match_reviewed_combined_configuration(self):
        path = Path(__file__).resolve().parents[2] / (
            "hardware/motherboard/simulation/combined-output-dcir-case.json"
        )
        config = json.loads(path.read_text())
        actual = {(r[1], r[2], r[3], r[4], r[5]): r[6] for r in field.LOADS}
        expected = {}
        for load in config["current_loads"]:
            p, n = load["terminals"]["positive"], load["terminals"]["negative"]
            expected[p["net"], p["component"], p["pin"], n["component"], n["pin"]] = load[
                "current_a"
            ]
        self.assertEqual(set(actual), set(expected))
        for key, value in actual.items():
            self.assertAlmostEqual(value, expected[key], places=14)
        for row in field.VRMS:
            candidates = [v for v in config["voltage_sources"] if v["rail"] == row[1]]
            self.assertEqual(len(candidates), 1)
            source = candidates[0]
            p, n = source["terminals"]["positive"], source["terminals"]["negative"]
            self.assertEqual((p["component"], p["pin"], n["component"], n["pin"]), row[2:6])
            self.assertEqual(source["voltage_v"], row[6])
        bead = config["explicit_added_resistors"][0]
        self.assertEqual(bead["resistance_ohm"], field.BEAD[7])
        p, n = bead["terminals"]["positive"], bead["terminals"]["negative"]
        self.assertEqual((p["net"], p["component"], p["pin"]), field.BEAD[1:4])
        self.assertEqual((n["net"], n["component"], n["pin"]), field.BEAD[4:7])
        self.assertEqual(len(actual), 18)
        self.assertAlmostEqual(sum(r[6] for r in field.LOADS[:14]), 3.0)
        self.assertEqual(field.SOURCE_SHA256[:8], "202ab97c")

    def test_three_rail_prepare_isolated_with_explicit_sources_and_no_solver(self):
        result = self.execute()
        self.assertEqual(result["status"], "PREPARED_GUI_REVIEW_REQUIRED_NOT_SOLVED")
        self.assertFalse(result["solver_ran"])
        self.assertFalse(result["board_pass"])
        self.assertEqual(self.fs.digest(field.SOURCE_FILE), self.source_hash)
        self.assertEqual(self.doc.mutations.count("save_as"), 1)
        self.assertEqual(len(self.doc.elements), 22)
        self.assertEqual(self.doc.selected_nets, set(field.PG))
        self.assertEqual(set(self.doc.power_ground_nets), set(field.PG))
        expected_ground = {row[0]: 0 for row in field.VRMS + field.LOADS}
        expected_ground["ARC_C_V12"] = 1
        self.assertEqual(self.doc.ground_nodes, expected_ground)
        self.assertEqual(self.doc.nf_options["offset"], (10.0,) * 6)
        self.assertEqual(self.doc.nf_options["edge"], 2.0)
        self.assertEqual(self.doc.nf_options["mesh_frequency"], ["1000000"])
        self.assertEqual(self.doc.nf_options["passes"], (1, 10, 3.0))
        self.assertEqual(self.doc.nf_options["sweep"], ("nf", 1e6, 1e6, 1, False))
        self.assertEqual(self.doc.nf_options["cpu"], 4)
        self.assertEqual(self.doc.nf_options["memory"], (75, "%"))
        self.assertEqual(self.doc.temperature, "100cel")
        self.assertEqual(len(self.doc.layer_material_setters), 7)
        self.assertEqual(len(self.doc.filler_setters), 6)
        for row in field.LOADS:
            args = self.doc.elements[row[0]]
            self.assertEqual(args[13], 50e6)
            self.assertEqual(args[15:], (row[6], 0.0))
        self.assertEqual(self.doc.elements[field.BEAD[0]][13], 0.045)

    def test_source_hash_missing_endpoint_and_disjoint_fail_before_save(self):
        for variant in ("hash", "endpoint", "disjoint", "active", "wrong_directory"):
            with self.subTest(variant=variant):
                self.setUp()
                if variant == "hash":
                    self.fs.files[field.SOURCE_FILE] = "modified"
                elif variant == "endpoint":
                    del self.doc.pins[("QH2", "5")]
                elif variant == "disjoint":
                    self.doc.net_states["LOGIC_3V3"] = True
                elif variant == "active":
                    self.doc.active_excitations["Ports"] = ["unreviewed P0"]
                else:
                    self.doc.directory = field.RUNS + "/arbitrary"
                with self.assertRaises(RuntimeError):
                    self.execute()
                self.assertEqual(self.doc.mutations, [])

    def test_selection_material_and_nf_failure_cannot_report_prepared(self):
        for variant in ("selection", "material", "offset"):
            with self.subTest(variant=variant):
                self.setUp()
                if variant == "selection":
                    self.doc.selection_works = False
                elif variant == "material":
                    self.doc.fail_material_readback = True
                else:
                    self.doc.native_results["offset"] = False
                with self.assertRaises(RuntimeError):
                    self.execute()
                self.assertEqual(self.fs.digest(field.SOURCE_FILE), self.source_hash)
                reports = [v for k, v in self.fs.files.items() if k.endswith("preparation.json")]
                self.assertEqual(json.loads(reports[-1])["status"], "FAILED")

    def test_native_ironpython27_compile(self):
        interpreter = Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/"
            "common/commonfiles/IronPython/ipy64.exe"
        )
        if not interpreter.exists():
            self.skipTest("Native IronPython2.7 unavailable")
        script = str(Path(field.__file__).resolve())
        code = (
            "import sys;assert sys.version_info[:2]==(2,7);"
            "compile(open(%r,'rb').read(),%r,'exec');print('COMPILED')"
            % (script, script)
        )
        result = subprocess.run(
            [str(interpreter), "-c", code], capture_output=True, text=True, timeout=30, check=False
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("COMPILED", result.stdout)


if __name__ == "__main__":
    unittest.main()
