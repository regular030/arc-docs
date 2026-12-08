"""Reject stale values, duplicate damping, wrong pad polarity and baseline changes."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

import siwave_import_dec8 as source
import siwave_prepare_rmii_20261208 as prep
import verify_rmii_resistor_dec8 as v
from test_verify_rmii_resistor_readback import ce_text
from verify_rmii_resistor_readback import digest, parse_ce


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
            "positive": {"reference": ref, "pin": "2", "net": "LOGIC_3V3"},
            "negative": {"reference": ref, "pin": "1", "net": "GND"},
        }
    for ref, part, r, p, n in prep.FIXES:
        p = {"reference": ref, "pin": "2", "net": p}
        n = {"reference": ref, "pin": "1", "net": n}
        rows[ref] = {
            "kind": "res",
            "part": part,
            "reference": ref,
            "active": False,
            "resistance_ohm": r * 1e-6,
            "capacitance_f": 0.0,
            "inductance_h": 0.0,
            "positive": p,
            "negative": n,
        }
        nr, np = "ARC_DEC8_" + ref, "ARC_DEC8_VALUE_" + ref
        rows[nr] = dict(rows[ref], reference=nr, part=np, active=True, resistance_ohm=r)
        facts.append(
            {
                "original_ref": ref,
                "original_part": part,
                "requested_resistance_ohm": r,
                "new_ref": nr,
                "new_part": np,
                "positive": dict(p, part=part),
                "negative": dict(n, part=part),
            }
        )
    before = sorted(x["part"] + " " + r for r, x in rows.items() if not r.startswith("ARC_"))
    after = sorted(x["part"] + " " + r for r, x in rows.items() if x["active"])
    endpoints = {
        n: [{"reference": r, "pin": p, "part": "OriginalPart"} for r, p in pins]
        for n, pins in source.EXPECTED_PINS.items()
    }
    record = {
        "status": v.PENDING,
        "source_sha256": v.SOURCE_SHA256,
        "source_raw_odb_sha256": source.RAW_SHA256,
        "source_compat_sha256": source.ARCHIVE_SHA256,
        "source_preserved": True,
        "solver_started": False,
        "geometry_healed": False,
        "board_pass": False,
        "numeric_resistance_readback_verified": False,
        "physical_series_resistors_in_extraction": True,
        "add_extra_series_resistance_after_extraction": False,
        "source_snapshot": {
            "native_net_count": 214,
            "net_names": source.EXPECTED_NETS,
            "rmii_endpoints": endpoints,
            "active_circuit_elements": {"RLC": before},
        },
        "corrections": facts,
        "final_active_rlcs": after,
    }
    return record, rows


class Dec8CeTests(unittest.TestCase):
    def test_nine_physical_models_once_r93_flip_and_no_extra_aedt_r(self):
        record, rows = fixture()
        result = v.verify_records(record, parse_ce(ce_text(rows)))
        self.assertEqual(
            [r["resistance_ohm"] for r in result["verified_replacements"]],
            [33, 10, 10, 10, 68, 68, 68, 68, 47],
        )
        self.assertEqual(result["defined_rlc_count"], 206)
        self.assertFalse(result["extra_aedt_damping_resistors_permitted"])
        self.assertFalse(result["original197_numeric_and_pad_baseline_checked"])
        r93 = next(r for r in result["verified_replacements"] if r["reference"] == "R93")
        self.assertEqual(r93["positive"]["net"], "$9N685")
        self.assertEqual(r93["negative"]["net"], "ETH_MDIO")

    def test_bad_values_states_pad_order_and_duplicate_damping_rejected(self):
        mutations = [
            lambda r: r["ARC_DEC8_R91"].update(resistance_ohm=68e-6),
            lambda r: r["ARC_DEC8_R94"].update(resistance_ohm=68),
            lambda r: r["R82"].update(active=True),
            lambda r: r["ARC_DEC8_R93"]["positive"].update(net="ETH_MDIO"),
            lambda r: r["ARC_DEC8_R92"].update(inductance_h=1e-9),
            lambda r: r["C1"].update(active=False),
            lambda r: r.update(EXTRA=copy.deepcopy(r["ARC_DEC8_R91"])),
        ]
        for mutate in mutations:
            record, rows = fixture()
            mutate(rows)
            with self.assertRaises(ValueError):
                v.verify_records(record, rows)

    def test_stale_route_or_preparation_rejected(self):
        for field, value in [
            ("source_sha256", "0" * 64),
            ("status", "STOPPED"),
            ("add_extra_series_resistance_after_extraction", True),
        ]:
            record, rows = fixture()
            record[field] = value
            with self.assertRaises(ValueError):
                v.verify_records(record, rows)
        record, rows = fixture()
        record["source_snapshot"]["rmii_endpoints"]["ETH_TXD0"] = [
            {"reference": "U1", "pin": "73"},
            {"reference": "U9", "pin": "17"},
        ]
        with self.assertRaises(ValueError):
            v.verify_records(record, rows)

    def test_only_fresh_197_active_numeric_baseline_is_usable(self):
        record, rows = fixture()
        baseline = {r: dict(x, active=True) for r, x in rows.items() if not r.startswith("ARC_")}
        self.assertTrue(
            v.verify_records(record, rows, baseline)[
                "original197_numeric_and_pad_baseline_checked"
            ]
        )
        baseline["C1"]["capacitance_f"] = 1e-6
        with self.assertRaisesRegex(ValueError, "numeric/pad"):
            v.verify_records(record, rows, baseline)

    def test_independent_hashes_and_ce_units_remain_mandatory(self):
        record, rows = fixture()
        with tempfile.TemporaryDirectory() as root:
            ce = Path(root) / "fresh.ce"
            p = Path(root) / "prep.json"
            ce.write_text(ce_text(rows))
            p.write_text(json.dumps(record))
            h1, h2 = digest(ce.read_bytes()), digest(p.read_bytes())
            self.assertTrue(v.verify_files(ce, p, h1, h2)["numeric_resistance_readback_verified"])
            with self.assertRaises(ValueError):
                v.verify_files(ce, p, "0" * 64, h2)
        with self.assertRaises(ValueError):
            parse_ce(ce_text(rows).replace("Resistance (ohms)", "Resistance (milliohms)"))


if __name__ == "__main__":
    unittest.main()
