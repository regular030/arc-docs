"""Empirical DP/DN flagged-CSV multiset match; no undocumented format inference.

Pure IronPython2.7 filesystem work in the exact fresh z8 project. Keeps every
leg/row separately. Numeric meaning of HotSpot columns is supported only by
matching actual CSV records. Differential completeness is never assumed. No COM/solver.
"""

import hashlib
import json
import math
import os
import shlex

READER_SHA256 = "aebda5200bf764b5c90725c3e963ddc759cdd385cf3f669e918d296f04950d96"
PROJECT_TAIL = "/runs/z8565661de7642/p.siw"
COORDINATE_TOLERANCE_MM = 0.000001
IMPEDANCE_TOLERANCE_OHM = 0.0005


def require(value, message):
    if not value:
        raise ValueError(message)


def execute_source(source, path, namespace):
    exec(compile(source, path, "exec"), namespace)


def load_reader(path):
    with open(path, "rb") as stream:
        data = stream.read()
    require(hashlib.sha256(data).hexdigest() == READER_SHA256, "Wrong reviewed native reader")
    namespace = {"__name__": "arc_mdi_readonly_reader"}
    execute_source(data, path, namespace)
    require(namespace["PROJECT_TAIL"] == PROJECT_TAIL, "Stale native project identity")
    return namespace


def hotspot_candidates(text, target_nets):
    rows = [(i, shlex.split(line)) for i, line in enumerate(text.splitlines(), 1) if line.strip()]
    require(rows and rows[0][1] == ["UNIT", "ohm"], "Unexpected native HotSpot unit header")
    differential, other = [], 0
    for index, fields in rows[1:]:
        require(len(fields) in (11, 12), "Unknown HotSpot row width at line" + str(index))
        if len(fields) == 11:
            other += 1
            continue
        require(fields[-1] in ("DP", "DN"), "Unknown tagged HotSpot record")
        suffix = "_P" if fields[-1] == "DP" else "_N"
        require(fields[9].endswith(suffix), "Differential tag does not match native leg suffix")
        require(fields[9] in target_nets, "Unexpected differential candidate net")
        values = [float(fields[i]) for i in (1, 2, 4, 5, 8)]
        require(
            all(not math.isnan(v) and not math.isinf(v) for v in values),
            "Nonfinite HotSpot candidate",
        )
        require(values[4] > 0, "Invalid HotSpot candidate impedance")
        differential.append(
            {
                "native_line": index,
                "native_tag": fields[-1],
                "net": fields[9],
                "start_layer": fields[3],
                "end_layer": fields[6],
                "start_mm_candidate": [1000 * values[0], 1000 * values[1]],
                "end_mm_candidate": [1000 * values[2], 1000 * values[3]],
                "impedance_ohm_candidate": values[4],
                "uninterpreted_field0": fields[0],
                "uninterpreted_field7": fields[7],
                "uninterpreted_field10": fields[10],
            }
        )
    require(differential, "No differential candidates in native text")
    tag_counts = {"DP": 0, "DN": 0}
    for record in differential:
        tag_counts[record["native_tag"]] += 1
    return {
        "differential_records": differential,
        "differential_tag_counts": tag_counts,
        "dp_positive_dn_negative_suffixes_verified": True,
        "untagged_rows_not_interpreted_as_differential": other,
        "nonempty_lines": len(rows),
    }


def coordinate_error(left, right):
    return max(abs(a - b) for a, b in zip(left, right))


def compare(csv_record, candidate):
    if (
        csv_record["net"] != candidate["net"]
        or csv_record["layer"] != candidate["start_layer"]
        or csv_record["layer"] != candidate["end_layer"]
    ):
        return None
    dz = abs(csv_record["impedance_ohm"] - candidate["impedance_ohm_candidate"])
    forward = max(
        coordinate_error(csv_record["start_mm"], candidate["start_mm_candidate"]),
        coordinate_error(csv_record["end_mm"], candidate["end_mm_candidate"]),
    )
    reverse = max(
        coordinate_error(csv_record["start_mm"], candidate["end_mm_candidate"]),
        coordinate_error(csv_record["end_mm"], candidate["start_mm_candidate"]),
    )
    error = min(forward, reverse)
    if dz <= IMPEDANCE_TOLERANCE_OHM and error <= COORDINATE_TOLERANCE_MM:
        return {
            "coordinate_error_mm": error,
            "impedance_error_ohm": dz,
            "endpoint_order_reversed": reverse < forward,
        }
    return None


def match_records(csv_records, native):
    require(csv_records, "Actual flagged table must be nonempty")
    differential, used, matches, ambiguous = native["differential_records"], set(), [], 0
    for row in csv_records:
        choices = []
        for i, candidate in enumerate(differential):
            if i not in used:
                errors = compare(row, candidate)
                if errors is not None:
                    choices.append((i, errors))
        require(choices, "No unused differential match for flagged CSV row" + str(row["csv_row"]))
        # Preserve multiplicity; identical rows are not collapsed into one record.
        if len(choices) > 1:
            ambiguous += 1
        i, errors = choices[0]
        used.add(i)
        matches.append(
            dict(errors, csv_row=row["csv_row"], native_line=differential[i]["native_line"])
        )
    remaining = [r for i, r in enumerate(differential) if i not in used]
    per_leg_layer = []
    for net, layer in sorted(set((r["net"], r["start_layer"]) for r in differential)):
        selected = [r for r in differential if r["net"] == net and r["start_layer"] == layer]
        per_leg_layer.append(
            {
                "net": net,
                "layer": layer,
                "differential_candidate_records": len(selected),
                "minimum_differential_candidate": min(
                    selected, key=lambda r: r["impedance_ohm_candidate"]
                ),
                "maximum_differential_candidate": max(
                    selected, key=lambda r: r["impedance_ohm_candidate"]
                ),
            }
        )
    return {
        "all_csv_rows_have_distinct_differential_matches": True,
        "csv_flagged_leg_records": len(csv_records),
        "differential_candidate_records": len(differential),
        "differential_tag_counts": native["differential_tag_counts"],
        "dp_positive_dn_negative_suffixes_verified": True,
        "matched_distinct_differential_rows": len(used),
        "unmatched_differential_rows": len(remaining),
        "rows_with_multiple_eligible_matches": ambiguous,
        "individual_equal_record_identity_is_not_claimed": bool(ambiguous),
        "differential_and_flagged_csv_are_same_record_multiset": len(remaining) == 0,
        "coordinates_metres_to_mm_empirically_supported_for_matched_rows": True,
        "column8_ohms_empirically_supported_for_matched_rows": True,
        "coordinate_tolerance_mm": COORDINATE_TOLERANCE_MM,
        "impedance_tolerance_ohm": IMPEDANCE_TOLERANCE_OHM,
        "max_match_coordinate_error_mm": max(r["coordinate_error_mm"] for r in matches),
        "max_match_impedance_error_ohm": max(r["impedance_error_ohm"] for r in matches),
        "matches": matches,
        "unmatched_differential_candidates": remaining,
        "per_leg_layer_differential_candidates": per_leg_layer,
        "all_differential_candidates": differential,
        "complete_normal_and_flagged_profile_proven": False,
        "complete_route_coverage_proven": False,
        "untagged_rows_not_interpreted_as_differential": native[
            "untagged_rows_not_interpreted_as_differential"
        ],
    }


def inspect_match(config):
    reader = load_reader(config["reader_file"])
    project = config["project_file"]
    require(
        reader["canonical"](project).replace("\\", "/").endswith(PROJECT_TAIL),
        "Wrong fresh native project",
    )
    root = os.path.dirname(project)
    before = reader["digest"](project)
    assets = {}
    for role in ("csv", "hotspot"):
        path = config[role + "_file"]
        reader["contained"](path, root)
        assets[role] = reader["read_asset"](path)
    flags = reader["inspect_csv"](assets["csv"]["text"])
    candidates = hotspot_candidates(assets["hotspot"]["text"], reader["NETS"])
    matched = match_records(flags["records"], candidates)
    result = {
        "status": "NATIVE_FLAGGED_CSV_DP_DN_MULTISET_CORRESPONDENCE_VERIFIED",
        "native_project": PROJECT_TAIL.lstrip("/"),
        "native_project_sha256": before,
        "simulation_name": reader["SIMULATION"],
        "matcher": matched,
        "source_assets": {
            r: {k: a[k] for k in ("bytes", "sha256", "encoding")} for r, a in assets.items()
        },
        "board_pass": False,
        "full_channel_qualified": False,
        "hardware_order_approval": False,
        "limits": [
            "DP/DN column meaning is empirical from this actual CSV match; "
            "the native text format is not documented.",
            "A matching DP/DN dump may contain only flagged sections. "
            "It does not prove a complete profile.",
            "Keep both P/N legs and every duplicate row; "
            "do not count them as independent full channels.",
            "Local 2D scan only; preliminary Dk, omitted zero-thickness mask, "
            "and minimum 0.1 mm processing remain.",
        ],
    }
    for role, asset in assets.items():
        require(
            reader["digest"](config[role + "_file"]) == asset["sha256"],
            "Native export changed during matching",
        )
    require(reader["digest"](project) == before, "Native project changed during inspection")
    result["native_project_preserved"] = True
    output = config.get("output_json")
    if output:
        reader["contained"](output, root)
        require(not os.path.exists(output), "Do not overwrite a historical match")
        fd = os.open(output, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0))
        with os.fdopen(fd, "wb") as stream:
            stream.write((json.dumps(result, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    return result


def print_summary(result):
    skip = ("matches", "all_differential_candidates", "unmatched_differential_candidates")
    summary = {k: v for k, v in result["matcher"].items() if k not in skip}
    print("Z0_DIFFERENTIAL_CORRESPONDENCE " + json.dumps(summary, sort_keys=True))
    print("Z0_ASSET_HASHES " + json.dumps(result["source_assets"], sort_keys=True))
