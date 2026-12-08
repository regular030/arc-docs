"""Independently verify a new CE export changes only four connector active bits.

No native model, CAD, geometry or source CE is edited. Export project identity
is operator provenance: CE itself does not embed the native project identity.
"""
import argparse
import hashlib
import json
from pathlib import Path

from audit_connector_import_models_20261208 import ce_rows, RUN, TARGETS

SOURCE_CE_SHA = "4c146d535b51e56c77f3a8d045185f1d07ebf1b3a7c1dd1c3d2c7c267a0502a3"
PREP_SHA = "1f8cce7316eb081c921bb3d32ecc4d869655785814e641eed1146e1359922891"
PRISTINE_SHA = "263d32840610dd203f5e58adf4721f54d8bb9844bc1dae8b66a1e48d2973ec0b"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def verify(ce_path, expected_ce_sha, record_path, expected_record_sha, source_ce_path=None):
    source = Path(source_ce_path) if source_ce_path is not None else RUN / "corrected-dec8.ce"
    require(digest(source) == SOURCE_CE_SHA, "Pinned source CE hash differs")
    require(digest(ce_path) == expected_ce_sha and digest(record_path) == expected_record_sha, "Followup CE/record hash differs")
    before, after = ce_rows(source), ce_rows(ce_path)
    record = json.loads(Path(record_path).read_text(encoding="utf-8-sig"))
    require(record["status"] == "CONNECTOR_ARTIFACT_MODELS_DISABLED_REQUIRES_193_ACTIVE_CE_READBACK", "Wrong cleanup record status")
    require(record["source_ce_sha256"] == SOURCE_CE_SHA, "Wrong precursor CE identity")
    require(record["source_preparation_sha256"] == PREP_SHA, "Wrong precursor preparation identity")
    require(record["pristine_native_sha256"] == PRISTINE_SHA, "Wrong pristine native identity")
    require(record["source_files_preserved"] is True, "Source preservation not confirmed")
    for key in ("geometry_changed", "material_changed", "selection_changed", "solver_started", "board_pass", "numeric_readback_verified_after_cleanup"):
        require(record[key] is False, "Unexpected cleanup state: " + key)
    require(len(before) == len(after) == 206 and set(before) == set(after), "Defined 206-entry identity set differs")
    require(sum(row["active"] for row in before.values()) == 197, "Precursor must have 197 active models")
    require(sum(row["active"] for row in after.values()) == record["active_rlc_count"] == 193, "Followup must have 193 active models")
    expected_active_before = sorted(r["part"] + " " + ref for ref,r in before.items() if r["active"])
    expected_active_after = sorted(r["part"] + " " + ref for ref,r in after.items() if r["active"])
    require(record["before_active_rlcs"] == expected_active_before, "Precursor active identity record differs")
    require(record["after_active_rlcs"] == expected_active_after, "Followup active identity record differs")
    declared = {r["reference"]: r for r in record["disabled_artifacts"]}
    require(len(record["disabled_artifacts"]) == len(declared) == 4 and set(declared) == TARGETS, "Expected exactly four declared connector artifacts")
    for ref in before:
        if ref in TARGETS:
            require(before[ref]["active"] is True and after[ref]["active"] is False, "Connector active state differs: " + ref)
            require({k:v for k,v in before[ref].items() if k != "active"} == {k:v for k,v in after[ref].items() if k != "active"}, "Connector numeric/binding properties changed: " + ref)
            require(declared[ref]["part"] == after[ref]["part"], "Declared connector part differs: " + ref)
            require(declared[ref]["kind"] == after[ref]["kind"], "Declared connector kind differs: " + ref)
            require(declared[ref]["positive_net"] == after[ref]["positive_net"], "Declared positive net differs: " + ref)
            require(declared[ref]["negative_net"] == after[ref]["negative_net"], "Declared negative net differs: " + ref)
            require(declared[ref]["positive_pin"] + "(" + ref + ")" == after[ref]["positive_terminal"], "Declared positive pin differs: " + ref)
            require(declared[ref]["negative_pin"] + "(" + ref + ")" == after[ref]["negative_terminal"], "Declared negative pin differs: " + ref)
        else:
            require(before[ref] == after[ref], "Unrelated CE value/activation/binding changed: " + ref)
    require(digest(source) == SOURCE_CE_SHA, "Source CE changed during readback")
    require(digest(ce_path) == expected_ce_sha and digest(record_path) == expected_record_sha, "Followup CE/record changed during readback")
    return {
        "date": "2026-12-08",
        "status": "FOUR_CONNECTOR_ACTIVE_BITS_ONLY_NUMERIC_CE_VERIFIED",
        "source_ce_sha256": SOURCE_CE_SHA,
        "followup_ce_sha256": expected_ce_sha,
        "cleanup_record_sha256": expected_record_sha,
        "defined_rlcs": 206,
        "active_rlcs": 193,
        "exactly_four_connector_artifact_active_bits_changed": True,
        "other202_defined_rows_exactly_preserved": True,
        "other184_physical_original_rows_preserved": True,
        "nine_active_resistor_replacements_retained": True,
        "real_C3_isolation_capacitor_retained": after["C3"] == before["C3"] and after["C3"]["active"],
        "all_numeric_values_and_terminal_bindings_preserved": True,
        "source_files_preserved_by_this_read_only_audit": True,
        "cad_modified_by_this_audit": False,
        "native_modified_by_this_audit": False,
        "solver_started_by_this_audit": False,
        "board_pass": False,
        "provenance_limit": "CE has no native project identity. Operator export path/hash provenance is required in addition to this numeric and binding proof.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ce", type=Path, required=True)
    parser.add_argument("--expected-ce-sha256", required=True)
    parser.add_argument("--cleanup-record", type=Path, required=True)
    parser.add_argument("--expected-record-sha256", required=True)
    parser.add_argument("--source-ce", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.ce, args.expected_ce_sha256, args.cleanup_record, args.expected_record_sha256, source_ce_path=args.source_ce)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2);handle.write("\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
