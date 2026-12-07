"""Read-only LV_RUN_RAW contact audit and diagram from the committed ODB++.

No snapping, healing, new routing, or solver result is produced. Supports the
rectangular/oval pads and round-ended straight tracks present on this net;
rejects other copper primitives instead of silently omitting them.
"""

import csv
import hashlib
import json
import math
import os
import re
import shlex
import tarfile
import tempfile
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SIM = ROOT / "hardware/motherboard/simulation"
ARCHIVE = SIM / "input/odb++_pcb_2026-12-06.tgz"
EXPECTED_SHA256 = "bd2c39a058211d593118552b62e7ee7adea7e3c22aa106b147def4b591d585dd"
OUTPUT = SIM / "source-input-path-contact-audit-2026-12-07.json"
STEM = "lv-run-raw-source-copper-islands-2026-12-07"
COLORS = (
    "#1769aa",
    "#d17a00",
    "#26864c",
    "#bf3f3f",
    "#8356a1",
    "#916344",
    "#c04986",
    "#61747d",
    "#848600",
    "#008b92",
)


def point_segment(point, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    fraction = (
        max(0, min(1, ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / (dx * dx + dy * dy)))
        if dx or dy
        else 0
    )
    return math.hypot(point[0] - a[0] - fraction * dx, point[1] - a[1] - fraction * dy)


def cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def segment_distance(a, b, c, d):
    boxes_overlap = max(min(a[0], b[0]), min(c[0], d[0])) <= min(
        max(a[0], b[0]), max(c[0], d[0])
    ) and max(min(a[1], b[1]), min(c[1], d[1])) <= min(max(a[1], b[1]), max(c[1], d[1]))
    if (
        boxes_overlap
        and cross(a, b, c) * cross(a, b, d) <= 0
        and cross(c, d, a) * cross(c, d, b) <= 0
    ):
        return 0.0
    return min(
        point_segment(a, c, d),
        point_segment(b, c, d),
        point_segment(c, a, b),
        point_segment(d, a, b),
    )


def box(obj):
    if obj["type"] == "rect":
        return obj["box"]
    a, b, radius = obj["a"], obj["b"], obj["radius"]
    return (
        min(a[0], b[0]) - radius,
        min(a[1], b[1]) - radius,
        max(a[0], b[0]) + radius,
        max(a[1], b[1]) + radius,
    )


def box_distance(first, second):
    x1, y1, x2, y2 = first
    u1, v1, u2, v2 = second
    return math.hypot(max(x1 - u2, u1 - x2, 0), max(y1 - v2, v1 - y2, 0))


def gap(first, second):
    "Signed capsule boundary gap, or zero for overlapping rectangles, in mm."
    if first["layer"] != second["layer"]:
        return math.inf
    if first["type"] == second["type"] == "rect":
        return box_distance(first["box"], second["box"])
    if first["type"] == "rect":
        first, second = second, first
    if second["type"] == "capsule":
        return (
            segment_distance(first["a"], first["b"], second["a"], second["b"])
            - first["radius"]
            - second["radius"]
        )
    x1, y1, x2, y2 = second["box"]
    if any(x1 <= x <= x2 and y1 <= y <= y2 for x, y in (first["a"], first["b"])):
        return -first["radius"]
    corners = [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]
    return (
        min(
            segment_distance(first["a"], first["b"], corners[i], corners[(i + 1) % 4])
            for i in range(4)
        )
        - first["radius"]
    )


def connected_groups(objects, tolerance=0.0, bounding_boxes=False):
    parent = list(range(len(objects)))

    def find(index):
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    for i, obj in enumerate(objects):
        for j in range(i):
            distance = (
                box_distance(box(obj), box(objects[j])) if bounding_boxes else gap(obj, objects[j])
            )
            if obj["layer"] == objects[j]["layer"] and distance <= tolerance:
                parent[find(i)] = find(j)
    groups = defaultdict(list)
    for i in range(len(objects)):
        groups[find(i)].append(i)
    return sorted(
        groups.values(), key=lambda group: min(objects[i].get("pin", "~") for i in group)
    )


def read_geometry(path):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != EXPECTED_SHA256:
        raise ValueError("Source archive differs from the reviewed snapshot")
    with tarfile.open(path) as archive:

        def read(name):
            return archive.extractfile("job/" + name).read().decode()

        eda = read("steps/pcb/eda/data").splitlines()
        layers = next(row for row in eda if row.startswith("LYR ")).split()[1:]
        features, symbols = {}, {}
        for layer in layers:
            rows = read("steps/pcb/layers/" + layer + "/features").splitlines()
            if "UNITS=MM" not in rows:
                raise ValueError("Expected millimetre ODB features")
            features[layer] = [
                r for r in rows if r.startswith(("P ", "L ", "A ", "S ", "T ", "B "))
            ]
            symbols[layer] = {
                int(m[1]): m[2] for row in rows if (m := re.match(r"^\$(\d+) (\S+)", row))
            }
        components = []
        for side in ("top", "bot"):
            for row in read("steps/pcb/layers/comp_+_" + side + "/components").splitlines():
                if row.startswith("CMP "):
                    parts = shlex.split(row)
                    component = {"name": parts[6], "pins": []}
                    components.append(component)
                elif row.startswith("TOP "):
                    component["pins"].append(shlex.split(row))
        net, sub, objects, counts = "", "", [], Counter()
        for row in eda:
            if row.startswith("NET "):
                net = row[4:]
            elif row.startswith("SNT "):
                sub = row[4:]
            elif row.startswith("FID ") and net == "LV_RUN_RAW":
                kind, layer_id, feature_id = row.split()[1:]
                layer = layers[int(layer_id)]
                raw = features[layer][int(feature_id)]
                p = raw.split()
                counts[(kind, layer, p[0])] += 1
                if kind != "C":
                    continue
                obj = {"layer": layer, "fid": int(feature_id), "raw": raw, "sub": sub}
                if p[0] == "L":
                    symbol = symbols[layer][int(p[5])]
                    if not re.fullmatch(r"r[0-9.]+", symbol):
                        raise ValueError("Unsupported track width symbol")
                    obj.update(
                        type="capsule",
                        a=tuple(map(float, p[1:3])),
                        b=tuple(map(float, p[3:5])),
                        radius=float(symbol[1:]) / 2000,
                    )
                elif p[0] == "P":
                    symbol = symbols[layer][int(p[3])]
                    dimensions = [
                        float(x) / 1000 for x in re.findall(r"[0-9]+(?:\.[0-9]+)?", symbol)
                    ]
                    x, y = map(float, p[1:3])
                    orientation = int(p[6])
                    if orientation not in (0, 1, 2, 3):
                        raise ValueError("Unsupported pad rotation")
                    if symbol.startswith(("rect", "oval")):
                        w, h = dimensions
                        if orientation in (1, 3):
                            w, h = h, w
                        if symbol.startswith("rect"):
                            obj.update(
                                type="rect", box=(x - w / 2, y - h / 2, x + w / 2, y + h / 2)
                            )
                        elif w >= h:
                            obj.update(
                                type="capsule",
                                a=(x - (w - h) / 2, y),
                                b=(x + (w - h) / 2, y),
                                radius=h / 2,
                            )
                        else:
                            obj.update(
                                type="capsule",
                                a=(x, y - (h - w) / 2),
                                b=(x, y + (h - w) / 2),
                                radius=w / 2,
                            )
                    elif symbol.startswith("r"):
                        obj.update(type="capsule", a=(x, y), b=(x, y), radius=dimensions[0] / 2)
                    else:
                        raise ValueError("Unsupported pad symbol " + symbol)
                    if sub.startswith("TOP T "):
                        _, _, component_index, pin_index = sub.split()
                        component = components[int(component_index)]
                        pin = component["pins"][int(pin_index)]
                        if (Decimal(pin[2]), Decimal(pin[3])) != (Decimal(p[1]), Decimal(p[2])):
                            raise ValueError("Exact component-pad centre identity differs")
                        obj["pin"] = component["name"] + "." + pin[8]
                        obj["xy_mm"] = [x, y]
                        obj["component"] = component["name"]
                        obj["pin_number"] = pin[8]
                else:
                    raise ValueError("Unsupported copper primitive: " + raw)
                obj["symbol"] = symbol
                objects.append(obj)
    return objects, counts, digest


def audit():
    objects, counts, digest = read_geometry(ARCHIVE)
    if len(objects) != 59 or {o["layer"] for o in objects} != {"top_layer"}:
        raise ValueError("Expected snapshot copper coverage differs")
    with (SIM / "net-labels/pins.csv").open(newline="") as stream:
        expected = Counter(
            r["component"] + "." + r["pin"]
            for r in csv.DictReader(stream)
            if r["net"] == "LV_RUN_RAW"
        )
    actual = Counter(o["pin"] for o in objects if "pin" in o)
    if actual != expected:
        raise ValueError("ODB component-pad membership differs from independent saved pin CSV")
    groups = connected_groups(objects)
    relaxed = connected_groups(objects, tolerance=0.001)
    conservative = connected_groups(objects, bounding_boxes=True)
    if not len(groups) == len(relaxed) == len(conservative) == 10:
        raise ValueError("Contact/island sensitivity differs from expected snapshot")
    islands = []
    for number, indices in enumerate(groups, 1):
        for index in indices:
            objects[index]["island"] = number
        islands.append(
            {
                "id": number,
                "color": COLORS[number - 1],
                "shape_count": len(indices),
                "pins": sorted(objects[i]["pin"] for i in indices if "pin" in objects[i]),
                "feature_ids": [objects[i]["fid"] for i in indices],
            }
        )
    pairs = []
    for label, first, second in (
        ("R68 output to 12 V stage", "R68.1", "QH1.5"),
        ("5 V switch input to controller VIN", "Q4.5", "U8.20"),
    ):
        left = next(o["island"] for o in objects if o.get("pin") == first)
        right = next(o["island"] for o in objects if o.get("pin") == second)
        left_ids, right_ids = groups[left - 1], groups[right - 1]
        distance, i, j = min(
            (gap(objects[i], objects[j]), i, j) for i in left_ids for j in right_ids
        )
        pairs.append(
            {
                "label": label,
                "endpoint_pins": [first, second],
                "islands": [left, right],
                "nearest_copper_gap_mm": distance,
                "nearest_feature_ids": [objects[i]["fid"], objects[j]["fid"]],
                "nearest_pad_names": [objects[i].get("pin"), objects[j].get("pin")],
            }
        )
    report = {
        "schema_version": 1,
        "recorded_on": "2026-12-07",
        "status": "SOURCE_LV_RUN_RAW_HAS_DISCONNECTED_COPPER",
        "net": "LV_RUN_RAW",
        "source_odb": str(ARCHIVE.relative_to(ROOT)).replace("\\", "/"),
        "source_odb_sha256": digest,
        "physical_component_pad_count": sum(actual.values()),
        "expected_pin_csv_membership_exact": True,
        "copper_shape_count": len(objects),
        "all_eda_fid_counts": [
            {"kind": kind, "layer": layer, "shape": shape, "count": value}
            for (kind, layer, shape), value in sorted(counts.items())
        ],
        "copper_layers_present": ["top_layer"],
        "copper_surface_count": 0,
        "drill_or_via_fid_count": 0,
        "contact_graph_component_count": len(groups),
        "one_micrometre_clearance_sensitivity_component_count": len(relaxed),
        "bounding_box_superset_component_count": len(conservative),
        "method": {
            "pad_coordinates": "Exact Decimal equality to TOP component-pin positions",
            "pad_shapes": "Rectangle/oval axes swapped for orientations1/3; no snapping",
            "tracks": "Round-ended capsules with source widths",
            "contacts": "Same-layer true rectangle/capsule distance <=0; no epsilon joins",
            "numerical_limit": (
                "Double precision contact distances; mm-scale open gaps remai"
                "n disconnected even with1um contact tolerance and conservati"
                "ve bounding-box overlap"
            ),
            "cross_layer": (
                "All assigned copper is TOP; no vias, drills or surfaces exist for this net"
            ),
            "scope": (
                "Net-exclusive copper connectivity, not unrelated-net clearan"
                "ce/short DRC or a native SIwave geometry audit"
            ),
        },
        "islands": islands,
        "target_island_gaps": pairs,
        "geometry": objects,
        "routing_completion_required": [
            (
                "Connect the R68.1 output island to the main12V converter inp"
                "ut bank QH1 drain pins5/6/7/8; C20.1 andC22..C26.2 already s"
                "hare that bank."
            ),
            ("Connect the same LV_RUN_RAW bus to Q4 drain pins5/6/7/8 for the5V converter input."),
            "Connect U8.20 VIN andU8.1 EN, already joined together, to that input bus.",
            "Connect D3.2/R15.2/R18.1 island to the input bus.",
            (
                "Connect the isolated input-capacitor supply pads C32.2,C45.2"
                ",C46.2,C48.2,C49.2 to their intended local LV_RUN_RAW input "
                "nodes."
            ),
            (
                "Choose power routing dimensions from the actual current/temp"
                "erature/stackup budget; this audit does not select a width o"
                "r upgrade the2A XH connector."
            ),
            (
                "Run PCB DRC/unrouted-net checks and export a fresh ODB++ aft"
                "er completing routing; do not bridge or heal simulation copp"
                "er."
            ),
        ],
        "native_input_attempt": {
            "status": "BLOCKED_BEFORE_MODEL_MUTATIONS",
            "reason": "Input path disjoint:LV_RUN_RAW",
            "report": "runs/ba6479394367a/input-case-summary.json",
        },
        "limitations": [
            (
                "Findings apply to the committed2026-12-06 routed export, not"
                " an unexported newer CAD revision."
            ),
            "Masks/paste are nonconductive and are excluded from contacts.",
            (
                "No all-layer XY union, gap healing, assumed net-name connect"
                "ivity or solver bypass is performed."
            ),
            (
                "No board pass, thermal qualification, current-capacity ratin"
                "g or native solver result is produced."
            ),
        ],
    }
    OUTPUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def polygon(obj):
    if obj["type"] == "rect":
        x1, y1, x2, y2 = obj["box"]
        return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]
    a, b, radius = obj["a"], obj["b"], obj["radius"]
    angle = math.atan2(b[1] - a[1], b[0] - a[0])
    result = []
    for centre, start in ((b, angle - math.pi / 2), (a, angle + math.pi / 2)):
        result.extend(
            (
                centre[0] + radius * math.cos(start + i * math.pi / 128),
                centre[1] + radius * math.sin(start + i * math.pi / 128),
            )
            for i in range(129)
        )
    return result


def render(report):
    os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "arc-matplotlib"))
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "svg.fonttype": "none"})
    fig = plt.figure(figsize=(15, 13), facecolor="white")
    grid = fig.add_gridspec(3, 2, width_ratios=(1.05, 1.0), height_ratios=(1.35, 1.0, 1.0))
    overview, upper, lower = (
        fig.add_subplot(grid[:, 0]),
        fig.add_subplot(grid[0, 1]),
        fig.add_subplot(grid[1, 1]),
    )
    legend = fig.add_subplot(grid[2, 1])
    legend.axis("off")
    axes = (overview, upper, lower)
    for ax in axes:
        for obj in report["geometry"]:
            ax.add_patch(
                Polygon(
                    polygon(obj),
                    facecolor=COLORS[obj["island"] - 1],
                    edgecolor="#263238",
                    linewidth=0.35,
                )
            )
        ax.set_aspect("equal")
        ax.grid(alpha=0.18)
        ax.set_xlabel("ODB x (mm)")
        ax.set_ylabel("ODB y (mm)")
    overview.set(
        xlim=(5.5, 29.5), ylim=(-82, -13), title="All assigned LV_RUN_RAW copper: TOP only"
    )
    upper.set(
        xlim=(5.7, 22), ylim=(-43, -24), title="R68 output and 12 V converter input are separate"
    )
    lower.set(xlim=(16, 29), ylim=(-81, -71), title="5 V converter and controller input islands")
    labels = {
        "R68.1": (22, 12),
        "QH1.5": (30, 14),
        "Q4.5": (-7, -34),
        "U8.20": (-60, 25),
        "D3.2": (30, -5),
        "C32.2": (35, -12),
        "C45.2": (-48, 0),
        "C46.2": (-48, 0),
        "C48.2": (-48, 0),
        "C49.2": (-48, -5),
    }
    for ax in axes:
        for name, offset in labels.items():
            if ax is upper and name not in ("R68.1", "QH1.5"):
                continue
            if ax is lower and name not in ("Q4.5", "U8.20"):
                continue
            if ax is lower:
                offset = (0, -36) if name == "Q4.5" else (12, 12)
            obj = next(o for o in report["geometry"] if o.get("pin") == name)
            x, y = obj["xy_mm"]
            if (
                not ax.get_xlim()[0] <= x <= ax.get_xlim()[1]
                or not ax.get_ylim()[0] <= y <= ax.get_ylim()[1]
            ):
                continue
            text = name if ax is overview else f"{name}\n({x:.3f}, {y:.3f})"
            ax.annotate(
                text,
                (x, y),
                xytext=offset,
                textcoords="offset points",
                fontsize=8,
                arrowprops={"arrowstyle": "-", "color": "#455a64", "lw": 0.6},
                bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.88, "pad": 1.5},
            )
    upper.annotate(
        "1.102 mm OPEN GAP\nR68 island to C26 pad",
        (10.8, -29.1),
        xytext=(35, 42),
        textcoords="offset points",
        color="#a52222",
        fontsize=9,
        arrowprops={"arrowstyle": "->", "color": "#a52222", "lw": 0.8},
        bbox={"facecolor": "white", "edgecolor": "#a52222", "pad": 4},
    )
    lower.annotate(
        "0.970 mm OPEN GAP",
        (23.4, -74.05),
        xytext=(-105, 52),
        textcoords="offset points",
        color="#a52222",
        fontsize=9,
        arrowprops={"arrowstyle": "->", "color": "#a52222", "lw": 0.8},
        bbox={"facecolor": "white", "edgecolor": "#a52222", "pad": 3},
    )
    for number, island in enumerate(report["islands"]):
        names = ", ".join(sorted(set(island["pins"])))
        if len(names) > 78:
            names = names[:75] + "..."
        y = 0.97 - number * 0.086
        legend.plot(
            [0, 0.04],
            [y, y],
            color=island["color"],
            lw=6,
            transform=legend.transAxes,
            solid_capstyle="round",
        )
        legend.text(
            0.065,
            y,
            f"{island['id']:02d}: {names}",
            fontsize=8.3,
            transform=legend.transAxes,
            va="center",
        )
    fig.suptitle(
        "LV_RUN_RAW has 10 separate copper islands in the routed export",
        fontsize=18,
        weight="bold",
        x=0.04,
        ha="left",
        y=0.985,
    )
    fig.text(
        0.04,
        0.954,
        (
            "Source ODB++ geometry, not simulated fields. Same net name d"
            "oes not create a PCB connection."
        ),
        fontsize=11,
        color="#455a64",
    )
    fig.text(
        0.04,
        0.018,
        (
            "59 copper shapes = 29 pads + 30 tracks. No inner/bottom copp"
            "er, planes or vias on this net.\n"
            "Exact pin membership matches saved CSV. No snapping/healing;"
            " even a 1 micrometre contact tolerance leaves 10 islands.\n"
            "Complete power routing and re-export before input DCIR. Widt"
            "h/current/thermal qualification remains separate."
        ),
        fontsize=9.5,
        color="#455a64",
    )
    fig.subplots_adjust(left=0.06, right=0.97, top=0.91, bottom=0.105, hspace=0.25, wspace=0.23)
    output = SIM / "plots"
    output.mkdir(exist_ok=True)
    for extension in ("png", "svg"):
        fig.savefig(output / (STEM + "." + extension), dpi=180, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    result = audit()
    render(result)
    print(str(OUTPUT.relative_to(ROOT)))
    print(("LV_RUN_RAW:59 shapes,10 islands; source pin membership and1um sensitivity verified"))
