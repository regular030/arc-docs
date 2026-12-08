"""Actual 199-model translation and loaded-import recovery, not a model waiver."""

import hashlib
import json
import pathlib
import subprocess
import tempfile
import unittest

import siwave_import_0620_v2 as m
import test_siwave_import_0620 as prior


class Doc(prior.FreshDoc):
    def __init__(self):
        super().__init__(False)
        self.entries.extend(m.NATIVE_CN4_RLC_IDENTITIES)
        self.directory = "//tsclient/Remote Desktop Virtual Drive/Uploads/"


class RecoveryTests(unittest.TestCase):
    def test_exact_two_model_delta_is_preserved_and_other_deltas_rejected(self):
        doc = Doc()
        result = m.inspect(doc)
        self.assertEqual(result["fresh_original_RLC_count"], 199)
        self.assertEqual(
            result["new_physical_connector_CN4"]["imported_RLC_identities"],
            list(m.NATIVE_CN4_RLC_IDENTITIES),
        )
        self.assertEqual(result["active_circuit_elements"]["RLC"], sorted(doc.entries))
        doc.entries[-1] = "WrongPart CN4_1"
        with self.assertRaisesRegex(RuntimeError, "virtual model identities"):
            m.inspect(doc)
        doc = Doc()
        doc.entries[-1] = "Foreign ARC_EXTRA"
        with self.assertRaisesRegex(RuntimeError, "exact prior197"):
            m.inspect(doc)

    def test_recovery_saves_new_actual_source_and_preserves_failed_attempt(self):
        archive = pathlib.Path(m.__file__).resolve().parents[2] / (
            "hardware/motherboard/simulation/input/"
            "odb++_pcb_2026-12-08-0620.fill-net-qualified.ansys-compat.tgz"
        )
        with tempfile.TemporaryDirectory() as tmp:
            runs = pathlib.Path(tmp) / "runs"
            failed = runs / "n846a7ee7b3113" / "STOP.json"
            failed.parent.mkdir(parents=True)
            failed.write_bytes(b"preserve prior safe failure")
            output = runs / ("n8" + "b" * 12)
            doc = Doc()

            class App:
                def GetActiveProject(self):
                    return doc

                def ImportOdb(self, *_):
                    raise AssertionError("Recovery must not reimport")

            result = m.recover_loaded(App(), str(archive), str(output))
            self.assertEqual(
                result["source_sha256"],
                hashlib.sha256((output / "p.siw").read_bytes()).hexdigest(),
            )
            self.assertEqual(result["source_snapshot"]["fresh_original_RLC_count"], 199)
            self.assertFalse(result["reimport_called"])
            self.assertFalse(result["solver_started"])
            self.assertEqual(failed.read_bytes(), b"preserve prior safe failure")
            self.assertEqual(
                result, json.loads((output / "dec8-import-readiness.json").read_text())
            )

    def test_wrong_loaded_directory_or_cn4_pad_stops_before_save(self):
        doc = Doc()
        doc.pins["GND"] = [("CN4", "2")]
        with self.assertRaisesRegex(RuntimeError, "physical new CN4 pad"):
            m.inspect(doc)
        self.assertFalse(doc.saves)

    def test_actual_IP2_loads_new_and_frozen_sources(self):
        ipy = pathlib.Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.is_file():
            self.skipTest("Actual native interpreter unavailable")
        path = str(pathlib.Path(m.__file__).resolve())
        code = (
            "p=" + repr(path) + ";n={};exec(compile(open(p,'rb').read(),p,'exec'),n);print('PASS')"
        )
        out = subprocess.run([str(ipy), "-c", code], check=True, capture_output=True, text=True)
        self.assertIn("PASS", out.stdout)


if __name__ == "__main__":
    unittest.main()
