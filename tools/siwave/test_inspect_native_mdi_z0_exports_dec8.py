"""Actual IronPython portability plus bounded CSV/HTML/path inspection guards."""

import subprocess
import tempfile
import unittest
from pathlib import Path

import inspect_native_mdi_z0_exports_dec8 as native


def sample():
    return (
        ",".join(native.HEADER)
        + "\r\n"
        + (
            '"Violation","ETH_TX_N","top_layer","20.32","-179.087",'
            '"20.32","-178.960","232.3","132.3"\r\n'
        )
    )


class NativeZ0InspectionTests(unittest.TestCase):
    def test_csv_quotes_and_finite_coordinates_flagged_only(self):
        result = native.inspect_csv(sample())
        self.assertEqual(result["flagged_leg_records"], 1)
        self.assertEqual(result["records"][0]["start_mm"], [20.32, -179.087])
        self.assertFalse(result["complete_segment_profile"])
        self.assertEqual(native.csv_rows('a,"b,c","d""e"\r\n'), [["a", "b,c", 'd"e']])
        for old, new in (("232.3", "nan"), ("ETH_TX_N", "OLD_NET"), ("132.3", "0")):
            with self.assertRaises(ValueError):
                native.inspect_csv(sample().replace(old, new))

    def test_html_tables_and_relative_asset_scope(self):
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / "report.htm"
            (Path(root) / "plot.png").write_bytes(b"image fixture")
            result = native.inspect_html(
                "<table><tr><th>Net</th><th>Z</th></tr><tr><td>ETH_TX_N</td>"
                '<td>232.3&nbsp;ohm</td></tr></table><img src="plot.png">'
                '<img src="../outside.png"><a href="https://example.com">x</a>',
                str(file),
                root,
            )
            self.assertEqual(result["tables"][0][1], ["ETH_TX_N", "232.3 ohm"])
            self.assertTrue(any(r.get("scope_rejected") for r in result["linked_assets"]))
            self.assertTrue(any(r.get("bytes") == 13 for r in result["linked_assets"]))
            nested = native.inspect_html(
                "<table><tr><td>layout<table><tr><th>Net</th><th>Z</th></tr>"
                "<tr><td>ETH_RX_P</td><td>66.4</td></tr></table></td></tr></table>",
                str(file),
                root,
            )
            self.assertIn([["Net", "Z"], ["ETH_RX_P", "66.4"]], nested["tables"])
            with self.assertRaisesRegex(ValueError, "incomplete table"):
                native.inspect_html("<table><tr><td>still exporting", str(file), root)

    def test_inspection_preserves_native_project_and_refuses_overwrite_or_escape(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary) / native.PROJECT_TAIL.lstrip("/")
            project.parent.mkdir(parents=True)
            project.write_bytes(b"native fixture unchanged")
            export = project.parent / "exports"
            export.mkdir()
            csv = export / "flagged.csv"
            csv.write_bytes(sample().encode())
            output = export / "inspection.json"
            cfg = {
                "project_file": str(project),
                "export_root": str(export),
                "csv_file": str(csv),
                "output_json": str(output),
            }
            result = native.inspect_exports(cfg)
            self.assertTrue(result["native_project_preserved_by_this_inspection"])
            self.assertFalse(result["board_pass"])
            self.assertEqual(project.read_bytes(), b"native fixture unchanged")
            with self.assertRaises(ValueError):
                native.inspect_exports(cfg)
            with self.assertRaises(ValueError):
                native.contained(str(export / ".." / "outside.csv"), str(export))

    def test_real_ironpython_executes_csv_and_html_parsers(self):
        ipy = Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.exists():
            self.skipTest("Ansys IronPython absent")
        with tempfile.TemporaryDirectory() as root:
            csv = Path(root) / "sample.csv"
            csv.write_bytes(sample().encode("ascii"))
            module = str(Path(native.__file__).resolve()).replace("\\", "/")
            code = (
                "n={};p=" + repr(module) + ';exec(compile(open(p).read(),p,"exec"),n);'
                'r=n["inspect_csv"](open(' + repr(str(csv)) + ").read());"
                'assert r["flagged_leg_records"]==1;'
                'h=n["Tables"]();h.feed("<table><tr><td>x</td></tr></table>");'
                'assert h.tables==[[["x"]]];print("IP27_PASS")'
            )
            result = subprocess.run(
                [str(ipy), "-c", code], capture_output=True, check=True, text=True
            )
            self.assertIn("IP27_PASS", result.stdout)

    def test_native_text_schema_peek_is_bounded_and_not_a_numeric_claim(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary) / native.PROJECT_TAIL.lstrip("/")
            project.parent.mkdir(parents=True)
            project.write_bytes(b"preserved project")
            source = project.parent / "SegmentsZ.txt"
            source.write_text("Unknown native header\n1 2 3 4\n", encoding="utf-8")
            cfg = {
                "project_file": str(project),
                "export_root": str(project.parent),
                "native_text_files": [str(source)],
            }
            value = native.inspect_exports(cfg)
            candidate = value["native_text_candidates"][0]
            self.assertEqual(candidate["line_count"], 2)
            self.assertEqual(candidate["first20lines"], ["Unknown native header", "1 2 3 4"])
            self.assertFalse(candidate["numeric_column_meanings_verified"])
            self.assertFalse(value["complete_numeric_profile_available"])
            cfg["native_text_files"] = [str(source), str(source)]
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                native.inspect_exports(cfg)
            cfg["native_text_files"] = [str(project.parent / "library.ibs")]
            with self.assertRaisesRegex(ValueError, "Only explicit native text"):
                native.inspect_exports(cfg)


if __name__ == "__main__":
    unittest.main()
