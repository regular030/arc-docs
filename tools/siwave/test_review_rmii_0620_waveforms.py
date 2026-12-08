"""Revision/circuit/hash guards and unchanged reviewed math; no new SI result fixture."""

import ast
import pathlib
import subprocess
import tempfile
import unittest

import review_rmii_0620_waveforms as review


def context():
    root = pathlib.Path(__file__).resolve().parent
    return {"channel": str(root / "rmii_0620_channel.py"),
            "core": str(root / "aedt_run_rmii18_case.py"),
            "network_sha": "a" * 64, "original_sp_sha": "b" * 64}


class Completed0620Tests(unittest.TestCase):
    def test_math_functions_byte_equivalent_ast_after_context_changes(self):
        old = review.unpack(review.ANALYSIS_COMPRESSED, review.ANALYSIS_SHA)
        new = review.transform_context(old, True)
        names = {"_uncached_crossings", "pad_statistics", "edge_in_window", "settling",
                 "path_diagnostics", "clock_statistics", "crossings", "read_table"}
        def functions(text):
            return {n.name: ast.dump(n, include_attributes=False) for n in ast.parse(text).body
                    if isinstance(n, ast.FunctionDef) and n.name in names}
        self.assertEqual(functions(old), functions(new))
        n = review.definitions(context())
        self.assertEqual(n["MANIFEST_SHA"], review.MANIFEST_SHA)
        self.assertEqual(n["NETWORK_SHA"], "a" * 64)
        self.assertTrue(pathlib.Path(n["ADAPTER_FILE"]).is_absolute())

    def test_old_or_1454_source_rejected_without_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            new = pathlib.Path(temporary) / "out.json"
            for name in ("r89bede8489ceb", "z8962fbd6880e1", "n87f2679173cd1"):
                with self.assertRaisesRegex(ValueError, "Only actual0620"):
                    review.run(str(pathlib.Path(temporary) / "runs" / name),
                               context()["channel"], context()["core"], str(new))
            self.assertFalse(new.exists())

    def test_plot_specification_uses_observed_edge_windows_and_new_hashes(self):
        n = review.definitions(context(), True)
        ports, paths = [], {}
        for i, signal in enumerate(n["SIGNALS"]):
            driver, receiver = "padA" + str(i), "padB" + str(i)
            ports += [driver, receiver]
            paths[signal] = {"driver_board_side_node": driver, "receiver_pcb_pad_node": receiver,
                             "events": [
                                 {"direction": direction, "receiver": {"unique_midpoint": True},
                                  "control_midpoint_s": at}
                                 for direction, at in (("rising", 20e-9), ("falling", 40e-9))]}
        value = {"status": "ACTUAL_NATIVE_DEC8_NINE_PATH_800NS_CHARACTERIZATION_NO_ACCEPTANCE",
                 "case": "d8g", "qualification_manifest_sha256": review.MANIFEST_SHA,
                 "network_sha256": "a" * 64, "observed_duration_s": 8e-7,
                 "actual_maximum_step_s": 5e-11, "extra_aedt_resistance_ohm": 0,
                 "native_solver": {"simulation_succeeded": True, "fit_passive": True},
                 "board_pass": False, "timing_pass": False,
                 "exports": {k: {"sha256": v} for k, v in review.CSV_SHA.items()}, "paths": paths}
        specs = n["plot_specs"](value, ports)
        self.assertEqual(len(specs), 15)
        self.assertTrue(all(0 <= s["display_window_s"][0] < s["display_window_s"][1] <= 8e-7
                            for s in specs))
        value["exports"]["all_pads"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "CSV identity"):
            n["plot_specs"](value, ports)

    def test_actual_IP2_loads_both_immutable_definition_chains(self):
        ipy = pathlib.Path("C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
                           "commonfiles/IronPython/ipy64.exe")
        if not ipy.is_file():
            self.skipTest("Actual Ansys IronPython unavailable")
        path = str(pathlib.Path(review.__file__).resolve())
        c = repr(context())
        code = ("p=" + repr(path) + ";n={};exec(compile(open(p,'rb').read(),p,'exec'),n);"
                "n['definitions'](" + c + ");n['definitions'](" + c + ",True);print('PASS')")
        out = subprocess.run([str(ipy), "-c", code], check=True, capture_output=True, text=True)
        self.assertIn("PASS", out.stdout)


if __name__ == "__main__":
    unittest.main()
