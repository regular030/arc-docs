"""Verify a corrected derivative's native CE export without opening Ansys or CAD.

Independent native CE and preparation hashes are mandatory. CE has no embedded
project identity: native export path/hash provenance must be recorded by the
operator. This gate verifies numeric circuit readback; GUI review is still due.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

import siwave_prepare_rmii_resistor_correction as preparation

HEADINGS = {
    "Capacitors": ("cap", ("capacitance_f", "inductance_h", "resistance_ohm")),
    "Inductors": ("ind", ("inductance_h", "capacitance_f", "resistance_ohm")),
    "Resistors": ("res", ("resistance_ohm", "capacitance_f", "inductance_h")),
}
PENDING = "REQUIRES_CE_NUMERIC_READBACK_AND_GUI_REVIEW"
BASELINE_SHA256 = "5306833c122fd206e965254ea33a688fac2d4d81d5490ab4a0d95225da7c08d5"
UNITS = {
    "Capacitors": ("Capacitance (F)", "Parasitic L (H)", "Parasitic R (ohms)"),
    "Inductors": ("Inductance (H)", "Parasitic C (F)", "Parasitic R (ohms)"),
    "Resistors": ("Resistance (ohms)", "Parasitic C (F)", "Parasitic L (H)"),
}


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_hash(data, expected, label):
    require(
        re.fullmatch(r"[0-9a-f]{64}", expected or "") is not None,
        "An independent lowercase SHA256 is required for " + label,
    )
    require(digest(data) == expected, "Native evidence hash mismatch: " + label)


def parse_ce(text):
    """Parse all defined RLCs, including inactive originals and exact pad owners."""
    result, seen, headers, category = {}, set(), set(), None
    for raw in text.lstrip("\ufeff").splitlines():
        if raw in HEADINGS:
            require(raw not in seen, "Duplicate CE section")
            seen.add(raw)
            category = raw
            continue
        if raw and not raw.startswith("\t"):
            category = None
        if category is None:
            continue
        fields = [x.strip() for x in raw.split("\t") if x.strip()]
        if not fields:
            continue
        if fields[0] == "Active":
            expected = (
                ["Active", "Part Number", "RefDes"]
                + list(UNITS[category])
                + [
                    'Positive "Terminal" Net',
                    'Negative "Terminal" Net',
                    'Positive "Terminal"',
                    'Negative "Terminal"',
                ]
            )
            require(fields == expected and category not in headers, "Wrong CE header/units")
            headers.add(category)
            continue
        require(category in headers, "CE row precedes unit header")
        require(len(fields) == 10, "Unsupported CE RLC row")
        state, part, ref = fields[:3]
        require(state in ("YES", "NO"), "Invalid CE activation state")
        require(ref not in result, "Duplicate CE RLC reference: " + ref)
        kind, keys = HEADINGS[category]
        values = [float(x) for x in fields[3:6]]
        require(all(math.isfinite(x) and x >= 0 for x in values), "Invalid CE numeric value")
        row = {"kind": kind, "part": part, "reference": ref, "active": state == "YES"}
        row.update(zip(keys, values))
        for key, net, token in zip(("positive", "negative"), fields[6:8], fields[8:10]):
            match = re.fullmatch(r"([^()]+)\(([^()]+)\)", token)
            require(match is not None, "Unsupported CE pad attachment")
            row[key] = {"reference": match[2], "pin": match[1], "net": net}
        result[ref] = row
    require(seen == headers == set(HEADINGS), "Missing CE RLC section or unit header")
    require(result, "Empty CE RLC table")
    return result


def active_identities(entries):
    require(
        isinstance(entries, list) and len(entries) == len(set(entries)) == 192,
        "Expected192 distinct active RLC identities",
    )
    result = {}
    for entry in entries:
        require(isinstance(entry, str) and " " in entry, "Invalid native RLC identity")
        part, ref = entry.rsplit(None, 1)
        require(part and ref and ref not in result, "Ambiguous native RLC reference")
        result[ref] = part
    return result


def validate_preparation(record):
    require(record.get("status") == PENDING, "Wrong or incomplete correction preparation")
    require(
        record.get("source_sha256") == preparation.SOURCE_SHA256, "Wrong pristine native source"
    )
    require(
        record.get("reviewed_rmii_preparer_sha256") == preparation.HELPER_SHA256,
        "Unreviewed underlying RMII preparer",
    )
    require(
        record.get("source_preserved") is True
        and record.get("all_other_imported_rlcs_preserved") is True
        and record.get("solver_started") is False
        and record.get("ready_for_extraction") is False
        and record.get("numeric_resistance_readback_verified") is False
        and record.get("copper_edit_method_called") is False,
        "Preparation does not preserve the required pending gates",
    )
    before = active_identities(record.get("original_active_rlcs"))
    after = active_identities(record.get("final_active_rlcs"))
    expected, facts = dict(before), []
    require(len(record.get("corrections", [])) == 4, "Expected exactly four corrections")
    for ref, part, resistance, positive, negative in preparation.FIXES:
        new_ref, new_part = "ARC_RMII_" + ref, "ARC_VALUE_QUALIFIED_" + ref
        require(
            before.get(ref) == part and new_ref not in before,
            "Incorrect original or preexisting replacement identity",
        )
        require(not any(r.startswith("ARC_") for r in before), "Artificial original fixture")
        expected.pop(ref)
        expected[new_ref] = new_part
        matches = [row for row in record["corrections"] if row.get("original_ref") == ref]
        fact = {
            "original_ref": ref,
            "original_part": part,
            "requested_resistance_ohm": resistance,
            "new_ref": new_ref,
            "new_part": new_part,
            "positive": {"reference": ref, "pin": "2", "net": positive, "part": part},
            "negative": {"reference": ref, "pin": "1", "net": negative, "part": part},
        }
        require(matches == [fact], "Preparation correction endpoints/value differ")
        facts.append(fact)
    require(after == expected, "Preparation active set differs beyond exact four replacements")
    return before, after, facts


def verify_records(record, rows, baseline_rows=None):
    before, after, facts = validate_preparation(record)
    original_refs = set(before)
    require(
        set(rows) == original_refs | {r["new_ref"] for r in facts},
        "Missing, stale or unexpected CE RLC definitions",
    )
    require(len(rows) == 196, "Expected196 defined RLCs after four replacements")
    ce_active = {ref: row["part"] for ref, row in rows.items() if row["active"]}
    require(
        ce_active == after, "CE activation/part states do not match prepared192-active fixture"
    )
    for ref in original_refs:
        require(rows[ref]["part"] == before[ref], "Original CE part identity changed")
    verified = []
    for fact in facts:
        old, new = rows[fact["original_ref"]], rows[fact["new_ref"]]
        require(
            old["kind"] == new["kind"] == "res" and not old["active"] and new["active"],
            "Original/replacement resistor activation or type differs",
        )
        require(
            new["resistance_ohm"] == fact["requested_resistance_ohm"],
            "Explicit resistance numeric readback differs",
        )
        require(
            new["capacitance_f"] == new["inductance_h"] == 0,
            "Unexpected explicit resistor parasitic L/C",
        )
        for key in ("positive", "negative"):
            expected = {k: fact[key][k] for k in ("reference", "pin", "net")}
            require(
                old[key] == new[key] == expected, "CE original/replacement pad/net pair differs"
            )
        verified.append(
            {
                "original_reference": fact["original_ref"],
                "replacement_reference": fact["new_ref"],
                "resistance_ohm": new["resistance_ohm"],
                "positive": new["positive"],
                "negative": new["negative"],
                "original_inactive": True,
                "replacement_active": True,
                "explicit_l_h": 0,
                "explicit_c_f": 0,
            }
        )
    if baseline_rows is not None:
        require(original_refs.issubset(baseline_rows), "Baseline lacks imported RLC definitions")
        for ref in original_refs:
            # This baseline is a SEPARATE field model. Its activation states are
            # deliberately ignored; only unchanged imported numeric/pad data is compared.
            a = {k: v for k, v in rows[ref].items() if k != "active"}
            b = {k: v for k, v in baseline_rows[ref].items() if k != "active"}
            require(a == b, "Imported numeric RLC/pad properties changed: " + ref)
    return {
        "schema_version": 1,
        "date": "2026-12-07",
        "status": "FOUR_RMII_RESISTOR_CE_READBACK_VERIFIED_GUI_REVIEW_REQUIRED",
        "numeric_resistance_readback_verified": True,
        "gui_review_completed": False,
        "verifier_started_solver": False,
        "board_pass": False,
        "timing_pass": False,
        "defined_rlc_count": 196,
        "active_rlc_count": 192,
        "other188_imported_active_identities_preserved": True,
        "imported_numeric_and_pad_baseline_checked": baseline_rows is not None,
        "baseline_activation_scope": "Separate field CE states were NOT used for RMII activation",
        "verified_replacements": verified,
        "source_native_project_sha256": preparation.SOURCE_SHA256,
        "scope": (
            "Four existing CAD values in this derivative only; "
            "remaining wrong import values unresolved"
        ),
        "provenance_limit": (
            "CE format has no project identity; "
            "operator native export path/hash evidence is required"
        ),
        "next_step": (
            "Review native GUI and corrected logical-net grouping before new extraction; "
            "no solve performed by verifier"
        ),
    }


def verify_files(ce_path, prep_path, ce_sha, prep_sha, baseline_path=None):
    ce, prep = Path(ce_path).read_bytes(), Path(prep_path).read_bytes()
    check_hash(ce, ce_sha, "CE export")
    check_hash(prep, prep_sha, "native preparation")
    baseline = None
    if baseline_path is not None:
        data = Path(baseline_path).read_bytes()
        check_hash(data, BASELINE_SHA256, "imported-value baseline CE")
        baseline = parse_ce(data.decode("utf-8-sig"))
    result = verify_records(
        json.loads(prep.decode("utf-8-sig")), parse_ce(ce.decode("utf-8-sig")), baseline
    )
    require(
        Path(ce_path).read_bytes() == ce and Path(prep_path).read_bytes() == prep,
        "Native evidence changed during verification",
    )
    result["evidence"] = {
        "native_ce": {"file": Path(ce_path).name, "sha256": ce_sha, "bytes": len(ce)},
        "native_preparation": {
            "file": Path(prep_path).name,
            "sha256": prep_sha,
            "bytes": len(prep),
        },
        "imported_value_baseline_ce_sha256": BASELINE_SHA256 if baseline is not None else None,
    }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ce", required=True, type=Path)
    parser.add_argument("--preparation", required=True, type=Path)
    parser.add_argument("--expected-ce-sha256", required=True)
    parser.add_argument("--expected-preparation-sha256", required=True)
    parser.add_argument("--imported-value-baseline-ce", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = verify_files(
        args.ce,
        args.preparation,
        args.expected_ce_sha256,
        args.expected_preparation_sha256,
        args.imported_value_baseline_ce,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(result["status"])


if __name__ == "__main__":
    main()
