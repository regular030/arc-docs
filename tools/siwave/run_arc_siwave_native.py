"""Run reviewed SIwave desktop setups and verify their exported data."""

from __future__ import annotations

import csv
import hashlib
import math
import re
import shutil

import run_siwave as runner

AC = "AC rail impedance"
NEAR_FIELD = "Top/bottom E- and H-fields"
SETUP_KEYS = {AC: "ac_rail_impedance", NEAR_FIELD: "near_field"}


def project_digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_setup(config, analysis, config_directory):
    setups = config.get("native_setups", {})
    if not isinstance(setups, dict):
        raise runner.WorkflowError("native_setups must be an object.")
    key = SETUP_KEYS[analysis]
    if key not in setups:
        return None
    setup = setups[key]
    if not isinstance(setup, dict) or type(setup.get("enabled")) is not bool:
        raise runner.WorkflowError(f"native_setups.{key}.enabled must be true or false.")
    if not setup["enabled"]:
        return None
    fields = ["project", "project_sha256", "layout_sha256"]
    if analysis == AC:
        fields += ["simulation_name", "source_model_reference", "decoupling_reference"]
    else:
        fields += ["excitation_reference", "termination_reference", "observation_reference"]
    for field in fields:
        if not isinstance(setup.get(field), str) or not setup[field].strip():
            raise runner.WorkflowError(f"native_setups.{key}.{field} is required.")
    for field in ("project_sha256", "layout_sha256"):
        digest = setup[field].lower()
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise runner.WorkflowError(f"{field} must be a 64-digit SHA-256 hash.")
    frequencies = setup.get("frequencies_hz")
    if (
        not isinstance(frequencies, list) or not frequencies
        or not all(runner.positive_number(value) for value in frequencies)
        or any(b <= a for a, b in zip(frequencies, frequencies[1:]))
        or (analysis == AC and len(frequencies) < 2)
    ):
        raise runner.WorkflowError(
            "frequencies_hz must list the expected unique positive frequencies in ascending order "
            "(at least two for impedance)."
        )
    if analysis == AC and not runner.positive_number(setup.get("reference_ohm")):
        raise runner.WorkflowError("Enter the reviewed one-port Touchstone reference_ohm.")
    if analysis == NEAR_FIELD:
        bottom, top = setup.get("bottom_z_m"), setup.get("top_z_m")
        if not all(
            isinstance(z, (int, float)) and not isinstance(z, bool) and math.isfinite(z)
            for z in (bottom, top)
        ) or bottom >= top:
            raise runner.WorkflowError(
                "Enter absolute Cartesian bottom_z_m and top_z_m in meters with bottom below top."
            )
    project = (config_directory / setup["project"]).resolve(strict=True)
    if project.suffix.lower() != ".siw" or not project.is_file() or not project.stat().st_size:
        raise runner.WorkflowError("Provide a nonempty reviewed, unsolved SIwave .siw project.")
    if project_digest(project) != setup["project_sha256"].lower():
        raise runner.WorkflowError("SIwave project SHA-256 differs from the reviewed project.")
    return setup, project


def check_frequencies(observed, expected):
    if len(observed) != len(expected) or any(
        not math.isclose(a, b, rel_tol=1e-8) for a, b in zip(observed, expected)
    ):
        raise runner.WorkflowError("Exported frequency points differ from frequencies_hz.")


def run_ac(directory, project, setup, root, timeout):
    # Reuse the existing named SYZ export and result verification.
    case = {"name": setup["simulation_name"], "analysis": "syz", "ports": [{}]}
    script = directory / "solve_and_export.py"
    script.write_text(
        runner.reporting_script(case, directory, solve_syz=True), encoding="ascii"
    )
    runner.run_process(
        [str(root / "siwave.exe"), str(project), "-RunScriptAndExit", str(script)],
        directory, "solve-and-export.log", timeout,
    )
    return runner.verify_results(case, directory)[0]


def run_near_field(directory, project, root, cpus, timeout):
    script = directory / "solve.exec"
    solution = directory / "solution.siw"
    # ExecNfSim uses the reviewed desktop setup. Independently check the
    # exported frequencies and the absolute Z positions of the two faces.
    script.write_text(
        f'SetNumCpus {cpus}\nExecNfSim\nExportNearField\nSaveSiw "{solution.as_posix()}"\n',
        encoding="utf-8",
    )
    runner.run_process(
        [str(root / "siwave_ng.exe"), str(project), str(script), "-formatOutput", "-useSubdir"],
        directory, "solver.log", timeout,
    )
    if not solution.is_file() or not solution.stat().st_size:
        raise runner.WorkflowError("No saved near-field project was produced. See solver.log.")


def execute_native(analysis, reviewed, directory, root, cpus, timeout, layout, layout_sha,
                   export_impedance):
    setup, source = reviewed
    if (
        setup["layout_sha256"].lower() != layout_sha
        or runner.input_digest(layout) != layout_sha
    ):
        raise runner.WorkflowError("The reviewed setup does not match the reconciled board hash.")
    directory.mkdir(parents=True)
    project = directory / "board.siw"
    shutil.copyfile(source, project)
    if project_digest(project) != setup["project_sha256"].lower():
        raise runner.WorkflowError("The copied SIwave project does not match its reviewed hash.")
    runner.write_json(directory / "setup.json", setup)
    if analysis == AC:
        result = run_ac(directory, project, setup, root, timeout)
        detail = export_impedance(result, setup)
    else:
        run_near_field(directory, project, root, cpus, timeout)
        detail = export_near_field(directory, setup)
    if (
        project_digest(source) != setup["project_sha256"].lower()
        or runner.input_digest(layout) != layout_sha
    ):
        raise runner.WorkflowError("A source input changed during the solve.")
    return detail



# Cartesian complex E/H layout documented for Ansys NFD exports.
NFD_HEADER = (
    "#index,x,y,z,ex(real,imag),ey(real,imag),ez(real,imag),"
    "hx(real,imag),hy(real,imag),hz(real,imag)"
)
LENGTH_TO_METERS = {
    "": 1, "m": 1, "meter": 1, "cm": 1e-2, "mm": 1e-3, "um": 1e-6,
    "nm": 1e-9, "in": 0.0254, "ft": 0.3048, "mil": 2.54e-5, "uin": 2.54e-8,
}


def nfd_coordinate(token):
    match = re.fullmatch(
        r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?)\s*([a-z]*)",
        token.strip().lower(),
    )
    if not match or match[2] not in LENGTH_TO_METERS:
        raise ValueError(f"Unsupported NFD coordinate {token!r}.")
    return float(match[1]) * LENGTH_TO_METERS[match[2]]


def read_cartesian_nfd(path):
    blocks = {}
    expected_count = None
    header = False
    current = None
    with path.open(encoding="utf-8-sig") as stream:
        for line_number, raw in enumerate(stream, 1):
            line = raw.strip()
            if not line:
                continue
            try:
                if line.startswith("#"):
                    signature = "".join(line.lower().split())
                    if signature.startswith("#index") and signature != NFD_HEADER:
                        raise ValueError("Expected Cartesian complex E and H in the same file.")
                    header |= signature == NFD_HEADER
                    continue
                fields = line.split()
                if fields[0] == "Frequencies" and expected_count is None and not blocks:
                    if len(fields) != 2:
                        raise ValueError("Invalid Frequencies declaration.")
                    expected_count = int(fields[1])
                    continue
                if fields[0] == "Frequency" and expected_count is not None:
                    if len(fields) != 2:
                        raise ValueError("Invalid Frequency record.")
                    frequency = float(fields[1])
                    if not runner.positive_number(frequency) or frequency in blocks:
                        raise ValueError("Invalid or repeated frequency.")
                    current = blocks[frequency] = []
                    continue
                row = line.split(",")
                if not header or current is None or len(row) != 16 or int(row[0]) < 0:
                    raise ValueError("Expected a Cartesian complex E/H data row.")
                x, y, z = (nfd_coordinate(cell) for cell in row[1:4])
                e = math.hypot(*(float(cell) for cell in row[4:10]))
                h = math.hypot(*(float(cell) for cell in row[10:16]))
                if not all(math.isfinite(value) for value in (x, y, z, e, h)):
                    raise ValueError("Nonfinite near-field result.")
                current.append((x, y, z, e, h))
            except ValueError as exc:
                raise runner.WorkflowError(f"{path.name}:{line_number}: {exc}") from exc
    if not blocks or expected_count != len(blocks) or not all(blocks.values()):
        raise runner.WorkflowError(f"{path.name} has incomplete NFD frequency data.")
    return blocks


def plot_field(path, side, frequency, field, unit, rows, bounds, peak, column):
    xmin, xmax, ymin, ymax = bounds
    scale = 480 / max(xmax - xmin, ymax - ymin)
    with path.open("x", encoding="utf-8") as stream:
        stream.write(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 560 616">\n'
            '<rect width="560" height="616" fill="white"/>\n'
            f'<text x="30" y="28">{side.title()} |{field}| at {frequency:g} Hz</text>\n'
            f'<text x="30" y="550">XY samples viewed from +Z. Z = {rows[0][2]:.6g} m.</text>\n'
            '<text x="30" y="575">Magnitude scale shared by both faces</text>\n'
        )
        for step in range(101):
            hue = 240 * (1 - step / 100) if peak else 240
            stream.write(
                f'<rect x="{130 + 3 * step}" y="586" width="3" height="12" '
                f'fill="hsl({hue:.1f}, 85%, 42%)"/>\n'
            )
        stream.write(f'<text x="113" y="598">0</text>\n'
                     f'<text x="440" y="598">{peak:.5g} {unit}</text>\n')
        for row in rows:
            x, y = row[:2]
            hue = 240 * (1 - row[column] / peak) if peak else 240
            stream.write(
                f'<circle cx="{30 + (x - xmin) * scale:.3f}" '
                f'cy="{525 - (y - ymin) * scale:.3f}" r="2.4" '
                f'fill="hsl({hue:.1f}, 85%, 42%)"/>\n'
            )
        stream.write("</svg>\n")


def export_near_field(directory, settings):
    results = {}
    for path in sorted(directory.rglob("*.nfd")):
        if path.is_symlink() or directory.resolve() not in path.resolve().parents:
            raise runner.WorkflowError(f"Near-field export points outside the job: {path}")
        blocks = read_cartesian_nfd(path)
        if results.keys() & blocks.keys():
            raise runner.WorkflowError(f"A near-field frequency appears in multiple exports: {path}")
        results.update(blocks)
    actual = sorted(results)
    expected = settings["frequencies_hz"]
    if len(actual) != len(expected) or not all(
        math.isclose(a, b, rel_tol=1e-6) for a, b in zip(actual, expected)
    ):
        raise runner.WorkflowError("NFD exports are missing or differ from frequencies_hz.")
    bottom, top = settings["bottom_z_m"], settings["top_z_m"]
    tolerance = min((top - bottom) / 4, max(1e-9, (top - bottom) * 1e-6))
    faces_by_frequency = {}
    for frequency, rows in sorted(results.items()):
        elevations = [row[2] for row in rows]
        if abs(min(elevations) - bottom) > tolerance or abs(max(elevations) - top) > tolerance:
            raise runner.WorkflowError(f"Near-field cuboid at {frequency:g} Hz has different Z limits.")
        faces = {
            side: [row for row in rows if abs(row[2] - z) <= tolerance]
            for side, z in (("top", top), ("bottom", bottom))
        }
        for side, points in faces.items():
            if (
                len({point[:2] for point in points}) < 3
                or len({point[0] for point in points}) < 2
                or len({point[1] for point in points}) < 2
            ):
                raise runner.WorkflowError(f"No usable {side} face in the {frequency:g} Hz export.")
        faces_by_frequency[frequency] = faces
    for index, (frequency, faces) in enumerate(faces_by_frequency.items(), 1):
        all_points = faces["top"] + faces["bottom"]
        x, y = zip(*(point[:2] for point in all_points))
        bounds = (min(x), max(x), min(y), max(y))
        peaks = {column: max(row[column] for row in all_points) for column in (3, 4)}
        for side, rows in faces.items():
            stem = directory / f"field-{index:02d}-{side}"
            with stem.with_suffix(".csv").open("x", newline="", encoding="utf-8") as stream:
                writer = csv.writer(stream)
                writer.writerow(("frequency_hz", "x_m", "y_m", "z_m", "E_V_per_m", "H_A_per_m"))
                writer.writerows((frequency, *row) for row in rows)
            for field, unit, column in (("E", "V/m", 3), ("H", "A/m", 4)):
                plot_field(stem.with_name(f"{stem.name}-{field}.svg"), side, frequency,
                           field, unit, rows, bounds, peaks[column], column)
    return f"Verified top and bottom E/H samples, CSVs and SVGs at {len(actual)} frequencies."
