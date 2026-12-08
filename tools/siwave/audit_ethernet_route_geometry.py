"""Measure pinned Ethernet copper; do not infer impedance or edit CAD.

Ground results are sampled trace-centerline coverage by net-owned surface
features only. They are not a DRC, complete conductor union, or return-path
acceptance. Cable-side plane clearance is intentional manufacturer context.
"""

from __future__ import annotations

import hashlib
import json
import math
import tarfile
from collections import Counter
from pathlib import Path

import compare_latest_ethernet_geometry as reader

ROOT = Path(__file__).resolve().parents[2]
SIM = ROOT / "hardware/motherboard/simulation"
SOURCE = SIM / "input/odb++_pcb_2026-12-07-1557.fill-net-qualified.tgz"
SOURCE_HASH = "2c66b5c8fde6585e0735ef94e856de30a0b7130239bbb8f79a75786309b1d8af"
CAD_HASH = "b54efa126e952547669603cf462e88872a193ddbae7a431e7a5a1c1caeecf7aa"
ROUTING_SOURCE = (
    "https://ww1.microchip.com/downloads/en/DeviceDoc/LAN8742_QFN_Rev_A_Routing_Checklist.pdf"
)
OUTPUT = SIM / "ethernet-route-geometry-audit-2026-12-07.json"
TEXT = OUTPUT.with_suffix(".txt")
PAIR_NAMES = ("ETH_TX", "ETH_RX", "KETH_TX", "KETH_RX")
MDI = tuple(f"{pair}_{p}" for pair in PAIR_NAMES for p in ("P", "N"))
DIGITAL = (
    "ETH_TXD0",
    "ETH_TXD1",
    "ETH_TX_EN",
    "ETH_REF_CLK",
    "ETH_MDC",
    "ETH_MDIO",
    "ETH_RXD0",
    "ETH_RXD1",
    "ETH_CRS_DV",
    "$9N2035",
    "$9N2975",
    "$9N3022",
    "$9N3119",
    "PHY_NRST",
)
SAGITTA_MM = 0.001
SAMPLE_STEP_MM = 0.1
NEARBY_GAP_SEARCH_MM = 1.0  # Display/search bound only; not a design limit.


def need(ok, message):
    if not ok:
        raise ValueError(message)


def xy(p):
    return tuple(map(float, p))


def length(line):
    return math.dist(xy(line[1]), xy(line[2]))


def parallel_window(first, second):
    """Same-layer parallel centerlines with positive projected overlap only."""
    if first[0] != second[0]:
        return None
    a, b, c, d = map(xy, (first[1], first[2], second[1], second[2]))
    u, v = (b[0] - a[0], b[1] - a[1]), (d[0] - c[0], d[1] - c[1])
    lu, lv = math.hypot(*u), math.hypot(*v)
    if not lu or not lv or abs(u[0] * v[1] - u[1] * v[0]) > 1e-9 * lu * lv:
        return None
    ux, uy = u[0] / lu, u[1] / lu
    projected = sorted(((p[0] - a[0]) * ux + (p[1] - a[1]) * uy for p in (c, d)))
    overlap = min(lu, projected[1]) - max(0, projected[0])
    if overlap <= 1e-9:
        return None
    separation = abs((c[0] - a[0]) * uy - (c[1] - a[1]) * ux)
    return {
        "edge_gap_mm": separation - (float(first[3]) + float(second[3])) / 2,
        "overlap_mm": overlap,
        "layer": first[0],
    }


def arc_points(start, end, center, clockwise, sagitta=SAGITTA_MM):
    radius = math.dist(start, center)
    need(
        radius > 0 and abs(math.dist(end, center) - radius) < 1e-5,
        "Invalid or inconsistent ODB arc",
    )
    a = math.atan2(start[1] - center[1], start[0] - center[0])
    b = math.atan2(end[1] - center[1], end[0] - center[0])
    sweep = -((a - b) % (2 * math.pi)) if clockwise else (b - a) % (2 * math.pi)
    if start == end:
        sweep = -2 * math.pi if clockwise else 2 * math.pi
    max_angle = 2 * math.acos(max(-1.0, 1 - min(sagitta, radius) / radius))
    count = max(1, math.ceil(abs(sweep) / max_angle))
    points = [
        (
            center[0] + radius * math.cos(a + sweep * i / count),
            center[1] + radius * math.sin(a + sweep * i / count),
        )
        for i in range(1, count + 1)
    ]
    points[-1] = end
    return points


def point_segment(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    f = (
        max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
        if dx or dy
        else 0
    )
    return math.hypot(p[0] - a[0] - f * dx, p[1] - a[1] - f * dy)


def contour_status(point, contour):
    x, y = point
    x0, y0, x1, y1 = contour["bounds"]
    e = SAGITTA_MM
    if x < x0 - e or x > x1 + e or y < y0 - e or y > y1 + e:
        return False, False
    inside, boundary = False, False
    pts = contour["points"]
    for a, b in zip(pts, pts[1:]):
        if point_segment(point, a, b) <= e:
            boundary = True
        if (a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]:
            inside = not inside
    return inside, boundary


def parse_surface(records):
    need(records[0].split()[1] == "P", "Negative surface polarity not supported")
    contours = []
    for row in records[1:]:
        p = row.split()
        if p[0] == "OB":
            need(p[3] in ("I", "H"), "Unknown contour type")
            current = {"kind": p[3], "points": [(float(p[1]), float(p[2]))]}
        elif p[0] == "OS":
            current["points"].append((float(p[1]), float(p[2])))
        elif p[0] == "OC":
            need(p[5] in ("Y", "N"), "Unknown arc direction")
            current["points"].extend(
                arc_points(
                    current["points"][-1],
                    (float(p[1]), float(p[2])),
                    (float(p[3]), float(p[4])),
                    p[5] == "Y",
                )
            )
        elif p[0] == "OE":
            if current["points"][-1] != current["points"][0]:
                current["points"].append(current["points"][0])
            pts = current["points"]
            current["bounds"] = (
                min(p[0] for p in pts),
                min(p[1] for p in pts),
                max(p[0] for p in pts),
                max(p[1] for p in pts),
            )
            contours.append(current)
        elif p[0] == "SE":
            break
        else:
            raise ValueError("Unsupported surface primitive: " + p[0])
    need(any(c["kind"] == "I" for c in contours), "Surface has no island")
    need(
        sum(c["kind"] == "I" for c in contours) == 1,
        "Multiple islands in one surface require explicit hole ownership",
    )
    return contours


def source_surfaces(archive):
    def read(name):
        return archive.extractfile("job/" + name).read().decode().splitlines()

    eda = read("steps/pcb/eda/data")
    layers = next(r for r in eda if r.startswith("LYR ")).split()[1:]
    ground = {"inner_layer1": set(), "inner_layer3": set()}
    net = ""
    for row in eda:
        if row.startswith("NET "):
            net = row[4:]
        elif row.startswith("FID C ") and net == "GND":
            _, _, li, fi = row.split()
            layer = layers[int(li)]
            if layer in ground:
                ground[layer].add(int(fi))
    output = {}
    for layer, owned in ground.items():
        rows = read("steps/pcb/layers/" + layer + "/features")
        fid = -1
        blocks = []
        for i, row in enumerate(rows):
            if row.startswith(("P ", "L ", "A ", "S ", "T ", "B ")):
                fid += 1
            if row.startswith("S ") and fid in owned:
                end = next(j for j in range(i + 1, len(rows)) if rows[j] == "SE")
                blocks.append(parse_surface(rows[i : end + 1]))
        need(blocks, "No net-owned GND surface on " + layer)
        output[layer] = blocks
    return output


def ground_status(point, surfaces):
    uncertain = False
    for contours in surfaces:
        island = False
        hole = False
        for c in contours:
            inside, boundary = contour_status(point, c)
            uncertain |= boundary
            if c["kind"] == "I":
                island |= inside
            else:
                hole |= inside
        if island and not hole:
            return "boundary_uncertain" if uncertain else "on_main_gnd_surface"
    return "boundary_uncertain" if uncertain else "not_on_main_gnd_surface"


def samples(lines):
    points = {}
    for line in lines:
        a, b = xy(line[1]), xy(line[2])
        n = max(1, math.ceil(length(line) / SAMPLE_STEP_MM))
        for i in range(n + 1):
            p = (a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)
            points[(round(p[0], 9), round(p[1], 9))] = p
    return list(points.values())


def main():
    need(
        hashlib.sha256(SOURCE.read_bytes()).hexdigest() == SOURCE_HASH, "Pinned ODB source changed"
    )
    old_hash, old_nets = reader.EXPECTED_ODB, reader.NETS
    try:
        reader.EXPECTED_ODB = SOURCE_HASH
        reader.NETS = MDI + DIGITAL
        geometry = reader.odb_geometry(SOURCE)
    finally:
        reader.EXPECTED_ODB, reader.NETS = old_hash, old_nets
    with tarfile.open(SOURCE) as archive:
        surfaces = source_surfaces(archive)
    nets = []
    for name, geo in geometry.items():
        lines = geo["lines"]
        need(
            len(geo["vias"]) == len(set(geo["vias"])),
            "Duplicate via records require explicit census handling",
        )
        lengths = Counter()
        for line in lines:
            lengths[line[0]] += length(line)
        via_details = []
        for x, y, od, drill in geo["vias"]:
            incident = sorted({ln[0] for ln in lines if (x, y) in (ln[1], ln[2])})
            via_details.append(
                {
                    "coordinate_mm": [float(x), float(y)],
                    "outer_diameter_mm": float(od),
                    "drill_mm": float(drill),
                    "incident_trace_layers": incident,
                    "scope": (
                        "Exact centerline endpoints at this plated six-layer via; "
                        "not a return-via model"
                    ),
                }
            )
        coverage = []
        for layer in lengths:
            pts = samples([ln for ln in lines if ln[0] == layer])
            refs = (
                ("inner_layer1",)
                if layer == "top_layer"
                else ("inner_layer1", "inner_layer3")
                if layer == "inner_layer2"
                else ()
            )
            for ref in refs:
                counts = Counter(ground_status(p, surfaces[ref]) for p in pts)
                examples = [
                    list(p)
                    for p in pts
                    if ground_status(p, surfaces[ref]) == "not_on_main_gnd_surface"
                ][:5]
                coverage.append(
                    {
                        "signal_layer": layer,
                        "ground_layer": ref,
                        "sample_count": len(pts),
                        "counts": dict(counts),
                        "first_uncovered_sample_coordinates_mm": examples,
                    }
                )
        nets.append(
            {
                "net": name,
                "trace_segments": len(lines),
                "trace_widths_mm": sorted({float(ln[3]) for ln in lines}),
                "sum_trace_centerline_length_mm": sum(lengths.values()),
                "trace_lengths_by_layer_mm": dict(lengths),
                "unique_six_layer_via_count": len(via_details),
                "six_layer_vias": via_details,
                "route_feature_census_not_endpoint_path": True,
                "main_gnd_surface_centerline_samples": coverage,
            }
        )
    pairs = []
    for pair in PAIR_NAMES:
        all_windows = []
        for i, a in enumerate(geometry[pair + "_P"]["lines"]):
            windows = []
            for j, b in enumerate(geometry[pair + "_N"]["lines"]):
                w = parallel_window(a, b)
                if w is not None:
                    w.update({"p_trace_index": i, "n_trace_index": j})
                    windows.append(w)
            if windows:
                all_windows.append(min(windows, key=lambda w: w["edge_gap_mm"]))
        nearby = [w for w in all_windows if w["edge_gap_mm"] <= NEARBY_GAP_SEARCH_MM]
        pairs.append(
            {
                "pair": pair,
                "nearest_parallel_window_per_p_segment": all_windows,
                "nearby_window_search_bound_mm": NEARBY_GAP_SEARCH_MM,
                "search_bound_is_not_design_acceptance": True,
                "nearby_windows": nearby,
                "p_segments_without_nearby_parallel_window": len(geometry[pair + "_P"]["lines"])
                - len(nearby),
                "minimum_nearby_edge_gap_mm": min(
                    (w["edge_gap_mm"] for w in nearby), default=None
                ),
                "maximum_nearby_edge_gap_mm": max(
                    (w["edge_gap_mm"] for w in nearby), default=None
                ),
                "gap_scope": (
                    "Nearest same-layer parallel N trace with positive projected overlap "
                    "for each P trace. May include far windows where no tightly coupled "
                    "mate exists; corners, pads and nonparallel portions are excluded. "
                    "Not a constant pair spacing, coupling-length total, DRC or impedance."
                ),
            }
        )
    placement = []
    for net, driver, resistor, downstream, sink in (
        ("$9N2975", "U9.7", "R30.2", "ETH_RXD1", "U1.45"),
        ("$9N3022", "U9.8", "R31.2", "ETH_RXD0", "U1.44"),
        ("$9N3119", "U9.11", "R32.2", "ETH_CRS_DV", "U1.43"),
        ("$9N2035", "U9.14", "R21.1", "ETH_REF_CLK", "U1.35"),
    ):

        def pad(label, group):
            matches = [p for p in geometry[group]["pads"] if p[0] == label and p[1] == "top_layer"]
            need(len(matches) == 1, "Expected one TOP pad for " + label)
            return float(matches[0][3]), float(matches[0][4])

        src, term = pad(driver, net), pad(resistor, net)
        placement.append(
            {
                "driver": driver,
                "resistor_source_pad": resistor,
                "driver_pad_coordinate_mm": list(src),
                "resistor_pad_coordinate_mm": list(term),
                "straight_line_pad_center_distance_mm": math.dist(src, term),
                "phy_side_net": net,
                "phy_side_sum_trace_length_mm": sum(
                    length(line) for line in geometry[net]["lines"]
                ),
                "downstream_named_net": downstream,
                "receiver": sink,
                "downstream_sum_trace_length_mm": sum(
                    length(line) for line in geometry[downstream]["lines"]
                ),
                "interpretation": (
                    "Placement diagnostic only. Manufacturer recommends source-series "
                    "terminations close to the driving PHY pin. Trace-length sums may "
                    "include strap branches; straight-line pad distance is not electrical "
                    "path length."
                ),
            }
        )
    result = {
        "schema_version": 1,
        "recorded_on": "2026-12-07",
        "status": "MEASURED_PINNED_COPPER_GEOMETRY_NOT_ELECTRICAL_ACCEPTANCE",
        "source": {
            "file": str(SOURCE.relative_to(SIM)).replace("\\", "/"),
            "sha256": SOURCE_HASH,
            "cad_snapshot_sha256": CAD_HASH,
            "scope": "15:57 qualified ODB; source geometry preserved; locked live CAD not reread",
        },
        "board_pass": False,
        "impedance_calculated": False,
        "solver_ran": False,
        "cad_changed": False,
        "nets": nets,
        "pairs": pairs,
        "existing_phy_source_resistor_placement": placement,
        "ground_sampling": {
            "maximum_centerline_sample_step_mm": SAMPLE_STEP_MM,
            "arc_flattening_sagitta_bound_mm": SAGITTA_MM,
            "boundary_uncertainty_band_mm": SAGITTA_MM,
            "surface_feature_counts": {k: len(v) for k, v in surfaces.items()},
            "scope": (
                "Net-owned main GND surface features only; pad/trace/via copper not unioned. "
                "Sampled centerlines, not full trace widths or continuous electromagnetic "
                "returns. Coverage absence near launches/antipads or cable-side keepout "
                "is not automatically a defect."
            ),
            "bottom_layer_not_evaluated": (
                "Bottom signal traces are not included in this GND coverage calculation. "
                "The nearest inner copper layer is inner_layer4; its power copper is not "
                "automatically treated as a verified RF ground reference. Bottom-layer "
                "return paths need a separate review."
            ),
        },
        "manufacturer_reference_distinction": {
            "phy_side": "ETH pairs: contiguous digital ground reference recommended",
            "cable_side": (
                "KETH pairs: intentional plane-clear/isolation region; do not blindly add GND"
            ),
            "source": ROUTING_SOURCE + ", pp2/5",
        },
        "limitations": [
            "Centerline length sums include branches; "
            "not endpoint flight times or delay-matching results.",
            "Via counts are unique named-net feature censuses, "
            "not a proven serial signal-path via count.",
            "100 ohm network-port normalization does not measure characteristic impedance.",
            "No fabrication stackup width/gap solution or new hardware value selected.",
            "No PCB DRC, complete reference-plane union, TDR, timing, "
            "full-link or manufacturing acceptance.",
        ],
        "concrete_review_candidates": [
            {
                "affected": ["R30", "R31", "R32"],
                "finding": (
                    "The existing PHY-output series resistors are 24.84-28.38 mm "
                    "straight-line pad-center distance from their PHY source pins. "
                    "Review moving their footprints close to U9 as recommended by "
                    "Microchip; this is a placement proposal, not a new resistance selection."
                ),
                "evidence": "existing_phy_source_resistor_placement",
                "source": ROUTING_SOURCE + ", p11",
            },
            {
                "affected": ["ETH_REF_CLK", "R21"],
                "finding": (
                    "The downstream named clock net has 95.719494 mm total exported "
                    "trace length and 5 unique vias; the separate U9.14-to-R21 net has "
                    "6.248161 mm total trace and 2 unique vias. These are feature censuses, "
                    "not proven endpoint paths. Review source-resistor proximity and "
                    "shorter/simpler clock routing, then evaluate clock-relative timing; "
                    "no timing failure is inferred from length alone."
                ),
            },
            {
                "affected": ["ETH_TX_P/N", "ETH_RX_P/N", "KETH_TX_P/N", "KETH_RX_P/N"],
                "finding": (
                    "All measured trace widths are 0.254 mm, but nearby parallel edge gaps "
                    "vary. No characteristic impedance follows from that width or the "
                    "simulation's 100 ohm port normalization. Review transitions/coupling "
                    "against the physical stackup while retaining the PHY-side versus "
                    "cable-side reference distinction."
                ),
            },
            {
                "affected": ["Bottom-layer RMII portions", "Signal-via launches"],
                "finding": (
                    "Main-pour sample absence is a screening observation, not a "
                    "demonstrated return-path fault. Inspect launches/antipads and "
                    "bottom-layer reference/return continuity before assigning a routing change."
                ),
            },
        ],
    }
    need(
        hashlib.sha256(SOURCE.read_bytes()).hexdigest() == SOURCE_HASH,
        "Pinned ODB changed during geometry audit",
    )
    OUTPUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    rows = [
        "ETHERNET ROUTE GEOMETRY AUDIT - 7 DECEMBER 2026",
        "",
        "Pinned 15:57 qualified ODB geometry only. "
        "No CAD edit, impedance calculation or solver run.",
        "Length sums include branches; they are not endpoint flight times.",
        "",
        "NET / WIDTHS / TRACE LENGTH / VIAS",
    ]
    for n in nets:
        rows.append(
            f"{n['net']}: widths {n['trace_widths_mm']} mm; "
            f"total trace-feature sum {n['sum_trace_centerline_length_mm']:.6f} mm; "
            f"unique vias {n['unique_six_layer_via_count']}; "
            f"layers {n['trace_lengths_by_layer_mm']}"
        )
    rows += ["", "PARALLEL WINDOW EDGE GAPS"]
    for p in pairs:
        rows.append(
            f"{p['pair']}: {p['minimum_nearby_edge_gap_mm']:.6f} to "
            f"{p['maximum_nearby_edge_gap_mm']:.6f} mm in nearby parallel windows "
            "(1 mm search bound only, not acceptance). "
            "Not one constant spacing or an impedance value."
        )
    rows += ["", "EXISTING PHY SOURCE-RESISTOR PLACEMENT"]
    for p in placement:
        rows.append(
            f"{p['driver']} -> {p['resistor_source_pad']}: straight-line pad-center "
            f"distance {p['straight_line_pad_center_distance_mm']:.6f} mm; "
            f"PHY-side trace sum {p['phy_side_sum_trace_length_mm']:.6f} mm; "
            f"downstream named-net trace sum {p['downstream_sum_trace_length_mm']:.6f} mm. "
            "Source placement review candidate, not a new resistor-value choice."
        )
    rows += [
        "",
        "REFERENCE COVERAGE SCOPE",
        result["ground_sampling"]["scope"],
        result["ground_sampling"]["bottom_layer_not_evaluated"],
        "PHY-side ETH pairs require a contiguous digital-ground reference. "
        "Cable-side KETH clearance is intentional; do not treat it as a defect automatically.",
        "Per-net sample counts and uncovered coordinates are in the companion JSON.",
        result["manufacturer_reference_distinction"]["source"],
        "",
        "CONCRETE REVIEW CANDIDATES",
    ]
    rows += ["- " + candidate["finding"] for candidate in result["concrete_review_candidates"]]
    rows += ["", "SOURCE", SOURCE.name, SOURCE_HASH, ""]
    TEXT.write_text("\n".join(rows), encoding="utf-8")
    print(
        json.dumps(
            {"nets": len(nets), "pairs": len(pairs), "json": str(OUTPUT), "txt": str(TEXT)},
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
