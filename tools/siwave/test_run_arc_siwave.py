"""Offline checks for Ethernet postprocessing. No Ansys installation is needed."""

import tempfile
import unittest
from pathlib import Path

import run_arc_siwave as launcher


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
