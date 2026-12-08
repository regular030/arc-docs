"""Verify CURRENT15:57 native 10 mm NFD data; no solving or field scaling.

Input directory: n.and, n_0.nfd, power-field-10mm-preparation.json,
design-bounds.json (or native-bounds.json), solver-cfg, solver-acinfo and solver-simlog.
Bounds JSON records api='ScrGetDesignBoundingBox', units='mm', project,
source_sha256 and bounding_box_mm=[xmin,ymin,zmin,xmax,ymax,zmax].
Missing native conductivity/adaptive evidence stays NOT_VERIFIED. Use
--require-full-verification to reject such incomplete numerical validation.
"""

import argparse
import hashlib
import json
import math
import re
import zipfile
from pathlib import Path

import plot_power_nearfields as common
import siwave_gui_power_fields_10mm as setup

OLD_5MM_NFD_SHA256 = "0c063e7d162c58ea77baaf40f2fbeb9a179749bd0294526baceca38185d0798f"
COORDINATE_TOLERANCE_MM = 0.00005  # Explicit float32 native coordinate export precision.
NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eEdD][+-]?\d+)?"


def require(value, message):
    if not value:
        raise ValueError(message)


def finite(value):
    require(not isinstance(value, bool), "Boolean is not a physical number")
    value = float(str(value).replace("D", "e").replace("d", "e"))
    require(math.isfinite(value), "Nonfinite physical value")
    return value


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalized(path):
    return str(path).replace(chr(92), "/").rstrip("/").lower()


def public_project(path):
    match = re.search(r"(?:^|/)runs/(n[0-9a-f]{12})/p\.siw$", normalized(path))
    require(match is not None and match[1] != "n688a79830e79", "Wrong new field derivative")
    return "runs/" + match[1] + "/p.siw"


def validate_preparation(prepared):
    require(
        prepared["status"] == "PREPARED_GUI_REVIEW_REQUIRED_NOT_SOLVED",
        "Expected completed current preparation, not an old/partial case",
    )
    for name, expected in (
        ("source_sha256", setup.SOURCE_SHA256),
        ("source_raw_sha256", setup.RAW_SHA256),
        ("source_cad_sha256", setup.CAD_SHA256),
        ("source_compat_sha256", setup.COMPAT_SHA256),
    ):
        require(prepared.get(name) == expected, "Wrong current source identity: " + name)
    require(prepared.get("source_preserved") is True, "Original source preservation missing")
    require(
        set(prepared["selected_nets"]) == set(setup.PG) and len(prepared["selected_nets"]) == 5,
        "Wrong selected power nets",
    )
    require(
        prepared["offsets_mm"] == [10.0] * 6 and prepared["frequency_hz"] == 1000000,
        "Preparation is not the current 10 mm / 1 MHz case",
    )
    for records, expected_rows, kind, resistance in (
        (prepared["voltage_sources"], setup.VRMS, "vsource", 0.0),
        (prepared["current_sources"], setup.LOADS, "csource", 50000000.0),
    ):
        by_name = {row["name"]: row for row in records}
        require(
            len(by_name) == len(records) == len(expected_rows)
            and set(by_name) == {row[0] for row in expected_rows},
            "Source count/identity differs",
        )
        for row in expected_rows:
            actual = by_name[row[0]]
            require(
                actual["type"] == kind and actual["resistance_ohm"] == resistance,
                "Wrong source type or parasitic",
            )
            require(
                abs(finite(actual["magnitude"]) - row[6]) <= 1e-13
                and finite(actual["phase_degrees"]) == 0.0,
                "Source amplitude/phase differs",
            )
            for key, expected in (
                ("positive", (row[1], row[2], row[3])),
                ("negative", ("GND", row[4], row[5])),
            ):
                endpoint = actual[key]
                require(
                    (endpoint["net"], endpoint["reference"], endpoint["pin"]) == expected
                    and bool(endpoint["part"]),
                    "Wrong native source terminal",
                )
    bead = prepared["bead_reference"]
    require(
        bead["name"] == setup.BEAD[0]
        and bead["type"] == "res"
        and finite(bead["resistance_ohm"]) == 0.045,
        "Wrong static bead model",
    )
    for key, expected in (("positive", setup.BEAD[1:4]), ("negative", setup.BEAD[4:7])):
        endpoint = bead[key]
        require(
            (endpoint["net"], endpoint["reference"], endpoint["pin"]) == expected,
            "Wrong static bead terminal",
        )
    return public_project(prepared["project"])


def command_value(text, key, count=1):
    lines = re.findall(r"^" + re.escape(key) + r"\s+([^\r\n]+)$", text, re.M)
    require(len(lines) == 1, "One solver command required: " + key)
    values = [finite(value) for value in lines[0].split()]
    require(len(values) == count, "Unexpected solver command fields: " + key)
    return values[0] if count == 1 else values


def verify_box(prepared, bounds, cfg, descriptor, rows):
    observed_schema = "bounds" in bounds and "native_return_code" in bounds
    require(
        bounds.get("api") == "ScrGetDesignBoundingBox"
        or (observed_schema and bounds.get("api") in (None, "ScrGetDesignBoundingBox")),
        "Unknown native bounding-box evidence schema",
    )
    if observed_schema:
        require(
            bounds["native_return_code"] is True
            or type(bounds["native_return_code"]) is int
            and bounds["native_return_code"] == 1,
            "Native design-bounds query did not succeed",
        )
    require(
        bounds["units"] == "mm"
        and bounds["source_sha256"] == setup.SOURCE_SHA256
        and normalized(bounds["project"]) == normalized(prepared["project"]),
        "Native design bounds provenance differs",
    )
    bb = [finite(value) for value in bounds["bounds" if observed_schema else "bounding_box_mm"]]
    require(
        len(bb) == 6 and all(bb[i + 3] > bb[i] for i in range(3)), "Invalid native design bounds"
    )
    expected = [value - 10.0 for value in bb[:3]] + [value + 10.0 for value in bb[3:]]
    box = command_value(cfg, "NearFieldBox", 7)
    require(box[6] == -1.0, "Unreviewed observation-box sentinel")
    box = [value * 1000.0 for value in box[:6]]

    def close(a, b):
        return abs(a - b) <= COORDINATE_TOLERANCE_MM

    require(
        all(close(a, b) for a, b in zip(box, expected)),
        "Actual solver observation box is not 10 mm beyond native design bounds",
    )
    parsed = {}
    for key in ("center", "size"):
        match = re.findall(r"\b" + key + r"='([^']+)'", descriptor)
        require(len(match) == 1, "Missing/ambiguous native descriptor " + key)
        tokens = match[0].split(",")
        require(
            len(tokens) == 3 and all(v.endswith("mm") for v in tokens),
            "Descriptor coordinates must be explicit mm",
        )
        parsed[key] = [finite(value[:-2]) for value in tokens]
    descriptor_box = [parsed["center"][i] - parsed["size"][i] / 2 for i in range(3)] + [
        parsed["center"][i] + parsed["size"][i] / 2 for i in range(3)
    ]
    require(
        all(close(a, b) for a, b in zip(box, descriptor_box)),
        "Descriptor box differs from solver box",
    )
    extrema = [min(row[i + 1] for row in rows) for i in range(3)] + [
        max(row[i + 1] for row in rows) for i in range(3)
    ]
    require(all(close(a, b) for a, b in zip(box, extrema)), "NFD extrema differ from box")
    for row in rows:
        xyz = row[1:4]
        require(
            all(
                box[i] - COORDINATE_TOLERANCE_MM <= xyz[i] <= box[i + 3] + COORDINATE_TOLERANCE_MM
                for i in range(3)
            ),
            "NFD observation outside solver box",
        )
        require(
            any(close(xyz[i], box[i]) or close(xyz[i], box[i + 3]) for i in range(3)),
            "NFD observation is not on an exported cuboid face",
        )
        require(all(math.isfinite(value) for value in row), "Nonfinite field vector norm")
    return {
        "native_design_bounds_mm": bb,
        "actual_observation_bounds_mm": box,
        "all_six_offsets_verified_mm": [10.0] * 6,
        "coordinate_comparison_tolerance_mm": COORDINATE_TOLERANCE_MM,
    }


def native_validation(log):
    sigma = re.findall(
        r"Conductivity of copper has been changed to ("
        + NUMBER
        + r") S/m.*?at ("
        + NUMBER
        + r") deg C",
        log,
    )
    conductivity = {"status": "NOT_VERIFIED", "value_s_per_m": None, "temperature_c": None}
    if sigma:
        require(
            len(sigma) == 1 and finite(sigma[0][0]) > 0 and finite(sigma[0][1]) == 100,
            "Conflicting native conductivity evidence",
        )
        conductivity = {
            "status": "VERIFIED_FROM_NATIVE_SIMULATION_LOG",
            "value_s_per_m": finite(sigma[0][0]),
            "temperature_c": 100.0,
        }
    errors = [
        (int(i), finite(v))
        for i, v in re.findall(
            r"Iteration (\d+): Estimated global error = (" + NUMBER + r") %", log
        )
    ]
    passes = re.findall(r"Solution converged after (\d+) passes", log)
    convergence = {
        "status": "NOT_VERIFIED",
        "actual_passes": None,
        "actual_final_error_percent": None,
        "requested_target_percent": 3.0,
    }
    if errors or passes:
        require(
            1 <= len(errors) <= 10
            and len(passes) == 1
            and int(passes[0]) == len(errors)
            and [i for i, _ in errors] == list(range(1, len(errors) + 1))
            and all(v >= 0 for _, v in errors),
            "Incomplete native adaptive evidence",
        )
        convergence.update(
            status="VERIFIED_FROM_NATIVE_SIMULATION_LOG",
            actual_passes=len(errors),
            actual_final_error_percent=errors[-1][1],
            requested_target_met=errors[-1][1] <= 3.0,
        )
    return conductivity, convergence


def auxiliary_native_evidence(directory):
    """Read observed source tables/material inputs without implying effective temperature."""
    evidence, used = {}, []
    expected = {row[0]: row for row in setup.VRMS + setup.LOADS}
    verified = {}
    for name in ("nf10-current-sources.ce", "nf10-voltage-sources.ce"):
        path = directory / name
        if not path.is_file():
            continue
        used.append(path)
        section = None
        for raw in path.read_text(encoding="utf-8-sig").splitlines():
            if raw.strip() in ("Current Sources", "Voltage Sources"):
                section = raw.strip()
                continue
            if raw and not raw[0].isspace():
                section = None
            if not section or not raw.strip():
                continue
            cells = [value.strip() for value in raw.split("\t") if value.strip()]
            if not cells or cells[0] == "Active":
                continue
            require(
                len(cells) == 9 and cells[0] == "YES" and cells[1] in expected,
                "Unexpected native source-parameter table row",
            )
            require(
                (cells[1] in {r[0] for r in setup.VRMS}) == (section == "Voltage Sources"),
                "Native source category differs",
            )
            row = expected[cells[1]]
            require(
                abs(finite(cells[2]) - row[6]) <= 1e-13
                and finite(cells[3]) == 0.0
                and finite(cells[4]) == (0.0 if section == "Voltage Sources" else 50e6)
                and cells[5:7] == [row[1], "GND"]
                and cells[7:9] == [row[3] + "(" + row[2] + ")", row[5] + "(" + row[4] + ")"],
                "Native source-parameter values/terminals differ",
            )
            value = {
                "type": section,
                "magnitude": finite(cells[2]),
                "phase_degrees": finite(cells[3]),
                "source_resistance_ohm": finite(cells[4]),
                "positive_net": cells[5],
                "negative_net": cells[6],
                "positive_terminal": cells[7],
                "negative_terminal": cells[8],
            }
            require(
                cells[1] not in verified or verified[cells[1]] == value,
                "Conflicting native source parameter exports",
            )
            verified[cells[1]] = value
    evidence["source_parameter_readback"] = {
        "verified_native_records": verified,
        "verified_record_count": len(verified),
        "complete_all_21_source_readback": set(verified) == set(expected),
        "remaining_creation_arguments_only": sorted(set(expected) - set(verified)),
        "limit": "Filtered CE tables verify visible rows; absent rows are not inactive.",
    }
    material = directory / "0000_n.tmat"
    if material.is_file():
        used.append(material)
        rows = re.findall(
            r"^\s*C copper\s+(" + NUMBER + r")\s+(" + NUMBER + r")\s*$", material.read_text(), re.M
        )
        require(
            len(rows) == 1 and finite(rows[0][0]) > 0 and finite(rows[0][1]) > 0,
            "Native copper input material row differs",
        )
        evidence["copper_input_material"] = {
            "status": "VERIFIED_FROM_NATIVE_SOLVER_INPUT_TMAT",
            "relative_permeability": finite(rows[0][0]),
            "input_conductivity_s_per_m": finite(rows[0][1]),
            "requested_uniform_temperature_c": 100,
            "effective_temperature_adjusted_conductivity_verified": False,
            "limit": "Input conductivity is not proof that a 100 C thermal modifier was applied.",
        }
    profile = directory / "0000_n.prof"
    if profile.is_file():
        used.append(profile)
        mesh = []
        for raw in profile.read_text().splitlines():
            cells = [value.strip() for value in raw.split("|")]
            if len(cells) == 7 and cells[1] in ("geomproc", "bsm_adapt", "Radiation", "SIwave"):
                count = re.fullmatch(r"(\d+)\s+(triangle|triangles|elements|matrix)", cells[5])
                if count:
                    mesh.append({"command": cells[1], "count": int(count[1]), "kind": count[2]})
        evidence["native_profile_mesh_records"] = mesh
        evidence["mesh_record_limit"] = "Processing counts are not adaptive passes or final error."
    return evidence, used


def verify_bundle(path, directory):
    require(path.stat().st_size < 100000000, "Unexpected archive size")
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        require(
            len(names) == len(set(name.lower() for name in names)) <= 200
            and all(
                Path(name).name == name and "/" not in name and "\\" not in name for name in names
            )
            and sum(info.file_size for info in archive.infolist()) < 50000000,
            "Unsafe/ambiguous native result archive",
        )
        manifest = json.loads(archive.read("native-export-manifest.json"))
        require(
            len(manifest) == len(names) - 1
            and {entry["file"] for entry in manifest}
            == set(names) - {"native-export-manifest.json"},
            "Native manifest membership differs",
        )
        for entry in manifest:
            content = archive.read(entry["file"])
            require(
                len(content) == entry["bytes"]
                and hashlib.sha256(content).hexdigest() == entry["sha256"]
                and (directory / entry["file"]).is_file()
                and sha256(directory / entry["file"]) == entry["sha256"],
                "Native bundle/extracted member differs: " + entry["file"],
            )
    return {
        "file": path.name,
        "size_bytes": path.stat().st_size,
        "sha256": sha256(path),
        "manifest_entries_verified": len(manifest),
        "flat_members": len(names),
    }


def analyze(directory, require_full=False):
    bounds_paths = [
        directory / name
        for name in ("design-bounds.json", "native-bounds.json")
        if (directory / name).is_file()
    ]
    require(len(bounds_paths) == 1, "Exactly one native design-bounds evidence file required")
    paths = {
        name: directory / name
        for name in (
            "power-field-10mm-preparation.json",
            "n.and",
            "n_0.nfd",
            "solver-cfg",
            "solver-acinfo",
            "solver-simlog",
        )
    }
    paths[bounds_paths[0].name] = bounds_paths[0]
    require(all(p.is_file() for p in paths.values()), "Missing current native result evidence")
    prepared = json.loads(paths["power-field-10mm-preparation.json"].read_text())
    project = validate_preparation(prepared)
    require(sha256(paths["n_0.nfd"]) != OLD_5MM_NFD_SHA256, "Old 5 mm NFD reuse forbidden")
    descriptor = paths["n.and"].read_text(encoding="utf-8-sig")
    require(
        re.findall(r"\bfsweep='([^']+)'", descriptor) == ["1.0000000000000000e+06Hz"]
        and "'n_0.nfd'" in descriptor
        and "geometry='box'" in descriptor,
        "Wrong native descriptor frequency/file/geometry",
    )
    rows = common.read_nfd(paths["n_0.nfd"])
    cfg = paths["solver-cfg"].read_text(encoding="utf-8-sig")
    acinfo = paths["solver-acinfo"].read_text(encoding="utf-8-sig")
    log = paths["solver-simlog"].read_text(encoding="utf-8-sig")
    require(
        re.search(r'Near field simulation ["\x27]n["\x27] completed', log),
        "Current native near-field completion marker absent",
    )
    require(project.rsplit("/", 1)[0] in normalized(log), "Native log is for another project")
    for kind, records in (("VOLTAGE_SOURCE", setup.VRMS), ("CURRENT_SOURCE", setup.LOADS)):
        actual = re.findall(r"^" + kind + r' "([^"]+)"\s*$', acinfo, re.M)
        require(
            len(actual) == len(records) and set(actual) == {row[0] for row in records},
            "Actual native source participation differs",
        )
    require(
        command_value(acinfo, "NUM_FREQ_PTS") == 1
        and command_value(cfg, "Num_Frequency_Points") == 1
        and re.findall(r"^Custom_Frequency\s*\r?\n(" + NUMBER + r")\s*$", cfg, re.M)
        and finite(re.findall(r"^Custom_Frequency\s*\r?\n(" + NUMBER + r")\s*$", cfg, re.M)[0])
        == 1e6
        and command_value(cfg, "NearFieldMeshingFreq") == 1e6
        and command_value(cfg, "GlobalTemperature") == 100
        and command_value(cfg, "MinAdaptivePasses") == 1
        and command_value(cfg, "MaxAdaptivePasses") == 10
        and command_value(cfg, "GlobalErrorTolerance") == 3.0
        and abs(command_value(cfg, "MaxEdgeLength") * 1000 - 2.0) < 1e-10,
        "Actual native frequency/temperature/mesh settings differ",
    )
    box = verify_box(prepared, json.loads(bounds_paths[0].read_text()), cfg, descriptor, rows)
    conductivity, convergence = native_validation(log)
    auxiliary, auxiliary_paths = auxiliary_native_evidence(directory)
    for path in auxiliary_paths:
        paths[path.name] = path
    included = re.findall(r"information 0051 ([^:\r\n]+):", log)
    require(len(included) == len(set(included)), "Duplicate native included-net records")
    verified = (
        conductivity["status"].startswith("VERIFIED")
        and convergence["status"].startswith("VERIFIED")
        and convergence.get("requested_target_met") is True
    )
    if require_full:
        require(
            verified and convergence.get("requested_target_met"),
            "Actual conductivity/adaptive convergence not fully verified",
        )
    return {
        "schema_version": 1,
        "recorded_on": "2026-12-07",
        "status": "COMPLETED_CURRENT_10MM_NATIVE_EXPORTS_VERIFIED",
        "native_project": project,
        "simulation_name": "n",
        "solver_completion_verified": True,
        "board_pass": False,
        "emissions_pass": False,
        "actual_ripple_or_device_load_claim": False,
        "source_native_sha256": setup.SOURCE_SHA256,
        "source_raw_sha256": setup.RAW_SHA256,
        "source_cad_sha256": setup.CAD_SHA256,
        "source_compat_sha256": setup.COMPAT_SHA256,
        "source_preserved_at_preparation": True,
        "frequency_hz": 1000000,
        "observation_geometry": box,
        "actual_sigma": conductivity,
        "actual_adaptive_convergence": convergence,
        "full_numerical_validation": verified,
        "source_amplitudes_provenance": "Exact creation arguments checked for all sources; "
        "native acinfo verifies identities and filtered CE tables "
        "confirm only their visible rows.",
        "native_amplitudes_independently_verified": auxiliary["source_parameter_readback"][
            "complete_all_21_source_readback"
        ],
        "auxiliary_native_evidence": auxiliary,
        "native_included_geometry_nets": included,
        "extra_included_geometry_is_not_an_excited_input_path": True,
        "requested_uniform_temperature_c": 100,
        "source_voltage_amplitudes_v": {r[0]: r[6] for r in setup.VRMS},
        "source_current_amplitudes_a": {r[0]: r[6] for r in setup.LOADS},
        "phase_degrees": 0.0,
        "native_source_count": {"voltage": 3, "current": 18},
        "field_metrics": common.describe(rows),
        "magnitude_definition": "sqrt(sum(real^2+imag^2) over three Cartesian components)",
        "rms_or_peak_convention": "NOT_INFERRED",
        "raw_evidence": [
            {"file": name, "size_bytes": p.stat().st_size, "sha256": sha256(p)}
            for name, p in paths.items()
        ],
        "limitations": [
            "Full supply/load amplitudes at 1 MHz, all phases zero: artificial AC stress.",
            "No fitted AC decouplers, active converter, external cable/harness or input source.",
            "The 0.045 ohm bead is a static DCR reference, not its 1 MHz complex impedance.",
            "3 A allocated equally to 14 sensor connectors; MCU/PHY demand unallocated.",
            "100 C requested; effective temperature correction unverified; "
            "no electrothermal prediction.",
            "Requested adaptive settings are not actual final error unless separately verified.",
            "Old 5 mm case has earlier copper and different included geometry: qualitative only.",
            "Near-field V/m and A/m at 10 mm do not establish far-field EMC compliance.",
            "Complex norm/irregular sampling can miss an unsampled spatial maximum.",
        ],
    }, rows


def plot(rows, archive, output, result=None):
    require(sha256(archive) == setup.COMPAT_SHA256, "Wrong current copper context archive")
    outline, tracks = common.context_geometry(archive)
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.tri as tri
    import numpy as np
    from matplotlib.collections import LineCollection
    from matplotlib.colors import LogNorm

    array = np.asarray(rows)
    low, high = array[:, 3].min(), array[:, 3].max()
    fig, axes = plt.subplots(1, 4, figsize=(16, 11), sharex=True, sharey=True)
    for ax, (field, col, side, z) in zip(
        axes,
        (
            ("E", 4, "Top", high),
            ("E", 4, "Bottom", low),
            ("H", 5, "Top", high),
            ("H", 5, "Bottom", low),
        ),
    ):
        points = array[array[:, 3] == z]
        positive = array[array[:, col] > 0, col]
        require(len(positive) > 0 and len(points) >= 3, "Insufficient nonzero field samples")
        vmin, vmax = positive.min(), positive.max()
        require(vmax > vmin, "Constant fields require a different display scale")
        art = ax.tripcolor(
            tri.Triangulation(points[:, 1], points[:, 2]),
            points[:, col],
            shading="gouraud",
            cmap="magma",
            norm=LogNorm(vmin, vmax),
            rasterized=True,
        )
        ax.add_collection(LineCollection(tracks, colors="white", linewidths=0.18, alpha=0.28))
        ox, oy = zip(*outline)
        ax.plot(ox, oy, color="#70e4ff", linewidth=0.8)
        maximum = points[points[:, col].argmax()]
        ax.plot(maximum[1], maximum[2], "o", ms=6, mfc="none", mec="cyan", mew=1.2)
        ax.set_title(
            "%s |%s| at z = %.3f mm\nSample max %.5g %s"
            % (side, field, z, maximum[col], "V/m" if field == "E" else "A/m"),
            fontsize=11,
        )
        ax.set_aspect("equal")
        ax.set_xlabel("X (mm)")
        bar = fig.colorbar(art, ax=ax, orientation="horizontal", pad=0.05, fraction=0.035)
        bar.set_label("|%s| (%s), logarithmic" % (field, "V/m" if field == "E" else "A/m"))
    axes[0].set_ylabel("Y (mm)")
    material = (result or {}).get("auxiliary_native_evidence", {}).get("copper_input_material", {})
    sigma = material.get("input_conductivity_s_per_m")
    sigma_label = (
        "native input sigma %.3g MS/m" % (sigma / 1e6) if sigma else "input sigma unverified"
    )
    fig.suptitle("Current-board native E/H fields: 1 MHz, 10 mm observation offset", fontsize=17)
    fig.text(
        0.5,
        0.922,
        "3 ideal voltage sources / 18 current sinks; full co-phasal amplitudes. "
        "Artificial stress, not actual converter ripple.\n"
        "Current 15:57 copper; no fitted AC decoupling. E and H use separate logarithmic scales.",
        ha="center",
        fontsize=11,
    )
    fig.text(
        0.5,
        0.055,
        "Actual native complex-vector norms; interpolation only between exported samples. "
        "Cyan: outline and sampled maxima; white: top trace centrelines.\n"
        "Box faces are 10 mm beyond native design bounds; not PCB-surface fields. "
        "RMS/peak convention is not inferred.\n"
        "100 C requested; " + sigma_label + "; effective adjustment/convergence unverified.\n"
        "Old 5 mm run uses different copper/scope. No EMC or hardware pass.",
        ha="center",
        fontsize=10,
    )
    fig.subplots_adjust(left=0.055, right=0.985, bottom=0.145, top=0.84, wspace=0.24)
    fig.savefig(output, dpi=180)
    fig.savefig(output.with_suffix(".svg"))
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--plot", type=Path, required=True)
    parser.add_argument("--geometry-archive", type=Path, required=True)
    parser.add_argument("--require-full-verification", action="store_true")
    parser.add_argument("--native-bundle", type=Path)
    args = parser.parse_args()
    require(
        not args.output.exists()
        and not args.plot.exists()
        and not args.plot.with_suffix(".svg").exists(),
        "Refuse existing public outputs",
    )
    result, rows = analyze(args.raw_dir, args.require_full_verification)
    if args.native_bundle is not None:
        result["downloaded_bundle"] = verify_bundle(args.native_bundle, args.raw_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.plot.parent.mkdir(parents=True, exist_ok=True)
    plot(rows, args.geometry_archive, args.plot, result)
    result["plot"] = args.plot.name
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "rows": len(rows),
                "status": result["status"],
                "full_numerical_validation": result["full_numerical_validation"],
            }
        )
    )


if __name__ == "__main__":
    main()
