import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import analyze_rmii_dec8_ipy27 as reader


class PortableReaderGuards(unittest.TestCase):
    def test_voltage_units_exact_columns_and_complete_time_window(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "wave.csv"
            original = '"Time [ns]","V(pad) [V]","V(control) [mV]"\n0,0,0\n400,3.3,1000\n800,0,0\n'
            path.write_text(original)
            time, waves, facts = reader.read_table(str(path), ["pad", "control"])
            for actual, expected in zip(time, [0, 400e-9, 800e-9]):
                self.assertAlmostEqual(actual, expected, delta=1e-21)
            self.assertEqual(waves["control"], [0, 1, 0])
            self.assertEqual(facts["sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
            for changed in (
                original.replace("800,", "400,"),
                original.replace("800,", "400.1,"),
                original.replace("400,3.3", "400,nan"),
                original.replace("[mV]", "[mA]"),
                original.replace('"V(control) [mV]"', '"V(pad) [V]"'),
            ):
                path.write_text(changed)
                with self.assertRaises(ValueError):
                    reader.read_table(str(path), ["pad", "control"])

    def test_wrong_current_source_or_manifest_stops_before_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "out.json"
            with self.assertRaisesRegex(ValueError, "Wrong current source"):
                reader.run(str(root), str(root), str(output))
            source = root / "r89bede8489ceb"
            source.mkdir()
            (source / "dec8-channel-qualification.json").write_text(json.dumps({}))
            with self.assertRaisesRegex(ValueError, "qualified manifest"):
                reader.run(str(root), str(source), str(output))
            self.assertFalse(output.exists())

    def test_actual_ironpython_csv_unicode_units_and_window_guard(self):
        ipy = Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/"
            "common/commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.exists():
            self.skipTest("Ansys IronPython unavailable")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "wave.csv"
            path.write_text(
                '"Time [ns]","V(pad) [V]","V(ctrl) [mV]"\n0,0,0\n400,3.3,1000\n800,0,0\n'
            )
            module_path = str(Path(reader.__file__).resolve()).replace("\\", "/")
            csv_path = str(path).replace("\\", "/")
            code = (
                "n={};p=" + repr(module_path) + ";exec(compile(open(p).read(),p,'exec'),n);"
                "t,w,f=n['read_table'](" + repr(csv_path) + ",['pad','ctrl']);"
                "assert w['ctrl']==[0,1,0];assert abs(t[-1]-8e-7)<1e-15;"
                "e=n['edge_in_window'](t,w['pad'],0,True,5e-7);"
                "assert e['unique_midpoint'];print('IP27_CSV_AND_EDGE_PASS')"
            )
            run = subprocess.run(
                [str(ipy), "-c", code], check=True, capture_output=True, text=True
            )
            self.assertIn("IP27_CSV_AND_EDGE_PASS", run.stdout)


if __name__ == "__main__":
    unittest.main()
