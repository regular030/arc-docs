"""Audit exact Dec8 model provenance without accepting connector placeholders.

This input-specific audit removes only four hash-pinned, exactly observed
UNRESOLVED connector rows before applying the unchanged strict CE parser.
It reports the binding delta and does NOT approve the197-active model.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import siwave_disable_connector_artifacts_dec8 as cleanup
import siwave_import_dec8 as source
import verify_rmii_resistor_dec8 as nine
from verify_rmii_resistor_readback import parse_ce, require

ORIGINAL_SHA256 = "b7997cb8762247e39af17bc4906fad94c648c85c136c5829abcbed058a749512"
REOPEN_SHA256 = "73e30271e77429c194a3ee91dc04cd58716da7291c7744ec1b5fa0dc88fd47aa"
PLACEHOLDER_LINES = {
    "CN1": "\tYES\t\tB8B-XH-A(LF)(SN)\tCN1\t1E-09\t0\t0\tGND\tGND\t\t\t",
    "CN2": "\tYES\t\tB8B-XH-A(LF)(SN)\tCN2\t1E-09\t0\t0\tGND\tGND\t\t\t",
    "CN3": "\tYES\t\tZX-XH2.54-4PZZ\tCN3\t1E-09\t0\t0\tVBAT\tGND\t\t\t",
    "RJ1": "\tYES\t\tRC00234\tRJ1\t50\t0\t0\t\t\t\t\t",
}


def physical_original_rows(text):
    rows = text.splitlines()
    for line in PLACEHOLDER_LINES.values():
        require(rows.count(line) == 1, "Unreviewed unresolved connector row")
    filtered = "\n".join(line for line in rows if line not in PLACEHOLDER_LINES.values()) + "\n"
    result = parse_ce(filtered)
    require(len(result) == 193, "Expected193 fully bound physical-originalRLC rows")
    require(
        not set(result) & set(PLACEHOLDER_LINES), "Connector placeholders must remain separate"
    )
    return result


def audit_records(record, corrected, original):
    report = nine.verify_records(record, corrected)
    old_refs = {f["original_ref"] for f in record["corrections"]}
    for ref, row in original.items():
        require(ref in corrected, "Missing physical original")
        require(
            {k: v for k, v in row.items() if k != "active"}
            == {k: v for k, v in corrected[ref].items() if k != "active"},
            "Physical original numeric/pad change:" + ref,
        )
        require(
            row["active"] is True and corrected[ref]["active"] is (ref not in old_refs),
            "Physical original active-state delta outside nineRs",
        )
    deltas = []
    for ref, part, kind, value, pnet, nnet, ppin, npin in cleanup.ARTIFACTS:
        row = corrected[ref]
        require(
            row["kind"] == kind and row["part"] == part and row["active"] is True,
            "Unexpected connector placeholder identity/state",
        )
        key = "capacitance_f" if kind == "cap" else "resistance_ohm"
        require(row[key] == value, "Connector placeholder numeric delta")
        require(
            all(
                row[k] == 0
                for k in ("resistance_ohm", "inductance_h", "capacitance_f")
                if k != key
            ),
            "Unexpected placeholder parasitic",
        )
        require(
            row["positive"] == {"reference": ref, "pin": ppin, "net": pnet}
            and row["negative"] == {"reference": ref, "pin": npin, "net": nnet},
            "Unexpected connector auto-binding",
        )
        fields = PLACEHOLDER_LINES[ref].split("\t")
        deltas.append(
            {
                "reference": ref,
                "part": part,
                "kind": kind,
                "value": value,
                "original_positive_net": fields[8],
                "original_negative_net": fields[9],
                "original_positive_terminal": None,
                "original_negative_terminal": None,
                "auto_bound_positive": row["positive"],
                "auto_bound_negative": row["negative"],
                "state_in_this_precursor": "ACTIVE_REQUIRES_NEW_DERIVATIVE_DEACTIVATION",
            }
        )
    report.update(
        status="NINE_RESISTOR_VALUES_VERIFIED_CONNECTOR_IMPORT_MODELS_REQUIRE_CLEANUP",
        original197_numeric_and_pad_baseline_checked=False,
        original197_numeric_part_and_kind_definitions_preserved=True,
        original193_physical_rlc_numeric_and_pad_values_preserved=True,
        other184_physical_rlc_active_numeric_and_pad_values_preserved=True,
        all_other188_original_bindings_preserved=False,
        connector_model_artifacts=deltas,
        model_ready_for_extraction=False,
        expected_clean_model_active_count=193,
        expected_clean_model_defined_count=206,
    )
    report["limitations"].append(
        "Four connector placeholders auto-resolved their missing terminals; "
        "only their model active states may be disabled in a new audited copy."
    )
    return report


def read_pinned(path, expected):
    data = Path(path).read_bytes()
    nine.check_hash(data, expected, Path(path).name)
    return data


def audit_files(root):
    root = Path(root)
    baseline = read_pinned(root / "original-dec8.ce", ORIGINAL_SHA256)
    ce = read_pinned(root / "corrected-dec8.ce", cleanup.CE_SHA256)
    prep = read_pinned(root / "rmii-dec8-preparation.json", cleanup.PREP_SHA256)
    report = audit_records(
        json.loads(prep),
        parse_ce(ce.decode("utf-8-sig")),
        physical_original_rows(baseline.decode("utf-8-sig")),
    )
    report["evidence"] = {
        "original_ce_sha256": ORIGINAL_SHA256,
        "corrected_ce_sha256": cleanup.CE_SHA256,
        "preparation_sha256": cleanup.PREP_SHA256,
        "source_native_sha256": nine.SOURCE_SHA256,
    }
    return report


def reopen_report(root):
    raw = read_pinned(Path(root) / "dec8-native-reopen-observations.json", REOPEN_SHA256)
    record = json.loads(raw)
    require(
        record["source_sha256"] == nine.SOURCE_SHA256
        and record["source_preserved"] is True
        and record["proper_native_close_reopen"] is True
        and record["geometry_changed"] is False,
        "Native unchanged-source reopen proof differs",
    )
    require(
        set(record["rmii_flags_before"])
        == set(record["rmii_flags_after"])
        == set(source.EXPECTED_PINS)
        and len(record["mdi_flags_after"]) == 8
        and all(
            type(x) is bool
            for key in ("rmii_flags_before", "rmii_flags_after", "mdi_flags_after")
            for x in record[key].values()
        )
        and not any(record["rmii_flags_after"].values())
        and not any(record["mdi_flags_after"].values()),
        "Native flag observation schema differs",
    )
    labels = []
    for ref, pin, part in record["dummy_pins"]:
        require(ref and pin and part, "Incomplete native unassigned pin")
        labels.append(ref + "." + ("0" if ref == "DC1" and pin == "0_1" else pin))
    normalized = sorted(set(labels))
    h = hashlib.sha256("\n".join(normalized).encode()).hexdigest()
    require(
        len(labels) == 80
        and len(normalized) == 79
        and h == "23d7566c237128d1f556cabc68d0432995eab6ed80e6a86caaf2266da9ec64d4",
        "Unassigned native pin inventory differs from source-qualified79labels",
    )
    return {
        "schema_version": 1,
        "date": "2026-12-08",
        "status": "UNCHANGED_SAVED_NATIVE_MODEL_FLAGS_REFRESHED_AFTER_CLOSE_REOPEN",
        "source_native_sha256": nine.SOURCE_SHA256,
        "native_observations_sha256": REOPEN_SHA256,
        "source_file_preserved": True,
        "geometry_edit_performed": False,
        "rmii_flags_before": record["rmii_flags_before"],
        "rmii_flags_after": record["rmii_flags_after"],
        "mdi_flags_after": record["mdi_flags_after"],
        "rmii_before_true_count": sum(record["rmii_flags_before"].values()),
        "rmii_after_true_count": 0,
        "mdi_after_true_count": 0,
        "unassigned_net": {
            "native_label": "DUMMY",
            "raw_pin_records": 80,
            "normalized_unique_labels": 79,
            "normalized_sha256": h,
            "normalization": "Only DC1.0_1 becomes DC1.0",
            "electrical_ground_connection_created": False,
        },
        "interpretation": (
            "Flag readbacks changed after proper close/reopen of the identical saved source; "
            "this is consistent with stale import state, not a demonstrated copper repair."
        ),
        "internal_software_cause_proven": False,
        "solver_started_by_this_audit": False,
        "waveform_pass": False,
        "board_pass": False,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("assets", type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--reopen-output", required=True, type=Path)
    a = p.parse_args()
    for path, value in (
        (a.output, audit_files(a.assets)),
        (a.reopen_output, reopen_report(a.assets)),
    ):
        with path.open("x", encoding="utf-8") as stream:
            json.dump(value, stream, indent=2)
            stream.write("\n")
    print("NINE_R_VALUES_PROVEN_FOUR_ARTIFACTS_REQUIRE_CLEANUP; NATIVE_REOPEN_PROOF_VERIFIED")


if __name__ == "__main__":
    main()
