"""Reject stale, ambiguous, wrong-value/state/pad and altered native evidence."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

import siwave_prepare_rmii_resistor_correction as preparation
import verify_rmii_resistor_readback as verifier


def fixture():
    rows, facts = {}, []
    for i in range(188):
        ref = "C" + str(i)
        rows[ref] = {
            "kind": "cap",
            "part": "CAP",
            "reference": ref,
            "active": True,
            "capacitance_f": 1e-7,
            "inductance_h": 0.0,
            "resistance_ohm": 0.0,
            "positive": {"reference": ref, "pin": "2", "net": "VDD"},
            "negative": {"reference": ref, "pin": "1", "net": "GND"},
        }
    for ref, part, resistance, positive, negative in preparation.FIXES:
        p = {"reference": ref, "pin": "2", "net": positive}
        n = {"reference": ref, "pin": "1", "net": negative}
        rows[ref] = {
            "kind": "res",
            "part": part,
            "reference": ref,
            "active": False,
            "resistance_ohm": resistance * 1e-6,
            "capacitance_f": 0.0,
            "inductance_h": 0.0,
            "positive": p,
            "negative": n,
        }
        new_ref, new_part = "ARC_RMII_" + ref, "ARC_VALUE_QUALIFIED_" + ref
        rows[new_ref] = dict(
            rows[ref], active=True, part=new_part, reference=new_ref, resistance_ohm=resistance
        )
        facts.append(
            {
                "original_ref": ref,
                "original_part": part,
                "new_ref": new_ref,
                "new_part": new_part,
                "requested_resistance_ohm": resistance,
                "positive": dict(p, part=part),
                "negative": dict(n, part=part),
            }
        )
    before = sorted(
        row["part"] + " " + ref for ref, row in rows.items() if not ref.startswith("ARC_")
    )
    after = sorted(row["part"] + " " + ref for ref, row in rows.items() if row["active"])
    record = {
        "status": verifier.PENDING,
        "source_sha256": preparation.SOURCE_SHA256,
        "reviewed_rmii_preparer_sha256": preparation.HELPER_SHA256,
        "source_preserved": True,
        "all_other_imported_rlcs_preserved": True,
        "solver_started": False,
        "ready_for_extraction": False,
        "numeric_resistance_readback_verified": False,
        "copper_edit_method_called": False,
        "original_active_rlcs": before,
        "final_active_rlcs": after,
        "corrections": facts,
    }
    return record, rows


def ce_text(rows):
    lines = []
    for title, (kind, keys) in verifier.HEADINGS.items():
        lines.append(title)
        header = (
            ["Active", "Part Number", "RefDes"]
            + list(verifier.UNITS[title])
            + [
                'Positive "Terminal" Net',
                'Negative "Terminal" Net',
                'Positive "Terminal"',
                'Negative "Terminal"',
            ]
        )
        lines.append("\t" + "\t".join(header) + "\t")
        for ref, row in rows.items():
            if row["kind"] != kind:
                continue
            values = ["YES" if row["active"] else "NO", row["part"], ref]
            values += [str(row[key]) for key in keys]
            values += [row[key]["net"] for key in ("positive", "negative")]
            values += [
                row[key]["pin"] + "(" + row[key]["reference"] + ")"
                for key in ("positive", "negative")
            ]
            lines.append("\t" + "\t".join(values) + "\t")
        lines.append("")
    lines += ["Ports", "\tActive\tName\t"]
    return "\n".join(lines) + "\n"


class CorrectedReadbackTests(unittest.TestCase):
    def test_exact_native_values_and_states_pass_but_do_not_approve_gui_or_timing(self):
        record, rows = fixture()
        parsed = verifier.parse_ce(ce_text(rows))
        result = verifier.verify_records(record, parsed)
        self.assertTrue(result["numeric_resistance_readback_verified"])
        self.assertFalse(result["gui_review_completed"])
        self.assertFalse(result["verifier_started_solver"])
        self.assertFalse(result["board_pass"])
        self.assertFalse(result["timing_pass"])
        self.assertEqual(
            [r["resistance_ohm"] for r in result["verified_replacements"]], [33, 10, 10, 10]
        )

    def test_wrong_value_state_pair_part_or_parasitic_fails(self):
        for mutation in (
            lambda rows: rows["ARC_RMII_R21"].update(resistance_ohm=3.3e-5),
            lambda rows: rows["ARC_RMII_R31"].update(resistance_ohm=33),
            lambda rows: rows["ARC_RMII_R30"].update(capacitance_f=1e-12),
            lambda rows: rows["ARC_RMII_R32"].update(inductance_h=1e-9),
            lambda rows: rows["R21"].update(active=True),
            lambda rows: rows["ARC_RMII_R21"].update(active=False),
            lambda rows: rows["C0"].update(active=False),
            lambda rows: rows["C0"].update(part="OTHER"),
            lambda rows: rows["ARC_RMII_R30"]["positive"].update(pin="1"),
            lambda rows: rows["ARC_RMII_R30"]["positive"].update(reference="R31"),
            lambda rows: rows["ARC_RMII_R32"]["negative"].update(net="ETH_RXD0"),
            lambda rows: rows.pop("ARC_RMII_R21"),
        ):
            record, rows = fixture()
            mutation(rows)
            with self.assertRaises(ValueError):
                verifier.verify_records(record, verifier.parse_ce(ce_text(rows)))

    def test_stale_original_or_foreign_preparation_is_not_a_corrected_fixture(self):
        record, rows = fixture()
        stale = {
            ref: dict(row, active=True) for ref, row in rows.items() if not ref.startswith("ARC_")
        }
        with self.assertRaises(ValueError):
            verifier.verify_records(record, stale)
        for key, value in (
            ("source_sha256", "0" * 64),
            ("source_preserved", False),
            ("status", "STOPPED"),
            ("numeric_resistance_readback_verified", True),
        ):
            changed = copy.deepcopy(record)
            changed[key] = value
            with self.assertRaises(ValueError):
                verifier.verify_records(changed, rows)

    def test_duplicate_missing_and_wrong_unit_headers_are_rejected(self):
        _, rows = fixture()
        text = ce_text(rows)
        line = next(line for line in text.splitlines() if "\tARC_RMII_R21\t" in line)
        for bad in (
            text.replace(line, line + "\n" + line),
            text.replace("Resistance (ohms)", "Resistance (milliohms)"),
            text.replace("Inductors\n", "Unknown\n"),
            text.replace("33.0", "NaN", 1),
        ):
            with self.assertRaises(ValueError):
                verifier.parse_ce(bad)

    def test_baseline_compares_values_and_pads_without_field_activation_leak(self):
        record, rows = fixture()
        baseline = {
            ref: dict(row, active=False) for ref, row in rows.items() if not ref.startswith("ARC_")
        }
        self.assertTrue(
            verifier.verify_records(record, rows, baseline)[
                "imported_numeric_and_pad_baseline_checked"
            ]
        )
        baseline["C0"]["capacitance_f"] = 1e-6
        with self.assertRaisesRegex(ValueError, "numeric RLC/pad"):
            verifier.verify_records(record, rows, baseline)

    def test_independently_supplied_file_hashes_gate_readback(self):
        record, rows = fixture()
        with tempfile.TemporaryDirectory() as tmp:
            ce, prep = Path(tmp) / "corrected.ce", Path(tmp) / "preparation.json"
            ce.write_text(ce_text(rows), encoding="utf-8")
            prep.write_text(json.dumps(record), encoding="utf-8")
            ce_hash, prep_hash = (
                verifier.digest(ce.read_bytes()),
                verifier.digest(prep.read_bytes()),
            )
            result = verifier.verify_files(ce, prep, ce_hash, prep_hash)
            self.assertTrue(result["numeric_resistance_readback_verified"])
            for a, b in (("0" * 64, prep_hash), (ce_hash, "0" * 64), ("", prep_hash)):
                with self.assertRaises(ValueError):
                    verifier.verify_files(ce, prep, a, b)


if __name__ == "__main__":
    unittest.main()
