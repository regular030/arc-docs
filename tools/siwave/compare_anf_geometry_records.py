#!/usr/bin/env python3
"""Conservative record comparison for observed SIwave Generic ANF exports.

This is deliberately NOT a polygon union/arc interpreter. Identical complete
geometry records prove those exported representations are unchanged. Changed
target-net copper never passes a full occupied-copper equivalence check here:
it requires a separately validated curve-aware comparator. Cutouts remain part
of their parent plane records and are never dropped or flattened.
"""
from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re


class UnsupportedAnf(ValueError):
    """Reject an unreviewed format rather than silently omitting geometry."""


def require(condition, message):
    if not condition:
        raise UnsupportedAnf(message)


def number_token(token):
    """Normalize numeric spelling without rounding coordinates or other fields."""
    try:
        value = Decimal(token)
    except InvalidOperation:
        return token
    require(value.is_finite(), "Nonfinite numeric token")
    # Decimal normalization uses the process precision; do not use it here.
    return value


def canonical_tokens(line):
    return tuple(number_token(token) for token in line.split())


def section(lines, name):
    start = [i for i, line in enumerate(lines) if line.strip() == "B_" + name]
    stop = [i for i, line in enumerate(lines) if line.strip() == "E_" + name]
    require(len(start) == len(stop) == 1 and start[0] < stop[0], "Missing/ambiguous section " + name)
    return lines[start[0] + 1 : stop[0]]


def parse_text(text):
    lines = text.splitlines()
    units = [line.strip() for line in lines if line.startswith("UNITS ")]
    require(len(units) == 1, "Missing/ambiguous units")
    names = {}
    for line in section(lines, "NETS"):
        parts = line.split()
        # This exactly matches the observed export dialect. Other name formats
        # require review; guessing quote/backtick escaping is unsafe.
        require(len(parts) == 6 and parts[0].isdigit(), "Unsupported net declaration")
        index = int(parts[0])
        require(index not in names and parts[1] not in names.values(), "Duplicate net identity")
        names[index] = parts[1]
    records = []
    current = None
    for line in section(lines, "GEOMETRY"):
        if not line.strip():
            continue
        if re.match(r"^  [A-Z]\s", line):
            parts = line.split()
            require(parts[0] in {"T", "P", "V", "X"}, "Unsupported geometry record " + parts[0])
            require(len(parts) > 2 and parts[1].isdigit(), "Invalid geometry header")
            index = int(parts[1])
            require(index in names, "Unknown geometry net index")
            if current is not None:
                records.append(current)
            header = tuple([parts[0], names[index]] + [number_token(token) for token in parts[2:]])
            current = {"kind": parts[0], "net": names[index], "header": header, "body": []}
        else:
            require(current is not None and line.startswith("    "), "Unrecognized geometry record layout")
            current["body"].append(canonical_tokens(line))
    if current is not None:
        records.append(current)
    require(records, "No geometry records")
    for record in records:
        record["body"] = tuple(record["body"])
    ancillary = {}
    # Complete raw pad-stack and custom-pad definitions are retained. This
    # includes layer spans, holes, offsets and fields whose meanings are not
    # guessed by this conservative comparator.
    for name in ("MATERIALS", "LAYERS", "NEGATIVE_LAYERS", "PADSTACKS", "PAD_SHAPES"):
        if name == "PAD_SHAPES":
            candidates = [i for i, line in enumerate(lines) if line.startswith("B_PAD_SHAPES ")]
            ends = [i for i, line in enumerate(lines) if line.strip() == "E_PAD_SHAPES"]
            require(len(candidates) == len(ends) == 1, "Missing/ambiguous custom pad definitions")
            body = lines[candidates[0] : ends[0]]
        else:
            body = section(lines, name)
        ancillary[name] = tuple(canonical_tokens(line) for line in body if line.strip())
    return {"units": canonical_tokens(units[0]), "nets": set(names.values()), "records": records, "ancillary": ancillary}


def counter(records, target=None, kind=None, exclude_target=False):
    return Counter(
        (record["header"], record["body"])
        for record in records
        if (target is None or (record["net"] != target if exclude_target else record["net"] == target))
        and (kind is None or record["kind"] in kind)
    )


def compare(before, after, target="LOGIC_5V"):
    require(target in before["nets"] and target in after["nets"], "Target net absent")
    same_nets = before["nets"] == after["nets"]
    same_units = before["units"] == after["units"]
    ancillary = {key: before["ancillary"][key] == after["ancillary"][key] for key in before["ancillary"]}
    same_other = counter(before["records"], target, exclude_target=True) == counter(after["records"], target, exclude_target=True)
    same_pads_vias = counter(before["records"], kind={"X", "V"}) == counter(after["records"], kind={"X", "V"})
    same_target = counter(before["records"], target) == counter(after["records"], target)
    unchanged = same_nets and same_units and all(ancillary.values()) and same_other and same_pads_vias and same_target
    if unchanged:
        status = "EXPORTED_GEOMETRY_RECORDS_UNCHANGED"
    elif same_nets and same_units and all(ancillary.values()) and same_other and same_pads_vias:
        status = "TARGET_COPPER_CHANGED_UNION_EQUIVALENCE_NOT_ESTABLISHED"
    else:
        status = "NON_TARGET_OR_PAD_VIA_DEFINITION_CHANGED_REVIEW_REQUIRED"
    return {
        "status": status,
        "target_net": target,
        "net_names_unchanged": same_nets,
        "units_unchanged": same_units,
        "ancillary_sections_unchanged": ancillary,
        "other_net_geometry_records_unchanged": same_other,
        "all_pad_and_via_records_unchanged": same_pads_vias,
        "target_geometry_records_unchanged": same_target,
        "complete_exported_geometry_records_unchanged": unchanged,
        "target_before_counts": dict(Counter(record["kind"] for record in before["records"] if record["net"] == target)),
        "target_after_counts": dict(Counter(record["kind"] for record in after["records"] if record["net"] == target)),
        "scope": "Exact numeric-token/opaque-record comparison for observed Generic ANF dialect. Geometry IDs resolved to net names. Nested cutouts retained. No geometry changed, no arcs flattened, no snapping or coordinate tolerance.",
        "limitations": [
            "A changed target copper representation requires a separately validated curve-aware occupied-union comparison; this tool does not establish its equivalence.",
            "Identical export geometry does not establish that the original board is fully connected, correctly imported or electrically qualified.",
            "Native disjoint/DC-short results and source evidence must be reviewed separately.",
        ],
    }


def compare_files(before_path, after_path, target="LOGIC_5V"):
    before_bytes = before_path.read_bytes()
    after_bytes = after_path.read_bytes()
    result = compare(parse_text(before_bytes.decode("utf-8-sig")), parse_text(after_bytes.decode("utf-8-sig")), target)
    result["before_file"] = str(before_path)
    result["after_file"] = str(after_path)
    result["before_sha256"] = hashlib.sha256(before_bytes).hexdigest()
    result["after_sha256"] = hashlib.sha256(after_bytes).hexdigest()
    require(before_path.read_bytes() == before_bytes and after_path.read_bytes() == after_bytes, "Input changed during audit")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--net", default="LOGIC_5V")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = compare_files(args.before, args.after, args.net)
    rendered = json.dumps(result, indent=2) + "\n"
    if args.output:
        require(args.output.resolve() not in (args.before.resolve(), args.after.resolve()), "Refuse to overwrite an input")
        require(not args.output.exists(), "Refuse to overwrite an existing audit")
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
