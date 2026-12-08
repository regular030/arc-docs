"""Synthetic result-evidence guards; fixtures are not solved field data."""

import contextlib
import io
import itertools
import json
import tempfile
import unittest
import zipfile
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
        observed.update(native_return_code=1, bounds=[str(v) for v in bounds["bounding_box_mm"]])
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

    def test_native_input_sigma_and_filtered_source_readback_are_separate_from_effective_sigma(
        self,
    ):
        self.write("0000_n.tmat", "B_MATERIALS\n C copper 1.000000 58000000.000000\nE_MATERIALS\n")
        rows = ["Voltage Sources"]
        for row in setup.VRMS:
            values = [
                "YES",
                row[0],
                row[6],
                0,
                0,
                row[1],
                "GND",
                row[3] + "(" + row[2] + ")",
                row[5] + "(" + row[4] + ")",
            ]
            rows.append("\t" + "\t".join(str(v) for v in values))
        rows += [
            "",
            "Current Sources",
            "\tYES\tARC_C_JETSON\t5\t0\t5E+07\t+12V\tGND\t1(DC1)\t2(DC1)\t",
        ]
        self.write("nf10-voltage-sources.ce", "\n".join(rows))
        self.write(
            "0000_n.prof", "| bsm_adapt | 00:00:06 | 00:00:06 | 754980K | 112552 triangles |\n"
        )
        result, _ = analysis.analyze(self.directory)
        aux = result["auxiliary_native_evidence"]
        self.assertEqual(aux["copper_input_material"]["input_conductivity_s_per_m"], 58e6)
        self.assertEqual(aux["source_parameter_readback"]["verified_record_count"], 4)
        self.assertEqual(
            len(aux["source_parameter_readback"]["remaining_creation_arguments_only"]), 17
        )
        self.assertEqual(aux["native_profile_mesh_records"][0]["count"], 112552)
        self.assertFalse(result["native_amplitudes_independently_verified"])
        self.assertEqual(result["actual_sigma"]["status"], "NOT_VERIFIED")
        self.assertEqual(result["actual_adaptive_convergence"]["status"], "NOT_VERIFIED")
        self.write(
            "nf10-voltage-sources.ce", "\n".join(rows).replace("5\t0\t5E+07", "5\t1\t5E+07")
        )
        with self.assertRaisesRegex(ValueError, "values/terminals differ"):
            analysis.analyze(self.directory)

    def test_native_bundle_manifest_matches_archive_and_extracted_files(self):
        import hashlib

        content = b"native sample data"
        self.write("example.dat", content.decode())
        manifest = [
            {
                "file": "example.dat",
                "bytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
            }
        ]
        path = self.directory / "native.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("example.dat", content)
            archive.writestr("native-export-manifest.json", json.dumps(manifest))
        result = analysis.verify_bundle(path, self.directory)
        self.assertEqual(result["flat_members"], 2)
        self.assertEqual(result["manifest_entries_verified"], 1)
        self.write("example.dat", "changed")
        with self.assertRaisesRegex(ValueError, "member differs"):
            analysis.verify_bundle(path, self.directory)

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
