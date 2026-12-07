"""Reject uncompleted/misbound DC evidence rather than creating voltage claims."""

import json
import tempfile
import unittest
from pathlib import Path

import analyze_fresh_output12 as analysis


class OutputResultTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        self.prepared = {
            "status": "OUTPUT12_AND_MATERIALS_PREPARED_REQUIRES_GUI_DC_REVIEW",
            "source_preserved": True,
            "original_pristine_source_preserved": True,
            "source_sha256": "202ab97cb197e67f6575567d67aea4c8a000f2cea9d08466aa55e2f8c7a13314",
            "input_raw_sha256": "0e2dc43c90338ca04d2399c10538eb9e6928f913ef61ae4a39ded27dca2ee208",
            "voltage_source": {
                "magnitude": 12,
                "positive": {"reference": "QH2", "pin": "5", "net": "+12V"},
                "negative": {"reference": "U7", "pin": "1", "net": "GND"},
            },
            "current_loads": [
                {
                    "magnitude": 5,
                    "parasitic_resistance_ohm": 50000000,
                    "positive": {"reference": "DC1", "pin": "1", "net": "+12V"},
                    "negative": {"reference": "DC1", "pin": "2", "net": "GND"},
                }
            ],
            "material_preparation": {
                "geometry_changed": False,
                "conductivity_or_conductor_material_setter_called": False,
            },
        }
        self.save_prepared()
        (self.directory / "current-sources.csv").write_text(
            "Current Sources\nSource Name\tParallel R Current / A\tVoltage / V\t\n"
            "ARC_OUT12_LOAD\t2.38e-7\t11.9\t\n"
        )
        (self.directory / "voltage-sources.csv").write_text(
            "Voltage Sources\nSource Name\tCurrent / A\tSeries R Voltage / V\tPower Output / W\t\n"
            "ARC_OUT12_VRM\t5.000001\t5e-9\t60.000012\t\n"
        )
        self.log = self.directory / "p.siwaveresults/0000_v/0000_v.simlog"
        self.log.parent.mkdir(parents=True)
        self.log.write_text(
            "Conductivity of copper has been changed to 4.39394E+07 S/m at 100 deg C\n"
            "Iteration 1: Estimated global error = 100 %\n"
            "Iteration 2: Estimated global error = .1 %\n"
            'Solution converged after 2 passes\nDC simulation "v" completed\n'
        )

    def save_prepared(self):
        (self.directory / "fresh-output12-summary.json").write_text(json.dumps(self.prepared))

    def test_valid_tables_retain_current_residual_and_scoped_claims(self):
        r = analysis.analyze(self.directory)
        self.assertAlmostEqual(r["nominal_to_load_drop_mv"], 100)
        self.assertFalse(r["board_pass"])
        self.assertNotEqual(r["source_minus_ideal_and_parallel_sink_current_a"], 0)

    def test_missing_completion_or_unconverged_log_rejected(self):
        text = self.log.read_text()
        self.log.write_text(text.replace('DC simulation "v" completed', "RUNNING"))
        with self.assertRaisesRegex(ValueError, "completion"):
            analysis.analyze(self.directory)
        self.log.write_text(text.replace("= .1 %", "= 1.0 %"))
        with self.assertRaisesRegex(ValueError, "convergence"):
            analysis.analyze(self.directory)

    def test_wrong_endpoint_or_geometry_changed_rejected(self):
        self.prepared["current_loads"][0]["positive"]["pin"] = "2"
        self.save_prepared()
        with self.assertRaisesRegex(ValueError, "endpoint"):
            analysis.analyze(self.directory)


if __name__ == "__main__":
    unittest.main()
