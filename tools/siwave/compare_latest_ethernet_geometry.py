"""Compare saved Ethernet path geometry with ODB++; do not edit source CAD.

Emits hashes, electrical geometry comparison results and explicit limitations.
Does not emit SQLite account data, document/client IDs or the source project.
Ground-pour payload equality between saved CAD versions is not substituted for
a geometric CAD-to-ODB ground-surface comparison.
"""

import hashlib
import itertools
import json
import re
import shlex
import subprocess
import tarfile
import tempfile
from collections import Counter, defaultdict
from decimal import Decimal as D
from pathlib import Path

import easyeda_inventory as inventory

ROOT = Path(__file__).resolve().parents[2]
SIM = ROOT / "hardware/motherboard/simulation"
RELATIVE_SOURCE = "hardware/motherboard/easyeda/ARC Motherboard.eprj2"
SOURCE = ROOT / RELATIVE_SOURCE
EXPECTED_CURRENT = "0bf6943ff631cddba66e23c757357d3b854f65109655dc0581435bddbfd4a91b"
EXPECTED_COMMITTED = "6be9e09282548baa4233a9890a1f6c4e2917ec2f08ea4f5b3c6fabdae14c209b"
EXPECTED_ODB = "bd2c39a058211d593118552b62e7ee7adea7e3c22aa106b147def4b591d585dd"
OUTPUT = SIM / "latest-saved-ethernet-geometry-comparison-2026-12-07-0bf6943.json"
NETS = tuple(
    f"{prefix}_{direction}_{polarity}"
    for prefix in ("ETH", "KETH")
    for direction in ("TX", "RX")
    for polarity in ("P", "N")
)
LAYERS = {
    1: "top_layer",
    15: "inner_layer1",
    16: "inner_layer2",
    17: "inner_layer3",
    18: "inner_layer4",
    2: "bottom_layer",
}
MIL = D("0.0254")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def decimal(value):
    return D(str(value))


def digest(value):
    return hashlib.sha256(value).hexdigest()


def pcb(path):
    streams, active = inventory._sqlite_streams(path)
    documents = inventory.materialize(streams)
    require(len(active) == 1, "Expected one active PCB")
    document = documents[next(iter(active))]
    require(not list(inventory._active_items(document, "DELETE_DOC")), "Active PCB deleted")
    return document, documents


def line_key(layer, a, b, width):
    a, b = sorted((tuple(a), tuple(b)))
    return layer, a, b, width


def current_geometry(document, documents):
    attrs = defaultdict(dict)
    for _, payload in inventory._active_items(document, "ATTR"):
        if payload.get("key") in {"Designator", "Footprint"}:
            attrs[payload.get("parentId")][payload["key"]] = payload.get("value")
    components = dict(inventory._active_items(document, "COMPONENT"))
    members = {}
    for rid, payload in inventory._active_items(document, "PAD_NET"):
        if payload.get("padNet") in NETS:
            fields = inventory._identifier(rid, "PAD_NET")
            key = fields[1], str(fields[2])
            require(key not in members or members[key] == payload["padNet"], "Pad net ambiguity")
            members[key] = payload["padNet"]
    result = {n: {"lines": [], "vias": [], "pads": [], "component_drills": []} for n in NETS}
    for (cid, number), net in members.items():
        component = components[cid]
        require(component["layerId"] == 1, "Unsupported component side")
        angle = component.get("angle", 0) % 360
        require(angle in (0, 90, 180, 270), "Unsupported component rotation")
        for _, pad in inventory._active_items(documents[attrs[cid]["Footprint"]], "PAD"):
            if str(pad["num"]) != number:
                continue
            require(not pad.get("specialPad"), "Unsupported special-layer pad")
            x, y = decimal(pad["centerX"]), decimal(pad["centerY"])
            tx, ty = {0: (x, y), 90: (-y, x), 180: (-x, -y), 270: (y, -x)}[angle]
            cx = (decimal(component["x"]) + tx) * MIL
            cy = (decimal(component["y"]) + ty) * MIL
            width = decimal(pad["defaultPad"]["width"]) * MIL
            height = decimal(pad["defaultPad"]["height"]) * MIL
            rotation = (angle + pad.get("padAngle", 0)) % 180
            require(rotation in (0, 90), "Unsupported pad rotation")
            if rotation == 90:
                width, height = height, width
            shape = pad["defaultPad"]["padType"]
            require(shape in {"RECT", "OVAL", "ELLIPSE"}, "Unsupported pad shape")
            if shape == "ELLIPSE":
                require(width == height, "Unsupported noncircular ellipse")
            label = attrs[cid]["Designator"] + "." + number
            if pad["layerId"] == 12:
                hole = pad.get("hole")
                require(hole and hole["holeType"] == "ROUND", "Unsupported through-hole")
                require(hole["width"] == hole["height"], "Noncircular drill")
                result[net]["component_drills"].append(
                    (label, cx, cy, decimal(hole["width"]) * MIL)
                )
                layers = tuple(LAYERS.values())
            else:
                require(pad.get("hole") is None, "Unexpected single-layer hole")
                layers = (LAYERS[pad["layerId"]],)
            for layer in layers:
                result[net]["pads"].append((label, layer, shape, cx, cy, width, height))
    for (tag, _), (_, _, payload) in document.records.items():
        if not isinstance(payload, dict) or payload.get("netName") not in NETS:
            continue
        net = payload["netName"]
        if tag == "LINE":
            result[net]["lines"].append(
                line_key(
                    LAYERS[payload["layerId"]],
                    (decimal(payload["startX"]) * MIL, decimal(payload["startY"]) * MIL),
                    (decimal(payload["endX"]) * MIL, decimal(payload["endY"]) * MIL),
                    decimal(payload["width"]) * MIL,
                )
            )
        elif tag == "VIA":
            require(
                payload.get("viaType") == "NORMAL" and not payload.get("unusedInnerLayers"),
                "Unsupported via stack",
            )
            result[net]["vias"].append(
                (
                    decimal(payload["centerX"]) * MIL,
                    decimal(payload["centerY"]) * MIL,
                    decimal(payload["viaDiameter"]) * MIL,
                    decimal(payload["holeDiameter"]) * MIL,
                )
            )
        else:
            raise ValueError("Unsupported signal primitive: " + tag)
    return result


def odb_geometry(path):
    require(digest(path.read_bytes()) == EXPECTED_ODB, "ODB source changed")
    with tarfile.open(path) as archive:

        def read(name):
            return archive.extractfile("job/" + name).read().decode()

        eda = read("steps/pcb/eda/data").splitlines()
        layers = next(r for r in eda if r.startswith("LYR ")).split()[1:]
        features, symbols = {}, {}
        for layer in layers:
            rows = read("steps/pcb/layers/" + layer + "/features").splitlines()
            require("UNITS=MM" in rows, "Unexpected ODB units")
            features[layer] = [
                r for r in rows if r.startswith(("P ", "L ", "A ", "S ", "T ", "B "))
            ]
            symbols[layer] = {
                int(m[1]): m[2] for r in rows if (m := re.match(r"^\$(\d+) (\S+)", r))
            }
        components = []
        for side in ("top", "bot"):
            for row in read("steps/pcb/layers/comp_+_" + side + "/components").splitlines():
                if row.startswith("CMP "):
                    parts = shlex.split(row)
                    component = {"ref": parts[6], "pins": []}
                    components.append(component)
                elif row.startswith("TOP "):
                    component["pins"].append(shlex.split(row))
        raw = defaultdict(list)
        net, sub, snt = "", "", 0
        for row in eda:
            if row.startswith("NET "):
                net = row[4:]
            elif row.startswith("SNT "):
                sub, snt = row[4:], snt + 1
            elif row.startswith("FID ") and net in NETS:
                kind, layer_index, feature_index = row.split()[1:]
                layer = layers[int(layer_index)]
                parts = features[layer][int(feature_index)].split()
                require(parts[0] in {"P", "L"}, "Unsupported ODB signal feature")
                symbol = symbols[layer][int(parts[3] if parts[0] == "P" else parts[5])]
                dimensions = tuple(D(v) / 1000 for v in re.findall(r"[0-9]+(?:\.[0-9]+)?", symbol))
                raw[net].append(
                    {
                        "kind": kind,
                        "layer": layer,
                        "parts": parts,
                        "symbol": symbol,
                        "dimensions": dimensions,
                        "sub": sub,
                        "snt": snt,
                    }
                )
        result = {n: {"lines": [], "vias": [], "pads": [], "component_drills": []} for n in NETS}
        for net, rows in raw.items():
            for row in rows:
                parts, dims = row["parts"], row["dimensions"]
                if row["kind"] == "C" and parts[0] == "L":
                    require(
                        row["symbol"].startswith("r") and len(dims) == 1,
                        "Unsupported trace symbol",
                    )
                    result[net]["lines"].append(
                        line_key(
                            row["layer"],
                            tuple(map(D, parts[1:3])),
                            tuple(map(D, parts[3:5])),
                            dims[0],
                        )
                    )
                elif row["kind"] == "C" and row["sub"].startswith("TOP T "):
                    _, _, ci, pi = row["sub"].split()
                    component = components[int(ci)]
                    label = component["ref"] + "." + component["pins"][int(pi)][8]
                    symbol = row["symbol"]
                    shape = (
                        "RECT"
                        if symbol.startswith("rect")
                        else "OVAL"
                        if symbol.startswith("oval")
                        else "ELLIPSE"
                        if symbol.startswith("r")
                        else None
                    )
                    require(shape, "Unsupported component pad symbol")
                    width, height = (dims[0], dims[0]) if len(dims) == 1 else dims
                    rotation = int(parts[6])
                    require(rotation in (0, 1, 2, 3), "Unsupported ODB pad orientation")
                    if rotation in (1, 3):
                        width, height = height, width
                    result[net]["pads"].append(
                        (label, row["layer"], shape, D(parts[1]), D(parts[2]), width, height)
                    )
                elif row["kind"] == "H":
                    require(len(dims) == 1, "Unsupported drill shape")
                    cx, cy = D(parts[1]), D(parts[2])
                    if row["sub"].startswith("TOP T "):
                        _, _, ci, pi = row["sub"].split()
                        component = components[int(ci)]
                        label = component["ref"] + "." + component["pins"][int(pi)][8]
                        result[net]["component_drills"].append((label, cx, cy, dims[0]))
                    else:
                        copper = [r for r in rows if r["snt"] == row["snt"] and r["kind"] == "C"]
                        require(
                            len(copper) == 6
                            and {r["layer"] for r in copper} == set(LAYERS.values()),
                            "Unverified ODB via layers",
                        )
                        require(
                            all(
                                r["parts"][0] == "P"
                                and D(r["parts"][1]) == cx
                                and D(r["parts"][2]) == cy
                                and len(r["dimensions"]) == 1
                                for r in copper
                            ),
                            "Unverified via pads",
                        )
                        require(
                            len({r["dimensions"][0] for r in copper}) == 1, "Varying via pad sizes"
                        )
                        result[net]["vias"].append((cx, cy, copper[0]["dimensions"][0], dims[0]))
                elif row["kind"] == "C":
                    require(parts[0] == "P", "Unmatched copper record")
        return result


def numeric_match(left, right, identity_columns):
    grouped = defaultdict(lambda: [[], []])
    for side, rows in enumerate((left, right)):
        for row in rows:
            grouped[row[:identity_columns]][side].append(row[identity_columns:])
    maximum = D(0)
    for first, second in grouped.values():
        require(len(first) == len(second), "Physical pad/drill identity or multiplicity differs")
        best = min(
            max(abs(a - b) for x, y in zip(first, permutation) for a, b in zip(x, y))
            for permutation in itertools.permutations(second)
        )
        maximum = max(maximum, best)
    return maximum


def public_digest(payload):
    return digest(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode())


def main():
    current_hash = digest(SOURCE.read_bytes())
    require(current_hash == EXPECTED_CURRENT, "Current saved project changed")
    current, documents = pcb(SOURCE)
    baseline_bytes = subprocess.check_output(["git", "show", "HEAD:" + RELATIVE_SOURCE], cwd=ROOT)
    require(digest(baseline_bytes) == EXPECTED_COMMITTED, "Committed saved source changed")
    with tempfile.TemporaryDirectory(prefix="arc-ethernet-geometry-") as directory:
        baseline_file = Path(directory) / "baseline.eprj2"
        baseline_file.write_bytes(baseline_bytes)
        baseline, _ = pcb(baseline_file)
        payload_comparison = {}
        for tag in ("POUR", "POURED", "FILL"):
            a = dict(inventory._active_items(current, tag))
            b = dict(inventory._active_items(baseline, tag))
            payload_comparison[tag] = {
                "current_count": len(a),
                "committed_count": len(b),
                "payloads_identical": a == b,
                "current_canonical_payload_sha256": public_digest(a),
                "committed_canonical_payload_sha256": public_digest(b),
            }
    now = current_geometry(current, documents)
    prior = odb_geometry(SIM / "input/odb++_pcb_2026-12-06.tgz")
    nets = []
    for net in NETS:
        left, right = now[net], prior[net]
        lines_equal = Counter(left["lines"]) == Counter(right["lines"])
        vias_equal = Counter(left["vias"]) == Counter(right["vias"])
        pad_error = numeric_match(left["pads"], right["pads"], 3)
        drill_error = numeric_match(left["component_drills"], right["component_drills"], 1)
        require(
            lines_equal and vias_equal and pad_error < D("0.000002") and drill_error == 0,
            "Signal geometry comparison differs: " + net,
        )
        nets.append(
            {
                "net": net,
                "track_segments": len(left["lines"]),
                "track_segments_by_layer": dict(Counter(r[0] for r in left["lines"])),
                "trace_widths_mm": sorted({str(r[3]) for r in left["lines"]}),
                "track_layer_endpoint_width_multiset_exact_decimal_equal": lines_equal,
                "normal_six_layer_vias": len(left["vias"]),
                "via_xy_drill_pad_diameters_exact_decimal_equal": vias_equal,
                "component_pad_copper_layer_instances": len(left["pads"]),
                "component_drills": len(left["component_drills"]),
                "component_pad_identity_shape_layer_multiplicity_matches": True,
                "maximum_pad_center_or_dimension_difference_mm": str(pad_error),
                "component_drill_geometry_exact_decimal_equal": drill_error == 0,
            }
        )
    fill_bounds = []
    for _, payload in inventory._active_items(current, "FILL"):
        coordinates = []
        for contour in payload["path"]:
            require(contour[2] == "L", "Unsupported FILL path for bounds")
            values = contour[:2] + contour[3:]
            require(all(type(v) in (int, float) for v in values), "Unsupported FILL command")
            coordinates.extend(
                (float(decimal(values[i]) * MIL), float(decimal(values[i + 1]) * MIL))
                for i in range(0, len(values), 2)
            )
        xs, ys = zip(*coordinates)
        bounds = [min(xs), min(ys), max(xs), max(ys)]
        overlap = bounds[0] <= 50 and bounds[2] >= 0 and bounds[1] <= -165 and bounds[3] >= -200
        fill_bounds.append(
            {
                "net": payload.get("netName"),
                "layer": LAYERS[payload["layerId"]],
                "bounds_mm": bounds,
                "overlaps_ethernet_region": overlap,
            }
        )
    ground_pours = [
        p for _, p in inventory._active_items(current, "POUR") if p.get("netName") == "GND"
    ]
    archive_a, archive_b = (
        SIM / "input/odb++_pcb_2026-12-06.tgz",
        SIM / "input/odb++_pcb_2026-12-07.tgz",
    )
    with tarfile.open(archive_a) as a, tarfile.open(archive_b) as b:
        first = {m.name: digest(a.extractfile(m).read()) for m in a.getmembers() if m.isfile()}
        second = {m.name: digest(b.extractfile(m).read()) for m in b.getmembers() if m.isfile()}
        require(set(first) == set(second), "Archive member set differs")
        changed = sorted(k for k in first if first[k] != second[k])
    require(digest(SOURCE.read_bytes()) == current_hash, "Source changed during comparison")
    result = {
        "schema_version": 1,
        "recorded_on": "2026-12-07",
        "status": (
            "EIGHT_SIGNAL_PATHS_MATCH_OLDER_EXPORT_GROUND_EXPORT_EQUIVALENCE_NOT_ESTABLISHED"
        ),
        "board_pass": False,
        "current_impedance_pass": False,
        "solver_ran": False,
        "sources": {
            "current_saved_filename": SOURCE.name,
            "current_saved_sha256": current_hash,
            "current_saved_size_bytes": SOURCE.stat().st_size,
            "committed_saved_sha256": digest(baseline_bytes),
            "committed_saved_size_bytes": len(baseline_bytes),
            "read_only_active_history_materialized": True,
            "source_hash_preserved": True,
            "source_cad_or_account_metadata_published": False,
            "december_6_odb_sha256": EXPECTED_ODB,
            "december_7_odb_sha256": digest(archive_b.read_bytes()),
            "archive_changed_members": changed,
        },
        "signal_net_comparisons": nets,
        "all_eight_signal_path_comparisons_passed": True,
        "cad_pour_fill_comparison": payload_comparison,
        "ethernet_region_mm": {"x_min": 0, "x_max": 50, "y_min": -200, "y_max": -165},
        "current_solid_fill_bounds": fill_bounds,
        "current_gnd_pour_definition_count": len(ground_pours),
        "current_gnd_pour_layers": sorted(LAYERS[p["layerId"]] for p in ground_pours),
        "ground_geometry_scope": {
            "current_vs_committed_cad_all_pour_and_cached_poured_payloads_identical": all(
                payload_comparison[t]["payloads_identical"] for t in ("POUR", "POURED")
            ),
            "current_vs_committed_solid_fill_payloads_identical": payload_comparison["FILL"][
                "payloads_identical"
            ],
            "current_solid_fills_overlapping_ethernet_region": sum(
                f["overlaps_ethernet_region"] for f in fill_bounds
            ),
            "cad_poured_surface_vs_exported_gnd_surface_equivalence": "NOT_ESTABLISHED",
            "reason": (
                "Cached POURED records contain arc contours in a different coordinate "
                "representation. Exact unchanged CAD payloads are established, but a full "
                "contour/void/thermal-relief CAD-to-ODB comparison was not performed."
            ),
            "do_not_infer": (
                "Unchanged GND net names or CAD pour payloads alone do not establish that "
                "manufacturing export and native solver retained every ground surface/void "
                "correctly."
            ),
        },
        "refined_input_fill_finding": (
            "The committed saved CAD used for the original inventory already contains "
            "exactly the same three LV_RUN_RAW FILL payloads as the current dirty working "
            "file. These are not represented in the older export's LV_RUN_RAW FID "
            "membership. Physical surface presence, actual net ownership and exporter "
            "assignment require a separate all-net contour/FID audit; this comparison "
            "does not establish missing physical copper or a chronology of CAD edits."
        ),
        "impedance_interpretation": (
            "The complete eight-net trace endpoint/width/layer multisets and via geometry "
            "match the older scanned export, with component-pad geometry matching within "
            "source numerical precision. This narrows signal-path freshness uncertainty. "
            "Ground-surface export fidelity and current native import remain unverified, "
            "so older local Z0 observations are relevant diagnostics but not "
            "current-board impedance or link approval."
        ),
        "next_export": {
            "saved_project": RELATIVE_SOURCE,
            "saved_project_sha256": EXPECTED_CURRENT,
            "steps": [
                "Open this exact saved project in EasyEDA Pro and select Motherboard PCB",
                "Check current CAD DRC and unrouted nets; do not add redundant copper",
                (
                    "Resolve solid-FILL surface/net ownership in the ODB++ export; "
                    "a new archive date alone is insufficient"
                ),
                (
                    "Export to a new archive, compare geometry and net membership, "
                    "then import into a new reviewed SIwave project"
                ),
            ],
        },
        "limitations": [
            "No source CAD, account fields, document IDs or edit-user metadata emitted",
            (
                "No unrelated-net clearance/short DRC, current capacity, thermal "
                "or board operation assessment"
            ),
            (
                "No generic arbitrary-arc ground-surface conversion or exact ground "
                "CAD-to-ODB equivalence proof"
            ),
            (
                "Local impedance scans are not full 3D launch/TDR, IBIS data-waveform "
                "or Ethernet-frame validation"
            ),
            "No automatic copper repair, snapping or net bridging",
        ],
        "related_observations": "ethernet-impedance-scan-observations-2026-12-07.json",
        "related_current_input_contact_audit": (
            "latest-saved-input-path-contact-audit-2026-12-07.json"
        ),
    }
    OUTPUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("Eight Ethernet track/via paths match ODB; ground export equivalence remains unproven.")
    print(str(OUTPUT.relative_to(ROOT)))


if __name__ == "__main__":
    main()
