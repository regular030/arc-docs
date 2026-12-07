"""Synthetic result-evidence guards; fixtures are not solved field data."""

import contextlib
import io
import itertools
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import analyze_power_fields_10mm as analysis
import siwave_gui_fresh_1557_input_path as fresh
import siwave_gui_power_fields_10mm as setup
import test_siwave_gui_fresh_input_path as shared
from test_siwave_gui_power_fields_10mm import FieldDoc
from test_siwave_gui_reference import STAMP, Files, TextBuilder


class CurrentFieldEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        fs = Files()
        with patch.object(shared, "fresh", fresh):
            doc = FieldDoc(fs)
        with patch.object(setup, "SOURCE_SHA256", fs.digest(setup.SOURCE_FILE)):
            with contextlib.redirect_stdout(io.StringIO()):
                self.prepared = setup.prepare(doc, fs, TextBuilder, STAMP)
        self.prepared["source_sha256"] = setup.SOURCE_SHA256
        self.write("power-field-10mm-preparation.json", json.dumps(self.prepared))
        self.write(
            "native-bounds.json",
            json.dumps(
                {
                    "api": "ScrGetDesignBoundingBox",
                    "units": "mm",
                    "project": self.prepared["project"],
                    "source_sha256": setup.SOURCE_SHA256,
                    "bounding_box_mm": [0, -200, 0, 50, 0, 1.538351],
                }
            ),
        )
        self.write(
            "solver-cfg",
            "\n".join(
                [
                    "Num_Frequency_Points 1",
                    "Custom_Frequency",
                    "1.0000000000000000e+06",
                    "NearFieldMeshingFreq 1.0000000000000000e+06",
                    "GlobalTemperature 100",
                    "MinAdaptivePasses 1",
                    "MaxAdaptivePasses 10",
                    "GlobalErrorTolerance 3",
                    "MaxEdgeLength 0.002",
                    "NearFieldBox -.01 -.21 -.01 .06 .01 .011538351 -1",
                    "",
                ]
            ),
        )
        self.write(
            "solver-acinfo",
            "NUM_FREQ_PTS 1\n"
            + "\n".join('VOLTAGE_SOURCE "%s"' % row[0] for row in setup.VRMS)
            + "\n"
            + "\n".join('CURRENT_SOURCE "%s"' % row[0] for row in setup.LOADS)
            + "\n",
        )
        self.log = (
            self.prepared["project"].rsplit("/", 1)[0]
            + '/p.siwaveresults/0000_n\nNear field simulation "n" completed\n'
        )
        self.write("solver-simlog", self.log)
        self.write(
            "n.and",
            "\n".join(
                [
                    "geometry='box'",
                    "center='25mm,-100mm,0.7691755mm'",
                    "size='70mm,220mm,21.538351mm'",
                    "fsweep='1.0000000000000000e+06Hz'",
                    "FreqData('1.0000000000000000e+06', 'n_0.nfd')",
                    "",
                ]
            ),
        )
        lines = ["# F = 1.0000000000000000e+06Hz"]
        for index, (x, y, z) in enumerate(
            itertools.product([-10, 60], [-210, 10], [-10, 11.538351]), 1
        ):
            values = [index, str(x) + "mm", str(y) + "mm", str(z) + "mm"]
            values += [index, 0, 0, 0, 0, 0, index / 10, 0, 0, 0, 0, 0]
            lines.append(", ".join(str(v) for v in values))
        self.write("n_0.nfd", "\n".join(lines) + "\n")

    def write(self, name, text):
        (self.directory / name).write_text(text, encoding="utf-8")

    def test_actual_six_faces_verified_but_missing_sigma_convergence_not_invented(self):
        result, rows = analysis.analyze(self.directory)
        self.assertEqual(len(rows), 8)
        self.assertEqual(result["observation_geometry"]["all_six_offsets_verified_mm"], [10] * 6)
        self.assertEqual(result["actual_sigma"]["status"], "NOT_VERIFIED")
        self.assertIsNone(result["actual_sigma"]["value_s_per_m"])
        self.assertEqual(result["actual_adaptive_convergence"]["status"], "NOT_VERIFIED")
        self.assertFalse(result["full_numerical_validation"])
        self.assertFalse(result["native_amplitudes_independently_verified"])
        self.assertEqual(result["field_metrics"]["global"]["E"]["maximum"], 8)
        self.assertFalse(result["board_pass"])
        with self.assertRaisesRegex(ValueError, "not fully verified"):
            analysis.analyze(self.directory, require_full=True)

    def test_actual_log_values_required_for_conductivity_and_adaptive_validation(self):
        self.write(
            "solver-simlog",
            self.log
            + (
                "Conductivity of copper has been changed to 4.39394E+07 S/m "
                "through application of default thermal modifiers at 100 deg C\n"
                "Iteration 1: Estimated global error = 100 %\n"
                "Iteration 2: Estimated global error = 2.5 %\n"
                "Solution converged after 2 passes\n"
            ),
        )
        result, _ = analysis.analyze(self.directory, require_full=True)
        self.assertTrue(result["full_numerical_validation"])
        self.assertEqual(result["actual_sigma"]["value_s_per_m"], 4.39394e7)
        self.assertEqual(result["actual_adaptive_convergence"]["actual_passes"], 2)
        self.assertEqual(result["actual_adaptive_convergence"]["actual_final_error_percent"], 2.5)

    def test_observed_native_design_bounds_schema_and_false_return_rejection(self):
        old = self.directory / "native-bounds.json"
        bounds = json.loads(old.read_text())
        observed = {key: bounds[key] for key in ("project", "source_sha256", "units")}
        observed.update(
            native_return_code=1, bounds=[str(v) for v in bounds["bounding_box_mm"]]
        )
        old.unlink()
        self.write("design-bounds.json", json.dumps(observed))
        result, _ = analysis.analyze(self.directory)
        self.assertEqual(
            result["observation_geometry"]["native_design_bounds_mm"], bounds["bounding_box_mm"]
        )
        observed["native_return_code"] = False
        self.write("design-bounds.json", json.dumps(observed))
        with self.assertRaisesRegex(ValueError, "did not succeed"):
            analysis.analyze(self.directory)

    def test_zero_pass_false_convergence_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Incomplete native adaptive"):
            analysis.native_validation("Solution converged after 0 passes")

    def test_old_5mm_current_renaming_and_source_amplitude_changes_are_rejected(self):
        with patch.object(
            analysis, "OLD_5MM_NFD_SHA256", analysis.sha256(self.directory / "n_0.nfd")
        ):
            with self.assertRaisesRegex(ValueError, "Old 5 mm"):
                analysis.analyze(self.directory)
        self.prepared["voltage_sources"][0]["magnitude"] = 1.0
        self.write("power-field-10mm-preparation.json", json.dumps(self.prepared))
        with self.assertRaisesRegex(ValueError, "amplitude/phase"):
            analysis.analyze(self.directory)

    def test_non_surface_observation_and_wrong_plane_offsets_are_rejected(self):
        path = self.directory / "n_0.nfd"
        original = path.read_text()
        self.write("n_0.nfd", original + "9, 25mm, -100mm, 0mm, " + ", ".join(["1"] * 12))
        with self.assertRaisesRegex(ValueError, "cuboid face"):
            analysis.analyze(self.directory)
        self.write("n_0.nfd", original)
        cfg = self.directory / "solver-cfg"
        self.write("solver-cfg", cfg.read_text().replace("-.01 -.21 -.01", "-.005 -.205 -.005"))
        with self.assertRaisesRegex(ValueError, "not 10 mm"):
            analysis.analyze(self.directory)

    def test_changed_native_project_frequency_and_source_participation_rejected(self):
        for variant in ("project", "frequency", "source"):
            with self.subTest(variant=variant):
                if variant == "project":
                    path = self.directory / "solver-simlog"
                    before = path.read_text()
                    self.write(
                        path.name,
                        'runs/pc610964c7804/p.siw\nNear field simulation "n" completed\n',
                    )
                elif variant == "frequency":
                    path = self.directory / "solver-cfg"
                    before = path.read_text()
                    self.write(path.name, before.replace("1.0000000000000000e+06", "2e6", 1))
                else:
                    path = self.directory / "solver-acinfo"
                    before = path.read_text()
                    self.write(path.name, before + 'CURRENT_SOURCE "UNREVIEWED"\n')
                with self.assertRaises(ValueError):
                    analysis.analyze(self.directory)
                self.write(path.name, before)


if __name__ == "__main__":
    unittest.main()
