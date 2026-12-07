#!/usr/bin/env python3
"""Hypothetical ideal microstrip reference estimate, NOT an Ansys solve.

Uses the actual ODB++ line symbols/coordinates, NumPy and an independently
implemented finite-volume electrostatic calculation. No vendor model executes.
Run from anywhere; optional --output writes one JSON report.

Model: equal rectangular copper strips above one continuous infinite ground
plane, air above the substrate, epsilon_r supplied explicitly. The domain is
truncated and refinement/domain changes are reported. Soldermask, nearby copper,
reference-plane voids, return transitions, pads, bends, vias, magnetics, devices,
dispersion and losses are omitted. This cannot certify the routed board.
The saved ODB++ has a plane void under the KETH runs: this model therefore does
NOT estimate actual routed KETH impedance. It only shows a continuous-plane
reference case using the exported trace width, gap and stackup dimensions.

The quasi-TEM relation Z = 1/(c*sqrt(C_dielectric*C_air)) is described in
NRAO Electronics Division Internal Report 168, section 2.2:
https://www.gb.nrao.edu/electronics/edir/edir168.pdf
Capacitance from electrostatic energy and dielectric flux continuity:
https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/Q3DExtractor/Content/Q3D/CapacitanceMatrices.htm
https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v251/en/Subsystems/Q3DExtractor/Content/Q3D/FormulationoftheCapacitanceConductanceSolution.htm

This is original finite-volume code, not copied Ansys or Qucs solver code.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import re
import tarfile
import time
from pathlib import Path

import numpy as np

EPSILON_0 = 8.8541878128e-12
C_0 = 299792458.0
ROOT = Path(__file__).resolve().parents[2]
NET_NAMES = [f"{prefix}_{polarity}" for prefix in
             ("ETH_RX", "ETH_TX", "KETH_RX", "KETH_TX")
             for polarity in ("P", "N")]


def read_odb_geometry(path: Path) -> dict:
    """Resolve EDA FID references to actual positive line features, in mm."""
    with tarfile.open(path, "r:gz") as archive:
        def read(member: str) -> str:
            handle = archive.extractfile("job/" + member)
            if handle is None:
                raise ValueError(f"Missing archive member {member}")
            return handle.read().decode("utf-8")

        eda = read("steps/pcb/eda/data").splitlines()
        layers = next(line for line in eda if line.startswith("LYR ")).split()[1:]
        features, symbols, surfaces = {}, {}, {}
        for layer in layers:
            lines = read(f"steps/pcb/layers/{layer}/features").splitlines()
            # A surface counts as one feature; OB/OS/OC/OE/SE are its body.
            features[layer] = [line for line in lines if
                               line.startswith(("P ", "L ", "A ", "S ", "T ", "B "))]
            symbols[layer] = {
                int(match.group(1)): match.group(2)
                for line in lines
                if (match := re.match(r"^\$(\d+)\s+(\S+)", line))
            }
            surfaces[layer] = []
            feature_id, surface, contour = -1, None, None
            for line in lines:
                fields = line.split()
                if not fields:
                    continue
                if fields[0] in ("P", "L", "A", "S", "T", "B"):
                    feature_id += 1
                if fields[0] == "S":
                    surface = {"feature_id": feature_id, "polarity": fields[1],
                               "contours": []}
                    surfaces[layer].append(surface)
                elif fields[0] == "OB":
                    contour = {"type": fields[-1],
                               "points": [(float(fields[1]), float(fields[2]))]}
                    surface["contours"].append(contour)
                elif fields[0] == "OS":
                    contour["points"].append((float(fields[1]), float(fields[2])))
                elif fields[0] == "OC":
                    end = (float(fields[1]), float(fields[2]))
                    centre = (float(fields[3]), float(fields[4]))
                    start = contour["points"][-1]
                    radius = math.dist(start, centre)
                    theta = math.atan2(start[1] - centre[1], start[0] - centre[0])
                    span = math.atan2(end[1] - centre[1], end[0] - centre[0]) - theta
                    if fields[5] == "Y":
                        while span >= 0:
                            span -= 2 * math.pi
                    else:
                        while span <= 0:
                            span += 2 * math.pi
                    count = max(2, math.ceil(abs(span) / (math.pi / 64)))
                    contour["points"].extend(
                        (centre[0] + radius * math.cos(theta + span * n / count),
                         centre[1] + radius * math.sin(theta + span * n / count))
                        for n in range(1, count + 1))
        traces = {name: [] for name in NET_NAMES}
        via_counts = collections.Counter()
        net, subnet, owners = "", "", {}
        for line in eda:
            if line.startswith("NET "):
                net = line[4:]
            elif line.startswith("SNT "):
                subnet = line[4:]
                if net in traces and subnet == "VIA":
                    via_counts[net] += 1
            elif line.startswith("FID C "):
                _, _, layer_number, feature_number = line.split()
                layer = layers[int(layer_number)]
                feature_number = int(feature_number)
                owners[(layer, feature_number)] = net
                if net not in traces or subnet != "TRC":
                    continue
                fields = features[layer][feature_number].split()
                if fields[0] != "L" or fields[6] != "P":
                    raise ValueError("This audit only supports positive straight trace features")
                symbol = symbols[layer][int(fields[5])]
                if not re.fullmatch(r"r[\d.]+", symbol):
                    raise ValueError(f"Unexpected line aperture: {symbol}")
                x1, y1, x2, y2 = map(float, fields[1:5])
                traces[net].append({
                    "layer": layer, "feature_id": feature_number,
                    "a_mm": [x1, y1], "b_mm": [x2, y2],
                    # ODB++ standard symbol dimensions are micrometres in MM jobs.
                    "width_mm": float(symbol[1:]) / 1000,
                    "length_mm": math.hypot(x2 - x1, y2 - y1),
                })
        if any(not value for value in traces.values()):
            raise ValueError("One or more required Ethernet nets have no trace features")
        pair_evidence = {}
        for prefix in ("ETH_RX", "ETH_TX", "KETH_RX", "KETH_TX"):
            hits = []
            for p in traces[prefix + "_P"]:
                length = p["length_mm"]
                if length <= 1e-12:
                    continue
                ux = (p["b_mm"][0] - p["a_mm"][0]) / length
                uy = (p["b_mm"][1] - p["a_mm"][1]) / length
                for n in traces[prefix + "_N"]:
                    if p["layer"] != n["layer"] or n["length_mm"] <= 1e-12:
                        continue
                    vx = (n["b_mm"][0] - n["a_mm"][0]) / n["length_mm"]
                    vy = (n["b_mm"][1] - n["a_mm"][1]) / n["length_mm"]
                    if abs(ux * vy - uy * vx) > 1e-5:
                        continue
                    dx = n["a_mm"][0] - p["a_mm"][0]
                    dy = n["a_mm"][1] - p["a_mm"][1]
                    spacing = abs(dx * uy - dy * ux)
                    gap = spacing - (p["width_mm"] + n["width_mm"]) / 2
                    q1 = dx * ux + dy * uy
                    q2 = ((n["b_mm"][0] - p["a_mm"][0]) * ux +
                          (n["b_mm"][1] - p["a_mm"][1]) * uy)
                    overlap = max(0, min(length, max(q1, q2)) - max(0, min(q1, q2)))
                    if overlap > 0.1 and -1e-6 <= gap < 3:
                        hits.append({
                            "layer": p["layer"], "p_feature_id": p["feature_id"],
                            "n_feature_id": n["feature_id"],
                            "overlap_mm": overlap, "centre_spacing_mm": spacing,
                            "edge_gap_mm": gap, "p_width_mm": p["width_mm"],
                            "n_width_mm": n["width_mm"],
                            "p_a_mm": p["a_mm"], "p_b_mm": p["b_mm"],
                            "n_a_mm": n["a_mm"], "n_b_mm": n["b_mm"],
                        })
            hits.sort(key=lambda row: row["overlap_mm"], reverse=True)
            pair_evidence[prefix] = hits

        def inside(point, polygon):
            x, y = point
            result = False
            for a, b in zip(polygon, polygon[1:] + polygon[:1]):
                if ((a[1] > y) != (b[1] > y) and
                        x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]):
                    result = not result
            return result

        plane_checks = []
        for layer in ("inner_layer1", "inner_layer3"):
            for point in ((20, -185.32233446), (25, -185.32233446),
                          (30, -185.32233446), (35, -185.32233446),
                          (30, -186.6392), (34, -188)):
                positive, holes = [], []
                for surface in surfaces[layer]:
                    if (surface["polarity"] != "P" or
                            owners.get((layer, surface["feature_id"])) != "GND"):
                        continue
                    in_island = any(c["type"] == "I" and inside(point, c["points"])
                                    for c in surface["contours"])
                    containing_holes = [
                        (i, c) for i, c in enumerate(surface["contours"])
                        if c["type"] == "H" and inside(point, c["points"])]
                    if in_island and not containing_holes:
                        positive.append(surface["feature_id"])
                    for i, c in containing_holes:
                        xx, yy = zip(*c["points"])
                        holes.append({"surface_feature_id": surface["feature_id"],
                                      "contour_index": i, "contour_type": "H",
                                      "bounds_mm": [min(xx), min(yy), max(xx), max(yy)]})
                plane_checks.append({"layer": layer, "sample_point_mm": list(point),
                                     "positive_gnd_surface_feature_ids": positive,
                                     "containing_gnd_hole_contours": holes})

        def attribute(layer: str, name: str) -> float:
            text = read(f"steps/pcb/layers/{layer}/attrlist")
            return float(re.search(re.escape(name) + r"\s*=\s*([\d.]+)", text).group(1))

        nets = {}
        for net, segments in traces.items():
            widths = collections.defaultdict(lambda: {"segments": 0, "length_mm": 0})
            for segment in segments:
                key = (segment["layer"], segment["width_mm"])
                widths[key]["segments"] += 1
                widths[key]["length_mm"] += segment["length_mm"]
            nets[net] = {
                "centreline_length_mm": sum(x["length_mm"] for x in segments),
                "physical_via_subnets": via_counts[net],
                "width_families": [dict(layer=layer, width_mm=width, **stats)
                                   for (layer, width), stats in widths.items()],
                "segments": segments,
            }
        void_confirmed = bool(plane_checks) and all(
            row["containing_gnd_hole_contours"] and not row["positive_gnd_surface_feature_ids"]
            for row in plane_checks)
        source_name = (path.relative_to(ROOT).as_posix()
                       if path.is_relative_to(ROOT) else path.name)
        return {
            "source": source_name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "coordinate_units": "mm", "nets": nets,
            "parallel_segment_evidence": pair_evidence,
            "reference_plane_geometry_audit": {
                "status": ("SOURCE_KETH_PLANE_VOID_CONFIRMED_AT_SAMPLES" if void_confirmed
                           else "PLANE_CONTINUITY_NOT_ESTABLISHED"),
                "scope": "Fixed saved-board KETH corridor samples, "
                         "not an arbitrary-board plane-continuity proof",
                "method": "Point membership in positive GND surface islands/holes; "
                          "curved contours polygonized at128segments per revolution; "
                          "samples away from boundary",
                "samples": plane_checks,
                "finding": ("The exported GND planes have explicit hole contours under "
                            "the sampled KETH corridor; a continuous L2 ground microstrip "
                            "model does not represent these routed sections."
                            if void_confirmed else
                            "The sampled geometry does not establish continuous ground beneath "
                            "the entire routed pair; no actual-route impedance claim "
                            "is permitted."),
            },
            "substrate_height_mm": attribute("dielectric_1", ".layer_dielectric"),
            "copper_thickness_mm": attribute("top_layer", ".copper_weight") / 1000,
            "notes": [
                "Trace lengths are summed line centrelines; they omit device/pad propagation.",
                "Parallel candidates include fanout/meander pieces, not a constant-gap claim.",
                "Only KETH top-layer long coupled sections are used "
                "for the cross-section estimate.",
                "ETH nets also use inner_layer2 (physical L3); "
                "the top-layer model does not apply there.",
            ],
        }


def axis(anchors: list[float], step: float, limit: float) -> np.ndarray:
    """Resolve every copper/interface edge exactly, then grade the distant air."""
    values = [0.0]
    for stop in anchors[1:]:
        count = max(1, math.ceil((stop - values[-1]) / step))
        if stop > values[-1] + 1e-14:
            values.extend(np.linspace(values[-1], stop, count + 1)[1:].tolist())
    stride = step
    while values[-1] + stride < limit:
        values.append(values[-1] + stride)
        stride *= 1.08
    values.append(limit)
    return np.array(values, dtype=float)


def weights(x: np.ndarray, y: np.ndarray, height: float, er: float):
    """Conservative face flux coefficients on an orthogonal nonuniform grid.

    The dielectric interface is a y node, not smeared across cell centres.
    Horizontal face permittivity is integrated over the control-volume height;
    vertical edges lie wholly in one medium. All dimensions use the same unit,
    so capacitance coefficients have units F/m after multiplication by epsilon0.
    """
    dx, dy = np.diff(x), np.diff(y)
    wx = np.r_[dx[0] / 2, (dx[:-1] + dx[1:]) / 2, dx[-1] / 2]
    wy = np.r_[dy[0] / 2, (dy[:-1] + dy[1:]) / 2, dy[-1] / 2]
    lower = np.r_[y[0], (y[:-1] + y[1:]) / 2]
    fraction = np.clip(height - lower, 0, wy) / wy
    er_x = 1 + (er - 1) * fraction
    er_y = np.where((y[:-1] + y[1:]) / 2 < height, er, 1.0)
    gx = er_x[:, None] * wy[:, None] / dx[None, :]
    gy = er_y[:, None] * wx[None, :] / dy[:, None]
    return gx, gy


def electrostatic(gx, gy, fixed, known, *, tolerance=1e-9, max_iterations=12000):
    """Matrix-free Jacobi-preconditioned conjugate gradient on the SPD stencil."""
    diagonal = np.zeros(fixed.shape, dtype=float)
    diagonal[:, :-1] += gx
    diagonal[:, 1:] += gx
    diagonal[:-1, :] += gy
    diagonal[1:, :] += gy

    def apply_full(value):
        result = diagonal * value
        result[:, :-1] -= gx * value[:, 1:]
        result[:, 1:] -= gx * value[:, :-1]
        result[:-1, :] -= gy * value[1:, :]
        result[1:, :] -= gy * value[:-1, :]
        return result

    def apply(value):
        result = apply_full(value)
        result[fixed] = 0
        return result

    rhs = -apply_full(known)
    rhs[fixed] = 0
    norm_rhs = float(np.sqrt(np.sum(rhs * rhs)))
    if norm_rhs == 0:
        raise ValueError("No electric excitation")
    value = np.zeros_like(known)
    residual = rhs.copy()
    z = residual / diagonal
    direction = z.copy()
    rz = float(np.sum(residual * z))
    relative_residual = 1.0
    for iteration in range(1, max_iterations + 1):
        ad = apply(direction)
        denominator = float(np.sum(direction * ad))
        if denominator <= 0:
            raise RuntimeError("Non-positive CG curvature")
        alpha = rz / denominator
        value += alpha * direction
        residual -= alpha * ad
        relative_residual = float(np.sqrt(np.sum(residual * residual))) / norm_rhs
        if relative_residual <= tolerance:
            break
        z = residual / diagonal
        next_rz = float(np.sum(residual * z))
        direction = z + (next_rz / rz) * direction
        rz = next_rz
    else:
        raise RuntimeError(f"CG did not converge: relative residual {relative_residual}")
    potential = value + known
    energy = EPSILON_0 / 2 * (
        float(np.sum(gx * np.diff(potential, axis=1) ** 2)) +
        float(np.sum(gy * np.diff(potential, axis=0) ** 2)))
    return potential, energy, iteration, relative_residual


def solve_section(width, gap, height, thickness, er, cells_per_h, extent_h):
    """Half odd-mode problem: virtual ground at x=0, right strip at +1 V.

    Mirroring supplies the other strip at -1 V. The differential voltage is2 V
    and full energy is twice the half-domain energy, hence Cdiff = U_half.
    """
    start = time.perf_counter()
    step = height / cells_per_h
    right_edge = gap / 2 + width
    xmax = right_edge + extent_h * height
    ymax = height + thickness + extent_h * height
    x = axis([0, gap / 2, right_edge], step, xmax)
    y = axis([0, height, height + thickness], step, ymax)
    xx, yy = np.meshgrid(x, y)
    conductor = ((xx >= gap / 2 - 1e-13) & (xx <= right_edge + 1e-13) &
                 (yy >= height - 1e-13) & (yy <= height + thickness + 1e-13))
    fixed = conductor.copy()
    fixed[[0, -1], :] = True
    fixed[:, [0, -1]] = True
    known = conductor.astype(float)
    materials = []
    for dielectric in (er, 1.0):
        gx, gy = weights(x, y, height, dielectric)
        potential, energy, iterations, residual = electrostatic(gx, gy, fixed, known)
        # For strip potential1 V, Q =2*U in the half domain. Verify by flux.
        dx_v = np.abs(np.diff(potential, axis=1))
        dy_v = np.abs(np.diff(potential, axis=0))
        charge = EPSILON_0 * (
            float(np.sum(gx * dx_v * (conductor[:, :-1] ^ conductor[:, 1:]))) +
            float(np.sum(gy * dy_v * (conductor[:-1, :] ^ conductor[1:, :]))))
        materials.append({
            "er": dielectric, "c_diff_f_per_m": energy,
            "charge_energy_relative_difference": abs(charge / (2 * energy) - 1),
            "cg_iterations": iterations, "cg_relative_residual": residual,
        })
    cd, ca = [row["c_diff_f_per_m"] for row in materials]
    return {
        "cells_per_substrate_height": cells_per_h, "domain_extent_h": extent_h,
        "grid_nodes_x": len(x), "grid_nodes_y": len(y),
        "unknown_nodes": int(np.count_nonzero(~fixed)),
        "x_domain_mm": xmax, "y_domain_mm": ymax,
        "z_diff_ohm": 1 / (C_0 * math.sqrt(cd * ca)),
        "effective_permittivity_odd": cd / ca,
        "c_diff_dielectric_f_per_m": cd, "c_diff_air_f_per_m": ca,
        "l_diff_h_per_m": 1 / (C_0 * C_0 * ca),
        "materials": materials, "runtime_s": time.perf_counter() - start,
    }


def self_test():
    """Analytic plates in uniform and layered dielectric test flux and energy."""
    x, y = np.linspace(0, 2, 41), np.linspace(0, 1, 31)
    xx, yy = np.meshgrid(x, y)
    fixed = np.zeros_like(xx, dtype=bool)
    fixed[[0, -1], :] = True
    fixed[:, [0, -1]] = True
    known = np.where(fixed, yy, 0.0)
    er = 4.1
    gx, gy = weights(x, y, 2, er)  # Entire domain filled with dielectric.
    potential, energy, iterations, residual = electrostatic(gx, gy, fixed, known)
    exact_energy = EPSILON_0 * er * 2 / 2
    potential_error = float(np.max(np.abs(potential - yy)))
    energy_error = abs(energy / exact_energy - 1)
    if potential_error > 1e-7 or energy_error > 1e-7:
        raise AssertionError((potential_error, energy_error))
    uniform = {"test": "analytic parallel plate V=y, width2/height1",
               "max_potential_error_v": potential_error,
               "relative_energy_error": energy_error,
               "cg_iterations": iterations, "cg_relative_residual": residual}
    interface = 0.4  # An exact y grid node: continuity of epsilon*dV/dy matters.
    denominator = interface / er + 1 - interface
    exact = np.where(yy <= interface, yy / er,
                     interface / er + yy - interface) / denominator
    known = np.where(fixed, exact, 0)
    gx, gy = weights(x, y, interface, er)
    potential, energy, iterations, residual = electrostatic(gx, gy, fixed, known)
    exact_energy = EPSILON_0 * 2 / denominator / 2
    potential_error = float(np.max(np.abs(potential - exact)))
    energy_error = abs(energy / exact_energy - 1)
    if potential_error > 1e-7 or energy_error > 1e-7:
        raise AssertionError((potential_error, energy_error))
    layered = {"test": "analytic layered parallel plate: epsilon4.1 below y0.4; air above",
               "max_potential_error_v": potential_error,
               "relative_energy_error": energy_error,
               "cg_iterations": iterations, "cg_relative_residual": residual}
    return {"tests": [uniform, layered], "result": "PASS"}


def main():
    execution_script_sha256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--odb", type=Path, default=ROOT /
                        "hardware/motherboard/simulation/input/odb++_pcb_2026-12-06.tgz")
    parser.add_argument("--er", type=float, default=4.1,
                        help="Published JLC3313 reference Dk; not measured laminate data")
    parser.add_argument("--cells", type=int, nargs="+", default=[16, 32, 64, 128])
    parser.add_argument("--extent-h", type=float, default=20)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.er < 1 or args.extent_h <= 1 or any(n <= 0 for n in args.cells):
        parser.error("Require er>=1, extent-h>1 and positive mesh sizes")
    if args.cells != sorted(set(args.cells)):
        parser.error("Mesh sizes must be distinct and increasing")
    test = self_test()
    if args.self_test:
        print(json.dumps(test, indent=2))
        return
    geometry = read_odb_geometry(args.odb.resolve())
    representative = geometry["parallel_segment_evidence"]["KETH_RX"][0]
    tx = geometry["parallel_segment_evidence"]["KETH_TX"][0]
    if (representative["layer"] != "top_layer" or tx["layer"] != "top_layer" or
            abs(representative["edge_gap_mm"] - tx["edge_gap_mm"]) > 1e-4):
        raise ValueError("KETH long runs do not share the expected top-layer cross-section")
    width = representative["p_width_mm"]
    if abs(width - representative["n_width_mm"]) > 1e-9:
        raise ValueError("Asymmetric pair requires a different model")
    gap = representative["edge_gap_mm"]
    height, thickness = geometry["substrate_height_mm"], geometry["copper_thickness_mm"]
    inputs = {"width_mm": width, "edge_gap_mm": gap,
              "substrate_height_mm": height, "copper_thickness_mm": thickness,
              "dielectric_constant": args.er, "soldermask": "OMITTED_UNKNOWN",
              "reference": "ASSUMED continuous ideal L2 ground plane"}
    refinement = []
    for cells in args.cells:
        result = solve_section(width, gap, height, thickness, args.er, cells, args.extent_h)
        refinement.append(result)
        print(json.dumps({"progress": "mesh", **result}), flush=True)
    domain = solve_section(width, gap, height, thickness, args.er,
                           args.cells[-1], 2 * args.extent_h)
    mesh_change = (abs(refinement[-1]["z_diff_ohm"] / refinement[-2]["z_diff_ohm"] - 1)
                   if len(refinement) > 1 else None)
    domain_change = abs(domain["z_diff_ohm"] / refinement[-1]["z_diff_ohm"] - 1)
    report = {
        "status": "PRELIM_ESTIMATE_NOT_SIWAVE", "native_siwave_solver_ran": False,
        "source_script_sha256": execution_script_sha256,
        "scope": "HYPOTHETICAL continuous-ground reference case using KETH dimensions; "
                 "exported KETH plane voids prevent an actual-route impedance estimate",
        "model_applicability_to_actual_keth": "NOT_ESTABLISHED_NO_CONTINUOUS_REFERENCE_PLANE",
        "actual_keth_z_diff_ohm": None,
        "actual_board_difference_from_100_ohm_percent": None,
        "method": "2D nonuniform conservative finite volume; odd-mode symmetry; "
                  "matrix-free preconditioned CG; air-reference quasi-TEM capacitance relation",
        "formula": "Zdiff=1/(c0*sqrt(Cdiff_dielectric*Cdiff_air)); Ldiff=1/(c0^2*Cdiff_air)",
        "method_sources": [
            "https://www.gb.nrao.edu/electronics/edir/edir168.pdf",
            "https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/Q3DExtractor/Content/Q3D/CapacitanceMatrices.htm",
            "https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v251/en/Subsystems/Q3DExtractor/Content/Q3D/FormulationoftheCapacitanceConductanceSolution.htm",
        ],
        "dielectric_source": "User-confirmed JLC06161H-3313; "
                             "Dk4.1 published reference, not measured lot data",
        "inputs": inputs, "geometry": geometry,
        "analytic_validation": test, "mesh_refinement": refinement,
        "expanded_domain_check": domain,
        "last_mesh_relative_impedance_change": mesh_change,
        "expanded_domain_relative_impedance_change": domain_change,
        "estimated_z_diff_ohm": domain["z_diff_ohm"],
        "estimated_z_diff_value_scope": "HYPOTHETICAL_CONTINUOUS_GROUND_REFERENCE_CASE_ONLY",
        "hypothetical_continuous_plane_z_diff_ohm": domain["z_diff_ohm"],
        "hypothetical_continuous_plane_difference_from_100_ohm_percent":
            (domain["z_diff_ohm"] / 100 - 1) * 100,
        "fabrication_acceptance": "NOT_ASSESSED",
        "limitations": [
            "No soldermask thickness or Dk, copper trapezoid, roughness or etch tolerance.",
            "The ODB GND surface has explicit voids under sampled KETH runs. "
            "The continuous-ground calculation is hypothetical and cannot assess "
            "actual KETH impedance or its deviation from100ohms.",
            "Nearby same-layer copper is omitted; this is not a coplanar model.",
            "All dielectric/conductor losses and frequency dispersion are omitted.",
            "The actual meanders/fanouts change spacing; "
            "pads/vias/ESD/magnetics/RJ45/cable/peer PHY are omitted.",
            "Inner-layer ETH routing requires its own stackup and field model.",
            "Grid/domain refinement measures numerical sensitivity, "
            "not laminate/fabrication/model uncertainty.",
            "A local estimate cannot determine Ethernet link operation, "
            "eye margin or manufacturing acceptance.",
        ],
    }
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "inputs": inputs,
                      "estimated_z_diff_ohm": report["estimated_z_diff_ohm"],
                      "value_scope": report["estimated_z_diff_value_scope"],
                      "actual_keth_z_diff_ohm": None,
                      "mesh_change": mesh_change, "domain_change": domain_change,
                      "output": str(args.output) if args.output else None}), flush=True)


if __name__ == "__main__":
    main()
