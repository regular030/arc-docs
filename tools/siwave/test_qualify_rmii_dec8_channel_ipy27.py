"""Portable qualifier preserves model/custody gates and runs under real IP2.7."""

import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import qualify_rmii_dec8_channel as cpython
import qualify_rmii_dec8_channel_ipy27 as portable
import verify_connector_cleanup_ipy27_dec8 as comparator
from test_aedt_run_rmii_dec8 import fixture as channel_fixture
from test_aedt_run_rmii_dec8 import touchstone
from test_verify_connector_cleanup_ipy27_dec8 import SOURCE
from test_verify_connector_cleanup_ipy27_dec8 import fixture as ce_fixture

BASE = Path(__file__).resolve().parents[2]
RAW = BASE / "hardware/motherboard/simulation/runs/dec8-model-proof-ce66652b95"
CLEAN = (
    BASE
    / "hardware/motherboard/simulation/runs/dec8-connector-ce-reconstruction-81091364292d"
    / "reconstructed-cleaned-dec8.ce"
)
PROOF = BASE / "hardware/motherboard/simulation/rmii-resistor-readback-2026-12-08.json"


class PortableQualificationTests(unittest.TestCase):
    def test_pure_guards_match_cpython_for_current18ports_and_control_wiring(self):
        mf, text = channel_fixture()
        n = portable.network_facts(touchstone(mf))
        self.assertEqual(n, cpython.network_facts(touchstone(mf)))
        self.assertEqual(portable.netlist_facts(text, n), cpython.netlist_facts(text, n))
        with self.assertRaises(ValueError):
            portable.netlist_facts(text.replace("pin_name=73", "pin_name=128"), n)

    def test_actual_ip2_qualifies_eight_asset_fixture_without_com(self):
        if not all(p.exists() for p in (SOURCE, CLEAN, PROOF)):
            self.skipTest("Private model proof fixtures unavailable")
        ipy = Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.exists():
            self.skipTest("Ansys IronPython unavailable")
        mf, text = channel_fixture()
        _, _, before, after, record = ce_fixture()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "runs" / portable.SOURCE_RUN
            designer = root / "p.siwaveresults/Designer"
            designer.mkdir(parents=True)
            roles = {
                "sp": "p.siwaveresults/Designer/current.sp",
                "s18p": "p.siwaveresults/Designer/current.s18p",
                "cfg": "p.siwaveresults/0000_Siwizard_Sim/current.cfg",
                "original_ce": "original-dec8.ce",
                "precleanup_ce": "precleanup-dec8.ce",
                "prep": "rmii-dec8-preparation.json",
                "ce": "cleaned-dec8.ce",
                "cleanup": "rmii-dec8-connector-cleanup.json",
            }
            for role, old in [
                ("original_ce", "original-dec8.ce"),
                ("precleanup_ce", "corrected-dec8.ce"),
                ("prep", "rmii-dec8-preparation.json"),
            ]:
                (root / roles[role]).write_bytes((RAW / old).read_bytes())
            (root / roles["ce"]).write_bytes(CLEAN.read_bytes())
            record.update(derivative_project=str(root / "p.siw"), derivative_sha256="b" * 64)
            (root / roles["cleanup"]).write_text(json.dumps(record))
            network = str(root / roles["s18p"]).replace("\\", "/")
            (root / roles["sp"]).write_text(text.replace("C:/Fixture/r9.s18p", network))
            (root / roles["s18p"]).write_text(touchstone(mf))
            cfg = root / roles["cfg"]
            cfg.parent.mkdir()
            cfg.write_text("Synthetic settings fixture only")
            out = root / "qualified.json"

            def path(p):
                return str(p).replace("\\", "/")

            patched = hashlib.sha256((root / roles["cleanup"]).read_bytes()).hexdigest()
            # Only this test fixture substitutes its synthetic record hash. Production
            # source remains hard-pinned to the real observed617c native record.
            code = (
                "n={};p="
                + repr(path(Path(portable.__file__).resolve()))
                + ";exec(compile(open(p).read(),p,'exec'),n);n['PINNED']['cleanup']="
                + repr(patched)
                + ";n['qualify']("
                + ",".join(
                    repr(path(p)) for p in [root, PROOF, Path(comparator.__file__).resolve(), out]
                )
                + ",roles="
                + repr(roles)
                + ")"
            )
            result = subprocess.run(
                [str(ipy), "-c", code], check=True, capture_output=True, text=True
            )
            self.assertIn("FRESH193_CHANNEL_QUALIFIED_NO_TRANSIENT", result.stdout)
            manifest = json.loads(out.read_text())
            self.assertEqual(manifest["active_rlc_count"], 193)
            self.assertEqual(len(manifest["source_files"]), 8)
            self.assertTrue(manifest["independent_local_download_verification_pending"])
            self.assertFalse(manifest["board_pass"])
            bad = dict(record, derivative_project="C:/wrong/runs/r8" + "f" * 12 + "/p.siw")
            (root / roles["cleanup"]).write_text(json.dumps(bad))
            with mock.patch.dict(
                portable.PINNED,
                cleanup=hashlib.sha256((root / roles["cleanup"]).read_bytes()).hexdigest(),
            ):
                with self.assertRaisesRegex(ValueError, "Cleanup identity"):
                    portable.qualify(
                        str(root),
                        str(PROOF),
                        str(Path(comparator.__file__).resolve()),
                        str(root / "bad.json"),
                        roles,
                    )


if __name__ == "__main__":
    unittest.main()
