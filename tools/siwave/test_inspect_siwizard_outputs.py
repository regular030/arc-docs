import tempfile
import unittest
from pathlib import Path

from inspect_siwizard_outputs import main, text_evidence, waveform_metrics


class EvidenceTests(unittest.TestCase):
    def test_model_tokens_are_not_assignment_proof(self):
        result = text_evidence(
            "* io8_ft_hs_3v3 and diosh8_pupd_3vo_3p3i are defined here\n.TRAN 0.1ns 400ns\n"
        )
        self.assertFalse(result["semantics_verified"])
        self.assertTrue(result["token_line_numbers"]["io8_ft_hs_3v3"])
        self.assertAlmostEqual(result["literal_tran_candidates"][0]["stop_s"], 400e-9)

    def test_symbolic_times_are_not_guessed(self):
        result = text_evidence(".tran {step} {stop}\nV1 a 0 PULSE(1 0 1ns 1ps 1ps 20ns 40ns)")
        self.assertIsNone(result["literal_tran_candidates"][0]["stop_s"])
        self.assertAlmostEqual(result["literal_pulse_candidates"][0]["period_s"], 40e-9)
        self.assertFalse(result["semantics_verified"])


class WaveformTests(unittest.TestCase):
    def call(self, text, **overrides):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "actual-export.csv"
            path.write_text(text, encoding="utf-8")
            options = dict(
                time_column="Time",
                time_unit="ns",
                columns=["RX"],
                voltage_unit="mV",
                low_v=0,
                high_v=1,
            )
            options.update(overrides)
            return waveform_metrics(path, **options)

    def test_explicit_units_and_nonuniform_time_weighting(self):
        result = self.call("Time,RX\n0,0\n1,1000\n3,1000\n")
        metrics = result["columns"]["RX"]
        self.assertAlmostEqual(metrics["time_weighted_mean_v"], 5 / 6)
        self.assertEqual(metrics["sample_max_v"], 1)
        self.assertAlmostEqual(metrics["rising_midpoint_crossings_s"][0], 0.5e-9)
        self.assertFalse(result["board_pass"])

    def test_duplicate_time_rejects_mixed_sweeps(self):
        with self.assertRaisesRegex(ValueError, "increase"):
            self.call("Time,RX\n0,0\n1,1000\n1,500\n")

    def test_nonfinite_samples_rejected(self):
        with self.assertRaisesRegex(ValueError, "Nonfinite"):
            self.call("Time,RX\n0,0\n1,nan\n2,1000\n")

    def test_missing_columns_and_insufficient_window_rejected(self):
        with self.assertRaisesRegex(ValueError, "absent"):
            self.call("Time,Other\n0,0\n1,1000\n2,1000\n")
        with self.assertRaisesRegex(ValueError, "three"):
            self.call("Time,RX\n0,0\n1,1000\n3,1000\n", start_s=1e-9)

    def test_cli_cannot_overwrite_native_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "native.csv"
            original = b"Time,RX\n0,0\n1,1000\n3,1000\n"
            path.write_bytes(original)
            with self.assertRaisesRegex(ValueError, "existing output"):
                main(
                    [
                        "waveform",
                        str(path),
                        "--time-column",
                        "Time",
                        "--time-unit",
                        "ns",
                        "--voltage-column",
                        "RX",
                        "--voltage-unit",
                        "mV",
                        "--nominal-low-v",
                        "0",
                        "--nominal-high-v",
                        "1",
                        "--output",
                        str(path),
                    ]
                )
            self.assertEqual(path.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
