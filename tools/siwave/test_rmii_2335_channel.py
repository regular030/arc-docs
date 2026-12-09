"""2335 custody/zero-extra-R guard contracts with synthetic historical fixtures."""

import copy
import hashlib
import json
import pathlib
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import aedt_run_rmii18_case as core
import rmii_2335_channel as channel
import test_verify_rmii_2335_ce as ce_fixture
import verify_rmii_2335_ce as verifier
from test_aedt_run_rmii_dec8 import fixture as old_fixture
from test_aedt_run_rmii_dec8 import touchstone


def manifest_fixture():
    mf, original = old_fixture()
    mf.update(
        source_native_sha256=channel.NATIVE_SHA256,
        source_raw_odb_sha256=channel.RAW_SHA256,
        source_compat_sha256=channel.COMPAT_SHA256,
        defined_rlc_count=208,
        six_connector_artifacts_inactive=True,
    )
    del mf["four_connector_artifacts_inactive"]
    mf["prepared_derivative_run"] = mf.pop("cleanup_derivative_run")
    mf["prepared_saved_project_sha256"] = mf.pop("cleanup_saved_project_sha256")
    mf["role_files"] = {r: r + ".fixture" for r in channel.ROLES}
    mf["source_files"] = {r: "a" * 64 for r in mf["role_files"].values()}
    return mf, original


def ce_text(rows):
    units = verifier.load_reader()["UNITS"]
    lines = []
    for section, kind in (("Capacitors", "cap"), ("Inductors", "ind"), ("Resistors", "res")):
        lines += [
            section,
            "\t".join(
                ["", "Active", "", "Part Number", "RefDes"]
                + units[section]
                + [
                    'Positive "Terminal" Net',
                    'Negative "Terminal" Net',
                    'Positive "Terminal"',
                    'Negative "Terminal"',
                    "",
                ]
            ),
        ]
        for ref, row in sorted(rows.items()):
            if row["kind"] == kind:
                lines.append(
                    "\t".join(
                        ["", "YES" if row["active"] else "NO", "", row["part"], ref]
                        + row["numeric_tokens"]
                        + list(verifier.bindings(row))
                        + [""]
                    )
                )
        lines.append("")
    return ("\r\n".join(lines) + "\r\n").encode()


class FreshChannelTests(unittest.TestCase):
    def test_current_manifest_scope_and_same_fs_model_zero_extra_r(self):
        mf, text = manifest_fixture()
        self.assertIs(channel.ADAPTER["validate_manifest"](mf), mf)
        with tempfile.TemporaryDirectory() as temporary:
            path = pathlib.Path(temporary) / "manifest.json"
            path.write_text(json.dumps(mf))
            channel.load_runner(
                core.__file__, str(path), hashlib.sha256(path.read_bytes()).hexdigest()
            )
            derived = channel.ADAPTER["transform"](text, 0)
            facts = channel.ADAPTER["verify_netlist"](
                derived,
                {
                    "case_stem": "d8n",
                    "driver_resistance_ohm": 0,
                    "network_path": "C:/Fixture/r9.s18p",
                },
            )
            self.assertEqual(facts["duration_s"], 8e-7)
            self.assertEqual(facts["defined_rlc_count"], 208)
            self.assertEqual(facts["driver_model"], "io8_ft_fs_3v3")
            self.assertNotIn("R_SER_", derived)
            self.assertIn(".option maxstep=5E-11\n.TRAN 1E-11 8E-07", derived)
            with self.assertRaises(ValueError):
                channel.ADAPTER["transform"](text, 68)

    def test_wrong_old_source_old_census_or_unqualified_artifacts_reject(self):
        mf, _ = manifest_fixture()
        for mutate in (
            lambda m: m.update(source_native_sha256="0" * 64),
            lambda m: m.update(defined_rlc_count=206),
            lambda m: m.update(six_connector_artifacts_inactive=False),
            lambda m: m.update(extra_aedt_resistors_permitted=True),
            lambda m: m["role_files"].update(precleanup_ce="old.ce"),
        ):
            value = copy.deepcopy(mf)
            mutate(value)
            with self.assertRaises(ValueError):
                channel.ADAPTER["validate_manifest"](value)

    @patch.object(channel, "ORIGINAL_CE_SHA256", hashlib.sha256(ce_fixture.CE.read_bytes()).hexdigest())
    def test_full_eight_asset_qualification_and_wrong_root_rejection(self):
        mf, text = manifest_fixture()
        before, after, prep = ce_fixture.ProofTests().fixture()
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary) / "runs" / mf["source_run"]
            root.mkdir(parents=True)
            roles = {role: role + ".fixture" for role in channel.ROLES}
            prep.update(
                source_raw_odb_sha256=channel.RAW_SHA256,
                source_compat_sha256=channel.COMPAT_SHA256,
                source_cad_sha256=channel.CAD_SHA256,
                derivative_project="C:/Fixture/runs/" + root.name + "/p.siw",
            )
            imported = {
                "source_sha256": channel.NATIVE_SHA256,
                "input_odb_sha256": channel.RAW_SHA256,
                "cad_sha256": channel.CAD_SHA256,
                "actual_import_archive_sha256": channel.COMPAT_SHA256,
            }
            imported_bytes = json.dumps(imported).encode()
            import_sha = hashlib.sha256(imported_bytes).hexdigest()
            prep["source_import_record_sha256"] = import_sha
            prep_bytes = json.dumps(prep).encode()
            prep_sha = hashlib.sha256(prep_bytes).hexdigest()
            final_ce = ce_text(after)
            proof = verifier.verify_rows(before, after, prep)
            proof.update(
                original_ce_sha256=channel.ORIGINAL_CE_SHA256,
                final_ce_sha256=hashlib.sha256(final_ce).hexdigest(),
                preparation_sha256=prep_sha,
            )
            proof_bytes = json.dumps(proof).encode()
            proof_sha = hashlib.sha256(proof_bytes).hexdigest()
            network_path = "C:/Fixture/runs/" + root.name + "/" + roles["s18p"]
            text = text.replace("C:/Fixture/r9.s18p", network_path)
            contents = {
                "sp": text.encode(),
                "s18p": touchstone(mf).encode(),
                "cfg": b"fixture",
                "prep": prep_bytes,
                "ce": final_ce,
                "original_ce": ce_fixture.CE.read_bytes(),
                "model_proof": proof_bytes,
                "import_record": imported_bytes,
            }
            for role, data in contents.items():
                (root / roles[role]).write_bytes(data)
            with patch.object(channel, "IMPORT_RECORD_SHA256", import_sha):
                result = channel.qualify(
                    str(root),
                    verifier.__file__,
                    str(root / "qualified.json"),
                    prep_sha,
                    proof_sha,
                    roles,
                )
                self.assertEqual(result["defined_rlc_count"], 208)
                self.assertEqual(len(result["source_files"]), 8)
                prep["derivative_project"] = "C:/Fixture/runs/r8bbbbbbbbbbbb/p.siw"
                bad = json.dumps(prep).encode()
                (root / roles["prep"]).write_bytes(bad)
                with self.assertRaises(ValueError):
                    channel.qualify(
                        str(root),
                        verifier.__file__,
                        str(root / "wrong.json"),
                        hashlib.sha256(bad).hexdigest(),
                        proof_sha,
                        roles,
                    )

    def test_actual_ironpython_loads_frozen_math_and_native_adapter(self):
        ipy = pathlib.Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.is_file():
            self.skipTest("Actual Ansys IronPython unavailable")
        path = str(pathlib.Path(channel.__file__).resolve())
        code = (
            "p=" + repr(path) + ";n={};exec(compile(open(p,'rb').read(),p,'exec'),n);print('PASS')"
        )
        out = subprocess.run([str(ipy), "-c", code], check=True, capture_output=True, text=True)
        self.assertIn("PASS", out.stdout)


if __name__ == "__main__":
    unittest.main()
