"""Fresh-source identity/CN4 adaptation; no native solver or copper operations."""

import hashlib
import json
import pathlib
import subprocess
import tempfile
import unittest

import siwave_import_0620 as m
from test_siwave_import_dec8 import Doc


class FreshDoc(Doc):
    def __init__(self, include_cn4=True):
        super().__init__()
        self.entries = ["OriginalPart " + ref for ref in m.BASELINE_IMPORTED_REFS]
        if include_cn4:
            self.entries.append("SM02B-SRSS-TB_CN4 CN4")
        self.pins["GND"] = [("CN4", "1")]
        self.pins["LOGIC_5V"] = [("CN4", "2")]
        self.name, self.directory, self.saves = "pcb", "unsaved", []

    def GetName(self):
        return self.name

    def GetFileDir(self):
        return self.directory

    def ScrSaveProjectAs(self, stem):
        self.name, self.directory = "p", str(pathlib.Path(stem).parent)
        self.saves.append(stem)
        pathlib.Path(stem + ".siw").write_bytes(b"new 0620 native source fixture")
        return True


class FreshImportTests(unittest.TestCase):
    def test_cn4_model_preserved_and_reported_in_full_census(self):
        doc = FreshDoc()
        before = doc.entries[:]
        result = m.inspect(doc)
        self.assertEqual(result["fresh_original_RLC_count"], 198)
        self.assertEqual(result["active_circuit_elements"]["RLC"], sorted(before))
        self.assertEqual(doc.entries, before)
        self.assertTrue(result["new_physical_connector_CN4"]["imported_RLC_present"])
        self.assertFalse(
            result["new_physical_connector_CN4"]["numeric_or_component_model_qualification"]
        )

    def test_physical_connector_does_not_require_a_fictitious_rlc(self):
        result = m.inspect(FreshDoc(False))
        self.assertEqual(result["fresh_original_RLC_count"], 197)
        self.assertFalse(result["new_physical_connector_CN4"]["imported_RLC_present"])

    def test_unexpected_missing_duplicate_or_wrong_cn4_pad_rejects(self):
        for kind in ("extra", "missing", "duplicate", "pad"):
            doc = FreshDoc()
            if kind == "extra":
                doc.entries.append("Artificial ARC_FOREIGN")
            elif kind == "missing":
                doc.entries.pop(0)
            elif kind == "duplicate":
                doc.entries.append("Other CN4")
            else:
                doc.pins["LOGIC_5V"] = [("CN4", "1")]
            with self.assertRaises(RuntimeError):
                m.inspect(doc)
            self.assertFalse(doc.saves)

    def test_fresh_archive_save_and_provenance_not_old_native_hash(self):
        archive = pathlib.Path(m.__file__).resolve().parents[2] / (
            "hardware/motherboard/simulation/input/"
            "odb++_pcb_2026-12-08-0620.fill-net-qualified.ansys-compat.tgz"
        )
        with tempfile.TemporaryDirectory() as tmp:
            output = pathlib.Path(tmp) / "runs" / ("n8" + "a" * 12)
            output.parent.mkdir()
            doc = FreshDoc()

            class App:
                active = None

                def GetActiveProject(self):
                    return self.active

                def ImportOdb(self, path, option):
                    self.active = doc
                    return None

            record = m.prepare(App(), str(archive), str(output))
            self.assertEqual(
                record["source_sha256"],
                hashlib.sha256((output / "p.siw").read_bytes()).hexdigest(),
            )
            self.assertEqual(record["actual_import_archive_sha256"], m.ARCHIVE_SHA256)
            self.assertEqual(record["input_odb_sha256"], m.RAW_SHA256)
            self.assertEqual(record["source_snapshot"]["fresh_original_RLC_count"], 198)
            self.assertNotIn("known_orphan_clock_via_mm", record)
            self.assertFalse(record["solver_started"])
            saved = json.loads((output / "dec8-import-readiness.json").read_text())
            self.assertEqual(record, saved)

    def test_real_ironpython_loads_both_native_and_embedded_source(self):
        ipy = pathlib.Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.is_file():
            self.skipTest("Actual Ansys IronPython unavailable")
        path = str(pathlib.Path(m.__file__).resolve())
        code = (
            "p="
            + repr(path)
            + ";n={'__name__':'actual_ip2'};"
            "exec(compile(open(p,'rb').read(),p,'exec'),n);print('PASS')"
        )
        result = subprocess.run([str(ipy), "-c", code], capture_output=True, text=True, check=True)
        self.assertIn("PASS", result.stdout)


if __name__ == "__main__":
    unittest.main()
