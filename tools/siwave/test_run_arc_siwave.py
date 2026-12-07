"""Offline checks for layout reconciliation and Ethernet postprocessing."""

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
