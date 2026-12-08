"""Fresh result-context and flagged-multiset parsing, not synthetic SI results."""

import hashlib
import json
import pathlib
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import review_mdi_0620_results as m


def fixture():
    rows = [",".join(m.READER["HEADER"])]
    native = ['UNIT "ohm"']
    for suffix, y in (("P", 2.0), ("N", 2.4064)):
        rows.append(
            "Warning,KETH_TX_" + suffix + ",top_layer,1," + str(y) + ",4," + str(y) + ",116,16"
        )
        tag = "DP" if suffix == "P" else "DN"
        native.append(
            "0 .001 "
            + str(y / 1000)
            + ' "top_layer" .004 '
            + str(y / 1000)
            + ' "top_layer" 2 116 KETH_TX_'
            + suffix
            + " None "
            + tag
        )
    return "\n".join(rows), "\n".join(native), "<table><tr><td>fresh</td></tr></table>"


class FreshResultTests(unittest.TestCase):
    def test_both_legs_tagged_and_long_sections_are_not_full_profile(self):
        result = m.summarize(*fixture())
        self.assertEqual(result["csv"]["flagged_leg_records"], 2)
        self.assertTrue(
            result["DP_DN_match"]["differential_and_flagged_csv_are_same_record_multiset"]
        )
        self.assertEqual(result["DP_DN_match"]["differential_tag_counts"], {"DP": 1, "DN": 1})
        self.assertEqual(len(result["long_KETH_positive_leg_flagged_sections_mm_at_least1"]), 1)
        self.assertFalse(result["complete_normal_and_flagged_profile"])
        self.assertEqual(result["source_mapped_internal_TX_positive_leg_current_matches"], [])

    def test_wrong_differential_suffix_or_value_is_not_silently_matched(self):
        csv, native, html = fixture()
        with self.assertRaises(ValueError):
            m.summarize(csv, native.replace("None DN", "None DP"), html)
        with self.assertRaises(ValueError):
            m.summarize(csv, native.replace(" 116 ", " 117 "), html)

    def test_end_to_end_new_context_hashes_and_exclusive_output(self):
        csv, native, html = fixture()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "runs" / "z8c2709cdc9aa5"
            source = root.parent / "n88e66b1762e87" / "p.siw"
            source.parent.mkdir(parents=True)
            source.write_bytes(b"fresh pristine fixture")
            root.mkdir()
            project = root / "p.siw"
            project.write_bytes(b"fresh solved model fixture")
            prep = {
                "source_native_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "source_raw_odb_sha256": m.RAW_SHA,
                "source_compat_odb_sha256": m.COMPAT_SHA,
                "derivative_project": str(project),
                "source_native_preserved": True,
                "source_compat_preserved": True,
                "full_original_RLC_count": 199,
            }
            prep_path = root / "mdi-dec8-preparation.json"
            prep_path.write_text(json.dumps(prep))
            flags = source.parent / "d8g0620z-flags.csv"
            flags.write_text(csv)
            raw = root / "p.siwaveresults" / "0000_d8g0620z"
            raw.mkdir(parents=True)
            for name, text in (
                ("ImpedanceHotSpotz.txt", native),
                ("ImpedanceHotSpot.html", html),
                ("0000_d8g0620z.cfg", "fresh config"),
                ("SegmentsZ.txt", "raw"),
                ("Segments.txt", "raw"),
                ("Traces.txt", "raw"),
                ("StatisticsTraces.txt", "raw"),
            ):
                if name == "ImpedanceHotSpot.html":
                    (raw / name).write_bytes((text + "\u00a9").encode("cp1252"))
                else:
                    (raw / name).write_text(text)
            output = root / "new-review.json"
            config = {
                "project_file": str(project),
                "source_file": str(source),
                "project_sha256": hashlib.sha256(project.read_bytes()).hexdigest(),
                "preparation_sha256": hashlib.sha256(prep_path.read_bytes()).hexdigest(),
                "csv_file": str(flags),
                "output_json": str(output),
            }
            with patch.object(m, "SOURCE_SHA", prep["source_native_sha256"]):
                result = m.review(config)
                self.assertFalse(result["solver_called"])
                self.assertEqual(result["decoded_text_encodings"]["html"], "cp1252")
                self.assertFalse(result["board_pass"])
                with self.assertRaises(ValueError):
                    m.review(config)
            self.assertEqual(project.read_bytes(), b"fresh solved model fixture")
            config["project_sha256"] = "0" * 64
            with self.assertRaises(ValueError):
                m.review(config)

    def test_actual_IP2_loads_frozen_pure_parsers(self):
        ipy = pathlib.Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.is_file():
            self.skipTest("Actual Ansys IronPython unavailable")
        path = str(pathlib.Path(m.__file__).resolve())
        code = (
            "p=" + repr(path) + ";n={};exec(compile(open(p,'rb').read(),p,'exec'),n);print('PASS')"
        )
        out = subprocess.run([str(ipy), "-c", code], check=True, capture_output=True, text=True)
        self.assertIn("PASS", out.stdout)


if __name__ == "__main__":
    unittest.main()
