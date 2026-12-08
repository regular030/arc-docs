"""Four connector active-state changes only; preserved geometry and real C3."""

import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import siwave_disable_connector_artifacts_dec8 as cleanup
import test_siwave_prepare_rmii_20261208 as fixture


class ConnectorCleanupTests(unittest.TestCase):
    def run_fixture(self, mutate=None):
        doc, prep = fixture.Dec8RmiiTests().run_fake()
        for i, (ref, part, kind, value, pnet, nnet, ppin, npin) in enumerate(cleanup.ARTIFACTS):
            del doc.active_models["X" + str(i)]
            doc.active_models[ref] = part
            doc.part_by_ref[ref] = part
            doc.pair[ref] = (pnet, nnet)
            doc.pins.setdefault(pnet, []).append((ref, ppin))
            doc.pins.setdefault(nnet, []).append((ref, npin))
        del doc.active_models["X4"]
        doc.active_models["C3"] = "1808B102K302NT"
        prep["final_active_rlcs"] = sorted(p + " " + r for r, p in doc.active_models.items())
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "runs"
            source = root / "r8d907be318aa5" / "p.siw"
            source.parent.mkdir(parents=True)
            source.write_bytes(b"preserved precursor")
            pristine = root / "n8fabec480bf3c" / "p.siw"
            pristine.parent.mkdir()
            pristine.write_bytes(b"pristine")
            before_hash = hashlib.sha256(pristine.read_bytes()).hexdigest()
            prep["source_sha256"] = before_hash
            pp = source.parent / "prep.json"
            pp.write_text(json.dumps(prep))
            ce = source.parent / "prior.ce"
            ce.write_bytes(b"reviewed proof fixture")
            doc.directory = str(source.parent)
            doc.flagged = set()
            doc.calls = []
            cfg = {
                "source_file": str(source),
                "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "output_dir": str(root / ("r8" + "c" * 12)),
                "preparation_file": str(pp),
                "corrected_ce_file": str(ce),
            }
            if mutate:
                mutate(doc, cfg)
            with (
                mock.patch.object(cleanup, "PRISTINE_SHA256", before_hash),
                mock.patch.object(
                    cleanup, "PREP_SHA256", hashlib.sha256(pp.read_bytes()).hexdigest()
                ),
                mock.patch.object(
                    cleanup, "CE_SHA256", hashlib.sha256(ce.read_bytes()).hexdigest()
                ),
            ):
                result = cleanup.prepare(fixture.App(doc), cfg, fixture.Text)
            self.assertEqual(source.read_bytes(), b"preserved precursor")
            self.assertEqual(pristine.read_bytes(), b"pristine")
            return doc, result

    def test_four_only_disabled_after_saveas_c3_remains(self):
        doc, result = self.run_fixture()
        self.assertEqual(doc.calls[0][0], "SaveAs")
        self.assertEqual(
            [x[1] for x in doc.calls if x[0] == "Deactivate"], ["CN1", "CN2", "CN3", "RJ1"]
        )
        self.assertIn("C3", doc.active_models)
        self.assertEqual(len(doc.active_models), 193)
        self.assertFalse(result["numeric_readback_verified_after_cleanup"])
        self.assertFalse(result["solver_started"])
        self.assertTrue(result["source_files_preserved"])

    def test_wrong_artifact_part_or_terminal_fails_before_saveas(self):
        for mode in ("part", "terminal"):
            holder = []

            def mutate(doc, cfg):
                holder.append(doc)
                if mode == "part":
                    doc.active_models["CN3"] = "OTHER"
                else:
                    doc.pair["RJ1"] = ("KETH_TX_N", "ETH_SHIELD")

            with self.assertRaises(RuntimeError):
                self.run_fixture(mutate)
            self.assertEqual(holder[0].calls, [])

    def test_actual_ironpython_compiles(self):
        ipy = Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.exists():
            self.skipTest("Ansys IronPython not installed")
        p = str(Path(cleanup.__file__).resolve()).replace("\\", "/")
        subprocess.run(
            [str(ipy), "-c", "p=" + repr(p) + ";compile(open(p).read(),p,'exec')"],
            check=True,
            capture_output=True,
        )


if __name__ == "__main__":
    unittest.main()
