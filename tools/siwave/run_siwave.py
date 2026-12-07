"""Prepare and run real SIwave jobs from a copied EDB/ODB++/IPC-2581 design.

Offline commands use the standard library. Ansys commands require the pinned
PyEDB version and a full SIwave installation on the machine running this file.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time
import zipfile
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree

PYEDB_VERSION = "0.88.0"
ANSYS_VERSIONS = ("2026.1", "2026.2")
CASE_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")
MAX_ARCHIVE_BYTES = 2 * 1024**3
MAX_XML_BYTES = 256 * 1024**2


class WorkflowError(Exception):
    """An input, installation, or solver check failed."""


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def positive_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value > 0
    )


def read_config(path):
    try:
        config = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise WorkflowError(f"Cannot read configuration: {exc}") from exc
    if not isinstance(config, dict):
        raise WorkflowError("Configuration must be a JSON object.")
    return config


def selected_cases(config, names=None):
    cases = config.get("cases", [])
    if not isinstance(cases, list):
        raise WorkflowError("cases must be a list.")
    if names:
        unknown = set(names) - {case.get("name") for case in cases if isinstance(case, dict)}
        if unknown:
            raise WorkflowError("Unknown case(s): " + ", ".join(sorted(unknown)))
        return [case for case in cases if isinstance(case, dict) and case.get("name") in names]
    return [case for case in cases if isinstance(case, dict) and case.get("enabled") is True]


def validate_endpoint(endpoint, label, errors):
    if not isinstance(endpoint, dict):
        errors.append(f"{label}: component, pins and net are required.")
        return
    for key in ("component", "net"):
        if not isinstance(endpoint.get(key), str) or not endpoint[key].strip():
            errors.append(f"{label}.{key}: provide the exact imported name.")
    pins = endpoint.get("pins")
    if (
        not isinstance(pins, list)
        or not pins
        or any(not isinstance(p, str) or not p for p in pins)
    ):
        errors.append(f"{label}.pins: provide a nonempty list of physical pin numbers as strings.")
    elif len(set(pins)) != len(pins):
        errors.append(f"{label}.pins: duplicate pin numbers.")


def validate_stackup(config):
    """Check the shared fabrication inputs independently of individual cases."""
    errors = []
    if config.get("schema_version") != 1:
        errors.append("schema_version must be 1.")
    if config.get("ansys_version") not in ANSYS_VERSIONS:
        errors.append("ansys_version must be 2026.1 or 2026.2, matching the university desktop.")
    stackup = config.get("stackup", {})
    if not isinstance(stackup, dict):
        stackup = {}
    if stackup.get("confirmed") is not True:
        errors.append("stackup.confirmed: confirm the actual fabricator stackup first.")
    if not isinstance(stackup.get("reference"), str) or not stackup["reference"].strip():
        errors.append("stackup.reference: identify the fabricator stackup document/revision.")
    layers = stackup.get("layers")
    if not isinstance(layers, list) or not layers:
        errors.append("stackup.layers: supply the imported physical layers, top to bottom.")
    else:
        layer_names = []
        for index, layer in enumerate(layers):
            label = f"stackup.layers[{index}]"
            if not isinstance(layer, dict):
                errors.append(f"{label}: expected an object.")
                continue
            layer_names.append(layer.get("name"))
            if not isinstance(layer.get("name"), str) or not layer["name"]:
                errors.append(f"{label}.name is required.")
            if not positive_number(layer.get("thickness_m")):
                errors.append(f"{label}.thickness_m must be a positive number in meters.")
            if layer.get("type") == "dielectric":
                if not positive_number(layer.get("relative_permittivity")):
                    errors.append(f"{label}.relative_permittivity must be positive.")
                loss = layer.get("loss_tangent")
                if (
                    not isinstance(loss, (int, float))
                    or isinstance(loss, bool)
                    or not math.isfinite(loss)
                    or loss < 0
                ):
                    errors.append(f"{label}.loss_tangent must be a nonnegative number.")
            elif layer.get("type") == "signal":
                if not positive_number(layer.get("conductivity_s_per_m")):
                    errors.append(f"{label}.conductivity_s_per_m must be positive.")
                fill = layer.get("dielectric_fill", {})
                if not isinstance(fill, dict) or not positive_number(
                    fill.get("relative_permittivity")
                ):
                    errors.append(f"{label}.dielectric_fill.relative_permittivity is required.")
                fill_loss = fill.get("loss_tangent") if isinstance(fill, dict) else None
                if (
                    not isinstance(fill_loss, (int, float))
                    or isinstance(fill_loss, bool)
                    or not math.isfinite(fill_loss)
                    or fill_loss < 0
                ):
                    errors.append(f"{label}.dielectric_fill.loss_tangent is required.")
            else:
                errors.append(f"{label}.type must be signal or dielectric, as reported by PyEDB.")
        if len(set(str(n) for n in layer_names)) != len(layer_names):
            errors.append("stackup.layers contains duplicate layer names.")
    return errors


def validate_config(config, names=None):
    """Check all physical inputs before importing or modifying a copied design."""
    errors = validate_stackup(config)
    cases = selected_cases(config, names)
    if not cases:
        errors.append("Select at least one case, or enable a case in the configuration.")
    all_names = [c.get("name") for c in config.get("cases", []) if isinstance(c, dict)]
    if len(set(str(n) for n in all_names)) != len(all_names):
        errors.append("Case names must be unique.")
    for case in cases:
        name = case.get("name", "<unnamed>")
        if not isinstance(name, str) or not CASE_NAME.fullmatch(name):
            errors.append(f"Invalid case name {name!r}.")
        if case.get("analysis") == "syz":
            sweep = case.get("sweep_hz", {})
            start, stop, step = (sweep.get(key) for key in ("start", "stop", "step"))
            if not all(positive_number(value) for value in (start, stop, step)):
                errors.append(f"{name}: provide positive sweep_hz.start, stop and step in Hz.")
            elif stop <= start or step > stop - start or (stop - start) / step > 100_000:
                errors.append(f"{name}: invalid sweep bounds or more than 100,001 points.")
            ports = case.get("ports")
            if not isinstance(ports, list) or len(ports) < 2:
                errors.append(f"{name}: at least two explicitly defined ports are required.")
            else:
                for index, port in enumerate(ports):
                    if not isinstance(port, dict):
                        errors.append(f"{name}.ports[{index}] must be an object.")
                        continue
                    validate_endpoint(port.get("positive"), f"{name}.port{index}.positive", errors)
                    validate_endpoint(port.get("negative"), f"{name}.port{index}.negative", errors)
                    if not positive_number(port.get("impedance_ohm")):
                        errors.append(f"{name}.port{index}.impedance_ohm must be positive.")
        elif case.get("analysis") == "dcir":
            if case.get("scope") != "single_rail_copper":
                errors.append(
                    f"{name}: DCIR scope must be single_rail_copper, excluding converters."
                )
            source = case.get("source", {})
            validate_endpoint(source.get("positive"), f"{name}.source.positive", errors)
            validate_endpoint(source.get("negative"), f"{name}.source.negative", errors)
            if not positive_number(source.get("voltage_v")):
                errors.append(f"{name}.source.voltage_v must be positive.")
            loads = case.get("loads")
            if not isinstance(loads, list) or not loads:
                errors.append(f"{name}: at least one measured/budgeted current load is required.")
            else:
                for index, load in enumerate(loads):
                    if not isinstance(load, dict):
                        errors.append(f"{name}.loads[{index}] must be an object.")
                        continue
                    validate_endpoint(load.get("positive"), f"{name}.load{index}.positive", errors)
                    validate_endpoint(load.get("negative"), f"{name}.load{index}.negative", errors)
                    if not positive_number(load.get("current_a")):
                        errors.append(
                            f"{name}.load{index}.current_a must be positive; do not guess."
                        )
            if case.get("passive_models_reviewed") is not True:
                errors.append(f"{name}: review all passive connections on this rail first.")
        else:
            errors.append(f"{name}: analysis must be syz or dcir.")
    return errors


def installation_candidates(explicit=None, version=None):
    candidates = []
    if explicit:
        candidates.append(Path(explicit))
    suffixes = [version.replace(".", "")[2:]] if version else ["262", "261"]
    keys = [f"ANSYSEM_ROOT{suffix}" for suffix in suffixes] + ["SIWAVE_INSTALL_DIR"]
    for key in keys:
        if os.environ.get(key):
            directory = Path(os.environ[key])
            candidates.extend((directory, directory / "Win64"))
    for name in ("siwave_ng.exe", "siwave.exe"):
        if path := shutil.which(name):
            candidates.append(Path(path).parent)
    program_files = Path(os.environ.get("ProgramFiles", "C:/Program Files"))
    for base in (program_files / "AnsysEM", program_files / "ANSYS Inc"):
        if base.is_dir():
            for suffix in suffixes:
                candidates.extend(base.glob(f"v{suffix}/Win64"))
                candidates.extend(base.glob(f"v{suffix}/AnsysEM"))
                candidates.extend(base.glob(f"v{suffix}/AnsysEM/Win64"))
                candidates.extend(base.glob(f"AnsysEM/v{suffix}/Win64"))
    return list(dict.fromkeys(candidates))


def find_installation(explicit=None, version=None):
    suffixes = [version.replace(".", "")[2:]] if version else ["262", "261"]
    partial = None
    for candidate in installation_candidates(explicit, version):
        detected = next((p[1:] for p in candidate.parts if re.fullmatch(r"[vV]\d{3}", p)), None)
        if detected and detected not in suffixes:
            continue
        if (candidate / "siwave_ng.exe").is_file():
            if (candidate / "siwave.exe").is_file():
                return candidate.resolve()
            if partial is None:
                partial = candidate.resolve()
    return partial


def doctor(explicit=None, version=None):
    root = find_installation(explicit, version)
    try:
        package_version = importlib.metadata.version("pyedb")
    except importlib.metadata.PackageNotFoundError:
        package_version = None
    issues = []
    if sys.platform != "win32":
        issues.append(
            "This adapter targets the university Windows SIwave 2026 R1/R2 installation."
        )
    if package_version != PYEDB_VERSION:
        issues.append(f"Install pyedb[dotnet]=={PYEDB_VERSION} in this Python environment.")
    dotnet_dependencies = importlib.util.find_spec("pythonnet") is not None
    if not dotnet_dependencies:
        issues.append("The pythonnet dependency is missing; install requirements-ansys.txt.")
    if root is None:
        issues.append("siwave_ng.exe was not found. Electronics Student does not include SIwave.")
    elif not (root / "siwave.exe").is_file():
        issues.append("siwave.exe is required to export verified solve reports.")
    return {
        "python": sys.version.split()[0],
        "pyedb": package_version,
        "ansys_version_requested": version,
        "dotnet_dependencies_present": dotnet_dependencies,
        "ansys_root": str(root) if root else None,
        "ready": not issues,
        "license_checkout_tested": False,
        "issues": issues,
    }


def check_layout(path):
    """Reject malformed/unsafe imports before passing archives to the CAD translator."""
    path = Path(path)
    if path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction()):
        raise WorkflowError("Layout input must not be a symbolic link or junction.")
    path = path.resolve()
    if path.is_dir() and path.suffix.lower() == ".aedb":
        if not (path / "edb.def").is_file():
            raise WorkflowError("The complete .aedb directory must contain edb.def.")
        for entry in path.rglob("*"):
            if entry.is_symlink() or (hasattr(entry, "is_junction") and entry.is_junction()):
                raise WorkflowError("Linked files are not accepted inside the EDB input.")
        return path
    if not path.is_file():
        raise WorkflowError(f"Layout file does not exist: {path}")
    if path.suffix.lower() == ".eprj2":
        raise WorkflowError("Use easyeda_inventory.py for .eprj2; export EDB or ODB++ for SIwave.")
    if path.suffix.lower() in {".xml", ".cvg"}:
        if path.stat().st_size > MAX_XML_BYTES:
            raise WorkflowError("IPC-2581 input exceeds the 256 MiB XML limit.")
        with path.open("rb") as stream:
            tail = b""
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                scanned = (tail + chunk).replace(b"\x00", b"").upper()
                if b"<!DOCTYPE" in scanned or b"<!ENTITY" in scanned:
                    raise WorkflowError(
                        "External entities/DOCTYPE are not accepted in IPC-2581 inputs."
                    )
                tail = scanned[-32:]
        try:
            with path.open("rb") as stream:
                root = next(ElementTree.iterparse(stream, events=("start",)))[1]
        except (ElementTree.ParseError, StopIteration) as exc:
            raise WorkflowError("Invalid IPC-2581 XML.") from exc
        if root.tag.rsplit("}", 1)[-1] != "IPC-2581":
            raise WorkflowError(
                "XML input must be an IPC-2581 export, not a netlist or settings file."
            )
        return path
    if path.suffix.lower() not in {".zip", ".tgz", ".gz"}:
        raise WorkflowError(
            "Supply a complete .aedb directory, ODB++ .zip/.tgz, or IPC-2581 .xml."
        )
    names, total = [], 0
    try:
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as archive:
                for item in archive.infolist():
                    if (item.external_attr >> 16) & 0o170000 == 0o120000:
                        raise WorkflowError("Archive contains a symbolic link.")
                    names.append(item.filename)
                    total += item.file_size
        else:
            with tarfile.open(path, "r:gz") as archive:
                for item in archive:
                    if not (item.isfile() or item.isdir()):
                        raise WorkflowError("ODB++ archive contains a link or special file.")
                    names.append(item.name)
                    total += item.size
    except (OSError, tarfile.TarError, zipfile.BadZipFile) as exc:
        raise WorkflowError(f"Invalid layout archive: {exc}") from exc
    for name in names:
        normalized = name.replace("\\", "/")
        parsed = PurePosixPath(normalized)
        if parsed.is_absolute() or ".." in parsed.parts or ":" in normalized or "\x00" in name:
            raise WorkflowError("Archive contains an unsafe path.")
        if any(part.endswith((".", " ")) for part in parsed.parts):
            raise WorkflowError(
                "Archive contains an unsafe path with Windows trailing-dot/space aliases."
            )
    if total > MAX_ARCHIVE_BYTES or len(names) > 200_000:
        raise WorkflowError("Archive exceeds the 2 GiB / 200,000 entry import limit.")
    if not any(name.replace("\\", "/").endswith("matrix/matrix") for name in names):
        raise WorkflowError("Archive has no ODB++ matrix/matrix; a Gerber ZIP is insufficient.")
    if not any("steps/" in name.replace("\\", "/") for name in names):
        raise WorkflowError("Archive has no ODB++ steps directory.")
    return path


def input_digest(path):
    digest = hashlib.sha256()
    files = sorted(p for p in path.rglob("*") if p.is_file()) if path.is_dir() else [path]
    for file in files:
        digest.update(str(file.relative_to(path) if path.is_dir() else file.name).encode())
        with file.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
    return digest.hexdigest()


def stage_odb_zip(source, target):
    """Match the staged ZIP wrapper to the stem expected by the PyEDB translator."""
    with zipfile.ZipFile(source) as archive:
        entries = [
            (item, PurePosixPath(item.filename.replace("\\", "/")))
            for item in archive.infolist()
        ]
        roots = [
            path.parent.parent
            for item, path in entries
            if not item.is_dir() and path.parts[-2:] == ("matrix", "matrix")
        ]
        if len(roots) != 1:
            raise WorkflowError("ODB++ ZIP must contain one job with a matrix/matrix file.")
        root = roots[0]
        members = []
        for item, path in entries:
            if item.is_dir() and (path == root or path in root.parents):
                continue
            if not path.is_relative_to(root) or path == root:
                raise WorkflowError("ODB++ ZIP contains entries outside its job directory.")
            members.append((item, path.relative_to(root)))
        if not any(path.parts[0] == "steps" and not item.is_dir() for item, path in members):
            raise WorkflowError("ODB++ ZIP has no step files in its job directory.")

        with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED) as staged:
            for item, path in members:
                name = f"{target.stem}/{path.as_posix()}"
                if item.is_dir():
                    staged.writestr(name + "/", b"")
                else:
                    with archive.open(item) as stream, staged.open(name, "w") as destination:
                        shutil.copyfileobj(stream, destination)


def copy_input(source, output):
    output = Path(output).resolve()
    source = check_layout(source)
    if output == source or output in source.parents or source in output.parents:
        raise WorkflowError("Input and output must be separate, non-nested locations.")
    if output.exists():
        raise WorkflowError(f"Output already exists; choose a fresh directory: {output}")
    output.mkdir(parents=True)
    if source.is_dir():
        target = output / "layout.aedb"
        shutil.copytree(source, target)
    elif source.suffix.lower() in {".xml", ".cvg"}:
        target = output / "layout.xml"
        shutil.copy2(source, target)
    elif zipfile.is_zipfile(source):
        target = output / "layout.zip"
        stage_odb_zip(source, target)
    else:
        target = output / "layout.tgz"
        shutil.copy2(source, target)
    return target


def open_edb(path, root=None, version="2026.1"):
    if root:
        os.environ["ANSYSEM_ROOT" + version.replace(".", "")[2:]] = str(root)
    try:
        package_version = importlib.metadata.version("pyedb")
        if package_version != PYEDB_VERSION:
            raise WorkflowError(f"Expected pyedb=={PYEDB_VERSION}; found {package_version}.")
        from pyedb import Edb
    except (ImportError, importlib.metadata.PackageNotFoundError) as exc:
        raise WorkflowError(
            "Install tools/siwave/requirements-ansys.txt on the SIwave computer."
        ) from exc
    # Explicit backend avoids depending on changing automatic gRPC selection.
    return Edb(edbpath=str(path), version=version, grpc=False)


def inventory(edb):
    layers = []
    for name, layer in edb.stackup.layers.items():
        material = edb.materials.materials.get(layer.material)
        fill_name = layer.dielectric_fill if layer.type == "signal" else None
        fill = edb.materials.materials.get(fill_name) if fill_name else None
        layers.append(
            {
                "name": name,
                "type": layer.type,
                "thickness_m": float(layer.thickness),
                "material": layer.material,
                "lower_elevation_m": float(layer.lower_elevation),
                "relative_permittivity": float(material.permittivity) if material else None,
                "loss_tangent": float(material.dielectric_loss_tangent) if material else None,
                "conductivity_s_per_m": float(material.conductivity) if material else None,
                "dielectric_fill": {
                    "material": fill_name,
                    "relative_permittivity": float(fill.permittivity) if fill else None,
                    "loss_tangent": float(fill.dielectric_loss_tangent) if fill else None,
                }
                if layer.type == "signal"
                else None,
            }
        )
    layers.sort(key=lambda layer: -layer["lower_elevation_m"])
    components = {}
    for name, component in edb.components.instances.items():
        components[name] = {str(number): pin.net_name for number, pin in component.pins.items()}
    return {
        "schema_version": 1,
        "net_names": sorted(edb.nets.netlist),
        "components": components,
        "physical_stackup_top_to_bottom": layers,
        "stackup_confirmed": False,
        "note": "Imported material defaults are not evidence of the actual fabrication stackup.",
    }


def check_bindings(case, found):
    endpoints = []
    if case["analysis"] == "syz":
        for port in case["ports"]:
            endpoints.extend((port["positive"], port["negative"]))
    else:
        endpoints.extend((case["source"]["positive"], case["source"]["negative"]))
        for load in case["loads"]:
            endpoints.extend((load["positive"], load["negative"]))
    for endpoint in endpoints:
        component, net = endpoint["component"], endpoint["net"]
        if net not in found["net_names"]:
            raise WorkflowError(
                f"{case['name']}: net {net!r} is missing from the imported layout."
            )
        pins = found["components"].get(component)
        if pins is None:
            raise WorkflowError(f"{case['name']}: component {component!r} is missing.")
        for pin in endpoint["pins"]:
            if pins.get(pin) != net:
                raise WorkflowError(
                    f"{case['name']}: {component}.{pin} is on {pins.get(pin)!r}, expected {net!r}."
                )
    for element in case.get("ports", []) + case.get("loads", []) + [case.get("source", {})]:
        if "positive" in element and element["positive"]["net"] == element["negative"]["net"]:
            raise WorkflowError(
                "Source/port positive and negative terminals must be on different nets."
            )
    if case["analysis"] == "dcir":
        source = case["source"]
        for load in case["loads"]:
            for side in ("positive", "negative"):
                if load[side]["net"] != source[side]["net"]:
                    raise WorkflowError(
                        "DCIR copper cases cannot bridge regulators or different rails."
                    )


def apply_stackup(edb, settings):
    actual = inventory(edb)["physical_stackup_top_to_bottom"]
    expected = settings["layers"]
    if [layer["name"] for layer in actual] != [layer["name"] for layer in expected]:
        raise WorkflowError(
            "Configured layer names/order differ from the imported physical stackup."
        )
    for index, layer in enumerate(expected):
        native = edb.stackup.layers[layer["name"]]
        if native.type != layer["type"]:
            raise WorkflowError(f"Layer type mismatch for {layer['name']}.")
        material_name = f"arc_siwave_layer_{index}"
        if material_name in edb.materials.materials:
            raise WorkflowError(
                f"Simulation material {material_name} already exists; use a fresh EDB."
            )
        properties = (
            {
                "permittivity": layer["relative_permittivity"],
                "dielectric_loss_tangent": layer["loss_tangent"],
            }
            if layer["type"] == "dielectric"
            else {"conductivity": layer["conductivity_s_per_m"]}
        )
        edb.materials.add_material(material_name, **properties)
        native.material = material_name
        native.thickness = layer["thickness_m"]
        if layer["type"] == "signal":
            fill_name = material_name + "_fill"
            fill = layer["dielectric_fill"]
            edb.materials.add_material(
                fill_name,
                permittivity=fill["relative_permittivity"],
                dielectric_loss_tangent=fill["loss_tangent"],
            )
            native.dielectric_fill = fill_name
    after = inventory(edb)["physical_stackup_top_to_bottom"]
    for target, actual in zip(expected, after, strict=True):
        if not math.isclose(target["thickness_m"], actual["thickness_m"], rel_tol=1e-7):
            raise WorkflowError("Stackup thickness readback failed.")
        properties = (
            ("relative_permittivity", "loss_tangent")
            if target["type"] == "dielectric"
            else ("conductivity_s_per_m",)
        )
        for prop in properties:
            if not math.isclose(target[prop], actual[prop], rel_tol=1e-7, abs_tol=1e-12):
                raise WorkflowError(f"Stackup material readback failed: {target['name']}.{prop}")
        if target["type"] == "signal":
            for prop in ("relative_permittivity", "loss_tangent"):
                if not math.isclose(
                    target["dielectric_fill"][prop],
                    actual["dielectric_fill"][prop],
                    rel_tol=1e-7,
                    abs_tol=1e-12,
                ):
                    raise WorkflowError(f"Copper fill material readback failed: {target['name']}")


def checked_result(result, operation):
    if result is False or result is None:
        raise WorkflowError(f"PyEDB failed to {operation}.")
    return result


def pin_group(edb, endpoint, name):
    result = checked_result(
        edb.siwave.create_pin_group(endpoint["component"], endpoint["pins"], name),
        f"create pin group {name}",
    )
    if not isinstance(result, tuple) or len(result) != 2 or not result[0]:
        raise WorkflowError(f"Invalid pin-group result for {name}.")
    return result[0]


def configure_case(edb, case):
    if case["analysis"] == "syz":
        for index, port in enumerate(case["ports"], 1):
            positive = pin_group(edb, port["positive"], f"arc_port{index}_p")
            negative = pin_group(edb, port["negative"], f"arc_port{index}_n")
            checked_result(
                edb.siwave.create_circuit_port_on_pin_group(
                    positive, negative, impedance=port["impedance_ohm"], name=f"port{index}"
                ),
                "create circuit port",
            )
        sweep = case["sweep_hz"]
        checked_result(
            edb.siwave.add_siwave_syz_analysis(
                name=case["name"],
                accuracy_level=1,
                sweeptype=0,
                start_freq=sweep["start"],
                stop_freq=sweep["stop"],
                step_freq=sweep["step"],
                discrete_sweep=False,
            ),
            "create SYZ setup",
        )
    else:
        source = case["source"]
        positive = pin_group(edb, source["positive"], "arc_vrm_p")
        negative = pin_group(edb, source["negative"], "arc_vrm_n")
        checked_result(
            edb.siwave.create_voltage_source_on_pin_group(
                positive, negative, magnitude=source["voltage_v"], name="arc_vrm"
            ),
            "create voltage source",
        )
        for index, load in enumerate(case["loads"], 1):
            positive = pin_group(edb, load["positive"], f"arc_load{index}_p")
            negative = pin_group(edb, load["negative"], f"arc_load{index}_n")
            checked_result(
                edb.siwave.create_current_source_on_pin_group(
                    positive, negative, magnitude=load["current_a"], name=f"arc_load{index}"
                ),
                "create current load",
            )
        setup = checked_result(
            edb.siwave.add_siwave_dc_analysis(case["name"]), "create DCIR setup"
        )
        setup.add_source_terminal_to_ground("arc_vrm", terminal=1)
        if setup.dc_ir.source_terms_to_ground.get("arc_vrm") != 1:
            raise WorkflowError("Failed to ground the negative VRM terminal.")
        setup.settings.dc.plot_jv = True
        if not setup.settings.dc.plot_jv:
            raise WorkflowError("Failed to enable DC voltage and current-density plots.")


def reporting_script(case, output, *, solve_syz=False, dc_filter=None):
    """Generate an IronPython script for a separate SIwave reporting process."""

    def literal(path):
        return "u" + ascii(str(path))

    lines = [
        "import json",
        "oDoc = oApp.GetActiveProject()",
        "if oDoc is None: raise RuntimeError('No active SIwave project')",
        f"name = {literal(case['name'])}",
    ]
    if solve_syz:
        lines.extend(
            [
                "if oDoc.IsSolutionDataAvailable(name): raise RuntimeError('Setup already has results')",
                "rc = oDoc.ScrRunSimulation('syz', name)",
                "if rc != 0: raise RuntimeError('SIwave SYZ solve failed: %s' % rc)",
                "if not oDoc.IsSolutionDataAvailable(name): raise RuntimeError('Missing SYZ result')",
                "oDoc.Save()",
            ]
        )
    if case["analysis"] == "dcir":
        report = output / "dcir.htm"
        if dc_filter is not None:
            lines.extend(
                [
                    f"rc = oDoc.ScrExportDcSimReportOptions(True, {literal(dc_filter)})",
                    "if rc != 0: raise RuntimeError('SIwave DC report options failed: %s' % rc)",
                ]
            )
        lines.extend(
            [
                f"rc = oDoc.ScrExportDcSimReport({case['name']!r}, 'white', {literal(report)})",
                "if rc != 0: raise RuntimeError('SIwave DC report export failed: %s' % rc)",
            ]
        )
        for kind, filename in (
            ("Vias", "vias.txt"),
            ("Current Sources", "current_sources.txt"),
            ("Voltage Sources", "voltage_sources.txt"),
        ):
            lines.append(
                f"rc = oDoc.ScrExportElementData({case['name']!r}, "
                f"{literal(output / filename)}, {kind!r})"
            )
            lines.append("if rc != 0: raise RuntimeError('SIwave element export failed: %s' % rc)")
    else:
        lines.extend(
            [
                "rc = oDoc.ScrExportNamedSimToTouchstone('syz', name, "
                f"{literal(output / 'channel')})",
                "if rc != 0: raise RuntimeError('SIwave Touchstone export failed: %s' % rc)",
            ]
        )
    lines.extend(
        [
            f"with open({literal(output / 'export-ok.json')}, 'w') as f:",
            "    json.dump({'exported': True}, f)",
            "",
        ]
    )
    return "\n".join(lines)


def run_process(arguments, output, log_name, timeout):
    try:
        options = {}
        if sys.platform == "win32":
            options["creationflags"] = subprocess.CREATE_NO_WINDOW
            startup = subprocess.STARTUPINFO()
            startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startup.wShowWindow = 0
            options["startupinfo"] = startup
        with (output / log_name).open("wb") as log:
            subprocess.run(
                arguments,
                cwd=output,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
                timeout=timeout,
                **options,
            )
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise WorkflowError(
            f"Solver/report process failed; inspect {output / log_name}: {exc}"
        ) from exc


def verify_results(case, output):
    marker = output / "export-ok.json"
    if not marker.is_file() or json.loads(marker.read_text())["exported"] is not True:
        raise WorkflowError("SIwave did not confirm a successful report export.")
    if case["analysis"] == "syz":
        expected = output / f"channel.s{len(case['ports'])}p"
        if not expected.is_file() or expected.stat().st_size < 40:
            raise WorkflowError("Expected nonempty Touchstone results were not exported.")
        lines = expected.read_text(errors="replace").splitlines()
        if not any(line.lstrip().startswith("#") for line in lines):
            raise WorkflowError("Exported file has no Touchstone option line.")
        values = []
        for line in lines:
            line = line.split("!", 1)[0].strip()
            if not line or line.startswith("#"):
                continue
            try:
                row = [float(token) for token in line.split()]
            except ValueError as exc:
                raise WorkflowError("Touchstone export contains invalid numerical data.") from exc
            if not all(math.isfinite(value) for value in row):
                raise WorkflowError("Touchstone export contains nonfinite results.")
            values.extend(row)
        width = 1 + 2 * len(case["ports"]) ** 2
        if not values or len(values) % width:
            raise WorkflowError("Touchstone export contains no complete numerical result records.")
        frequencies = values[::width]
        if any(f < 0 for f in frequencies) or any(
            b <= a for a, b in zip(frequencies, frequencies[1:])
        ):
            raise WorkflowError("Touchstone frequencies are invalid or not increasing.")
        return [expected]
    expected = [
        output / name for name in ("dcir.htm", "voltage_sources.txt", "current_sources.txt")
    ]
    if any(not file.is_file() or file.stat().st_size == 0 for file in expected):
        raise WorkflowError("DCIR report or source/load result files are missing/empty.")
    required_names = {
        "voltage_sources.txt": ["arc_vrm"],
        "current_sources.txt": [f"arc_load{i}" for i in range(1, len(case["loads"]) + 1)],
    }
    for file in expected[1:]:
        lines = file.read_text(errors="replace").splitlines()
        for name in required_names[file.name]:
            valid_row = False
            for line in lines:
                tokens = re.split(r"[,;\t ]+", line.strip().replace('"', ""))
                if name not in tokens:
                    continue
                numbers = []
                for token in tokens:
                    try:
                        numbers.append(float(token))
                    except ValueError:
                        continue
                if numbers and all(math.isfinite(number) for number in numbers):
                    valid_row = True
            if not valid_row:
                raise WorkflowError(f"DCIR export has no finite numerical row for {name}.")
    return expected


def prepare_case(layout, config, case, output, root, solve=False, cpus=2, timeout=3600,
                 dc_filter=None):
    source = check_layout(layout)
    before = input_digest(source)
    copied = copy_input(source, output)
    output = copied.parent
    status = {"case": case["name"], "status": "importing", "source_sha256": before}
    write_json(output / "status.json", status)
    edb = None
    try:
        edb = open_edb(copied, root, config["ansys_version"])
        found = inventory(edb)
        write_json(output / "imported-layout.json", found)
        check_bindings(case, found)
        if edb.setups or edb.ports or getattr(edb, "sources", {}):
            raise WorkflowError(
                "Imported EDB already has setups, ports or sources; supply an unconfigured copy."
            )
        apply_stackup(edb, config["stackup"])
        configure_case(edb, case)
        aedb = Path(edb.edbpath).resolve()
        if output not in aedb.parents:
            raise WorkflowError("Ansys imported the board outside the isolated job directory.")
        checked_result(edb.save_edb(), "save the configured EDB")
        write_json(output / "configured-layout.json", inventory(edb))
        checked_result(edb.close_edb(), "close the configured EDB before solving")
        edb = None
        exec_file = output / "solve.exec"
        operation = "ExecSyzSim" if case["analysis"] == "syz" else "ExecDcSim"
        exec_file.write_text(f"SetNumCpus {cpus}\n{operation}\nSaveSiw\n", encoding="utf-8")
        siw = aedb.with_suffix(".siw")
        report_script = output / "export_results.py"
        report_script.write_text(reporting_script(case, output, dc_filter=dc_filter), encoding="ascii")
        status.update(
            {
                "status": "prepared",
                "aedb": str(aedb),
                "analysis": case["analysis"],
                "simulation_performed": False,
            }
        )
        write_json(output / "status.json", status)
        if solve:
            if root is None or not (root / "siwave.exe").is_file():
                raise WorkflowError("Full SIwave batch and reporting executables are required.")
            run_process(
                [
                    str(root / "siwave_ng.exe"),
                    str(aedb),
                    str(exec_file),
                    "-formatOutput",
                    "-useSubdir",
                ],
                output,
                "solver.log",
                timeout,
            )
            if not siw.is_file() or siw.stat().st_size == 0:
                raise WorkflowError("Solver returned without the expected saved SIwave project.")
            run_process(
                [str(root / "siwave.exe"), str(siw), "-RunScriptAndExit", str(report_script)],
                output,
                "export.log",
                timeout,
            )
            results = verify_results(case, output)
            status.update(
                {
                    "status": "solved",
                    "simulation_performed": True,
                    "results": [str(p) for p in results],
                    "completed_utc_unix": time.time(),
                }
            )
        if input_digest(source) != before:
            raise WorkflowError(
                "Source layout changed during the run; results are not reproducible."
            )
        write_json(output / "status.json", status)
        return status
    except Exception as exc:
        status.update({"status": "failed", "simulation_performed": False, "error": str(exc)})
        write_json(output / "status.json", status)
        raise
    finally:
        if edb is not None:
            edb.close_edb()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    health = sub.add_parser(
        "doctor", help="Check the installation without checking out a license."
    )
    health.add_argument("--ansys-root", type=Path)
    health.add_argument("--ansys-version", choices=ANSYS_VERSIONS)
    validate = sub.add_parser("validate", help="Validate physical settings without Ansys.")
    validate.add_argument("--config", required=True, type=Path)
    validate.add_argument("--case", action="append")
    inspect = sub.add_parser(
        "inspect", help="Import a copied board and list actual nets/pins/layers."
    )
    inspect.add_argument("--layout", required=True, type=Path)
    inspect.add_argument("--output", required=True, type=Path)
    inspect.add_argument("--ansys-root", type=Path)
    inspect.add_argument("--ansys-version", choices=ANSYS_VERSIONS, required=True)
    for command in ("prepare", "run"):
        action = sub.add_parser(
            command,
            help="Create ready-to-solve jobs"
            if command == "prepare"
            else "Prepare, solve and verify exported numerical results",
        )
        action.add_argument("--layout", required=True, type=Path)
        action.add_argument("--config", required=True, type=Path)
        action.add_argument("--output", required=True, type=Path)
        action.add_argument("--case", action="append")
        action.add_argument("--ansys-root", type=Path)
        action.add_argument("--cpus", type=int, default=2)
        action.add_argument("--timeout-seconds", type=int, default=3600)
        action.add_argument("--dc-report-filter", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "doctor":
            found = doctor(args.ansys_root, args.ansys_version)
            print(json.dumps(found, indent=2))
            return 0 if found["ready"] else 2
        if args.command == "validate":
            errors = validate_config(read_config(args.config), args.case)
            print(json.dumps({"valid": not errors, "errors": errors}, indent=2))
            return 0 if not errors else 2
        root = find_installation(args.ansys_root, getattr(args, "ansys_version", None))
        if args.command == "inspect":
            source = check_layout(args.layout)
            before = input_digest(source)
            copied = copy_input(source, args.output)
            edb = open_edb(copied, root, args.ansys_version)
            try:
                found = inventory(edb)
                found["source_sha256"] = before
                write_json(copied.parent / "imported-layout.json", found)
                write_json(
                    copied.parent / "stackup-to-confirm.json",
                    {
                        "confirmed": False,
                        "reference": "",
                        "layers": found["physical_stackup_top_to_bottom"],
                    },
                )
            finally:
                checked_result(edb.close_edb(), "close the inspected EDB")
            if input_digest(source) != before:
                raise WorkflowError("Source layout changed during inspection.")
            print(f"Imported {len(found['net_names'])} nets. Review {copied.parent}")
            return 0
        config = read_config(args.config)
        errors = validate_config(config, args.case)
        if errors:
            raise WorkflowError("Configuration is incomplete:\n- " + "\n- ".join(errors))
        if args.cpus < 1 or args.timeout_seconds < 1:
            raise WorkflowError("CPU count and timeout must be positive.")
        if args.command == "run":
            health = doctor(args.ansys_root, config["ansys_version"])
            if not health["ready"]:
                raise WorkflowError("\n".join(health["issues"]))
        root = find_installation(args.ansys_root, config["ansys_version"])
        if args.output.exists():
            raise WorkflowError("Output exists; use a new run directory to avoid stale results.")
        results = []
        for case in selected_cases(config, args.case):
            results.append(
                prepare_case(
                    args.layout,
                    config,
                    case,
                    args.output / case["name"],
                    root,
                    solve=args.command == "run",
                    cpus=args.cpus,
                    timeout=args.timeout_seconds,
                    dc_filter=args.dc_report_filter.resolve(strict=True) if args.dc_report_filter else None,
                )
            )
        write_json(args.output / "summary.json", results)
        print(json.dumps(results, indent=2))
        return 0
    except (WorkflowError, OSError, ValueError, KeyError, TypeError) as exc:
        print(f"SIwave workflow: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
