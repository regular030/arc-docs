"""Current-source custody, new import activation and strict localZ0 guards."""

import hashlib
import json
import pathlib
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import siwave_import_2119 as importer
import siwave_prepare_mdi_2119 as mdi
import test_siwave_import_0620_v2 as import_fixture
import test_siwave_prepare_mdi_0620_v2 as mdi_fixture

ROOT = pathlib.Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / ("hardware/motherboard/simulation/input/"
                  "odb++_pcb_2026-12-08-2119.fill-net-qualified.ansys-compat.tgz")


class Doc(import_fixture.Doc):
    def __init__(self):
        super().__init__()
        self.pins.update((net, list(pins)) for net, pins in importer.MDI_PINS.items())


class Native2119Tests(unittest.TestCase):
    def test_exact_new_archive_import_mdi_pins_and_full199_preserved(self):
        doc = Doc()

        class App:
            active = None
            imported = []

            def GetActiveProject(self):
                return self.active

            def ImportOdb(self, path, option):
                self.imported.append((path, option))
                self.active = doc
                return None

        app = App()
        with tempfile.TemporaryDirectory() as temporary:
            output = pathlib.Path(temporary) / "runs" / ("n8" + "a" * 12)
            output.parent.mkdir()
            result = importer.prepare(app, str(ARCHIVE), str(output))
            self.assertEqual(len(app.imported), 1)
            self.assertEqual(hashlib.sha256(ARCHIVE.read_bytes()).hexdigest(),
                             importer.ARCHIVE_SHA256)
            self.assertEqual(result["status"], importer.STATUS)
            self.assertEqual(result["input_odb_sha256"], importer.RAW_SHA256)
            self.assertEqual(result["source_snapshot"]["fresh_original_RLC_count"], 199)
            self.assertEqual(len(result["source_snapshot"]["mdi_endpoints"]), 8)
            self.assertFalse(result["solver_started"])
            self.assertFalse(result["prior_0620_copper_reused"])
            self.assertEqual(result, json.loads((output / "dec8-import-readiness.json").read_text()))

    def test_wrong_mdi_pad_or_old_active_project_cannot_be_saved_as_new(self):
        doc = Doc()
        doc.pins["KETH_TX_P"] = [("RJ1", "3"), ("U10", "16")]
        with self.assertRaisesRegex(RuntimeError, "MDI physical pad map"):
            importer.inspect(doc)
        self.assertFalse(doc.saves)

        class App:
            def GetActiveProject(self):
                doc.name = "p"
                return doc

            def ImportOdb(self, *args):
                return None

        with self.assertRaisesRegex(RuntimeError, "new pcb step"):
            importer.ImportGuard(App()).ImportOdb("ignored", "")
        self.assertFalse(doc.saves)

    def test_actual_IP2_loads_both_frozen_dependency_chains(self):
        ipy = pathlib.Path("C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
                           "commonfiles/IronPython/ipy64.exe")
        if not ipy.exists():
            self.skipTest("Actual Ansys IronPython unavailable")
        code = ";".join("p=" + repr(str(pathlib.Path(module.__file__).resolve()))
                        + ";n={};exec(compile(open(p,'rb').read(),p,'exec'),n)"
                        for module in (importer, mdi)) + ";print('PASS')"
        result = subprocess.run([str(ipy), "-c", code], capture_output=True,
                                text=True, check=True)
        self.assertIn("PASS", result.stdout)


class Mdi2119Tests(unittest.TestCase):
    def setUp(self):
        old = mdi_fixture.FreshMdiTests()
        old.setUp()
        self.addCleanup(old.doCleanups)
        self.old, self.doc, self.fs, self.config = old, old.doc, old.fs, old.config
        self.record = old.record
        self.record.update(status=importer.STATUS, input_odb_sha256=mdi.RAW_SHA256,
                           cad_sha256=mdi.CAD_SHA256,
                           actual_import_archive_sha256=old.compat_hash)
        self.record_path = old.record_path
        for mapping, key in ((mdi.REVIEWED, "COMPAT_SHA256"),
                             (mdi.REVIEWED["MDI"], "COMPAT_ODB_SHA256")):
            p = patch.dict(mapping, {key: old.compat_hash})
            p.start()
            self.addCleanup(p.stop)
        self.refresh()

    def refresh(self):
        self.fs.files[self.record_path] = json.dumps(self.record)
        self.config["import_record_sha256"] = self.fs.digest(self.record_path)

    def test_current_record_all8false_and_new_copy_only_preserves199(self):
        result = mdi.prepare(self.doc, self.fs, self.config)
        self.assertEqual(result["source_revision"], "2026-12-08 21:19 export")
        self.assertEqual(result["full_original_RLC_count"], 199)
        self.assertEqual(result["source_snapshot"]["unassigned_sentinel"]["raw_pin_count"], 82)
        self.assertEqual(self.doc.mutations[0], "save_as")
        self.assertFalse(result["solver_started"])

    def test_old_source_status_or_disjoint_net_stops_before_save(self):
        self.record["status"] = "PRISTINE_0620_IMPORT_VERIFIED_NO_SOLVE"
        self.refresh()
        with self.assertRaisesRegex(RuntimeError, "qualified"):
            mdi.prepare(self.doc, self.fs, self.config)
        self.assertFalse(self.doc.mutations)
        self.record["status"] = importer.STATUS
        self.refresh()
        self.doc.net_states["KETH_RX_P"] = True
        with self.assertRaisesRegex(RuntimeError, "disjoint"):
            mdi.prepare(self.doc, self.fs, self.config)
        self.assertFalse(self.doc.mutations)


if __name__ == "__main__":
    unittest.main()
