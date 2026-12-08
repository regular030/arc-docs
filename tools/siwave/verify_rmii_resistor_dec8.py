"""Read-only numeric proof for the fresh Dec8 nine-resistor RMII derivative.

Consumes independently hashed native CE and preparation exports. CE has no
project identity; operator export-path/hash provenance is required. Reuses the
reviewed CE parser, never old project/source assumptions or native solver APIs.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import siwave_import_dec8 as source
import siwave_prepare_rmii_20261208 as preparation
from verify_rmii_resistor_readback import check_hash, parse_ce, require

SOURCE_SHA256 = "263d32840610dd203f5e58adf4721f54d8bb9844bc1dae8b66a1e48d2973ec0b"
PREPARER_SHA256 = "304371d29595a385f46f2179745e90e022476154120c20c2c3f78d01e447bc90"
PENDING = "REQUIRES_CE_NUMERIC_READBACK_AND_SIWIZARD_GUI_REVIEW"


def identities(entries):
    require(
        isinstance(entries, list) and len(entries) == len(set(entries)) == 197,
        "Expected197 unique native active RLC identities",
    )
    result = {}
    for entry in entries:
        require(isinstance(entry, str) and " " in entry, "Malformed native RLC identity")
        part, ref = entry.rsplit(None, 1)
        require(part and ref and ref not in result, "Ambiguous native part/reference")
        result[ref] = part
    return result


def validate_preparation(record):
    require(
        record.get("status") == PENDING and record.get("source_sha256") == SOURCE_SHA256,
        "Wrong/incomplete Dec8 source preparation",
    )
    require(
        record.get("source_raw_odb_sha256") == source.RAW_SHA256
        and record.get("source_compat_sha256") == source.ARCHIVE_SHA256,
        "Wrong Dec8 exported geometry provenance",
    )
    for key, value in {
        "source_preserved": True,
        "solver_started": False,
        "geometry_healed": False,
        "board_pass": False,
        "numeric_resistance_readback_verified": False,
        "physical_series_resistors_in_extraction": True,
        "add_extra_series_resistance_after_extraction": False,
    }.items():
        require(record.get(key) is value, "Wrong preparation state: " + key)
    snapshot = record.get("source_snapshot", {})
    require(
        snapshot.get("native_net_count") == 214
        and sorted(snapshot.get("net_names", [])) == sorted(source.EXPECTED_NETS),
        "Wrong exact Dec8 net inventory",
    )
    for net, pairs in source.EXPECTED_PINS.items():
        actual = snapshot.get("rmii_endpoints", {}).get(net, [])
        require(
            sorted((r["reference"], r["pin"]) for r in actual) == pairs,
            "Source physical endpoint map differs: " + net,
        )
    before = identities(snapshot.get("active_circuit_elements", {}).get("RLC"))
    after = identities(record.get("final_active_rlcs"))
    require(not any(r.startswith("ARC_") for r in before), "Original has artificial RLC")
    require(len(record.get("corrections", [])) == 9, "Expected nine exact corrections")
    expected, facts = dict(before), []
    for ref, part, resistance, pnet, nnet in preparation.FIXES:
        fact = {
            "original_ref": ref,
            "original_part": part,
            "requested_resistance_ohm": resistance,
            "new_ref": "ARC_DEC8_" + ref,
            "new_part": "ARC_DEC8_VALUE_" + ref,
            "positive": {"reference": ref, "pin": "2", "net": pnet, "part": part},
            "negative": {"reference": ref, "pin": "1", "net": nnet, "part": part},
        }
        require(before.get(ref) == part, "Original series part differs")
        require(
            [r for r in record["corrections"] if r.get("original_ref") == ref] == [fact],
            "Correction facts/pin order/value differ: " + ref,
        )
        del expected[ref]
        expected[fact["new_ref"]] = fact["new_part"]
        facts.append(fact)
    require(after == expected, "Active set changed beyond nine replacements")
    return before, after, facts


def verify_records(record, rows, baseline_rows=None):
    before, after, facts = validate_preparation(record)
    require(
        len(rows) == 206 and set(rows) == set(before) | {f["new_ref"] for f in facts},
        "Expected206 defined RLCs, including nine inactive originals",
    )
    require(
        {r: row["part"] for r, row in rows.items() if row["active"]} == after,
        "Numeric CE active197 identities differ",
    )
    for ref, part in before.items():
        require(rows[ref]["part"] == part, "Original part identity changed")
    verified = []
    for fact in facts:
        old, new = rows[fact["original_ref"]], rows[fact["new_ref"]]
        require(
            old["kind"] == new["kind"] == "res" and not old["active"] and new["active"],
            "Series original/replacement state or type differs",
        )
        require(
            new["resistance_ohm"] == fact["requested_resistance_ohm"]
            and new["capacitance_f"] == new["inductance_h"] == 0,
            "Series numeric resistance or ideal parasitics differ",
        )
        for key in ("positive", "negative"):
            expected = {k: fact[key][k] for k in ("reference", "pin", "net")}
            require(old[key] == new[key] == expected, "Original/replacement pad pair differs")
        verified.append(
            {
                "reference": fact["original_ref"],
                "resistance_ohm": new["resistance_ohm"],
                "replacement": fact["new_ref"],
                "positive": new["positive"],
                "negative": new["negative"],
                "original_inactive": True,
                "replacement_active": True,
                "explicit_l_h": 0,
                "explicit_c_f": 0,
            }
        )
    if baseline_rows is not None:
        require(
            set(baseline_rows) == set(before) and len(baseline_rows) == 197,
            "Baseline must contain exactly fresh197 originals",
        )
        require(
            {r: row["part"] for r, row in baseline_rows.items() if row["active"]} == before,
            "Baseline must be the pristine all197-active import",
        )
        for ref in before:
            a = {k: v for k, v in rows[ref].items() if k != "active"}
            b = {k: v for k, v in baseline_rows[ref].items() if k != "active"}
            require(a == b, "Original numeric/pad properties changed: " + ref)
    return {
        "schema_version": 1,
        "date": "2026-12-08",
        "status": "NINE_PHYSICAL_RMII_RESISTOR_VALUES_VERIFIED_GUI_REVIEW_REQUIRED",
        "source_native_sha256": SOURCE_SHA256,
        "declared_preparer_sha256": PREPARER_SHA256,
        "source_raw_odb_sha256": source.RAW_SHA256,
        "source_compat_odb_sha256": source.ARCHIVE_SHA256,
        "numeric_resistance_readback_verified": True,
        "defined_rlc_count": 206,
        "active_rlc_count": 197,
        "other188_active_part_reference_states_preserved": True,
        "original197_numeric_and_pad_baseline_checked": baseline_rows is not None,
        "verified_replacements": verified,
        "gui_review_completed": False,
        "solver_started": False,
        "timing_pass": False,
        "board_pass": False,
        "physical_resistors_in_extracted_network": True,
        "extra_aedt_damping_resistors_permitted": False,
        "limitations": [
            "Ideal nominal resistances; no resistor tolerance/parasitic package sweep",
            "Other188 numeric preservation requires independently hashed fresh original CE",
            "CE contains no project identity; native export provenance remains required",
            "This gate is circuit-value proof, not waveform/timing or hardware acceptance",
        ],
    }


def verify_files(
    ce_file, prep_file, ce_sha256, prep_sha256, baseline_file=None, baseline_sha256=None
):
    paths = [Path(ce_file), Path(prep_file)]
    data = [p.read_bytes() for p in paths]
    check_hash(data[0], ce_sha256, "fresh Dec8 corrected CE")
    check_hash(data[1], prep_sha256, "fresh Dec8 preparation")
    baseline = None
    if baseline_file is not None:
        paths.append(Path(baseline_file))
        data.append(paths[-1].read_bytes())
        check_hash(data[-1], baseline_sha256, "fresh Dec8 original CE")
        baseline = parse_ce(data[-1].decode("utf-8-sig"))
    require(baseline_file is not None or baseline_sha256 is None, "Baseline hash without evidence")
    result = verify_records(
        json.loads(data[1].decode("utf-8-sig")), parse_ce(data[0].decode("utf-8-sig")), baseline
    )
    require(
        all(p.read_bytes() == b for p, b in zip(paths, data)), "Native evidence changed while read"
    )
    result["evidence"] = {
        "corrected_ce_sha256": ce_sha256,
        "preparation_sha256": prep_sha256,
        "original_ce_sha256": baseline_sha256,
    }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ce", required=True, type=Path)
    parser.add_argument("--preparation", required=True, type=Path)
    parser.add_argument("--expected-ce-sha256", required=True)
    parser.add_argument("--expected-preparation-sha256", required=True)
    parser.add_argument("--baseline-ce", type=Path)
    parser.add_argument("--expected-baseline-sha256")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = verify_files(
        args.ce,
        args.preparation,
        args.expected_ce_sha256,
        args.expected_preparation_sha256,
        args.baseline_ce,
        args.expected_baseline_sha256,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(result["status"])


if __name__ == "__main__":
    main()
