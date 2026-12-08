"""Synthetic fail-closed regression tests; never substitute fixtures for native proof."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import audit_connector_cleanup_ce_20261208 as audit
from audit_connector_import_models_20261208 import ce_rows


FIXES = ("R21", "R30", "R31", "R32", "R82", "R91", "R92", "R93", "R94")


def row(ref, kind="res", active=True, value="1", part="synthetic"):
    return {"ref": ref, "kind": kind, "active": active, "value": value, "part": part,
            "pn": "GND", "nn": "SIGNAL", "pt": "1(" + ref + ")", "nt": "2(" + ref + ")"}


def render(rows):
    sections = []
    for heading,kind in (("Capacitors","cap"),("Inductors","ind"),("Resistors","res")):
        sections.append(heading)
        for r in rows:
            if r["kind"] == kind:
                sections.append("\t".join(["", "YES" if r["active"] else "NO", "", r["part"], r["ref"], r["value"], "0", "0", r["pn"], r["nn"], r["pt"], r["nt"], ""]))
        sections.append("")
    return "\n".join(sections)


class CleanupVerificationTests(unittest.TestCase):
    def setUp(self):
        # Cleanup is restricted to this verified new fixture directory.
        self.fixture_parent = Path(__file__).resolve().parents[2] / "hardware/motherboard/simulation/runs"
        self.temp = tempfile.TemporaryDirectory(prefix="connector-verifier-test-", dir=self.fixture_parent)
        self.folder = Path(self.temp.name).resolve()
        self.assertEqual(self.folder.parent, self.fixture_parent.resolve())
        self.source = self.folder / "copied-source.ce"
        self.followup = self.folder / "followup.ce"
        self.record_path = self.folder / "cleanup.json"
        self.rows = [row(ref,"cap",value="1E-09") for ref in ("CN1","CN2","CN3")]
        self.rows += [row("RJ1",value="50"),row("C3","cap",value="1E-09")]
        self.rows += [row(ref,active=False) for ref in FIXES]
        self.rows += [row("ARC_DEC8_" + ref,value=str(value)) for ref,value in zip(FIXES,(33,10,10,10,68,68,68,68,47))]
        self.rows += [row("SYNTHETIC_" + str(i)) for i in range(183)]
        self.source.write_text(render(self.rows),encoding="utf-8")
        self.source_sha = audit.digest(self.source)
        self.after = copy.deepcopy(self.rows)
        for r in self.after:
            if r["ref"] in audit.TARGETS:
                r["active"] = False
        self.record = {
            "status":"CONNECTOR_ARTIFACT_MODELS_DISABLED_REQUIRES_193_ACTIVE_CE_READBACK",
            "source_ce_sha256":self.source_sha,"source_preparation_sha256":audit.PREP_SHA,
            "pristine_native_sha256":audit.PRISTINE_SHA,"source_files_preserved":True,
            "active_rlc_count":193,
            "disabled_artifacts":[{"reference":r["ref"],"part":r["part"],"kind":r["kind"],"positive_net":r["pn"],"negative_net":r["nn"],"positive_pin":"1","negative_pin":"2"} for r in self.rows if r["ref"] in audit.TARGETS],
        }
        for key in ("geometry_changed","material_changed","selection_changed","solver_started","board_pass","numeric_readback_verified_after_cleanup"):
            self.record[key] = False

    def tearDown(self):
        self.assertEqual(self.folder.resolve().parent,self.fixture_parent.resolve())
        self.temp.cleanup()

    def save(self):
        self.followup.write_text(render(self.after),encoding="utf-8")
        self.record["before_active_rlcs"] = sorted(r["part"] + " " + r["ref"] for r in self.rows if r["active"])
        self.record["after_active_rlcs"] = sorted(r["part"] + " " + r["ref"] for r in self.after if r["active"])
        self.record_path.write_text(json.dumps(self.record),encoding="utf-8")

    def verify(self):
        self.save()
        with patch.object(audit,"SOURCE_CE_SHA",self.source_sha), patch.object(audit,"RUN",self.folder / "missing-old-run"):
            return audit.verify(self.followup,audit.digest(self.followup),self.record_path,audit.digest(self.record_path),source_ce_path=self.source)

    def test_copied_pinned_source_and_exact_four_active_bits_pass(self):
        result = self.verify()
        self.assertEqual(result["active_rlcs"],193)
        self.assertTrue(result["other202_defined_rows_exactly_preserved"])
        self.assertTrue(result["real_C3_isolation_capacitor_retained"])
        self.assertFalse(result["board_pass"])

    def test_unrelated_numeric_drift_is_rejected(self):
        next(r for r in self.after if r["ref"] == "SYNTHETIC_0")["value"] = "2"
        with self.assertRaisesRegex(ValueError,"Unrelated CE"):
            self.verify()

    def test_unrelated_pad_rebinding_is_rejected(self):
        next(r for r in self.after if r["ref"] == "SYNTHETIC_0")["pt"] = "3(OTHER)"
        with self.assertRaisesRegex(ValueError,"Unrelated CE"):
            self.verify()

    def test_balanced_wrong_deactivation_cannot_hide_real_C3_loss(self):
        next(r for r in self.after if r["ref"] == "C3")["active"] = False
        next(r for r in self.after if r["ref"] == "CN1")["active"] = True
        with self.assertRaisesRegex(ValueError,"Connector active state|Unrelated CE"):
            self.verify()

    def test_declared_wrong_connector_pin_is_rejected(self):
        self.record["disabled_artifacts"][0]["positive_pin"] = "4"
        with self.assertRaisesRegex(ValueError,"Declared positive pin"):
            self.verify()

    def test_missing_definition_is_rejected(self):
        self.after.pop()
        with self.assertRaisesRegex(ValueError,"206-entry"):
            self.verify()

    def test_source_hash_custody_is_not_bypassed_by_copy_path(self):
        self.save()
        with patch.object(audit,"SOURCE_CE_SHA","0" * 64):
            with self.assertRaisesRegex(ValueError,"Pinned source CE hash"):
                audit.verify(self.followup,audit.digest(self.followup),self.record_path,audit.digest(self.record_path),source_ce_path=self.source)

    def test_raw_parser_retains_empty_terminal_fields(self):
        blank = row("CN1","cap",value="1E-09")
        blank["pt"] = blank["nt"] = ""
        self.followup.write_text(render([blank]),encoding="utf-8")
        parsed = ce_rows(self.followup)["CN1"]
        self.assertEqual(parsed["positive_net"],"GND")
        self.assertEqual(parsed["negative_net"],"SIGNAL")
        self.assertEqual(parsed["positive_terminal"],"")
        self.assertEqual(parsed["negative_terminal"],"")

    def test_optimized_python_still_rejects_hash_mismatch_and_duplicate_rows(self):
        self.save()
        duplicate = self.folder / "duplicate.ce"
        duplicate.write_text(render([row("DUP"),row("DUP")]),encoding="utf-8")
        script = "\n".join([
            "import sys;sys.path.insert(0," + repr(str(Path(__file__).resolve().parent)) + ")",
            "import audit_connector_cleanup_ce_20261208 as a",
            "from audit_connector_import_models_20261208 import ce_rows",
            "a.SOURCE_CE_SHA=" + repr(self.source_sha),
            "try:",
            " a.verify(" + ",".join(repr(str(x)) for x in (self.followup,"0" * 64,self.record_path,audit.digest(self.record_path),self.source)) + ")",
            "except ValueError: pass",
            "else: raise RuntimeError('optimized hash guard disabled')",
            "try: ce_rows(" + repr(str(duplicate)) + ")",
            "except ValueError: pass",
            "else: raise RuntimeError('optimized parser duplicate guard disabled')",
        ])
        result = subprocess.run([sys.executable,"-O","-c",script],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)


if __name__ == "__main__":
    unittest.main()
