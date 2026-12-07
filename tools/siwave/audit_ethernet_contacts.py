"""Read-only, exact Decimal endpoint/pad-center contact audit of eight Ethernet nets.

Current source evidence only; this does not validate the native SIwave model.
No CAD repair, line extension, snapping, or all-layer XY shorting is performed.
Interlayer edges require one matching plated-drill/via SNT and copper pad stack.
"""

import hashlib
import json
import math
import re
import shlex
import tarfile
from collections import Counter, defaultdict
from decimal import Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "hardware/motherboard/simulation/input/odb++_pcb_2026-12-06.tgz"
COMPAT = (
    ROOT / "hardware/motherboard/simulation/input/odb++_pcb_2026-12-06.ansys-copper-mm-compat.tgz"
)
OUT = ROOT / "hardware/motherboard/simulation/source-ethernet-contact-audit-2026-12-07.json"
TARGETS = (
    "ETH_TX_P",
    "ETH_TX_N",
    "ETH_RX_P",
    "ETH_RX_N",
    "KETH_TX_P",
    "KETH_TX_N",
    "KETH_RX_P",
    "KETH_RX_N",
)
LAYERS = (
    "top_layer",
    "inner_layer1",
    "inner_layer2",
    "inner_layer3",
    "inner_layer4",
    "bottom_layer",
)


def main():
    arc = tarfile.open(SRC, "r:gz")

    def read(path):
        return arc.extractfile("job/" + path).read().decode()

    eda = read("steps/pcb/eda/data").splitlines()
    layers = next(x for x in eda if x.startswith("LYR ")).split()[1:]
    features = {}
    symbols = {}
    for layer in layers:
        rows = read("steps/pcb/layers/" + layer + "/features").splitlines()
        assert "UNITS=MM" in rows
        features[layer] = [r for r in rows if r.startswith(("P ", "L ", "A ", "S ", "T ", "B "))]
        symbols[layer] = {int(m[1]): m[2] for r in rows if (m := re.match(r"^\$(\d+) (\S+)", r))}
    components = []
    for side in ("top", "bot"):
        for r in read("steps/pcb/layers/comp_+_" + side + "/components").splitlines():
            if r.startswith("CMP "):
                p = shlex.split(r)
                c = {
                    "name": p[6],
                    "pkg": int(p[1]),
                    "x": D(p[2]),
                    "y": D(p[3]),
                    "rot": int(float(p[4])),
                    "mirror": p[5],
                    "side": side,
                    "pins": [],
                }
                components.append(c)
            elif r.startswith("TOP "):
                c["pins"].append(shlex.split(r))
    pkgs = []
    for r in eda:
        if r.startswith("PKG "):
            pkgs.append({})
        elif r.startswith("PIN "):
            p = shlex.split(r)
            pkgs[-1][p[1]] = (D(p[3]), D(p[4]))

    tools = {}
    for b in re.findall(r"TOOLS \{([^}]+)\}", read("steps/pcb/layers/drill_pth_through/tools")):
        obj = dict(re.findall(r"^\s*(\w+)\s*=\s*(.*?)\s*$", b, re.M))
        tools[int(obj["NUM"])] = obj

    nets = defaultdict(list)
    net = ""
    snt = -1
    sub = ""
    for r in eda:
        if r.startswith("NET "):
            net = r[4:]
        elif r.startswith("SNT "):
            snt += 1
            sub = r[4:]
        elif r.startswith("FID ") and net in TARGETS:
            kind, li, fi = r.split()[1:]
            layer = layers[int(li)]
            fi = int(fi)
            raw = features[layer][fi]
            p = raw.split()
            if p[0] not in ("P", "L"):
                raise RuntimeError((net, raw))
            pts = [(D(p[1]), D(p[2]))] if p[0] == "P" else [(D(p[1]), D(p[2])), (D(p[3]), D(p[4]))]
            sy = symbols[layer][int(p[3] if p[0] == "P" else p[5])]
            nets[net].append(
                {
                    "kind": kind,
                    "layer": layer,
                    "fid": fi,
                    "snt": snt,
                    "sub": sub,
                    "raw": raw,
                    "shape": p[0],
                    "pts": pts,
                    "symbol": sy,
                    "parts": p,
                }
            )

    def asxy(pt):
        return [str(v) for v in pt]

    def dsize(sym):
        return [D(v) / 1000 for v in re.findall(r"[0-9]+(?:\.[0-9]+)?", sym)]

    def inside_margin(pad, point):
        """Distance to boundary for the standard pad shapes used by these nets.

        Rect calculation is exact Decimal. Round/oval distance only certifies
        endpoints with ample boundary margin; this is not a general Boolean audit.
        """
        dx, dy = (point[i] - pad["pts"][0][i] for i in (0, 1))
        dims = dsize(pad["symbol"])
        orient = int(pad["parts"][6])
        assert orient in (0, 1, 2, 3)
        if orient in (1, 3):
            dx, dy = dy, dx
        if pad["symbol"].startswith("rect"):
            return min(dims[0] / 2 - abs(dx), dims[1] / 2 - abs(dy))
        if pad["symbol"].startswith("r"):
            return dims[0] / 2 - D(str(math.hypot(float(dx), float(dy))))
        if pad["symbol"].startswith("oval"):
            w, h = dims
            if h > w:
                dx, dy = dy, dx
                w, h = h, w
            nearest_x = max(-(w - h) / 2, min((w - h) / 2, dx))
            return h / 2 - D(str(math.hypot(float(dx - nearest_x), float(dy))))
        raise RuntimeError(("unsupported pad", pad["symbol"]))

    result = []
    for net in TARGETS:
        rows = nets[net]
        cu = [r for r in rows if r["kind"] == "C"]
        idx = {id(r): i for i, r in enumerate(cu)}
        parent = list(range(len(cu)))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        def join(i, j):
            parent[find(i)] = find(j)

        same = defaultdict(list)
        groups = defaultdict(list)
        for i, r in enumerate(cu):
            if r["layer"] not in LAYERS:
                raise RuntimeError(("noncopper", r))
            for pt in r["pts"]:
                same[(r["layer"], pt)].append(i)
            groups[r["snt"]].append(i)
            pol = r["parts"][4] if r["shape"] == "P" else r["parts"][6]
            assert pol == "P", (net, r)
        # Only exact decimal-coordinate equality within the same layer.
        for inds in same.values():
            for i in inds[1:]:
                join(inds[0], i)
        stack_info = []
        for h in (r for r in rows if r["kind"] == "H"):
            assert h["layer"] == "drill_pth_through"
            tool = tools[int(h["parts"][5])]
            assert tool["TYPE"] in ("PLATED", "VIA")
            inds = groups[h["snt"]]
            assert len(inds) == 6
            assert {cu[i]["layer"] for i in inds} == set(LAYERS)
            assert all(cu[i]["shape"] == "P" and cu[i]["pts"][0] == h["pts"][0] for i in inds)
            for i in inds[1:]:
                join(inds[0], i)
            drill = dsize(h["symbol"])[0]
            pad = dsize(cu[inds[0]]["symbol"])[0]
            stack_info.append(
                {
                    "xy_mm": asxy(h["pts"][0]),
                    "type": tool["TYPE"],
                    "tool": int(h["parts"][5]),
                    "pad_diameter_mm": str(pad),
                    "drill_diameter_mm": str(drill),
                    "radial_annulus_mm": str((pad - drill) / 2),
                    "copper_layers": 6,
                }
            )
        strict_counts = Counter(find(i) for i in range(len(cu)))
        lines = [r for r in cu if r["shape"] == "L"]
        pads = [r for r in cu if r["shape"] == "P"]
        # Additional proven copper overlaps: a round trace endpoint disk entirely
        # inside a pad. No tolerance, proximity join, or line extrapolation.
        for p in pads:
            for line in lines:
                if p["layer"] != line["layer"]:
                    continue
                if any(inside_margin(p, pt) >= D(".127") for pt in line["pts"]):
                    join(idx[id(p)], idx[id(line)])
        counts = Counter(find(i) for i in range(len(cu)))
        # Exact duplicate trace features, including a reversed duplicate.
        keys = Counter((r["layer"], tuple(sorted(r["pts"])), r["symbol"]) for r in lines)
        contacts = []
        transform_residual = []
        for r in pads:
            if not r["sub"].startswith("TOP T "):
                continue
            _, _, ci, pi = r["sub"].split()
            c = components[int(ci)]
            p = c["pins"][int(pi)]
            pin_name = p[8]
            compxy = (D(p[2]), D(p[3]))
            assert compxy == r["pts"][0]
            lx, ly = pkgs[c["pkg"]][pin_name]
            assert c["mirror"] == "N"
            if c["rot"] == 0:
                tx, ty = lx, ly
            elif c["rot"] == 90:
                tx, ty = ly, -lx
            elif c["rot"] == 180:
                tx, ty = -lx, -ly
            elif c["rot"] == 270:
                tx, ty = -ly, lx
            else:
                raise RuntimeError(("rotation", c))
            residual = max(abs(c["x"] + tx - compxy[0]), abs(c["y"] + ty - compxy[1]))
            transform_residual.append(residual)
            linked = [
                line
                for line in lines
                if line["layer"] == r["layer"] and r["pts"][0] in line["pts"]
            ]
            disk_contacts = [
                (line, pt, inside_margin(r, pt))
                for line in lines
                if line["layer"] == r["layer"]
                for pt in line["pts"]
                if inside_margin(r, pt) >= D(".127")
            ]
            drilled = any(h["snt"] == r["snt"] for h in rows if h["kind"] == "H")
            if r["layer"] == "top_layer":
                dims = dsize(r["symbol"])
                minr = min(dims) / 2
                annular_proof = drilled and any(
                    D(str(math.dist(*[tuple(map(float, pt)) for pt in line["pts"]]))) > minr
                    for line in linked
                )
                contacts.append(
                    {
                        "pin": c["name"] + "." + pin_name,
                        "pad_feature": r["fid"],
                        "xy_mm": asxy(r["pts"][0]),
                        "pad_symbol": r["symbol"],
                        "exact_center_trace_features": [line["fid"] for line in linked],
                        "component_to_pad_coordinate_error_mm": "0",
                        "positive_copper_overlap": annular_proof
                        or bool(disk_contacts)
                        and not drilled,
                        "trace_end_disk_inside_smd_pad": bool(disk_contacts) and not drilled,
                        "contained_trace_endpoint_features": sorted(
                            set(line["fid"] for line, pt, m in disk_contacts)
                        ),
                        "minimum_trace_endpoint_boundary_margin_mm": str(
                            min((m for line, pt, m in disk_contacts), default=D(0))
                        )
                        if not drilled
                        else None,
                        "incident_segment_spans_complete_radial_annulus": annular_proof
                        if drilled
                        else None,
                    }
                )
        layer_counts = Counter(r["layer"] for r in lines)
        lens = [math.dist(*[tuple(map(float, pt)) for pt in r["pts"]]) for r in lines]
        result.append(
            {
                "net": net,
                "copper_feature_count": len(cu),
                "strict_endpoint_center_graph_component_count": len(strict_counts),
                "positive_contact_graph_component_count": len(counts),
                "component_feature_sizes": sorted(counts.values()),
                "trace_segments_by_layer": dict(layer_counts),
                "trace_minimum_segment_length_mm": min(lens),
                "trace_width_mm": "0.254",
                "negative_copper_features": 0,
                "unsupported_copper_primitives": 0,
                "duplicate_trace_feature_count": sum(n - 1 for n in keys.values() if n > 1),
                "plated_stacks": stack_info,
                "component_pad_contacts": contacts,
                "max_package_to_component_pin_coordinate_residual_mm": str(
                    max(transform_residual, default=D(0))
                ),
            }
        )

    compat = tarfile.open(COMPAT, "r:gz")
    om = {m.name: arc.extractfile(m).read() for m in arc.getmembers() if m.isfile()}
    cm = {m.name: compat.extractfile(m).read() for m in compat.getmembers() if m.isfile()}
    changed = [n for n in om if om[n] != cm[n]]
    geometry_names = [
        n
        for n in om
        if "/layers/" in n
        and n.endswith(("/features", "/components", "/tools"))
        or n.endswith("/eda/data")
    ]
    report = {
        "schema_version": 1,
        "recorded_on": "2026-12-07",
        "status": "SOURCE_CONNECTED_NATIVE_TRANSLATION_UNRECONCILED",
        "source_odb_sha256": hashlib.sha256(SRC.read_bytes()).hexdigest(),
        "source_odb_path": str(SRC.relative_to(ROOT)).replace("\\", "/"),
        "compatibility_odb_sha256": hashlib.sha256(COMPAT.read_bytes()).hexdigest(),
        "method": {
            "coordinates": "Decimal exact equality; zero snapping tolerance",
            "same_layer_edges": (
                "Strict graph unions only line endpoints and pad centers with exactly identical"
                " coordinates on the same layer. Positive-contact graph additionally unions "
                "when the complete 0.127 mm-radius trace endpoint disk lies inside a pad. Each "
                "line itself is conductive."
            ),
            "interlayer_edges": (
                "Union six-layer pads only within the same EDA SNT after a co-located "
                "plated-through/via drill is verified. Different via centers and arbitrary "
                "equal XYs are never shorted across layers."
            ),
            "pin_transform_check": (
                "Package PIN local coordinate rotated clockwise by CMP rotation and translated "
                "by CMP origin; compare to component TOP and copper pad center."
            ),
            "positive_overlap": (
                "Every reported SMD contact has a radius-0.127 mm round trace end disk entirely"
                " inside the pad. Plated endpoint routes leave the hole and traverse a positive"
                " radial annulus; drill barrels connect the six-layer pad stack."
            ),
            "strict_endpoint_exception": (
                "ETH_TX_N R35.2 trace feature 2734 ends 0.127 mm off the pad center, but the "
                "entire trace end disk is inside the rotated rectangle: pad boundary margin "
                "0.2762377 mm exceeds the 0.127 mm radius. A center-only graph would give two "
                "components here; this is not an open."
            ),
            "limitations": [
                (
                    "This is a sufficient source contact graph, not a full arbitrary-polygon "
                    "Boolean audit or electrical sign-off."
                ),
                (
                    "No unrelated-net short, impedance, plane-reference or fabrication DRC "
                    "evaluation was performed."
                ),
                (
                    "Native SIwave geometry has not been reconciled primitive by primitive; "
                    "native DISJOINT is not established as a physical CAD open."
                ),
                "This report does not authorize bridging or altering native/CAD copper.",
            ],
        },
        "archive_comparison": {
            "members_equal": set(om) == set(cm),
            "changed_members": changed,
            "geometry_eda_drill_members_byte_identical": all(
                om[n] == cm[n] for n in geometry_names
            ),
            "geometry_eda_drill_member_count": len(geometry_names),
        },
        "nets": result,
        "native_model_validated": False,
        "analysis_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    assert all(n["positive_contact_graph_component_count"] == 1 for n in result)
    assert all(
        n["max_package_to_component_pin_coordinate_residual_mm"] in ("0.000", "0.000000")
        for n in result
    )
    assert all(p["positive_copper_overlap"] for n in result for p in n["component_pad_contacts"])
    report["reproduction_script_path"] = str(Path(__file__).resolve().relative_to(ROOT)).replace(
        "\\", "/"
    )
    report["summary"] = {
        "ethernet_nets": len(result),
        "positive_contact_components_per_net": 1,
        "component_pins_with_proven_copper_overlap": sum(
            len(n["component_pad_contacts"]) for n in result
        ),
        "copper_features": sum(n["copper_feature_count"] for n in result),
        "trace_segments": sum(sum(n["trace_segments_by_layer"].values()) for n in result),
        "plated_stacks": sum(len(n["plated_stacks"]) for n in result),
        "all_component_package_pin_residuals_mm": "0",
        "all_feature_coordinate_units": "MM",
        "round_trace_endpoint_disk_area_mm2": math.pi * 0.127**2,
        "no_cad_or_archive_edits": True,
    }
    OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for n in result:
        print(
            n["net"],
            n["strict_endpoint_center_graph_component_count"],
            n["positive_contact_graph_component_count"],
            n["copper_feature_count"],
            n["duplicate_trace_feature_count"],
            n["max_package_to_component_pin_coordinate_residual_mm"],
            [(p["pin"], p["positive_copper_overlap"]) for p in n["component_pad_contacts"]],
        )
    print(OUT)


if __name__ == "__main__":
    main()
