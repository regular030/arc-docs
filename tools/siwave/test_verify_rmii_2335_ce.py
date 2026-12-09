"""2335 model delta contract with historical199-row fixture, not native2335 proof."""

import copy
import pathlib
import subprocess
import unittest

import verify_rmii_2335_ce as verifier

ROOT = pathlib.Path(__file__).resolve().parents[2]
CE = ROOT / "hardware/motherboard/simulation/runs/original-d8g-0620.ce"


class ProofTests(unittest.TestCase):
    def fixture(self):
        before = verifier.load_reader()["parse_ce"](CE.read_bytes())
        after = copy.deepcopy(before)
        for ref, value in verifier.FIXES.items():
            after[ref]["active"] = False
            new = copy.deepcopy(before[ref])
            new.update(
                part="ARC_DEC8_VALUE_" + ref,
                reference="ARC_DEC8_" + ref,
                numeric_tokens=[str(value), "0", "0"],
            )
            after[new["reference"]] = new
        for ref, physical in verifier.ARTIFACTS.items():
            after[ref]["active"] = False
            for key, value in zip(
                ("positive_net", "negative_net", "positive_terminal", "negative_terminal"),
                physical,
            ):
                after[ref][key] = value
        record = {
            "status": "FRESH_2335_NUMERIC_MODELS_PREPARED_REQUIRES_208_ROW_CE_PROOF",
            "source_sha256": verifier.SOURCE_SHA256,
            "source_original_ce_sha256": verifier.ORIGINAL_CE_SHA256,
            "expected_final_defined_rlc_count": 208,
            "expected_final_active_rlc_count": 193,
            "expected_final_inactive_rlc_count": 15,
            "source_files_preserved": True,
            "derivative_project": "C:/Native/runs/r8abcdef012345/p.siw",
            "derivative_sha256": "a" * 64,
            "final_active_rlcs": sorted(
                row["part"] + " " + ref for ref, row in after.items() if row["active"]
            ),
        }
        for key in (
            "solver_started",
            "board_pass",
            "geometry_healed",
            "numeric_resistance_readback_verified",
            "native_disjoint_flag_waiver_used",
            "add_extra_series_resistance_after_extraction",
        ):
            record[key] = False
        return before, after, record

    def test_exact208193proof_allows_only_source_qualified_connector_resolution(self):
        result = verifier.verify_rows(*self.fixture())
        self.assertEqual(result["active_rlc_count"], 193)
        self.assertTrue(result["other184_original_rows_fully_identical"])
        self.assertEqual(
            result["connector_rows_with_native_resolved_binding_change"],
            ["CN1", "CN2", "CN3", "RJ1"],
        )
        self.assertFalse(result["board_pass"])
        self.assertFalse(result["network_extraction_or_timing_verified"])

    def test_value_pad_or_unrelated_row_drift_is_not_accepted(self):
        for mode in ("value", "pad", "other", "C3"):
            before, after, record = self.fixture()
            if mode == "value":
                after["ARC_DEC8_R91"]["numeric_tokens"][0] = "68E-06"
            elif mode == "pad":
                after["ARC_DEC8_R93"]["positive_terminal"] = "1(R93)"
            elif mode == "other":
                after["R28"]["numeric_tokens"][0] = "150"
            else:
                after["C3"]["active"] = False
                after["CN4_0"]["active"] = True
            with self.assertRaises(ValueError):
                verifier.verify_rows(before, after, record)

    def test_actual_ironpython_loads_reader_and_proof_definitions(self):
        ipy = pathlib.Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.is_file():
            self.skipTest("Actual Ansys IronPython unavailable")
        code = (
            "p="
            + repr(str(pathlib.Path(verifier.__file__).resolve()))
            + ";n={};exec(compile(open(p,'rb').read(),p,'exec'),n);"
            + "r=n['load_reader']()['parse_ce'](open("
            + repr(str(CE))
            + ",'rb').read());"
            + "assert len(r)==199;print('PASS')"
        )
        result = subprocess.run([str(ipy), "-c", code], check=True, capture_output=True, text=True)
        self.assertIn("PASS", result.stdout)


if __name__ == "__main__":
    unittest.main()
