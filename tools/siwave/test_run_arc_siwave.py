"""Offline checks for layout reconciliation and Ethernet postprocessing."""

import csv
import tempfile
import unittest
from pathlib import Path

import run_arc_siwave as launcher



class LayoutReconciliationTests(unittest.TestCase):
    def test_inspection_reports_case_endpoints_without_local_config(self):
        native = launcher.runner.read_config(launcher.SIM / "native-layout-inventory.json")
        (saved,) = native["boards"]
        imported = {
            "source_sha256": "test-import",
            "net_names": saved["net_names"],
            "components": {
                component["reference"]: {pin["number"]: pin["net"] for pin in component["pins"]}
                for component in saved["components"]
            },
            "physical_stackup_top_to_bottom": [],
        }
        del imported["components"]["RJ1"]["1"]
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "layout-reconciliation.json"
            detail = launcher.reconcile_layout(imported, destination)
            found = launcher.runner.read_config(destination)["saved_case_bindings"]
        self.assertIn("4/5 cases", detail)
        self.assertEqual(set(found), set(launcher.CASES))
        self.assertEqual(found["ethernet_cable_tx"]["status"], "mismatch")
        self.assertIn("RJ1.1", found["ethernet_cable_tx"]["detail"])
        self.assertTrue(
            all(
                check["status"] == "matched"
                for name, check in found.items()
                if name != "ethernet_cable_tx"
            )
        )


class TwoPortTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.channel = self.directory / "channel.s2p"
        self.case = {
            "name": "ethernet_test",
            "ports": [{"impedance_ohm": 100}] * 2,
            "sweep_hz": {"start": 1e6, "stop": 2e6, "step": 1e6},
        }

    def test_wrapped_ri_records_keep_touchstone_two_port_order(self):
        self.channel.write_text(
            "! example\n# MHz S RI R 100\n"
            "1 0.1 0 0.01 0\n0.001 0 0.0001 0 ! wrap\n"
            "2 0.1 0 0.01 0 0.001 0 0.0001 0\n",
            encoding="ascii",
        )
        reference, rows = launcher.read_two_port(self.channel, self.case)
        self.assertEqual(reference, 100)
        self.assertEqual(rows, [(1e6, -20, -40, -60, -80), (2e6, -20, -40, -60, -80)])
        launcher.export_ethernet(self.directory, self.case)
        self.assertIn("frequency_hz,s11_db,s21_db,s12_db,s22_db",
                      (self.directory / "s-parameters.csv").read_text())
        self.assertIn("S21", (self.directory / "transmission.svg").read_text())

    def test_rejects_reference_or_grid_mismatch_after_numeric_export(self):
        for header, second_frequency, error in (
            ("# MHz S DB R 50", 2, "reference"),
            ("# MHz S DB R 100", 1.5, "frequency coverage"),
        ):
            with self.subTest(header=header, second_frequency=second_frequency):
                self.channel.write_text(
                    f"{header}\n1 -20 0 -1 0 -1 0 -20 0\n"
                    f"{second_frequency} -20 0 -1 0 -1 0 -20 0\n",
                    encoding="ascii",
                )
                with self.assertRaisesRegex(launcher.runner.WorkflowError, error):
                    launcher.read_two_port(self.channel, self.case)


class NativeExportTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)

    def test_one_port_impedance_uses_complex_reflection_and_verified_grid(self):
        path = self.directory / "channel.s1p"
        path.write_text("# MHz S RI R 50\n1 0 0\n2 0 0.5\n", encoding="ascii")
        setup = {"reference_ohm": 50, "frequencies_hz": [1e6, 2e6]}
        launcher.export_impedance(path, setup)
        with (self.directory / "impedance.csv").open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        self.assertAlmostEqual(float(rows[1]["magnitude_ohm"]), 50)
        self.assertAlmostEqual(float(rows[1]["real_ohm"]), 30)
        self.assertAlmostEqual(float(rows[1]["imaginary_ohm"]), 40)
        self.assertTrue((self.directory / "impedance.svg").is_file())
        with self.assertRaisesRegex(launcher.runner.WorkflowError, "frequency"):
            launcher.export_impedance(path, {**setup, "frequencies_hz": [1e6, 3e6]})

    def test_cartesian_near_field_requires_both_reviewed_faces(self):
        path = self.directory / "field.nfd"
        path.write_text(
            launcher.native.NFD_HEADER + "\nFrequencies 1\nFrequency 1e6\n"
            + "".join(
                f"{index},{x},{y},{z}mm,3,4,0,0,0,0,5,12,0,0,0,0\n"
                for index, (x, y, z) in enumerate(
                    (x, y, z) for z in (-2, 3) for x, y in ((0, 0), (0, 1), (1, 0))
                )
            ),
            encoding="ascii",
        )
        setup = {"top_z_m": 0.003, "bottom_z_m": -0.002, "frequencies_hz": [1e6]}
        with self.assertRaisesRegex(launcher.runner.WorkflowError, "Z limits"):
            launcher.native.export_near_field(self.directory, {**setup, "top_z_m": 0.004})
        launcher.native.export_near_field(self.directory, setup)
        self.assertEqual(len(list(self.directory.glob("*.svg"))), 4)
        top = (self.directory / "field-01-top.csv").read_text(encoding="utf-8")
        self.assertIn("0.003,5.0,13.0", top)
