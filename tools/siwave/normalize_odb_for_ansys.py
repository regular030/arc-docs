#!/usr/bin/env python3
"""Create a NONSTANDARD, ANSYS-IMPORT-ONLY copper-unit experiment.

The original EasyEDA ODB++ metric .copper_weight values are standards-correct
micrometres. An observed SIwave import interpreted these six numbers as mm,
producing a132.1667918mm stack instead of the source-intended1.538351mm stack.
This adapter divides ONLY six known copper attributes by1000 in a separate TGZ
to test that importer behavior before any GUI layer resizing. It does not fix
the CAD or claim to make a standards-correct manufacturing ODB++ file.

NEVER send the derivative to fabrication. NEVER overwrite the original export.
No routes, pads, holes, components, netlists, dielectric thicknesses, Dk or loss
values change. A manifest verifies every archive member against the source.
Import into a fresh separate SIwave project; native elevations/connectivity
must be checked before using the experimental model for any simulation.

Specification: ODB++Design8.1 Update4, Units of Measurement, p23:
https://odbplusplus.com/wp-content/uploads/sites/2/2024/08/odb_spec_user.pdf
Metric copper weight means copper thickness in micrometres; imperial means
oz/ft². This adapter's target-specific mm encoding is explicitly nonstandard.
"""

from __future__ import annotations

import argparse
import copy
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import stat
import tarfile
import tempfile
from decimal import Decimal
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
KNOWN_SOURCE_SHA256 = "bd2c39a058211d593118552b62e7ee7adea7e3c22aa106b147def4b591d585dd"
KNOWN_COPPER_UM = {
    "top_layer": "35.0012",
    "inner_layer1": "15.1892",
    "inner_layer2": "15.1892",
    "inner_layer3": "15.1892",
    "inner_layer4": "15.1892",
    "bottom_layer": "35.0012",
}
EXPECTED_MEMBERS = {
    f"job/steps/pcb/layers/{layer}/attrlist": value
    for layer, value in KNOWN_COPPER_UM.items()
}
NUMBER = rb"[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
ATTRIBUTE = re.compile(rb"(?m)^(\.copper_weight[ \t]*=[ \t]*)(" + NUMBER + rb")([ \t]*)(\r?\n|$)")
UNITS_MM = re.compile(rb"(?m)^UNITS[ \t]*=[ \t]*MM[ \t]*(?:\r?\n|$)")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_name(name: str) -> None:
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name:
        raise ValueError(f"Unsafe archive path: {name}")


def encoded_copper(member_name: str, data: bytes) -> tuple[bytes, dict]:
    """Change only the numeric token, retaining whitespace and line endings."""
    if member_name not in EXPECTED_MEMBERS:
        raise ValueError("Copper rewrite requested outside the six allowed files")
    if not UNITS_MM.search(data):
        raise ValueError(f"Expected explicit metric units in {member_name}")
    matches = list(ATTRIBUTE.finditer(data))
    if len(matches) != 1:
        raise ValueError(f"Expected one copper attribute in {member_name}")
    match = matches[0]
    before = Decimal(match.group(2).decode("ascii"))
    if before != Decimal(EXPECTED_MEMBERS[member_name]):
        raise ValueError(f"Unexpected source copper thickness in {member_name}: {before}")
    after = before / Decimal(1000)
    token = format(after, "f").encode("ascii")
    rewritten = data[:match.start(2)] + token + data[match.end(2):]
    return rewritten, {
        "member": member_name,
        "source_numeric_token": match.group(2).decode("ascii"),
        "source_standard_unit": "micrometre",
        "source_intended_thickness_mm": format(after, "f"),
        "derivative_numeric_token": token.decode("ascii"),
        "derivative_encoding": "NONSTANDARD: value chosen for an importer observed "
                               "to treat copper_weight as mm",
        "scale_factor": "0.001",
    }


def metadata(member: tarfile.TarInfo) -> dict:
    return {name: getattr(member, name) for name in
            ("name", "size", "mode", "mtime", "uid", "gid", "uname", "gname", "type", "linkname")}


def archive_inventory(path: Path) -> dict:
    result = {}
    with tarfile.open(path, "r:gz") as archive:
        for member in archive:
            safe_name(member.name)
            if member.name in result:
                raise ValueError(f"Duplicate archive member: {member.name}")
            if not (member.isfile() or member.isdir()):
                raise ValueError(f"Unsupported archive entry type: {member.name}")
            data = archive.extractfile(member).read() if member.isfile() else None
            result[member.name] = {
                "metadata": metadata(member),
                "sha256": sha256_bytes(data) if data is not None else None,
            }
    return result


def remove_owned_final(record: dict) -> bool:
    """Rollback only the regular file exclusively created by this invocation."""
    final = record["path"]
    try:
        actual = final.lstat()
        identity = record["identity"]
        if (identity[1] == 0 or not stat.S_ISREG(actual.st_mode) or
                (actual.st_dev, actual.st_ino) != identity):
            return False
        if record["complete"]:
            if (actual.st_size != record["expected_size"] or
                    sha256_file(final) != record["expected_sha256"]):
                return False
        # Recheck after hashing; never intentionally remove a replacement file.
        actual = final.lstat()
        if (actual.st_dev, actual.st_ino) != identity:
            return False
        final.unlink()
        return True
    except OSError:
        return False


def publish_file(temporary: Path, final: Path, owned: list[dict]) -> None:
    """Create exclusively; capture ownership before any possibly failing write."""
    expected_hash = sha256_file(temporary)
    expected_size = temporary.stat().st_size
    with final.open("xb") as destination:
        created = os.fstat(destination.fileno())
        record = {"path": final, "identity": (created.st_dev, created.st_ino),
                  "complete": False, "expected_size": expected_size,
                  "expected_sha256": expected_hash}
        owned.append(record)
        with temporary.open("rb") as source:
            shutil.copyfileobj(source, destination)
        destination.flush()
        os.fsync(destination.fileno())
    if final.stat().st_size != expected_size or sha256_file(final) != expected_hash:
        raise OSError("Published artifact differs from its prepared temporary file")
    record["complete"] = True


def publish_pair(archive_temp: Path, archive_final: Path,
                 manifest_temp: Path, manifest_final: Path) -> None:
    """Publish prewritten files without overwrite; roll back only owned finals."""
    owned = []
    try:
        # Exclusive creation fails if another final appeared after the guard.
        # Consumers must require both complete files, not observe a partial pair.
        publish_file(archive_temp, archive_final, owned)
        publish_file(manifest_temp, manifest_final, owned)
    except OSError:
        for record in reversed(owned):
            remove_owned_final(record)
        raise


def normalize_archive(source: Path, output: Path, manifest_path: Path, *,
                      expected_source_sha256: str = KNOWN_SOURCE_SHA256) -> dict:
    source, output, manifest_path = map(lambda path: path.resolve(),
                                        (source, output, manifest_path))
    if len({source, output, manifest_path}) != 3:
        raise ValueError("Source, derivative and manifest paths must be different")
    if output.exists() or manifest_path.exists():
        raise ValueError("Refusing to overwrite an existing derivative or manifest")
    source_hash = sha256_file(source)
    if source_hash != expected_source_sha256:
        raise ValueError("Source archive hash does not match the explicitly expected source")
    before_inventory = archive_inventory(source)
    if not set(EXPECTED_MEMBERS).issubset(before_inventory):
        raise ValueError("The six known copper attribute files are required")
    output.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(prefix=".ansys-copper-compat-", suffix=".tgz",
                                          dir=output.parent)
    os.close(descriptor)
    temporary = Path(temp_name)
    manifest_temporary = None
    changes = []
    try:
        with temporary.open("wb") as raw:
            # A fixed gzip header makes identical source/transform runs reproducible.
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
                with tarfile.open(fileobj=compressed, mode="w",
                                  format=tarfile.PAX_FORMAT) as target:
                    with tarfile.open(source, "r:gz") as original:
                        for member in original:
                            copied = copy.copy(member)
                            if member.isfile():
                                data = original.extractfile(member).read()
                                if member.name in EXPECTED_MEMBERS:
                                    data, change = encoded_copper(member.name, data)
                                    changes.append(change)
                                copied.size = len(data)
                                target.addfile(copied, io.BytesIO(data))
                            else:
                                target.addfile(copied)
        after_inventory = archive_inventory(temporary)
        if set(before_inventory) != set(after_inventory):
            raise AssertionError("Archive member names changed")
        audit = []
        changed_names = set()
        for name, before in before_inventory.items():
            after = after_inventory[name]
            changed = before["sha256"] != after["sha256"]
            if changed:
                changed_names.add(name)
            if changed and name not in EXPECTED_MEMBERS:
                raise AssertionError(f"Unexpected member change: {name}")
            old_meta, new_meta = before["metadata"].copy(), after["metadata"].copy()
            if name in EXPECTED_MEMBERS:
                old_meta.pop("size")
                new_meta.pop("size")
            if old_meta != new_meta:
                raise AssertionError(f"Tar member metadata changed: {name}")
            if before["sha256"] is not None:
                audit.append({
                    "member": name, "changed": changed,
                    "source_sha256": before["sha256"], "derivative_sha256": after["sha256"],
                    "source_size_bytes": before["metadata"]["size"],
                    "derivative_size_bytes": after["metadata"]["size"],
                })
        if changed_names != set(EXPECTED_MEMBERS) or len(changes) != 6:
            raise AssertionError("Exactly the six allowed copper attributes must change")
        if sha256_file(source) != source_hash:
            raise RuntimeError("Original source archive changed during processing")
        intended_copper_mm = sum(Decimal(value) / 1000 for value in KNOWN_COPPER_UM.values())
        source_dielectrics_mm = Decimal("0")
        with tarfile.open(source, "r:gz") as archive:
            for layer in range(1, 6):
                member_name = f"job/steps/pcb/layers/dielectric_{layer}/attrlist"
                text = archive.extractfile(member_name).read()
                match = re.search(rb"(?m)^\.layer_dielectric\s*=\s*(" + NUMBER + rb")", text)
                if not match or not UNITS_MM.search(text):
                    raise ValueError("Expected metric dielectric thickness metadata")
                source_dielectrics_mm += Decimal(match.group(1).decode("ascii"))
        manifest = {
            "status": "ANSYS_IMPORT_COMPATIBILITY_EXPERIMENT_NOT_IMPORTED_NOT_SIMULATED",
            "warning": "NONSTANDARD ANSYS-IMPORT-ONLY ENCODING. NOT FOR FABRICATION. "
                       "The original metric copper-thickness encoding is standards-correct "
                       "and remains unchanged; this is not a whole-archive compliance claim.",
            "source": {"filename": source.name, "sha256": source_hash,
                       "size_bytes": source.stat().st_size},
            "derivative": {"filename": output.name, "sha256": sha256_file(temporary),
                           "size_bytes": temporary.stat().st_size},
            "changes": changes,
            "member_audit": audit,
            "verification": {
                "changed_member_count": len(changed_names),
                "all_other_member_contents_byte_identical": True,
                "features_eda_components_netlists_drills_unchanged": True,
                "source_archive_unchanged": True,
                "no_cad_route_material_selection_or_dielectric_change": True,
                "native_import_performed": False,
                "native_geometry_connectivity_accepted": False,
            },
            "expected_stackup_check": {
                "intended_source_copper_total_mm": str(intended_copper_mm),
                "unchanged_dielectric_total_mm": str(source_dielectrics_mm),
                "intended_native_total_mm": str(intended_copper_mm + source_dielectrics_mm),
                "observed_bad_import_interpretation_total_mm": str(
                    sum(Decimal(value) for value in KNOWN_COPPER_UM.values())
                    + source_dielectrics_mm),
                "note": "Source-export dimensions, not a new fabrication stackup choice; "
                        "actual native values must be inspected.",
            },
            "ab_procedure": [
                "Keep original ODB and previous SIwave projects unchanged.",
                "Import this derivative into a new separate native SIwave project "
                "with the same import options.",
                "Before GUI thickness edits, inspect all conductor/dielectric thicknesses "
                "and pad/via elevations. Compare total with the source-intended stackup.",
                "Compare original/derivative net names, component pins, hole/pad counts "
                "and ScrNetIsDisjoint results for all eight ETH/KETH nets.",
                "Do not change Dk, loss, routing or conductors during this "
                "import-only comparison.",
                "If connectivity changes, record an import-conversion finding, "
                "not a physical CAD repair or fabrication acceptance.",
                "Use this experimental model for later solves only after native "
                "geometry/material/port checks pass; do not send it for fabrication.",
            ],
            "unit_semantics_source": "https://odbplusplus.com/wp-content/uploads/sites/2/2024/08/odb_spec_user.pdf#page=24",
        }
        descriptor, temp_name = tempfile.mkstemp(
            prefix=".ansys-copper-manifest-", suffix=".json", dir=manifest_path.parent)
        os.close(descriptor)
        manifest_temporary = Path(temp_name)
        manifest_temporary.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        publish_pair(temporary, output, manifest_temporary, manifest_path)
        return manifest
    finally:
        if temporary.exists():
            temporary.unlink()
        if manifest_temporary is not None and manifest_temporary.exists():
            manifest_temporary.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    directory = ROOT / "hardware/motherboard/simulation/input"
    parser.add_argument("--source", type=Path, default=directory / "odb++_pcb_2026-12-06.tgz")
    parser.add_argument("--output", type=Path,
                        default=directory / "odb++_pcb_2026-12-06.ansys-copper-mm-compat.tgz")
    parser.add_argument(
        "--manifest", type=Path,
        default=directory / "odb++_pcb_2026-12-06.ansys-copper-mm-compat.manifest.json")
    parser.add_argument("--expected-source-sha256", default=KNOWN_SOURCE_SHA256)
    args = parser.parse_args()
    try:
        result = normalize_archive(args.source, args.output, args.manifest,
                                   expected_source_sha256=args.expected_source_sha256)
    except (ValueError, RuntimeError, AssertionError) as error:
        parser.error(str(error))
    print(json.dumps({"status": result["status"], "derivative": result["derivative"],
                      "manifest": str(args.manifest), "warning": result["warning"]}, indent=2))


if __name__ == "__main__":
    main()
