"""Portable IronPython2.7 filesystem-only proof of four connector state changes.

verify(source_ce, cleaned_ce, cleanup_record, new_output_json). No Ansys/COM,
process, source edits or solver call. Exact raw fields/units are preserved.
"""

import hashlib
import json
import math
import os

SOURCE_SHA256 = "4c146d535b51e56c77f3a8d045185f1d07ebf1b3a7c1dd1c3d2c7c267a0502a3"
PREPARATION_SHA256 = "1f8cce7316eb081c921bb3d32ecc4d869655785814e641eed1146e1359922891"
PRISTINE_SHA256 = "263d32840610dd203f5e58adf4721f54d8bb9844bc1dae8b66a1e48d2973ec0b"
SOURCE_MODEL_SHA256 = "e5ef2c71f7d35408378d2534d69d334d6d0b613ea38c12195cf86c175e97610a"
TARGETS = {
    "CN1": ("Capacitors", "B8B-XH-A(LF)(SN)", "1E-09", "GND", "LOGIC_3V3", "1(CN1)", "2(CN1)"),
    "CN2": ("Capacitors", "B8B-XH-A(LF)(SN)", "1E-09", "GND", "LOGIC_3V3", "1(CN2)", "2(CN2)"),
    "CN3": ("Capacitors", "ZX-XH2.54-4PZZ", "1E-09", "GND", "DUMMY", "1(CN3)", "2(CN3)"),
    "RJ1": ("Resistors", "RC00234", "50", "KETH_TX_P", "ETH_SHIELD", "1(RJ1)", "11(RJ1)"),
}
UNITS = {
    "Capacitors": ["Capacitance (F)", "Parasitic L (H)", "Parasitic R (ohms)"],
    "Inductors": ["Inductance (H)", "Parasitic C (F)", "Parasitic R (ohms)"],
    "Resistors": ["Resistance (ohms)", "Parasitic C (F)", "Parasitic L (H)"],
}


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    with open(path, "rb") as stream:
        return stream.read()


def parse(data):
    text = data.decode("utf-8-sig")
    rows = {}
    section = None
    seen = set()
    headers = set()
    for raw in text.splitlines():
        if raw in UNITS:
            require(raw not in seen, "Duplicate CE section")
            seen.add(raw)
            section = raw
            continue
        if raw and not raw.startswith("\t"):
            section = None
        if section is None or not raw:
            continue
        cells = raw.split("\t")
        require(
            len(cells) == 13 and cells[0] == cells[2] == cells[12] == "",
            "Unsupported CE table columns",
        )
        if cells[1] == "Active":
            expected = (
                ["", "Active", "", "Part Number", "RefDes"]
                + UNITS[section]
                + [
                    'Positive "Terminal" Net',
                    'Negative "Terminal" Net',
                    'Positive "Terminal"',
                    'Negative "Terminal"',
                    "",
                ]
            )
            require(cells == expected and section not in headers, "CE header/units differ")
            headers.add(section)
            continue
        require(
            section in headers and cells[1] in ("YES", "NO"), "Missing CE header/activation state"
        )
        require(all(cells[i] for i in range(3, 12)), "Missing numeric or terminal field")
        for value in cells[5:8]:
            number = float(value)
            require(
                not math.isnan(number) and not math.isinf(number) and number >= 0,
                "Invalid numeric CE",
            )
        ref = cells[4]
        require(ref not in rows, "Duplicate CE reference")
        rows[ref] = {"section": section, "active": cells[1] == "YES", "fields": cells[3:12]}
    require(seen == headers == set(UNITS) and len(rows) == 206, "Expected206 defined RLC rows")
    return rows


def verify_rows(before, after, record):
    require(set(before) == set(after) and len(before) == 206, "Defined identity set changed")
    require(sum(x["active"] for x in before.values()) == 197, "Before must have197 active")
    require(sum(x["active"] for x in after.values()) == 193, "After must have193 active")
    for ref in before:
        require(
            before[ref]["section"] == after[ref]["section"]
            and before[ref]["fields"] == after[ref]["fields"],
            "Numeric/part/pad fields changed: " + ref,
        )
        require(
            after[ref]["active"] is (False if ref in TARGETS else before[ref]["active"]),
            "Activation delta outside four exact connectors: " + ref,
        )
    for ref, (section, part, value, pnet, nnet, ppad, npad) in TARGETS.items():
        require(
            before[ref]["active"] is True and before[ref]["section"] == section,
            "Wrong original connector kind/state",
        )
        require(
            before[ref]["fields"] == [part, ref, value, "0", "0", pnet, nnet, ppad, npad],
            "Connector does not match pinned observed binding/value: " + ref,
        )
    require(
        record.get("status")
        == "CONNECTOR_ARTIFACT_MODELS_DISABLED_REQUIRES_193_ACTIVE_CE_READBACK"
        and record.get("source_ce_sha256") == SOURCE_SHA256
        and record.get("source_preparation_sha256") == PREPARATION_SHA256
        and record.get("pristine_native_sha256") == PRISTINE_SHA256
        and record.get("source_native_sha256") == SOURCE_MODEL_SHA256,
        "Wrong cleanup provenance",
    )
    require(
        record.get("source_files_preserved") is True and record.get("active_rlc_count") == 193,
        "Cleanup source preservation/count differs",
    )
    for key in (
        "geometry_changed",
        "material_changed",
        "selection_changed",
        "solver_started",
        "board_pass",
        "numeric_readback_verified_after_cleanup",
    ):
        require(record.get(key) is False, "Unexpected cleanup state: " + key)
    for key, rows in (("before_active_rlcs", before), ("after_active_rlcs", after)):
        identities = sorted(
            row["fields"][0] + " " + ref for ref, row in rows.items() if row["active"]
        )
        require(record.get(key) == identities, "Cleanup active identity record differs")
    require(after["C3"]["active"] is True and before["C3"] == after["C3"], "RealC3 changed")
    return {
        "status": "FOUR_CONNECTOR_ACTIVE_BITS_ONLY_PORTABLE_NUMERIC_CE_VERIFIED",
        "defined_rlc_count": 206,
        "active_rlc_count": 193,
        "inactive_rlc_count": 13,
        "only_changed_active_references": sorted(TARGETS),
        "all206_numeric_part_and_pad_tokens_unchanged": True,
        "other202_defined_rows_unchanged": True,
        "real_C3_retained": True,
        "cad_or_native_model_modified_by_audit": False,
        "solver_started_by_audit": False,
        "board_pass": False,
        "timing_pass": False,
    }


def verify(source_ce, cleaned_ce, cleanup_record, new_output_json):
    paths = [source_ce, cleaned_ce, cleanup_record]
    data = [read(p) for p in paths]
    require(digest(data[0]) == SOURCE_SHA256, "Pinned precursor CE hash differs")
    require(not os.path.exists(new_output_json), "Refuse existing proof output")
    record = json.loads(data[2].decode("utf-8-sig"))
    result = verify_rows(parse(data[0]), parse(data[1]), record)
    require(all(read(p) == b for p, b in zip(paths, data)), "Evidence changed during audit")
    result.update(
        source_ce_sha256=SOURCE_SHA256,
        cleaned_ce_sha256=digest(data[1]),
        cleanup_record_sha256=digest(data[2]),
        source_native_sha256=SOURCE_MODEL_SHA256,
        pristine_native_sha256=PRISTINE_SHA256,
        independent_local_download_verification_pending=True,
    )
    fd = os.open(
        new_output_json, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
    )
    with os.fdopen(fd, "wb") as stream:
        stream.write((json.dumps(result, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    print("PASS:206 defined /193 active /13 inactive; only CN1,CN2,CN3,RJ1 active bits changed")
    print("CLEANED_CE_SHA256 " + result["cleaned_ce_sha256"])
    print("CLEANUP_RECORD_SHA256 " + result["cleanup_record_sha256"])
    print("PROOF_JSON_SHA256 " + digest(read(new_output_json)))
    return result
