"""Orchestrate the existing SIwave CLI from the Windows PowerShell launcher."""

from __future__ import annotations

import argparse
import cmath
import csv
import math
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from html import escape
from pathlib import Path

import run_arc_siwave_native as native
import run_siwave as runner

TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parents[1]
SIM = REPO / "hardware" / "motherboard" / "simulation"
ETHERNET = ("ethernet_phy_tx", "ethernet_phy_rx", "ethernet_cable_tx", "ethernet_cable_rx")
DCIR = "jetson_12v_copper"
CASES = (*ETHERNET, DCIR)
LAYOUT_SUFFIXES = {".zip", ".tgz", ".gz", ".aedb", ".xml", ".cvg"}


def choose_layout(explicit):
    if explicit:
        return runner.check_layout(explicit)
    candidates = []
    for path in sorted((SIM / "input").iterdir()):
        if path.suffix.lower() in LAYOUT_SUFFIXES:
            try:
                candidates.append(runner.check_layout(path))
            except runner.WorkflowError as exc:
                print(f"Ignoring {path.name}: {exc}", flush=True)
    if len(candidates) != 1:
        names = ", ".join(path.name for path in candidates) or "none"
        raise runner.WorkflowError(
            f"Expected one valid layout in simulation/input (found {names}). "
            "Supply the routed ODB++ archive or select it with -BoardInput."
        )
    return candidates[0]


def find_full_siwave(explicit, requested, configured):
    versions = list(reversed(runner.ANSYS_VERSIONS))
    if requested:
        versions = [requested]
    elif configured in versions:
        versions.remove(configured)
        versions.insert(0, configured)
    if explicit:
        base = explicit.resolve(strict=True)
        candidates = [base, base / "Win64", base / "AnsysEM", base / "AnsysEM" / "Win64"]
    for version in versions:
        suffix = version.replace(".", "")[2:]
        if not explicit:
            candidates = runner.installation_candidates(version=version)
        env_path = os.environ.get(f"ANSYSEM_ROOT{suffix}")
        release_env = Path(env_path).resolve() if env_path else None
        for path in candidates:
            root = path.resolve()
            if not all((root / exe).is_file() for exe in ("siwave_ng.exe", "siwave.exe")):
                continue
            release_dirs = {
                part[1:] for part in root.parts if re.fullmatch(r"[vV]\d{3}", part)
            }
            if release_dirs:
                if release_dirs == {suffix}:
                    return version, root, f"v{suffix} installation directory"
            elif release_env and (root == release_env or release_env in root.parents):
                return version, root, f"ANSYSEM_ROOT{suffix}"
            elif explicit and requested:
                return version, root, "release explicitly supplied for custom installation path"
    raise runner.WorkflowError(
        "Full SIwave 2026 R1/R2 was not identified. Provide -AnsysRoot for the directory "
        "with siwave_ng.exe and siwave.exe. For a custom path without v261/v262 or "
        "a versioned Ansys environment variable, verify the executable release and "
        "also pass -AnsysVersion 2026.1 or 2026.2."
    )


def reconcile_layout(imported, destination):
    native = runner.read_config(SIM / "native-layout-inventory.json")
    saved, = native["boards"]
    saved_refs = Counter(c["reference"] for c in saved["components"])
    saved_pins = {
        (c["reference"], p["number"], p["net"])
        for c in saved["components"]
        for p in c["pins"]
        if c["reference"] and p["net"]
    }
    found_pins = {
        (ref, pin, net)
        for ref, pins in imported["components"].items()
        for pin, net in pins.items()
        if net
    }
    saved_nets = set(saved["net_names"])
    found_nets = set(imported["net_names"])
    names = {str(layer["id"]): layer["name"] for layer in saved["layers"]}
    saved_stackup = [
        {
            "name": names.get(str(layer["id"]), str(layer["id"])),
            "type": "signal" if layer["kind"] == "conductor" else "dielectric",
            "thickness_mm": layer["thickness_mil"] * 0.0254,
            "relative_permittivity": layer["relative_permittivity"],
            "loss_tangent": layer["loss_tangent"],
        }
        for layer in saved["physical_stackup"]
        if runner.positive_number(layer["thickness_mil"])
    ]
    imported_stackup = imported["physical_stackup_top_to_bottom"]
    order_matches = [x["type"] for x in saved_stackup] == [x["type"] for x in imported_stackup]
    positions = [
        {
            "saved_name": a["name"],
            "imported_name": b["name"],
            "saved_thickness_mm": a["thickness_mm"],
            "imported_thickness_mm": b["thickness_m"] * 1000,
            "imported_minus_saved_mm": b["thickness_m"] * 1000 - a["thickness_mm"],
        }
        for a, b in zip(saved_stackup, imported_stackup)
    ] if order_matches else []
    template = runner.read_config(SIM / "motherboard.example.json")
    case_bindings = {}
    for case in runner.selected_cases(template, CASES):
        try:
            runner.check_bindings(case, imported)
        except runner.WorkflowError as exc:
            case_bindings[case["name"]] = done("mismatch", str(exc))
        else:
            case_bindings[case["name"]] = done("matched", "Saved endpoints match the import.")
    matched_cases = sum(check["status"] == "matched" for check in case_bindings.values())
    result = {
        "saved_design_sha256": native["source"]["sha256"],
        "source_layout_sha256": imported["source_sha256"],
        "saved_net_count": len(saved_nets),
        "imported_net_count": len(found_nets),
        "saved_component_count": len(saved["components"]),
        "imported_component_count": len(imported["components"]),
        "missing_net_names": sorted(saved_nets - found_nets),
        "extra_net_names": sorted(found_nets - saved_nets),
        "missing_component_names": sorted(set(saved_refs) - set(imported["components"]) - {""}),
        "extra_component_names": sorted(set(imported["components"]) - set(saved_refs)),
        "duplicate_saved_references": {ref: n for ref, n in saved_refs.items() if ref and n > 1},
        "unlabeled_saved_components": saved_refs[""],
        "missing_named_pin_connections": sorted(saved_pins - found_pins),
        "extra_named_pin_connections": sorted(found_pins - saved_pins),
        "saved_case_bindings": case_bindings,
        "saved_positive_thickness_stackup": saved_stackup,
        "imported_stackup_top_to_bottom": imported_stackup,
        "layer_type_sequence_matches": order_matches,
        "thickness_by_position": positions,
        "note": "Review translator naming, duplicate designators, plane connectivity and actual "
                "fabrication materials in CAD. Positional comparison does not confirm a mapping.",
    }
    runner.write_json(destination, result)
    return (
        f"Saved/imported nets {len(saved_nets)}/{len(found_nets)}, components "
        f"{len(saved['components'])}/{len(imported['components'])}, named pin triples missing/extra "
        f"{len(saved_pins - found_pins)}/{len(found_pins - saved_pins)}. "
        f"Saved case endpoints matched for {matched_cases}/{len(case_bindings)} cases. "
        "See layout-reconciliation.json for endpoint and board differences."
    )


def read_s_parameters(path, port_count):
    units = {"hz": 1, "khz": 1e3, "mhz": 1e6, "ghz": 1e9}
    scale = reference = encoding = None
    numbers = []
    for line in path.read_text(encoding="ascii").splitlines():
        line = line.split("!", 1)[0].strip()
        if not line:
            continue
        if line.startswith("#"):
            fields = line[1:].lower().split()
            if (
                scale is not None or numbers or len(fields) != 5 or fields[0] not in units
                or fields[1] != "s" or fields[2] not in {"ri", "ma", "db"} or fields[3] != "r"
            ):
                raise runner.WorkflowError(f"Unsupported Touchstone option line: {line}")
            scale, encoding, reference = units[fields[0]], fields[2], float(fields[4])
        else:
            numbers.extend(float(field) for field in line.split())
    width = 1 + 2 * port_count**2
    if (
        scale is None or not runner.positive_number(reference) or not numbers
        or len(numbers) % width or not all(map(math.isfinite, numbers))
    ):
        raise runner.WorkflowError("Missing or invalid Touchstone data.")
    records = []
    for offset in range(0, len(numbers), width):
        frequency = numbers[offset] * scale
        pairs = list(zip(numbers[offset + 1:offset + width:2], numbers[offset + 2:offset + width:2]))
        if not runner.positive_number(frequency):
            raise runner.WorkflowError("Touchstone contains an invalid frequency.")
        records.append((frequency, pairs))
    return reference, encoding, records


def read_two_port(path, case):
    reference, encoding, records = read_s_parameters(path, 2)
    if any(
        not math.isclose(reference, port["impedance_ohm"], rel_tol=1e-6)
        for port in case["ports"]
    ):
        raise runner.WorkflowError("Touchstone reference does not match both configured ports.")
    rows = []
    for frequency, pairs in records:
        db_values = []
        for a, b in pairs:
            if encoding == "db":
                db_values.append(a)
            else:
                magnitude = math.hypot(a, b) if encoding == "ri" else a
                if not math.isfinite(magnitude) or magnitude < 0:
                    raise runner.WorkflowError("Touchstone contains an invalid magnitude.")
                db_values.append(20 * math.log10(magnitude) if magnitude else -math.inf)
        rows.append((frequency, *db_values))
    sweep = case["sweep_hz"]
    start, stop, step = (sweep[k] for k in ("start", "stop", "step"))
    count = math.floor((stop - start) / step + 1e-9) + 1
    grid = [start + n * step for n in range(count)]
    tolerance = min(step / 1000, max(stop * 1e-8, 1e-8))
    if len(rows) == count + 1 and stop - grid[-1] > tolerance:
        grid.append(stop)
    if len(rows) != len(grid) or any(
        abs(r[0] - expected) > tolerance for r, expected in zip(rows, grid)
    ) or any(b[0] <= a[0] for a, b in zip(rows, rows[1:])):
        raise runner.WorkflowError("Touchstone frequency coverage differs from the configured grid.")
    return reference, rows


def plot_series(path, title, rows, traces, subtitle, unit):
    left, top, width, height = 82, 84, 720, 315
    domain = (rows[0][0], rows[-1][0])
    values = [r[index] for r in rows for index, _, _ in traces if math.isfinite(r[index])]
    low, high = (min(values), max(values)) if values else (-300, 0)
    if any(r[i] == -math.inf for r in rows for i, _, _ in traces):
        low -= 10
    padding = max((high - low) * 0.05, abs(high) * 0.01, 1e-12) if unit == "ohms" else 1
    low = max(0, low - padding) if unit == "ohms" else low - padding
    high += padding
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="850" height="470" viewBox="0 0 850 470">',
        '<rect width="850" height="470" fill="white"/>',
        '<g font-family="Arial,sans-serif" font-size="14" fill="#17212b">',
        f'<text x="{left}" y="26" font-size="20">{escape(title)}</text>',
        f'<text x="{left}" y="49">{escape(subtitle)}</text>',
        f'<text x="18" y="73">{escape(unit)}</text>',
        '<text x="706" y="451">Frequency (MHz)</text>',
    ]
    for n in range(6):
        x, y = left + n * width / 5, top + n * height / 5
        mhz = (domain[0] + n * (domain[1] - domain[0]) / 5) / 1e6
        db = high - n * (high - low) / 5
        svg.extend([
            f'<path d="M{left} {y}h{width} M{x} {top}v{height}" stroke="#d5dce2"/>',
            f'<text x="{left - 8}" y="{y + 5}" text-anchor="end">{db:.4g}</text>',
            f'<text x="{x}" y="{top + height + 22}" text-anchor="middle">{mhz:.6g}</text>',
        ])
    for n, (index, label, color) in enumerate(traces):
        points = " ".join(
            f"{left + (r[0] - domain[0]) / (domain[1] - domain[0]) * width:.2f},"
            f"{top + (high - max(low, r[index])) / (high - low) * height:.2f}"
            for r in rows
        )
        svg.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="1.8"/>')
        svg.append(f'<text x="{left + 65 * n}" y="451" fill="{color}">{label}</text>')
    if any(r[i] == -math.inf for r in rows for i, _, _ in traces):
        svg.append('<text x="220" y="451">Exact zeros appear at the plot floor.</text>')
    path.write_text("\n".join([*svg, "</g></svg>"]), encoding="utf-8")


def export_ethernet(directory, case):
    reference, rows = read_two_port(directory / "channel.s2p", case)
    with (directory / "s-parameters.csv").open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(["frequency_hz", "s11_db", "s21_db", "s12_db", "s22_db"])
        writer.writerows(rows)
    plot_series(
        directory / "reflection.svg", f"{case['name']} reflection", rows,
        [(1, "S11", "#006fa6"), (4, "S22", "#b13a2c")],
        f"Differential reference {reference:g} ohm", "dB",
    )
    plot_series(
        directory / "transmission.svg", f"{case['name']} transmission", rows,
        [(2, "S21", "#006fa6"), (3, "S12", "#b13a2c")],
        f"Differential reference {reference:g} ohm", "dB",
    )
    extrema = []
    for i, label in enumerate(("S11", "S21", "S12", "S22"), 1):
        lo, hi = min(rows, key=lambda r: r[i]), max(rows, key=lambda r: r[i])
        extrema.append(
            f"{label} {lo[i]:.5g} dB at {lo[0] / 1e6:.6g} MHz to "
            f"{hi[i]:.5g} dB at {hi[0] / 1e6:.6g} MHz"
        )
    return (
        f"{len(rows)} points, {rows[0][0]:.8g} to {rows[-1][0]:.8g} Hz, "
        f"{reference:g} ohm. " + "; ".join(extrema)
    )


def export_impedance(path, setup):
    reference, encoding, records = read_s_parameters(path, 1)
    if not math.isclose(reference, setup["reference_ohm"], rel_tol=1e-6):
        raise runner.WorkflowError("One-port Touchstone reference differs from reference_ohm.")
    native.check_frequencies([frequency for frequency, _ in records], setup["frequencies_hz"])
    rows = []
    for frequency, ((a, b),) in records:
        if encoding == "ma" and a < 0:
            raise runner.WorkflowError("Touchstone contains a negative magnitude.")
        try:
            reflection = complex(a, b) if encoding == "ri" else cmath.rect(
                10 ** (a / 20) if encoding == "db" else a, math.radians(b)
            )
            impedance = reference * ((1 + reflection) / (1 - reflection))
            magnitude = abs(impedance)
        except (OverflowError, ZeroDivisionError) as exc:
            raise runner.WorkflowError("The one-port impedance cannot be resolved from S11.") from exc
        if not all(map(math.isfinite, (magnitude, impedance.real, impedance.imag))):
            raise runner.WorkflowError("The one-port impedance contains nonfinite values.")
        rows.append((frequency, magnitude, impedance.real, impedance.imag))
    if any(b[0] <= a[0] for a, b in zip(rows, rows[1:])):
        raise runner.WorkflowError("One-port frequencies must be strictly increasing.")
    with path.with_name("impedance.csv").open("x", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(("frequency_hz", "magnitude_ohm", "real_ohm", "imaginary_ohm"))
        writer.writerows(rows)
    plot_series(
        path.with_name("impedance.svg"), "DC1 driving-point impedance", rows,
        [(1, "|Z|", "#006fa6")], f"Touchstone reference {reference:g} ohm", "ohms",
    )
    peak = max(rows, key=lambda row: row[1])
    return (
        f"{len(rows)} points from {rows[0][0]:g} to {rows[-1][0]:g} Hz. "
        f"Largest sampled |Z| was {peak[1]:.6g} ohm at {peak[0]:g} Hz."
    )


def command(directory, name, executable, *args):
    log = directory / f"{name}.log"
    print(f"{name} [{log.name}]", flush=True)
    with log.open("xb") as output:
        result = subprocess.run(
            [str(executable), *map(str, args)],
            cwd=REPO,
            stdout=output,
            stderr=subprocess.STDOUT,
            check=False,
        )
    return result.returncode


def require_command(directory, name, executable, *args):
    code = command(directory, name, executable, *args)
    if code:
        raise runner.WorkflowError(f"{name} exited with code {code}. See {name}.log.")


def done(status, detail):
    return {"status": status, "detail": detail}


def select_case(config, name):
    case, = runner.selected_cases(config, [name])
    analysis = "dcir" if name == DCIR else "syz"
    if case.get("analysis") != analysis:
        raise runner.WorkflowError(f"Expected a case with analysis {analysis}.")
    if case.get("enabled") is not True:
        return None
    if name in ETHERNET and len(case.get("ports", [])) != 2:
        raise runner.WorkflowError("An Ethernet routing case requires two balanced ports.")
    return case


def report(out, report_data):
    runner.write_json(out / "launcher-status.json", report_data)
    lines = ["# ARC motherboard SIwave run", ""]
    for key, value in report_data["run"].items():
        lines.append(f"- {key} — {value}")
    for title, key in (("Preflight", "preflight"), ("Analyses", "analyses")):
        lines.extend(["", f"## {title}", ""])
        for name, result in report_data[key].items():
            lines.append(
                f"- **{name}** — **{result['status']}**. "
                + " ".join(result["detail"].splitlines())
            )
    lines.extend([
        "", "The Ethernet results cover the passive routing segments with separately modeled "
        "ports. No link-level compliance, fabricated stackup or end-to-end model is inferred.",
        "", "Per-case native solver/export logs and status are under 'cases/'. The launcher "
        "also checks Touchstone references and frequency points and verifies both near-field faces "
        "before reporting those analyses as solved.",
    ])
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def execute(args, data):
    out = args.run_directory.resolve()
    steps = data["preflight"]
    analyses = data["analyses"]
    steps["Python and offline tests"] = done("pending", "Setup in progress.")
    env = out / "venv"
    require_command(out, "venv", sys.executable, "-E", "-s", "-m", "venv", env)
    python = env / "Scripts" / "python.exe"
    pip = ("-E", "-s", "-m", "pip", "--disable-pip-version-check")
    inventory_code = command(
        out, "pip-inventory", python, *pip, "install", "--no-user",
        "-r", TOOLS / "requirements-inventory.txt",
    )
    test_code = command(
        out, "offline-tests", python, "-E", "-s", "-m", "unittest",
        "discover", "-s", TOOLS, "-p", "test_*.py",
    )
    tests_ready = not (test_code or inventory_code)
    steps["Python and offline tests"] = done(
        "passed" if tests_ready else "failed", "See pip-inventory.log and offline-tests.log."
    )

    config = None
    requested_config = args.config or SIM / "motherboard.local.json"
    snapshot = out / "config.json"
    try:
        shutil.copyfile(requested_config, snapshot)
        config = runner.read_config(snapshot)
    except (OSError, runner.WorkflowError) as exc:
        steps["Configuration"] = done(
            "input required",
            f"{exc} Use motherboard.example.json to create motherboard.local.json, "
            "then confirm the imported stackup and case settings.",
        )
    else:
        data["run"]["Configuration snapshot"] = str(snapshot.name)
        steps["Configuration"] = done("loaded", "Individual checks are below.")

    cli = ("-E", "-s", "-u", str(TOOLS / "run_siwave.py"))
    cases = {}
    for name in CASES:
        if config is None:
            continue
        try:
            case = select_case(config, name)
            if case is None:
                analyses[name] = done("skipped", "Case disabled in the local configuration.")
                continue
            code = command(out, f"validate-{name}", python, *cli, "validate",
                           "--config", snapshot, "--case", name)
            if code:
                analyses[name] = done("blocked", f"See validate-{name}.log for input errors.")
                continue
            if name == DCIR:
                reference = case.get("load_current_reference")
                if not isinstance(reference, str) or not reference.strip():
                    analyses[name] = done(
                        "blocked",
                        "Add load_current_reference to the enabled DCIR case. Cite the current "
                        "measurement or approved budget and the operating state.",
                    )
                    continue
            cases[name] = case
            analyses[name] = done("skipped", "Validated. Solve prerequisites are pending.")
        except (ValueError, TypeError, runner.WorkflowError) as exc:
            analyses[name] = done("blocked", str(exc))

    layout = None
    try:
        layout = choose_layout(args.board_input)
    except (OSError, runner.WorkflowError) as exc:
        steps["Board selection"] = done("blocked", str(exc))
    else:
        steps["Board selection"] = done("selected", str(layout))

    reviewed_setups = {}
    dc_report_filter = None
    if config is not None:
        shared_errors = runner.validate_stackup(config)
        steps["Stackup validation"] = done(
            "blocked" if shared_errors else "passed",
            " ".join(shared_errors) or "Configuration fields are complete.",
        )
        for analysis in native.SETUP_KEYS:
            try:
                reviewed = native.read_setup(config, analysis, requested_config.resolve().parent)
                if reviewed is None:
                    continue
                if shared_errors:
                    raise runner.WorkflowError("Resolve the stackup validation errors before solving.")
                reviewed_setups[analysis] = reviewed
                analyses[analysis] = done("skipped", "Reviewed project found. Solve prerequisites are pending.")
            except (OSError, ValueError, TypeError, runner.WorkflowError) as exc:
                analyses[analysis] = done("blocked", str(exc))

        if DCIR in cases and "dc_report_filter" in cases[DCIR]:
            try:
                relative_filter = cases[DCIR]["dc_report_filter"]
                if not isinstance(relative_filter, str) or not relative_filter.strip():
                    raise runner.WorkflowError("dc_report_filter must be a path to a SIwave filter XML.")
                filter_file = requested_config.resolve().parent / relative_filter
                if filter_file.suffix.lower() != ".xml":
                    raise runner.WorkflowError("dc_report_filter must point to a SIwave filter XML.")
                dc_report_filter = out / "dcir-report-filters.xml"
                shutil.copyfile(filter_file, dc_report_filter)
                if not dc_report_filter.stat().st_size:
                    raise runner.WorkflowError("The SIwave DC report filter XML is empty.")
            except (OSError, runner.WorkflowError) as exc:
                del cases[DCIR]
                analyses[DCIR] = done("blocked", str(exc))

    installed = None
    try:
        installed = find_full_siwave(
            args.ansys_root, args.ansys_version, config.get("ansys_version") if config else None
        )
    except (OSError, runner.WorkflowError) as exc:
        steps["SIwave discovery"] = done("blocked", str(exc))
    else:
        version, ansys_root, evidence = installed
        data["run"].update({"SIwave release": version, "SIwave binaries": str(ansys_root)})
        steps["SIwave discovery"] = done("detected", f"{evidence}. License checked at runtime.")
    if installed is None:
        return 1

    steps["Ansys Python adapter"] = done("pending", "Dependency installation and doctor.")
    try:
        require_command(
            out, "pip-ansys", python, *pip, "install", "--no-user",
            "-r", TOOLS / "requirements-ansys.txt",
        )
        require_command(out, "dependency-versions", python, *pip, "list", "--format=json")
        require_command(out, "doctor", python, *cli, "doctor",
                        "--ansys-version", version, "--ansys-root", ansys_root)
    except runner.WorkflowError as exc:
        steps["Ansys Python adapter"] = done("failed", str(exc))
        return 1
    steps["Ansys Python adapter"] = done("ready", "See doctor.log and dependency-versions.log.")
    if layout is None:
        return 1
    if layout.suffix.lower() != ".aedb" and not (ansys_root / "anstranslator.exe").is_file():
        steps["Import and reconciliation"] = done(
            "blocked", f"anstranslator.exe is missing from {ansys_root}. The .NET import needs it."
        )
        return 1

    inspect_dir = out / "inspect"
    steps["Import and reconciliation"] = done("pending", "Importing a staged board copy.")
    try:
        require_command(
            out, "inspect", python, *cli, "inspect", "--layout", layout,
            "--output", inspect_dir, "--ansys-version", version, "--ansys-root", ansys_root,
        )
        imported = runner.read_config(inspect_dir / "imported-layout.json")
        detail = reconcile_layout(imported, out / "layout-reconciliation.json")
    except (OSError, ValueError, KeyError, TypeError, runner.WorkflowError) as exc:
        steps["Import and reconciliation"] = done("failed", str(exc))
        return 1
    steps["Import and reconciliation"] = done("completed", detail)
    data["run"]["Board fingerprint"] = imported["source_sha256"]
    if args.inspect_only:
        for name in (*cases, *reviewed_setups):
            analyses[name] = done("skipped", "Inspection-only run.")
        return int(not tests_ready)

    if not tests_ready or config is None or config.get("ansys_version") != version:
        if config and config.get("ansys_version") != version:
            steps["Configuration"] = done(
                "blocked", f"Set ansys_version to the detected {version} release and review the inputs."
            )
        for name in (*cases, *reviewed_setups):
            analyses[name] = done(
                "skipped", "Offline tests and a version-matched configuration are required."
            )
        return 1

    for index, (name, case) in enumerate(cases.items(), 1):
        analyses[name] = done("pending", "Runner started. Completion requires verified results.")
        report(out, data)
        try:
            case_root = out / "cases" / f"{index:02d}"
            case_output = case_root / name
            if runner.input_digest(layout) != imported["source_sha256"]:
                raise runner.WorkflowError("Board export changed after inspection. Start a new run.")
            report_options = (
                ("--dc-report-filter", dc_report_filter)
                if name == DCIR and dc_report_filter is not None else ()
            )
            require_command(
                out, f"run-{name}", python, *cli, "run", "--layout", layout, "--config",
                snapshot, "--case", name, "--output", case_root, "--ansys-root",
                ansys_root, "--cpus", args.cpus, "--timeout-seconds", args.timeout_seconds,
                *report_options,
            )
            state = runner.read_config(case_output / "status.json")
            if state.get("status") != "solved" or state.get("simulation_performed") is not True:
                raise runner.WorkflowError("The native runner did not confirm a completed solve.")
            if state["source_sha256"] != imported["source_sha256"]:
                raise runner.WorkflowError("Case input differs from the reconciled board export.")
            relative = case_output.relative_to(out).as_posix()
            if name in ETHERNET:
                detail = export_ethernet(case_output, case)
                analyses[name] = done(
                    "solved",
                    f"{detail}. {relative}/ contains channel.s2p, s-parameters.csv, "
                    "reflection.svg and transmission.svg.",
                )
            else:
                analyses[name] = done(
                    "solved",
                    f"{relative}/ contains dcir.htm and native source/via data. "
                    f"Load provenance: {case['load_current_reference']}. "
                    "Voltage and current-density maps were requested. Review the report images "
                    "or open the native results to verify both quantities and layer coverage. "
                    "Use the exported terminal voltages to calculate the rail drop.",
                )
        except (OSError, ValueError, KeyError, TypeError, runner.WorkflowError) as exc:
            analyses[name] = done("failed", str(exc))
    for analysis, reviewed in reviewed_setups.items():
        job = out / "cases" / native.SETUP_KEYS[analysis]
        setup, _ = reviewed
        if setup["layout_sha256"].lower() != imported["source_sha256"]:
            analyses[analysis] = done("blocked", "The setup references a different board export hash.")
            continue
        analyses[analysis] = done("pending", "Native solver started. Completion requires verified exports.")
        report(out, data)
        try:
            detail = native.execute_native(
                analysis, reviewed, job, ansys_root, args.cpus, args.timeout_seconds,
                layout, imported["source_sha256"], export_impedance,
            )
            analyses[analysis] = done("solved", f"{detail} See {job.relative_to(out).as_posix()}/.")
        except (OSError, ValueError, KeyError, TypeError, runner.WorkflowError) as exc:
            analyses[analysis] = done("failed", str(exc))

    return int(
        any(analyses[name]["status"] != "solved" for name in ETHERNET)
        or any(result["status"] in {"blocked", "failed"} for result in analyses.values())
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-directory", type=Path, required=True)
    parser.add_argument("--board-input", type=Path)
    parser.add_argument("--ansys-root", type=Path)
    parser.add_argument("--ansys-version", choices=runner.ANSYS_VERSIONS)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--cpus", type=int, default=2)
    parser.add_argument("--timeout-seconds", type=int, default=3600)
    parser.add_argument("--inspect-only", action="store_true")
    args = parser.parse_args()
    out = args.run_directory.resolve()
    if out.parent != (SIM / "runs").resolve() or not out.is_dir() or any(out.iterdir()):
        parser.error("Use the PowerShell entry point to create a fresh directory under simulation/runs.")
    data = {
        "run": {"Python": f"{sys.version.split()[0]} ({sys.executable})"},
        "preflight": {},
        "analyses": {
            **{name: done("skipped", "Prerequisites unavailable.") for name in CASES},
            native.AC: done(
                "skipped", "No enabled reviewed one-port SIwave project. See native_setups in the workflow."
            ),
            native.NEAR_FIELD: done(
                "skipped", "No enabled reviewed near-field SIwave project. See native_setups in the workflow."
            ),
        },
    }
    code = 1
    try:
        code = execute(args, data)
    except KeyboardInterrupt:
        data["preflight"]["Launcher"] = done("interrupted", "Interrupted at the terminal.")
    except Exception as exc:
        data["preflight"]["Launcher"] = done("failed", f"{type(exc).__name__}: {exc}")
        print(f"Launcher failed: {exc}", file=sys.stderr, flush=True)
    finally:
        for result in (*data["preflight"].values(), *data["analyses"].values()):
            if result["status"] == "pending":
                result["status"] = "interrupted"
        data["run"]["Exit code"] = code
        report(out, data)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
