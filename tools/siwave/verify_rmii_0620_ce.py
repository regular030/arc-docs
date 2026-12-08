"""Portable filesystem-only proof of the fresh208defined/193active numeric model.

verify(original_ce, final_ce, preparation_json, expected_preparation_sha256,
       NEW_output_json). No native/COM/solver calls or source file mutations.
Six connector placeholders may resolve their previously empty terminal fields;
the other184 original rows must remain fully identical, including their bindings.
"""

import base64
import hashlib
import json
import os
import re
import zlib
from decimal import Decimal

SOURCE_SHA256 = "2d81b31ca507537e71096bdd306a5f42567e21c7bd113d480eef152574a9abcd"
ORIGINAL_CE_SHA256 = "19ae155d337ce3d9c63368da75f65f3caf9067d0012d7c01e9e5b7426130e5ee"
FIXES = {
    "R21": 33,
    "R30": 10,
    "R31": 10,
    "R32": 10,
    "R82": 68,
    "R91": 68,
    "R92": 68,
    "R93": 68,
    "R94": 47,
}
ARTIFACTS = {
    "CN1": ("GND", "LOGIC_3V3", "1(CN1)", "2(CN1)"),
    "CN2": ("GND", "LOGIC_3V3", "1(CN2)", "2(CN2)"),
    "CN3": ("GND", "DUMMY", "1(CN3)", "2(CN3)"),
    "RJ1": ("KETH_TX_P", "ETH_SHIELD", "1(RJ1)", "11(RJ1)"),
    "CN4_0": ("DUMMY", "GND", "4(CN4_0)", "1(CN4_0)"),
    "CN4_1": ("LOGIC_5V", "DUMMY", "2(CN4_1)", "3(CN4_1)"),
}


def require(value, message):
    if not value:
        raise ValueError(message)


def read(path):
    with open(path, "rb") as stream:
        return stream.read()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def execute(source, namespace):
    exec(compile(source, "reviewed_rmii_0620_ce.py", "exec"), namespace)


def load_reader():
    data = zlib.decompress(base64.b64decode(READER_COMPRESSED))
    require(digest(data) == READER_SHA256, "Reviewed reader bytes changed")
    namespace = {"__name__": "arc_fresh0620_readonly_ce_reader"}
    execute(data, namespace)
    return namespace


def without(row, keys):
    return dict((key, value) for key, value in row.items() if key not in keys)


def bindings(row):
    return tuple(
        row[key]
        for key in ("positive_net", "negative_net", "positive_terminal", "negative_terminal")
    )


def verify_rows(before, after, record):
    original_refs = set(before)
    new_refs = set("ARC_DEC8_" + ref for ref in FIXES)
    require(
        len(before) == 199 and all(row["active"] for row in before.values()),
        "Original source must be199 all-active models",
    )
    require(
        len(after) == 208 and set(after) == original_refs | new_refs,
        "Final defined identity set is not original199 plus exact9 replacements",
    )
    require(
        sum(row["active"] for row in after.values()) == 193,
        "Final model must have193 active /15 inactive",
    )
    untouched = original_refs - set(FIXES) - set(ARTIFACTS)
    require(len(untouched) == 184, "Other original row count differs")
    for ref in untouched:
        require(before[ref] == after[ref], "Unrelated original row drift: " + ref)
    for ref, value in FIXES.items():
        require(
            after[ref]["active"] is False
            and without(before[ref], ["active"]) == without(after[ref], ["active"]),
            "Original resistor changed beyond OFF: " + ref,
        )
        new = after["ARC_DEC8_" + ref]
        require(
            new["kind"] == "res"
            and new["active"] is True
            and new["part"] == "ARC_DEC8_VALUE_" + ref
            and new["reference"] == "ARC_DEC8_" + ref,
            "Wrong explicit resistor identity/state: " + ref,
        )
        require(
            tuple(Decimal(v) for v in new["numeric_tokens"])
            == (Decimal(value), Decimal(0), Decimal(0)),
            "Wrong physical resistor value/parasitics: " + ref,
        )
        require(bindings(new) == bindings(before[ref]), "Replacement physical pads differ: " + ref)
    changed_bindings = []
    for ref, physical in ARTIFACTS.items():
        old, final = before[ref], after[ref]
        require(final["active"] is False, "Connector placeholder remains active: " + ref)
        require(
            without(
                old,
                [
                    "active",
                    "positive_net",
                    "negative_net",
                    "positive_terminal",
                    "negative_terminal",
                ],
            )
            == without(
                final,
                [
                    "active",
                    "positive_net",
                    "negative_net",
                    "positive_terminal",
                    "negative_terminal",
                ],
            ),
            "Connector numeric/identity drift: " + ref,
        )
        allowed = [bindings(old), physical]
        if ref.startswith("CN4_"):
            allowed.append(tuple(v.replace("(" + ref + ")", "(CN4)") for v in physical))
        require(bindings(final) in allowed, "Unexpected connector resolved pads: " + ref)
        if bindings(final) != bindings(old):
            changed_bindings.append(ref)
    require(
        before["C3"] == after["C3"] and after["C3"]["active"],
        "Real isolation capacitor C3 changed",
    )
    require(
        record["status"] == "FRESH_0620_NUMERIC_MODELS_PREPARED_REQUIRES_208_ROW_CE_PROOF"
        and record["source_sha256"] == SOURCE_SHA256
        and record["source_original_ce_sha256"] == ORIGINAL_CE_SHA256
        and record["expected_final_defined_rlc_count"] == 208
        and record["expected_final_active_rlc_count"] == 193
        and record["expected_final_inactive_rlc_count"] == 15
        and record["source_files_preserved"] is True,
        "Wrong fresh preparation/source provenance",
    )
    require(
        re.search(
            r"/runs/r8[0-9a-f]{12}/p\.siw$",
            record["derivative_project"].replace(chr(92), "/"),
            re.I,
        )
        and re.match(r"^[0-9a-f]{64}$", record["derivative_sha256"]),
        "Wrong prepared derivative identity",
    )
    for key in (
        "solver_started",
        "board_pass",
        "geometry_healed",
        "numeric_resistance_readback_verified",
        "native_disjoint_flag_waiver_used",
        "add_extra_series_resistance_after_extraction",
    ):
        require(record.get(key) is False, "Unexpected preparation state: " + key)
    expected_active = sorted(
        row["part"] + " " + ref for ref, row in after.items() if row["active"]
    )
    require(record["final_active_rlcs"] == expected_active, "Native/CE active inventory differs")
    return {
        "status": "FRESH_0620_208_DEFINED_193_ACTIVE_CE_NUMERIC_AND_BINDING_VERIFIED",
        "defined_rlc_count": 208,
        "active_rlc_count": 193,
        "inactive_rlc_count": 15,
        "nine_same_pad_resistors_ohm": FIXES,
        "disabled_connector_model_references": sorted(ARTIFACTS),
        "connector_rows_with_native_resolved_binding_change": sorted(changed_bindings),
        "other184_original_rows_fully_identical": True,
        "nine_originals_unchanged_except_inactive": True,
        "real_C3_retained": True,
        "geometry_changed": False,
        "solver_started": False,
        "network_extraction_or_timing_verified": False,
        "board_pass": False,
        "scope": "Filesystem-only component-model proof; not proof of a future extracted network.",
    }


def verify(original_ce, final_ce, preparation_json, expected_preparation_sha256, output_json):
    paths = (original_ce, final_ce, preparation_json)
    data = [read(path) for path in paths]
    hashes = [digest(value) for value in data]
    require(hashes[0] == ORIGINAL_CE_SHA256, "Wrong original actual199 CE hash")
    require(hashes[2] == expected_preparation_sha256, "Independent preparation hash differs")
    reader = load_reader()
    result = verify_rows(
        reader["parse_ce"](data[0]),
        reader["parse_ce"](data[1]),
        json.loads(data[2].decode("utf-8-sig")),
    )
    result.update(
        original_ce_sha256=hashes[0],
        final_ce_sha256=hashes[1],
        preparation_sha256=hashes[2],
        actual_native_project_readby_this_tool=False,
    )
    require(
        all(digest(read(path)) == value for path, value in zip(paths, hashes)),
        "Input files changed during verification",
    )
    descriptor = os.open(
        output_json, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    )
    with os.fdopen(descriptor, "wb") as stream:
        stream.write((json.dumps(result, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    print("FRESH0620_CE_VERIFIED 208defined 193active 15inactive SHA256 " + hashes[1])
    return result


READER_SHA256 = "4e6c2fe7d99d6a793d4fa609ac46e2fa53d0f6f8cbe14279a4c0103f3c66b0b6"

READER_COMPRESSED = (
    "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"
)
