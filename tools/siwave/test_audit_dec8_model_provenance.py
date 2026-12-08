"""Actual precursor evidence stays partial; unknown unresolved rows never pass."""

import unittest
from pathlib import Path

import audit_dec8_model_provenance as audit

RAW = (
    Path(__file__).resolve().parents[2]
    / "hardware/motherboard/simulation/runs/dec8-model-proof-ce66652b95"
)


class ProvenanceTests(unittest.TestCase):
    def require_fixture(self):
        if not RAW.exists():
            self.skipTest("Private native Dec8 proof not distributed")

    def test_actual_nine_r_proof_does_not_approve_connector_artifacts(self):
        self.require_fixture()
        result = audit.audit_files(RAW)
        self.assertTrue(result["numeric_resistance_readback_verified"])
        self.assertTrue(result["other184_physical_rlc_active_numeric_and_pad_values_preserved"])
        self.assertFalse(result["all_other188_original_bindings_preserved"])
        self.assertFalse(result["model_ready_for_extraction"])
        self.assertEqual(len(result["verified_replacements"]), 9)
        self.assertEqual(len(result["connector_model_artifacts"]), 4)

    def test_only_exact_four_observed_placeholder_rows_are_excluded(self):
        self.require_fixture()
        text = (RAW / "original-dec8.ce").read_text(encoding="utf-8-sig")
        self.assertEqual(len(audit.physical_original_rows(text)), 193)
        with self.assertRaisesRegex(ValueError, "Unreviewed unresolved"):
            audit.physical_original_rows(
                text.replace(
                    audit.PLACEHOLDER_LINES["CN1"],
                    audit.PLACEHOLDER_LINES["CN1"].replace("1E-09", "1E-06"),
                )
            )

    def test_actual_reopen_is_observation_not_geometry_or_waveform_pass(self):
        self.require_fixture()
        result = audit.reopen_report(RAW)
        self.assertEqual(result["rmii_before_true_count"], 12)
        self.assertEqual(result["rmii_after_true_count"], 0)
        self.assertFalse(result["internal_software_cause_proven"])
        self.assertFalse(result["geometry_edit_performed"])
        self.assertFalse(result["waveform_pass"])


if __name__ == "__main__":
    unittest.main()
