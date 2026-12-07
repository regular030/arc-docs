"""Read-only contact comparison of the current saved CAD and older ODB++.

Only allowlisted electrical geometry is emitted. The working project is opened
query-only, its active history is materialized, and its hash is checked again.
No CAD, account metadata, solver setup, routing repair or DRC is produced.
"""

import hashlib
import itertools
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import audit_input_path_contacts as old
import easyeda_inventory as inventory

ROOT = Path(__file__).resolve().parents[2]
SIM = ROOT / "hardware/motherboard/simulation"
SOURCE = ROOT / "hardware/motherboard/easyeda/ARC Motherboard.eprj2"
SOURCE_HASH = "0bf6943ff631cddba66e23c757357d3b854f65109655dc0581435bddbfd4a91b"
OUTPUT = SIM / "latest-saved-input-path-contact-audit-2026-12-07-0bf6943.json"
STEM = "lv-run-raw-latest-saved-contact-audit-2026-12-07-0bf6943"
NET = "LV_RUN_RAW"
MIL = 0.0254


def require(condition, message):
    if not condition:
        raise ValueError(message)


def edges(points):
    return list(zip(points, points[1:] + points[:1]))


def polygon_from_fill(payload):
    require(
        payload.get("layerId") == 1
        and payload.get("fillStyle") == "SOLID"
        and len(payload.get("path", [])) == 1,
        "Unsupported fill layer, style, holes or multiple contours",
    )
    raw = payload["path"][0]
    require(len(raw) >= 9 and raw[2] == "L", "Unsupported fill path")
    values = raw[:2] + raw[3:]
    require(
        len(values) % 2 == 0 and all(type(v) in (int, float) and math.isfinite(v) for v in values),
        "Unsupported fill path command or coordinate",
    )
    points = [(values[i] * MIL, values[i + 1] * MIL) for i in range(0, len(values), 2)]
    if points[0] == points[-1]:
        points.pop()
    require(len(points) >= 3, "Degenerate fill")
    boundary = edges(points)
    require(all(a != b for a, b in boundary), "Zero-length fill edge")
    for i, (a, b) in enumerate(boundary):
        for j, (c, d) in enumerate(boundary[:i]):
            if i - j == 1 or (i == len(boundary) - 1 and j == 0):
                continue
            require(old.segment_distance(a, b, c, d) > 0, "Self-intersecting fill")
    area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in boundary)) / 2
    require(area > 0, "Zero-area fill")
    return {"type": "polygon", "points": points, "layer": "top_layer", "area_mm2": area}


def inside(point, points):
    x, y = point
    result = False
    for (ax, ay), (bx, by) in edges(points):
        if old.point_segment(point, (ax, ay), (bx, by)) == 0:
            return True
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            result = not result
    return result


def boundary_points(obj):
    if obj["type"] == "polygon":
        return obj["points"]
    require(obj["type"] == "rect", "Unsupported boundary shape")
    x1, y1, x2, y2 = obj["box"]
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


def gap(first, second):
    if first["layer"] != second["layer"]:
        return math.inf
    if first["type"] != "polygon" and second["type"] != "polygon":
        return old.gap(first, second)
    if first["type"] != "polygon":
        first, second = second, first
    points = first["points"]
    if second["type"] == "capsule":
        if inside(second["a"], points) or inside(second["b"], points):
            return -second["radius"]
        return (
            min(old.segment_distance(second["a"], second["b"], a, b) for a, b in edges(points))
            - second["radius"]
        )
    other = boundary_points(second)
    if any(inside(p, points) for p in other) or any(inside(p, other) for p in points):
        return 0.0
    return min(old.segment_distance(a, b, c, d) for a, b in edges(points) for c, d in edges(other))


def connected_groups(objects):
    parent = list(range(len(objects)))

    def find(index):
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    for i, obj in enumerate(objects):
        for j, other in enumerate(objects[:i]):
            if gap(obj, other) <= 0:
                parent[find(i)] = find(j)
    result = defaultdict(list)
    for i in range(len(objects)):
        result[find(i)].append(i)
    return sorted(
        result.values(), key=lambda group: min(objects[i].get("pin", "~") for i in group)
    )


def read_saved_geometry(path):
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    require(
        before == SOURCE_HASH, "Current saved CAD changed; review this audit before reusing it"
    )
    streams, active = inventory._sqlite_streams(path)
    documents = inventory.materialize(streams)
    require(len(active) == 1, "Expected one active PCB")
    document = documents.get(next(iter(active)))
    require(document is not None and document.doc_type == "PCB", "Active PCB missing")
    require(not list(inventory._active_items(document, "DELETE_DOC")), "Active PCB deleted")
    attrs = defaultdict(dict)
    for _, payload in inventory._active_items(document, "ATTR"):
        if payload.get("key") in {"Designator", "Footprint"}:
            attrs[payload.get("parentId")][payload["key"]] = payload.get("value")
    components = dict(inventory._active_items(document, "COMPONENT"))
    members = set()
    for record_id, payload in inventory._active_items(document, "PAD_NET"):
        if payload.get("padNet") == NET:
            fields = inventory._identifier(record_id, "PAD_NET")
            members.add((fields[1], str(fields[2])))
    objects = []
    for component_id, number in sorted(members):
        component = components[component_id]
        footprint = documents[attrs[component_id]["Footprint"]]
        require(component["layerId"] == 1, "Unsupported component side")
        angle = component.get("angle", 0)
        require(angle % 90 == 0, "Unsupported component rotation")
        radians = math.radians(angle)
        cosine, sine = round(math.cos(radians), 12), round(math.sin(radians), 12)
        matched = 0
        for _, pad in inventory._active_items(footprint, "PAD"):
            if str(pad["num"]) != number:
                continue
            matched += 1
            require(pad["layerId"] == 1 and pad.get("hole") is None, "Unsupported pad layer/hole")
            x, y = pad["centerX"], pad["centerY"]
            cx = (component["x"] + x * cosine - y * sine) * MIL
            cy = (component["y"] + x * sine + y * cosine) * MIL
            shape = pad["defaultPad"]
            width, height = shape["width"] * MIL, shape["height"] * MIL
            rotation = (angle + pad.get("padAngle", 0)) % 180
            require(rotation in (0, 90), "Unsupported pad rotation")
            if rotation == 90:
                width, height = height, width
            obj = {
                "pin": attrs[component_id]["Designator"] + "." + number,
                "layer": "top_layer",
                "xy_mm": [cx, cy],
            }
            if shape["padType"] == "RECT":
                require(not shape.get("radius"), "Unsupported rounded rectangle")
                obj.update(
                    type="rect",
                    box=(cx - width / 2, cy - height / 2, cx + width / 2, cy + height / 2),
                )
            elif shape["padType"] == "OVAL":
                if width >= height:
                    obj.update(
                        type="capsule",
                        a=(cx - (width - height) / 2, cy),
                        b=(cx + (width - height) / 2, cy),
                        radius=height / 2,
                    )
                else:
                    obj.update(
                        type="capsule",
                        a=(cx, cy - (height - width) / 2),
                        b=(cx, cy + (height - width) / 2),
                        radius=width / 2,
                    )
            else:
                raise ValueError("Unsupported pad shape")
            objects.append(obj)
        require(matched, "Missing footprint pad")
    for (tag, _), (_, _, payload) in document.records.items():
        if not isinstance(payload, dict) or payload.get("netName") != NET:
            continue
        require(tag in {"LINE", "FILL"}, "Unsupported assigned-net primitive")
        require(payload["layerId"] == 1, "Unsupported trace/fill layer")
        if tag == "LINE":
            objects.append(
                {
                    "type": "capsule",
                    "layer": "top_layer",
                    "a": (payload["startX"] * MIL, payload["startY"] * MIL),
                    "b": (payload["endX"] * MIL, payload["endY"] * MIL),
                    "radius": payload["width"] * MIL / 2,
                }
            )
        else:
            objects.append(polygon_from_fill(payload))
    require(
        before == hashlib.sha256(path.read_bytes()).hexdigest(), "Saved CAD changed while reading"
    )
    return objects, before


def _shape_coordinates(obj):
    if obj["type"] == "rect":
        return tuple(obj["box"])
    return (*obj["a"], *obj["b"], obj["radius"])


def pad_comparison_error(current, previous):
    maximum = 0.0
    labels = {o["pin"] for o in current if "pin" in o}
    require(labels == {o["pin"] for o in previous if "pin" in o}, "Pad identities changed")
    for label in labels:
        left = [o for o in current if o.get("pin") == label]
        right = [o for o in previous if o.get("pin") == label]
        require(len(left) == len(right), "Physical pad multiplicity changed")
        best = math.inf
        for permutation in itertools.permutations(right):
            if any(a["type"] != b["type"] for a, b in zip(left, permutation)):
                continue
            error = max(
                abs(x - y)
                for a, b in zip(left, permutation)
                for x, y in zip(_shape_coordinates(a), _shape_coordinates(b))
            )
            best = min(best, error)
        require(math.isfinite(best), "Pad shape type changed")
        maximum = max(maximum, best)
    return maximum


def line_key(obj):
    first, second = sorted((tuple(obj["a"]), tuple(obj["b"])))
    return tuple(round(v, 6) for v in (*first, *second, obj["radius"] * 2))


def audit():
    current, digest = read_saved_geometry(SOURCE)
    previous, _, old_digest = old.read_geometry(old.ARCHIVE)
    counts = Counter(
        "pad" if "pin" in o else "fill" if o["type"] == "polygon" else "track" for o in current
    )
    require(counts == {"pad": 29, "track": 30, "fill": 3}, "Saved geometry inventory changed")
    require(
        Counter(o["pin"] for o in current if "pin" in o)
        == Counter(o["pin"] for o in previous if "pin" in o),
        "Pad membership differs",
    )
    same_lines = Counter(
        line_key(o) for o in current if o["type"] == "capsule" and "pin" not in o
    ) == Counter(line_key(o) for o in previous if "pin" not in o)
    require(same_lines, "Track geometry changed")
    pad_error = pad_comparison_error(current, previous)
    require(pad_error < 0.000002, "Pad geometry differs beyond source precision")
    groups = connected_groups(current)
    without_fills = connected_groups([o for o in current if o["type"] != "polygon"])
    older_groups = old.connected_groups(previous)
    require(
        len(groups) == 1 and len(without_fills) == len(older_groups) == 10,
        "Contact result differs from reviewed observation",
    )
    return {
        "schema_version": 1,
        "recorded_on": "2026-12-07",
        "status": "LATEST_SAVED_NET_GEOMETRY_CONNECTED_FRESH_MANUFACTURING_EXPORT_REQUIRED",
        "net": NET,
        "source": {
            "file": SOURCE.name,
            "size_bytes": SOURCE.stat().st_size,
            "sha256": digest,
            "user_working_file_not_published": True,
            "saved_history_materialized": True,
            "read_only_source_hash_preserved": True,
        },
        "older_export": {
            "file": str(old.ARCHIVE.relative_to(ROOT)).replace("\\", "/"),
            "sha256": old_digest,
            "shape_count": len(previous),
            "contact_groups": len(older_groups),
            "solid_fill_count": 0,
            "scope": (
                "LV_RUN_RAW-assigned FID copper only. Not an all-net search for physical "
                "surface contours; surface ownership may differ from intended CAD net."
            ),
            "independent_orphan_surface_proof": {
                "layer": "top_layer",
                "surface_fids": [0, 1, 2],
                "full_contours_match_cad_fills": True,
                "eda_net_owner": None,
                "scope": (
                    "Independent team contour/FID audit confirmed these physical surfaces "
                    "exist but have no EDA net ownership in the December 6 export. "
                    "The ten-group result concerns assigned membership only."
                ),
            },
        },
        "latest_saved": {
            "shape_count": len(current),
            "physical_pad_shapes": counts["pad"],
            "track_shapes": counts["track"],
            "solid_fill_polygons": counts["fill"],
            "contact_groups": len(groups),
            "contact_groups_without_fills": len(without_fills),
            "track_geometry_matches_older_export_to_1nm_rounding": same_lines,
            "maximum_pad_geometry_coordinate_difference_mm": pad_error,
            "fill_areas_mm2": [o["area_mm2"] for o in current if o["type"] == "polygon"],
            "pad_instances": sorted(o["pin"] for o in current if "pin" in o),
        },
        "method": {
            "history": (
                "Existing read-only SQLite authenticated-history materializer; "
                "account/edit-user metadata is excluded"
            ),
            "coordinates": (
                "PCB mil coordinates converted to mm; footprint pad centers "
                "transformed by component placement/rotation"
            ),
            "pads": "28 rectangles and 1 oval; duplicate pin 8 physical pad instances retained",
            "fills": (
                "Simple single-contour solid polygons, explicitly reject curves, holes, "
                "self-intersections and unsupported primitives; use solid interior, "
                "not only outline"
            ),
            "contacts": (
                "Same-layer rectangle/capsule/polygon interior and boundary contact graph "
                "at zero added clearance; no snapping or geometry healing"
            ),
            "comparison": (
                "All 30 tracks match old ODB at 1 nm coordinate rounding; "
                "pad coordinate difference is source-format numerical precision"
            ),
            "fill_outline_width": (
                "Solid polygon interiors used; optional outline-width expansion "
                "is not required to obtain the connected result"
            ),
        },
        "conclusion": (
            "The ten-island LV_RUN_RAW-assigned FID subset does not represent the saved "
            "net: three solid fills connect all 29 physical pad shapes in CAD. Physical "
            "surfaces exist in the December 6 export as exact matching TOP surface FIDs "
            "0/1/2 without EDA net ownership, as independently verified. Do not add "
            "redundant copper from this membership-filtered graph; resolve export "
            "membership and native connectivity."
        ),
        "required_next_evidence": [
            "Run current-CAD DRC and unrouted-net checks",
            (
                "Open the exact hardware/motherboard/easyeda/ARC Motherboard.eprj2 "
                "saved project, verify the active Motherboard PCB, and resolve "
                "solid-FILL surface ownership before re-exporting"
            ),
            (
                "Import into a new guarded SIwave project and verify current "
                "geometry/connectivity before rerunning input DCIR"
            ),
        ],
        "limitations": [
            "Only this net's saved geometry was reconstructed; unsaved editor state is not read",
            (
                "No unrelated-net clearance/short DRC, polygon fabrication export, "
                "ampacity, thermal, whole-board or SIwave solver pass"
            ),
            (
                "The three fills may cross other nets or have inadequate width/clearance; "
                "not evaluated by this net-exclusive contact audit"
            ),
            (
                "Existing mandatory 2 A XH connector qualification issue "
                "is independent of these connections"
            ),
            (
                "Previous SIwave solutions still describe the older export, "
                "not this current saved geometry"
            ),
        ],
        "geometry": current,
        "board_pass": False,
        "solver_ran": False,
        "diagram": "plots/" + STEM + ".png",
    }


def render(report):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Polygon, Rectangle

    fig, ax = plt.subplots(figsize=(11, 11))
    for obj in report["geometry"]:
        if obj["type"] == "polygon":
            ax.add_patch(
                Polygon(
                    obj["points"],
                    closed=True,
                    facecolor="#aedccc",
                    edgecolor="#267761",
                    linewidth=1.1,
                    alpha=0.7,
                    zorder=1,
                )
            )
        elif obj["type"] == "rect":
            x1, y1, x2, y2 = obj["box"]
            ax.add_patch(Rectangle((x1, y1), x2 - x1, y2 - y1, facecolor="#174f7e", zorder=3))
        else:
            a, b, radius = obj["a"], obj["b"], obj["radius"]
            length = math.dist(a, b)
            if length:
                nx, ny = -(b[1] - a[1]) * radius / length, (b[0] - a[0]) * radius / length
                corners = [
                    (a[0] + nx, a[1] + ny),
                    (b[0] + nx, b[1] + ny),
                    (b[0] - nx, b[1] - ny),
                    (a[0] - nx, a[1] - ny),
                ]
                ax.add_patch(
                    Polygon(corners, closed=True, facecolor="#174f7e", linewidth=0, zorder=2)
                )
            for point in (a, b):
                ax.add_patch(Circle(point, radius, facecolor="#174f7e", linewidth=0, zorder=2))
    label_offsets = {
        "R68.1": (-45, 15),
        "QH1.5": (45, 4),
        "Q4.5": (-45, -15),
        "U8.20": (35, 0),
        "C32.2": (35, 10),
        "D3.2": (35, 10),
    }
    for obj in report["geometry"]:
        if obj.get("pin") in label_offsets:
            ax.annotate(
                obj["pin"],
                obj["xy_mm"],
                xytext=label_offsets[obj["pin"]],
                textcoords="offset points",
                fontsize=10,
                arrowprops={"arrowstyle": "-", "color": "#40536c"},
                bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.85},
                zorder=5,
            )
    ax.set_aspect("equal")
    ax.autoscale_view()
    ax.margins(x=0.24, y=0.08)
    ax.set_xlabel("Saved PCB X, mm")
    ax.set_ylabel("Saved PCB Y, mm")
    ax.grid(alpha=0.17)
    ax.set_title(
        "Current saved LV_RUN_RAW: one connected geometry group\n"
        "29 pad shapes + 30 tracks + 3 solid TOP fills",
        fontsize=15,
        pad=17,
    )
    fig.text(
        0.06,
        0.055,
        "Green: saved solid fill interiors. Blue: pads/tracks. Geometry diagram, "
        "not a simulated field.\nOld LV_RUN_RAW-assigned FIDs yield 10 groups; "
        "export surface/net ownership needs review.\nConnectivity only: clearance, "
        "shorts, width/current capacity and whole-board operation remain unverified.",
        fontsize=10,
        linespacing=1.5,
    )
    fig.subplots_adjust(bottom=0.17, top=0.90, left=0.11, right=0.95)
    destination = SIM / "plots"
    destination.mkdir(exist_ok=True)
    fig.savefig(destination / (STEM + ".png"), dpi=160, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    result = audit()
    OUTPUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    render(result)
    print("Current saved LV_RUN_RAW:62 shapes,1 group; older ODB:59 shapes,10 groups.")
    print(str(OUTPUT.relative_to(ROOT)))
