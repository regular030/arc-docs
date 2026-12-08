"""CE framing, source census and empty terminal preservation regression."""

import pathlib
import subprocess
import unittest

import rmii_0620_ce as reader

ROOT = pathlib.Path(__file__).resolve().parents[2]
ACTUAL = ROOT / "hardware/motherboard/simulation/runs/dec8-model-proof-ce66652b95/original-dec8.ce"


class ReaderTests(unittest.TestCase):
    def test_actual_original_preserves_unresolved_connector_terminals(self):
        rows = reader.parse_ce(ACTUAL.read_bytes())
        self.assertEqual(len(rows), 197)
        self.assertEqual(rows["CN1"]["positive_terminal"], "")
        self.assertEqual(rows["R21"]["positive_terminal"], "2(R21)")
        self.assertEqual(rows["R21"]["kind"], "res")
        with self.assertRaisesRegex(ValueError, "199"):
            reader.require_original_inventory(rows, [r["part"] + " " + k for k, r in rows.items()])

    def test_wrong_units_or_duplicate_rows_fail_explicitly(self):
        data = ACTUAL.read_bytes()
        with self.assertRaisesRegex(ValueError, "units"):
            reader.parse_ce(data.replace(b"Resistance (ohms)", b"Resistance (milliohms)"))
        lines = data.splitlines()
        row = next(x for x in lines if b"\tR21\t" in x)
        with self.assertRaisesRegex(ValueError, "Duplicate CE reference"):
            reader.parse_ce(data.replace(row, row + b"\r\n" + row))

    def test_actual_ironpython_reads_real_ce(self):
        ipy = pathlib.Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.is_file():
            self.skipTest("Actual Ansys IronPython unavailable")
        code = (
            "p="
            + repr(str(pathlib.Path(reader.__file__).resolve()))
            + ";n={};exec(compile(open(p,'rb').read(),p,'exec'),n);"
            + "r=n['parse_ce'](open("
            + repr(str(ACTUAL))
            + ",'rb').read());"
            + "assert len(r)==197 and r['CN1']['positive_terminal']=='';print('PASS')"
        )
        result = subprocess.run([str(ipy), "-c", code], check=True, capture_output=True, text=True)
        self.assertIn("PASS", result.stdout)


if __name__ == "__main__":
    unittest.main()
