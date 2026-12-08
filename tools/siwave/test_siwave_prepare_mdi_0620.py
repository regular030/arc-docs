"""Fresh source-record/NC/model preservation gates; no simulated physics."""

import json
import pathlib
import subprocess
import unittest
from unittest.mock import patch

import siwave_prepare_mdi_0620 as m
import test_siwave_prepare_mdi_20261208 as previous

SOURCE = previous.SOURCE
OUTPUT = previous.OUTPUT


class FreshMdiTests(unittest.TestCase):
    def setUp(self):
        previous.Dec8MdiPreparationTests.setUp(self)
        self.doc.active_rlc.append("SourceConnector CN4")
        self.doc.pins[("CN4", "1")] = "GND"
        self.doc.pins[("CN4", "2")] = "LOGIC_5V"
        self.doc.pins[("CN4", "3")] = "DUMMY"
        self.doc.pins[("CN4", "4")] = "DUMMY"
        self.record_path = SOURCE.rsplit("/", 1)[0] + "/dec8-import-readiness.json"
        self.record = {
            "status": "PRISTINE_0620_IMPORT_VERIFIED_NO_SOLVE",
            "input_odb_sha256": m.RAW_SHA256,
            "cad_sha256": m.CAD_SHA256,
            "actual_import_archive_sha256": self.compat_hash,
            "source_sha256": self.source_hash,
            "project": SOURCE,
            "source_snapshot": {
                "active_circuit_elements": {"RLC": sorted(self.doc.active_rlc)},
                "fresh_original_RLC_count": 198,
            },
        }
        for target, key in ((m, "COMPAT_SHA256"), (m.MDI, "COMPAT_ODB_SHA256")):
            context = (
                patch.object(target, key, self.compat_hash)
                if target is m
                else patch.dict(target, {key: self.compat_hash})
            )
            context.start()
            self.addCleanup(context.stop)
        self.refresh_record()

    def refresh_record(self):
        self.fs.files[self.record_path] = json.dumps(self.record)
        self.config["import_record_sha256"] = self.fs.digest(self.record_path)

    def test_new_model_preserved_freshNC_checked_and_no_solver(self):
        active = self.doc.active_rlc[:]
        result = m.prepare(self.doc, self.fs, self.config)
        self.assertEqual(result["full_original_RLC_count"], 198)
        self.assertEqual(result["source_snapshot"]["unassigned_sentinel"]["raw_pin_count"], 82)
        self.assertEqual(self.doc.active_rlc, active)
        self.assertEqual(self.doc.mutations[0], "save_as")
        self.assertFalse(result["CN4_model_ignored_or_disabled"])
        self.assertFalse(result["solver_started"])

    def test_stale_import_header_or_changed_record_fails_before_save(self):
        self.record["input_odb_sha256"] = "0" * 64
        self.refresh_record()
        with self.assertRaisesRegex(RuntimeError, "actual qualified"):
            m.prepare(self.doc, self.fs, self.config)
        self.assertFalse(self.doc.mutations)
        self.record["input_odb_sha256"] = m.RAW_SHA256
        self.refresh_record()
        self.fs.files[self.record_path] += " "
        with self.assertRaisesRegex(RuntimeError, "record bytes changed"):
            m.prepare(self.doc, self.fs, self.config)
        self.assertFalse(self.doc.mutations)

    def test_changed_CN4_NC_identity_model_or_disjoint_is_not_waived(self):
        for kind in ("NC", "RLC", "disjoint"):
            with self.subTest(kind=kind):
                self.setUp()
                if kind == "NC":
                    self.doc.pins[("CN4", "5")] = self.doc.pins.pop(("CN4", "4"))
                elif kind == "RLC":
                    self.doc.active_rlc.pop()
                else:
                    self.doc.net_states["ETH_RX_N"] = True
                with self.assertRaises(RuntimeError):
                    m.prepare(self.doc, self.fs, self.config)
                self.assertFalse(self.doc.mutations)
                self.assertNotIn(OUTPUT, self.fs.directories)

    def test_actual_IP2_loads_frozen_embedded_MDI(self):
        ipy = pathlib.Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.exists():
            self.skipTest("Actual Ansys IronPython unavailable")
        path = str(pathlib.Path(m.__file__).resolve())
        code = (
            "p=" + repr(path) + ";n={};exec(compile(open(p,'rb').read(),p,'exec'),n);print('PASS')"
        )
        out = subprocess.run([str(ipy), "-c", code], check=True, capture_output=True, text=True)
        self.assertIn("PASS", out.stdout)


if __name__ == "__main__":
    unittest.main()
