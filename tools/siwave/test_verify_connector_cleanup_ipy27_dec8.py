"""Exact-token portable proof, including real IronPython filesystem execution."""

import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import verify_connector_cleanup_ipy27_dec8 as portable

SOURCE = (
    Path(__file__).resolve().parents[2]
    / "hardware/motherboard/simulation/runs/dec8-model-proof-ce66652b95/corrected-dec8.ce"
)


def fixture():
    data = SOURCE.read_bytes()
    before = portable.parse(data)
    lines = []
    for line in data.decode("utf-8-sig").splitlines(True):
        cells = line.rstrip("\r\n").split("\t")
        if len(cells) == 13 and cells[4] in portable.TARGETS:
            cells[1] = "NO"
            tail = "\r\n" if line.endswith("\r\n") else "\n"
            line = "\t".join(cells) + tail
        lines.append(line)
    cleaned = "".join(lines).encode()
    after = portable.parse(cleaned)
    r = {
        "status": "CONNECTOR_ARTIFACT_MODELS_DISABLED_REQUIRES_193_ACTIVE_CE_READBACK",
        "source_ce_sha256": portable.SOURCE_SHA256,
        "source_preparation_sha256": portable.PREPARATION_SHA256,
        "pristine_native_sha256": portable.PRISTINE_SHA256,
        "source_native_sha256": portable.SOURCE_MODEL_SHA256,
        "source_files_preserved": True,
        "active_rlc_count": 193,
    }
    for key in (
        "geometry_changed",
        "material_changed",
        "selection_changed",
        "solver_started",
        "board_pass",
        "numeric_readback_verified_after_cleanup",
    ):
        r[key] = False
    for key, rows in [("before_active_rlcs", before), ("after_active_rlcs", after)]:
        r[key] = sorted(x["fields"][0] + " " + ref for ref, x in rows.items() if x["active"])
    return data, cleaned, before, after, r


class PortableProofTests(unittest.TestCase):
    def setUp(self):
        if not SOURCE.exists():
            self.skipTest("Private native source CE fixture is not distributed")

    def test_actual_source_fixture_all_fields_preserved_four_bits_only(self):
        data, cleaned, before, after, r = fixture()
        self.assertEqual(portable.digest(data), portable.SOURCE_SHA256)
        result = portable.verify_rows(before, after, r)
        self.assertEqual(result["active_rlc_count"], 193)
        self.assertFalse(result["board_pass"])
        for change in ("value", "pad", "active"):
            bad = copy.deepcopy(after)
            if change == "value":
                bad["C3"]["fields"][2] = "1E-06"
            elif change == "pad":
                bad["C3"]["fields"][-1] = "2(C3)"
            else:
                bad["C3"]["active"] = False
                bad["CN1"]["active"] = True
            with self.assertRaises(ValueError):
                portable.verify_rows(before, bad, r)

    def test_real_ironpython_executes_filesystem_only_proof(self):
        ipy = Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.exists():
            self.skipTest("Ansys IronPython unavailable")
        data, cleaned, before, after, r = fixture()
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            c = root / "cleaned.ce"
            c.write_bytes(cleaned)
            rec = root / "cleanup.json"
            rec.write_text(json.dumps(r))
            out = root / "proof.json"
            paths = [Path(portable.__file__).resolve(), SOURCE, c, rec, out]
            vals = [str(p).replace("\\", "/") for p in paths]
            code = (
                "n={};p=" + repr(vals[0]) + ";exec(compile(open(p).read(),p,'exec'),n);"
                "n['verify'](" + ",".join(repr(v) for v in vals[1:]) + ")"
            )
            result = subprocess.run(
                [str(ipy), "-c", code], check=True, capture_output=True, text=True
            )
            self.assertIn("PASS:206 defined /193 active /13 inactive", result.stdout)
            proof = json.loads(out.read_text())
            self.assertEqual(proof["cleaned_ce_sha256"], portable.digest(cleaned))
            self.assertTrue(proof["independent_local_download_verification_pending"])
            self.assertEqual(SOURCE.read_bytes(), data)


if __name__ == "__main__":
    unittest.main()
