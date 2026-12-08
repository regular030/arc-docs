"""Five-source transform guards and actual native loading/execution."""

import importlib
import subprocess
import tempfile
import unittest
from pathlib import Path

import aedt_prepare_rmii18_management as management
import aedt_run_rmii18_case as base
from test_aedt_run_rmii18_case import original


class ManagementPreparationTests(unittest.TestCase):
    def setUp(self):
        self.module = importlib.reload(management)
        self.helper = self.module.load_runner(str(Path(base.__file__).resolve()))
        self.cfg = {
            "case_stem": "r9m", "driver_resistance_ohm": 68,
            "network_path": "C:/Fixture/r9.s18p",
        }

    def test_five_candidates_only_and_all18_ports_preserved(self):
        text = self.module.transform(original(), 68)
        facts = self.module.verify_netlist(text, self.cfg)
        rows = self.helper["records"](text)
        self.assertEqual(len([r for r in rows if r.startswith("R_SER_")]), 5)
        self.assertEqual(len([r for r in rows if r.startswith("Vcnct")]), 13)
        self.assertEqual(facts["added_mac_source_resistors"], 5)
        self.assertFalse(facts["mdio_supply_bias_verified"])
        self.assertFalse(facts["reverse_mdio_or_turnaround_modelled"])
        self.assertEqual(facts["duration_s"], 8e-7)
        self.assertIn(".TRAN 1E-11 8E-07", text)
        self.assertEqual(
            next(r for r in rows if r.startswith("S1 ")),
            next(r for r in self.helper["records"](original()) if r.startswith("S1 ")),
        )

    def test_wrong_values_missing_candidate_and_parallel_short_rejected(self):
        text = self.module.transform(original(), 68)
        branch = "R_SER_MDIO n2 " + base.PORTS[4] + " 68"
        for bad in (
            text.replace(branch, ""), text.replace(branch, branch[:-2] + "47"),
            text + "Vcnct2 n2 " + base.PORTS[4] + " DC 0\n",
            text + branch + "\n",
        ):
            with self.assertRaises(ValueError):
                self.module.verify_netlist(bad, self.cfg)
        with self.assertRaises(ValueError):
            self.module.transform(original(), 47)

    def test_pins_models_modes_and_channel_remain_guarded(self):
        text = self.module.transform(original(), 68)
        for bad in (
            text.replace("pin_name=36", "pin_name=35", 1),
            text.replace("buffer_mode=__output__", "buffer_mode=__input__", 1),
            text.replace("S1 " + base.PORTS[0], "S1 WRONG"),
            text.replace("pkg_selector=2", "pkg_selector=0", 1),
        ):
            with self.assertRaises(ValueError):
                self.module.verify_netlist(bad, self.cfg)

    def test_changed_base_source_rejected_before_loading(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "changed.py"
            path.write_bytes(Path(base.__file__).read_bytes() + b"# changed\n")
            with self.assertRaisesRegex(ValueError, "frozen"):
                self.module.load_runner(str(path))

    def test_only800ns_case_and_both_native_report_contexts_are_explicit(self):
        text = self.module.transform(original(), 68)
        with self.assertRaises(ValueError):
            self.module.verify_netlist(text.replace("8E-07", "4E-07"), self.cfg)

        class Report:
            def CreateReport(self, *args):
                self.args = args

        report = Report()
        self.module.create_report(report, "diagnostic", base.PORTS + ["n3", "n4", "n5"])
        values = report.args[4][2]
        self.assertEqual(values[values.index("WE") + 2], "8E-07")
        self.assertEqual(values[values.index("WM") + 2], "8E-07")
        self.assertEqual(len(report.args[-2][-1]), 23)
        self.assertEqual(report.args[-2][-1][-2:], ["V(n1)", "V(n2)"])

    def test_native_ironpython_executes_five_source_transform(self):
        ipy = Path("C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
                   "commonfiles/IronPython/ipy64.exe")
        if not ipy.is_file():
            self.skipTest("Actual native interpreter unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            fixture = tmp / "source.sp"
            fixture.write_bytes(original().encode("utf-8"))
            script = tmp / "native.py"
            script.write_text(
                "ns={'__name__':'review'}\nexec(compile(open(%r,'rb').read(),%r,'exec'),ns)\n"
                "base=ns['load_runner'](%r)\n"
                "text=ns['transform'](open(%r,'rb').read().decode('utf-8'),68)\n"
                "facts=ns['verify_netlist'](text,%r)\n"
                "assert facts['added_mac_source_resistors']==5\n"
                "assert facts['duration_s']==8e-7\n"
                "class R(object):\n def CreateReport(self,*args): self.args=args\n"
                "report=R()\n"
                "ns['create_report'](report,'native',base['PORTS']+['n3','n4','n5'])\n"
                "assert report.args[4][2].count('8E-07')==2\n"
                "assert len(report.args[-2][-1])==23\nprint('FIVE_SOURCE_NATIVE_OK')\n"
                % (str(Path(management.__file__).resolve()),
                   str(Path(management.__file__).resolve()),
                   str(Path(base.__file__).resolve()), str(fixture), self.cfg)
            )
            result = subprocess.run([str(ipy), str(script)], capture_output=True,
                                    text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("FIVE_SOURCE_NATIVE_OK", result.stdout)


if __name__ == "__main__":
    unittest.main()
