"""Guard the one reverse active-pin diagnostic under CPython and native IP2.7."""

import importlib
import subprocess
import tempfile
import unittest
from pathlib import Path

import aedt_prepare_rmii18_management as management
import aedt_prepare_rmii18_mdio_reverse as reverse
import aedt_run_rmii18_case as base
from test_aedt_run_rmii18_case import original


def fixture():
    text = original().replace(
        "b_io8_2 a b n2 x c d e f ",
        "b_io8_2 unc2_1 unc2_2 n2 eyesrc_driver1 unc2_4 unc2_5 unc2_6 unc2_7 ",
    ).replace(
        "b_io8_11 a b n11 x c d e f ",
        "b_io8_11 unc11_1 unc11_2 n11 unc11_3 unc11_4 unc11_5 unc11_6 unc11_7 ",
    )
    return text + (
        "AEYEPROBE11 n11 COMPONENT=EYE_PROBE SOURCE_NAME=AEYESOURCEEYESRC1\n"
    )


class MdioReverseTests(unittest.TestCase):
    def setUp(self):
        self.module = importlib.reload(reverse)
        self.core = self.module.load_runner(str(Path(management.__file__).resolve()),
                                           str(Path(base.__file__).resolve()))
        self.config = {"case_stem": "r9q", "driver_resistance_ohm": 68,
                       "network_path": "C:/Fixture/r9.s18p"}

    def test_exact_roles_control_probe_and_other16buffers_unchanged(self):
        text = self.module.transform(fixture(), 68)
        facts = self.module.verify_netlist(text, self.config)
        self.assertEqual(facts["management_direction"], "PHY_TO_MAC_ACTIVE_PUSH_PULL_ONLY")
        self.assertTrue(facts["mdio_reverse_active_output_modelled"])
        self.assertFalse(facts["mdio_turnaround_modelled"])
        self.assertFalse(facts["mdio_supply_bias_verified"])
        self.assertEqual(facts["duration_s"], 8e-7)
        buffers = [r for r in self.core["records"](text) if r.startswith("b_io8_")]
        self.assertIn("n2 unc2_3 ", buffers[1])
        self.assertEqual(self.core["fields"](buffers[1])["buffer_mode"], "__input__")
        self.assertIn("n11 eyesrc_driver1 ", buffers[10])
        self.assertEqual(self.core["fields"](buffers[10])["buffer_mode"], "__output__")
        self.assertEqual(self.core["fields"](buffers[1])["pin_name"], "36")
        self.assertEqual(self.core["fields"](buffers[10])["pin_name"], "12")
        restored = self.module.switch_mdio(text, restore=True)
        self.assertEqual(restored, self.module._MANAGEMENT["transform"](fixture(), 68))
        self.assertEqual(len([r for r in self.core["records"](text) if r.startswith("R_SER_")]), 5)

    def test_wrong_pin_dual_driver_wrong_control_and_probe_are_rejected(self):
        text = self.module.transform(fixture(), 68)
        for bad in (
            text.replace("pin_name=12", "pin_name=13", 1),
            text.replace("n2 unc2_3", "n2 eyesrc_driver1", 1),
            text.replace("n11 eyesrc_driver1", "n11 unc11_3", 1),
            text.replace("AEYEPROBE11 n2", "AEYEPROBE11 n11"),
        ):
            with self.assertRaises(ValueError):
                self.module.verify_netlist(bad, self.config)

    def test_missing_or_duplicate_probe_and_unexpected_buffer_stop(self):
        for bad in (original(), fixture() + fixture().splitlines()[-1] + "\n",
                    fixture().replace("b_io8_11 ", "b_io8_19 ", 1)):
            with self.assertRaises(ValueError):
                self.module.transform(bad, 68)

    def test_actual_downloaded_r9_multiline_source_transform_is_guarded(self):
        root = Path(__file__).resolve().parents[2]
        source = root / (
            "hardware/motherboard/simulation/runs/rmii-r9-downloaded-20261207T2037/"
            "p.siwaveresults/Designer/r9.sp"
        )
        if not source.is_file():
            self.skipTest("Actual downloaded source unavailable")
        text = source.read_bytes().decode("utf-8-sig")
        self.assertEqual(base.sha256(source), base.SP_SHA256)
        cfg = dict(self.config)
        model = next(r for r in base.records(text) if r.lower().startswith(".model modelts "))
        cfg["network_path"] = base.fields(model)["tstonefile"]
        result = self.module.transform(text, 68)
        self.module.verify_netlist(result, cfg)
        self.assertEqual(self.module.switch_mdio(result, restore=True),
                         self.module._MANAGEMENT["transform"](text, 68))

    def test_native_ironpython_executes_reverse_transform_and_inverse_guards(self):
        ipy = Path("C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
                   "commonfiles/IronPython/ipy64.exe")
        if not ipy.is_file():
            self.skipTest("Actual native interpreter unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            source = tmp / "source.sp"
            source.write_bytes(fixture().replace("\n", "\r\n").encode())
            script = tmp / "native.py"
            script.write_text(
                "ns={'__name__':'review'}\nexec(compile(open(%r,'rb').read(),%r,'exec'),ns)\n"
                "core=ns['load_runner'](%r,%r)\n"
                "text=ns['transform'](open(%r,'rb').read().decode('utf-8'),68)\n"
                "facts=ns['verify_netlist'](text,%r)\n"
                "assert facts['mdio_reverse_active_output_modelled']\n"
                "assert not facts['mdio_turnaround_modelled']\nprint('REVERSE_NATIVE_OK')\n"
                % (str(Path(reverse.__file__).resolve()), str(Path(reverse.__file__).resolve()),
                   str(Path(management.__file__).resolve()), str(Path(base.__file__).resolve()),
                   str(source), self.config)
            )
            result = subprocess.run([str(ipy), str(script)], capture_output=True,
                                    text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("REVERSE_NATIVE_OK", result.stdout)


if __name__ == "__main__":
    unittest.main()
