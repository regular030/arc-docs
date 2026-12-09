"""2335 guards using a historical199-row fixture; no current native run claims."""

import hashlib
import json
import pathlib
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import siwave_import_2335 as importer
import siwave_prepare_rmii_2335 as prep
import test_siwave_prepare_rmii_20261208 as fixture

ROOT = pathlib.Path(__file__).resolve().parents[2]
CE = ROOT / "hardware/motherboard/simulation/runs/original-d8g-0620.ce"


class FreshNumericTests(unittest.TestCase):
    def test_actual_ironpython_loads_and_qualifies_real199_ce(self):
        ipy = pathlib.Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.is_file():
            self.skipTest("Actual Ansys IronPython unavailable")
        code = (
            "p="
            + repr(str(pathlib.Path(prep.__file__).resolve()))
            + ";n={};exec(compile(open(p,'rb').read(),p,'exec'),n);"
            + "r=n['READER']['parse_ce'](open("
            + repr(str(CE))
            + ",'rb').read());"
            + "s={'active_circuit_elements':{'RLC':sorted(v['part']+' '+k "
            + "for k,v in r.items())}};n['qualify_rows'](r,s,n['BASE']);print('PASS')"
        )
        result = subprocess.run([str(ipy), "-c", code], check=True, capture_output=True, text=True)
        self.assertIn("PASS", result.stdout)

    def run_fixture(self, mutate=None):
        with tempfile.TemporaryDirectory() as temporary:
            runs = pathlib.Path(temporary) / "runs"
            source = runs / "n879a2ec86ed30" / "p.siw"
            source.parent.mkdir(parents=True)
            source.write_bytes(b"fresh immutable pristine")
            source_sha = hashlib.sha256(source.read_bytes()).hexdigest()
            doc = fixture.Native(str(source))
            doc.flagged = set()
            doc.pins.update(dict((n,list(p)) for n,p in importer.MDI_PINS.items()))
            rows = prep.READER["parse_ce"](CE.read_bytes())
            doc.active_models = {ref: row["part"] for ref, row in rows.items()}
            doc.part_by_ref = dict(doc.active_models, CN4="SM02B-SRSS-TB(LF)(SN)")
            doc.pair = {
                ref: (row["positive_net"], row["negative_net"]) for ref, row in rows.items()
            }
            for ref, part, kind, value, physical, pnet, ppin, nnet, npin in prep.ARTIFACTS:
                for net, pin in ((pnet, ppin), (nnet, npin)):
                    target = doc.pins.setdefault(net, [])
                    if (physical, pin) not in target:
                        target.append((physical, pin))
            record = {
                "status": "PRISTINE_2335_IMPORT_VERIFIED_NO_SOLVE",
                "source_sha256": source_sha,
                "project": str(source),
                "input_odb_sha256": prep.RAW_SHA256,
                "cad_sha256": prep.CAD_SHA256,
                "actual_import_archive_sha256": prep.COMPAT_SHA256,
                "source_snapshot": importer.inspect(doc),
            }
            record_path = source.parent / "dec8-import-readiness.json"
            record_path.write_text(json.dumps(record))
            config = {
                "source_file": str(source),
                "output_dir": str(runs / ("r8" + "b" * 12)),
                "import_helper_file": importer.__file__,
                "import_record_sha256": hashlib.sha256(record_path.read_bytes()).hexdigest(),
                "original_ce_file": str(CE),
            }
            if mutate:
                mutate(doc, config)
            with patch.object(prep, "SOURCE_SHA256", source_sha), patch.object(prep, "CE_SHA256", hashlib.sha256(CE.read_bytes()).hexdigest()):
                result = prep.prepare(fixture.App(doc), config, fixture.Text)
            self.assertEqual(source.read_bytes(), b"fresh immutable pristine")
            return doc, result

    def test_one_saveas_nine_same_pad_rs_six_artifacts_off_c3_retained(self):
        doc, result = self.run_fixture()
        self.assertEqual(doc.calls[0][0], "SaveAs")
        self.assertEqual(sum(x[0] == "SaveAs" for x in doc.calls), 1)
        self.assertEqual(
            [x[14] for x in doc.calls if x[0] == "Place"], [33, 10, 10, 10, 68, 68, 68, 68, 47]
        )
        disabled = [x[1] for x in doc.calls if x[0] == "Deactivate"]
        self.assertEqual(
            disabled, [r[0] for r in prep.BASE["FIXES"]] + [r[0] for r in prep.ARTIFACTS]
        )
        self.assertEqual(len(doc.active_models), 193)
        self.assertIn("C3", doc.active_models)
        self.assertEqual(doc.pair["ARC_DEC8_R93"], ("$9N685", "ETH_MDIO"))
        self.assertEqual(result["expected_final_defined_rlc_count"], 208)
        self.assertEqual(result["other_original_rows_expected_unchanged"], 184)
        self.assertFalse(result["native_disjoint_flag_waiver_used"])
        self.assertFalse(result["solver_started"])
        self.assertFalse(result["numeric_resistance_readback_verified"])

    def test_wrong_physical_cn4_pad_fails_before_any_native_mutation(self):
        holder = []

        def change(doc, config):
            holder.append(doc)
            doc.pins["DUMMY"].remove(("CN4", "4"))

        with self.assertRaisesRegex(RuntimeError, "Wrong physical connector pad"):
            self.run_fixture(change)
        self.assertEqual(holder[0].calls, [])

    def test_clock_flag_or_ce_hash_drift_fails_before_native_mutation(self):
        for mode in ("clock", "ce"):
            holder = []

            def change(doc, config):
                holder.append(doc)
                if mode == "clock":
                    doc.flagged.add("ETH_REF_CLK")
                else:
                    config["original_ce_file"] = config["source_file"]

            with self.assertRaises(RuntimeError):
                self.run_fixture(change)
            self.assertEqual(holder[0].calls, [])


if __name__ == "__main__":
    unittest.main()
