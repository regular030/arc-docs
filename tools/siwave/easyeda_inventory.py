#!/usr/bin/env python3
"""Read saved EasyEDA Pro nets without exporting account data or changing CAD.

This is a connectivity inventory, not a geometry translator or an SIwave result.
V3 SQLite histories need the optional ``cryptography`` package. V3 exported ZIP
record streams use only the standard library. Log records are materialized by
document, primitive ID, ticket and client; baseline ``documents`` rows alone are
never presented as the latest saved design.

Format reference: https://github.com/easyeda/easyeda-client-cli/blob/main/easyeda-format.md
"""

from __future__ import annotations

import argparse
import base64
import csv
import gzip
import hashlib
import json
import re
import sqlite3
import sys
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class InventoryError(ValueError):
    """An input cannot be interpreted as a reliable saved design inventory."""


@dataclass
class Document:
    doc_type: str
    # Account/user data in DOCHEAD and EDIT_HEAD is deliberately not retained.
    records: dict[tuple[str, str], tuple[int, str, Any]] = field(default_factory=dict)


def _records(text: str):
    """Parse V3 records, including the empty-payload deletion representation."""
    for line_number, line in enumerate(text.splitlines(), 1):
        line = line.strip().lstrip("\ufeff")
        if not line:
            continue
        header, separator, data = line.partition("||")
        if not separator:
            raise InventoryError(f"Unsupported record format on line {line_number}")
        try:
            metadata = json.loads(header)
            body = data.removesuffix("|").strip()
            payload = json.loads(body) if body else ""
        except (ValueError, TypeError) as error:
            # Do not include input text: unknown records can contain private fields.
            raise InventoryError(f"Invalid V3 record on line {line_number}") from error
        if not isinstance(metadata, dict) or not isinstance(metadata.get("type"), str):
            raise InventoryError(f"Invalid record metadata on line {line_number}")
        yield metadata, payload


def materialize(streams: list[str]) -> dict[str, Document]:
    """Apply official V3 ticket/client precedence, respecting document boundaries."""
    documents: dict[str, Document] = {}
    for stream in streams:
        document: Document | None = None
        client = ""
        for header, payload in _records(stream):
            tag = header["type"]
            if tag == "DOCHEAD":
                if not isinstance(payload, dict):
                    raise InventoryError("Invalid document header")
                document_id = payload.get("uuid")
                doc_type = payload.get("docType")
                client = payload.get("client", "")
                if not all(isinstance(x, str) for x in (document_id, doc_type, client)):
                    raise InventoryError("Missing document ID, type or client")
                document = documents.setdefault(document_id, Document(doc_type))
                if document.doc_type != doc_type:
                    raise InventoryError("A document changes type in the saved history")
                continue
            if tag == "EDIT_HEAD":
                # Editors put account metadata here; it has no electrical meaning.
                continue
            record_id = header.get("id")
            if document is None or record_id is None:
                continue
            if not isinstance(record_id, str):
                raise InventoryError("Unsupported primitive ID encoding")
            ticket = header.get("ticket", 0)
            if isinstance(ticket, bool) or not isinstance(ticket, int):
                raise InventoryError("Invalid primitive ticket")
            key = (tag, record_id)
            previous = document.records.get(key)
            if (
                previous is None
                or ticket > previous[0]
                or (ticket == previous[0] and client < previous[1])
            ):
                document.records[key] = (ticket, client, payload)
            elif ticket == previous[0] and client == previous[1] and payload != previous[2]:
                raise InventoryError("Conflicting same-ticket records; export a fresh V3 archive")
    if not documents:
        raise InventoryError("No V3 document headers found; export the saved project as epro2")
    return documents


def _identifier(record_id: str, expected: str) -> list[Any]:
    try:
        fields = json.loads(record_id)
    except ValueError as error:
        raise InventoryError(f"Invalid {expected} record ID") from error
    if not isinstance(fields, list) or not fields or fields[0] != expected:
        raise InventoryError(f"Invalid {expected} record ID")
    return fields


def _active_items(document: Document, tag: str):
    for (record_type, record_id), (_, _, payload) in document.records.items():
        if record_type == tag and isinstance(payload, dict):
            yield record_id, payload


def _metadata(document: Document) -> dict[str, Any]:
    return next((payload for _, payload in _active_items(document, "META")), {})


def _sqlite_streams(path: Path) -> tuple[list[str], set[str]]:
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError as error:
        raise InventoryError(
            "Encrypted eprj2 histories require: python -m pip install cryptography; "
            "alternatively export a V3 epro2 archive"
        ) from error

    # The URI, query-only flag and transaction protect the user's working project.
    connection = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        connection.execute("PRAGMA query_only=ON")
        connection.execute("BEGIN")
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        required = {"projects", "branches", "history_data", "project_structures"}
        if not required.issubset(tables):
            raise InventoryError("Unsupported SQLite project schema; export a V3 epro2 archive")
        projects = connection.execute("SELECT branch_uuid FROM projects").fetchall()
        if len(projects) != 1:
            raise InventoryError("Expected exactly one project in the native database")
        branch = projects[0][0]
        heads = connection.execute(
            "SELECT history_uuid FROM branches WHERE uuid=?", (branch,)
        ).fetchall()
        if len(heads) != 1 or not heads[0][0]:
            raise InventoryError("No active saved history; baseline documents are insufficient")
        history: dict[str, tuple[str | None, str]] = {}
        for table in sorted(tables):
            # Only this narrowly validated identifier is interpolated into SQL.
            if not re.fullmatch(r"project_history_[0-9a-fA-F]{32}", table):
                continue
            for history_id, parent, key in connection.execute(
                f'SELECT uuid,parent,key FROM "{table}"'
            ):
                if history_id in history and history[history_id] != (parent, key):
                    raise InventoryError("Ambiguous project history identity")
                history[history_id] = (parent, key)
        active_history: set[str] = set()
        current = heads[0][0]
        while current:
            if current in active_history or current not in history:
                raise InventoryError("Broken or cyclic active project history")
            active_history.add(current)
            current = history[current][0]
        streams: list[str] = []
        for record_id, history_id, ciphertext in connection.execute(
            "SELECT uuid,history_uuid,dataStr FROM history_data ORDER BY id"
        ):
            if history_id not in active_history:
                continue
            try:
                key = bytes.fromhex(history[history_id][1])
                prefix = re.match(r"[0-9a-fA-F]+", record_id)
                if prefix is None or len(prefix[0]) != 32 or len(key) != 16:
                    raise ValueError("Unsupported history encryption parameters")
                nonce = bytes.fromhex(prefix[0])
                compressed = AESGCM(key).decrypt(
                    nonce, base64.b64decode(ciphertext, validate=True), None
                )
                streams.append(gzip.decompress(compressed).decode("utf-8"))
            except Exception as error:
                raise InventoryError(
                    "Could not authenticate/decode a saved history record"
                ) from error
        structure = connection.execute(
            "SELECT structure FROM project_structures WHERE branch_uuid=? "
            "ORDER BY id DESC LIMIT 1",
            (branch,),
        ).fetchone()
        if structure is None:
            raise InventoryError("Active project structure is missing")
        try:
            active_pcbs = json.loads(structure[0])["pcbs"]
        except (ValueError, KeyError, TypeError) as error:
            raise InventoryError("Invalid active PCB structure") from error
        if not isinstance(active_pcbs, dict):
            raise InventoryError("Unsupported active PCB structure")
        return streams, set(active_pcbs)
    except sqlite3.Error as error:
        raise InventoryError("Could not read the saved SQLite design") from error
    finally:
        connection.close()


def _zip_streams(path: Path) -> list[str]:
    streams = []
    try:
        with zipfile.ZipFile(path) as archive:
            if sum(info.file_size for info in archive.infolist()) > 256 * 1024 * 1024:
                raise InventoryError("Archive exceeds the 256 MiB inventory input limit")
            for info in archive.infolist():
                if info.is_dir() or info.file_size > 64 * 1024 * 1024:
                    continue
                # Never extract archive paths or read arbitrary account JSON into output.
                if Path(info.filename).suffix.lower() not in {
                    ".epcb",
                    ".esch",
                    ".pcb",
                    ".sch",
                    ".json",
                    ".txt",
                }:
                    continue
                try:
                    text = archive.read(info).decode("utf-8-sig")
                except UnicodeError:
                    continue
                if '"DOCHEAD"' in text and "||" in text:
                    streams.append(text)
    except zipfile.BadZipFile as error:
        raise InventoryError("Invalid project archive") from error
    return streams


def _board_inventory(
    document_id: str, document: Document, documents: dict[str, Document]
) -> dict[str, Any]:
    attributes: dict[str, dict[str, str]] = defaultdict(dict)
    for _, payload in _active_items(document, "ATTR"):
        if payload.get("key") in {"Designator", "Name", "Value", "Device", "Footprint"}:
            parent = payload.get("parentId")
            value = payload.get("value")
            if isinstance(parent, str) and isinstance(value, str):
                attributes[parent][payload["key"]] = value

    components: dict[str, dict[str, Any]] = {}
    for component_id, payload in _active_items(document, "COMPONENT"):
        attrs = attributes.get(component_id, {})
        reference = attrs.get("Designator", "")
        footprint_id = attrs.get("Footprint", "")
        device_id = attrs.get("Device", "")
        device = documents.get(device_id)
        footprint = documents.get(footprint_id)
        value = attrs.get("Value") or attrs.get("Name", "")
        if device is not None:
            for _, device_attr in _active_items(device, "ATTR"):
                if device_attr.get("key") == "Manufacturer Part":
                    value = value or device_attr.get("value", "")
            value = value or _metadata(device).get("title", "")
        components[component_id] = {
            "reference": reference,
            "component_id": component_id,
            "value": value if isinstance(value, str) else "",
            "footprint": _metadata(footprint).get("title", footprint_id)
            if footprint is not None
            else footprint_id,
            "layer_id": payload.get("layerId"),
            "pins": [],
        }

    net_names: set[str] = set()
    net_properties: dict[str, dict[str, Any]] = {}
    for record_id, payload in _active_items(document, "NET"):
        fields = _identifier(record_id, "NET")
        if len(fields) < 2 or not isinstance(fields[1], str):
            raise InventoryError("Invalid saved net name")
        name = fields[1]
        if name:
            net_names.add(name)
            net_properties[name] = {
                "differential_name": payload.get("differentialName"),
                "is_positive": payload.get("isPositiveNet"),
            }

    net_pins: dict[str, list[dict[str, str]]] = defaultdict(list)
    orphan_pad_count = 0
    for record_id, payload in _active_items(document, "PAD_NET"):
        fields = _identifier(record_id, "PAD_NET")
        if len(fields) < 3:
            raise InventoryError("Incomplete pad-net identity")
        component_id, number = fields[1], str(fields[2])
        name = payload.get("padNet", "")
        if not isinstance(name, str):
            raise InventoryError("Invalid pad net name")
        if component_id not in components:
            orphan_pad_count += 1
            continue
        pad_id = str(fields[3]) if len(fields) > 3 else ""
        components[component_id]["pins"].append({"number": number, "net": name, "pad_id": pad_id})
        if name:
            net_names.add(name)
            net_pins[name].append(
                {
                    "component": components[component_id]["reference"],
                    "pin": number,
                    "pad_id": pad_id,
                }
            )

    primitives: dict[str, Counter] = defaultdict(Counter)
    for (tag, _), (_, _, payload) in document.records.items():
        if not isinstance(payload, dict):
            continue
        name = payload.get("netName")
        if isinstance(name, str) and name:
            net_names.add(name)
            primitives[name][tag] += 1

    layers = [
        {
            "id": payload.get("layerId"),
            "name": payload.get("layerName"),
            "type": payload.get("layerType"),
            "enabled": payload.get("use"),
        }
        for _, payload in _active_items(document, "LAYER")
    ]
    copper_ids = {
        layer["id"]
        for layer in layers
        if layer["enabled"] and layer["type"] in {"TOP", "BOTTOM", "SIGNAL", "PLANE"}
    }
    physical_stackup = []
    missing_dielectrics = 0
    for record_id, payload in _active_items(document, "LAYER_PHYS"):
        fields = _identifier(record_id, "LAYER_PHYS")
        if len(fields) < 2:
            raise InventoryError("Incomplete physical-layer identity")
        layer_id = fields[1]
        thickness = payload.get("thickness")
        # Positive physical thicknesses are stored in mil, as are PCB coordinates.
        kind = "conductor" if layer_id in copper_ids else "dielectric_or_coating"
        physical_stackup.append(
            {
                "id": layer_id,
                "material": payload.get("material"),
                "kind": kind,
                "thickness_mil": thickness,
                "relative_permittivity": payload.get("permittivity"),
                "loss_tangent": payload.get("lossTangent"),
                "order": payload.get("zIndex"),
            }
        )
        if kind != "conductor" and isinstance(thickness, (int, float)) and thickness > 0:
            er = payload.get("permittivity")
            if not isinstance(er, (int, float)) or er <= 0:
                missing_dielectrics += 1

    warnings = []
    if missing_dielectrics:
        warnings.append(
            f"{missing_dielectrics} positive-thickness dielectric layers lack valid permittivity; "
            "obtain the manufacturer's stackup before solving"
        )
    if orphan_pad_count:
        warnings.append(f"Excluded {orphan_pad_count} pad-net records with no active component")
    references = [component["reference"] for component in components.values()]
    if len(set(references)) != len(references) or "" in references:
        warnings.append("Missing or duplicate component designators require native-CAD review")
    for component in components.values():
        component["pins"].sort(key=lambda pin: (pin["number"], pin["pad_id"]))
    return {
        "name": _metadata(document).get("title", document_id),
        "document_uuid": document_id,
        "net_names": sorted(net_names),
        "nets": [
            {
                "name": name,
                "pins": sorted(
                    net_pins[name], key=lambda pin: (pin["component"], pin["pin"], pin["pad_id"])
                ),
                "primitive_counts": dict(sorted(primitives[name].items())),
                **net_properties.get(name, {}),
            }
            for name in sorted(net_names)
        ],
        "components": sorted(components.values(), key=lambda component: component["reference"]),
        "layers": sorted(layers, key=lambda layer: layer["id"]),
        "physical_stackup": sorted(
            physical_stackup, key=lambda layer: (layer["order"] or 0, layer["id"])
        ),
        "warnings": warnings,
    }


def inventory(path: str | Path) -> dict[str, Any]:
    """Return an allowlisted electrical inventory of a saved native project."""
    source = Path(path)
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    with source.open("rb") as handle:
        magic = handle.read(16)
    active_pcbs = None
    if magic == b"SQLite format 3\x00":
        streams, active_pcbs = _sqlite_streams(source)
        source_format = "easyeda-pro-v3-sqlite"
    elif zipfile.is_zipfile(source):
        streams = _zip_streams(source)
        source_format = "easyeda-pro-v3-archive"
    else:
        raise InventoryError("Expected a saved EasyEDA Pro eprj2 database or V3 epro2 archive")
    documents = materialize(streams)
    boards = []
    for document_id, document in documents.items():
        if document.doc_type != "PCB" or (
            active_pcbs is not None and document_id not in active_pcbs
        ):
            continue
        if any(True for _ in _active_items(document, "DELETE_DOC")):
            continue
        boards.append(_board_inventory(document_id, document, documents))
    if not boards:
        raise InventoryError("No active, readable PCB exists in the saved project")
    after = hashlib.sha256(source.read_bytes()).hexdigest()
    if before != after:
        raise InventoryError("The project changed during extraction; save and run again")
    return {
        "schema_version": 1,
        "inventory_only": True,
        "source": {"file": source.name, "sha256": before, "format": source_format},
        "boards": sorted(boards, key=lambda board: board["name"]),
        "warnings": [
            "Connectivity inventory only: no geometry translation, DRC, electrical validation "
            "or SIwave solve has been performed",
            "Reads the saved file, not unsaved editor memory; account tables and edit-user "
            "metadata are excluded",
        ],
    }


def write_csv(result: dict[str, Any], output_dir: Path) -> None:
    """Write simple lookup tables without duplicating private project metadata."""
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "nets.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["board", "net", "connected_pads"])
        for board in result["boards"]:
            writer.writerows(
                (board["name"], net["name"], len(net["pins"])) for net in board["nets"]
            )
    with (output_dir / "pins.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["board", "component", "pin", "net", "pad_id"])
        for board in result["boards"]:
            for component in board["components"]:
                writer.writerows(
                    (
                        board["name"],
                        component["reference"],
                        pin["number"],
                        pin["net"],
                        pin["pad_id"],
                    )
                    for pin in component["pins"]
                )
    with (output_dir / "layers.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["board", "layer_id", "layer_name", "layer_type", "enabled"])
        for board in result["boards"]:
            writer.writerows(
                (board["name"], layer["id"], layer["name"], layer["type"], layer["enabled"])
                for layer in board["layers"]
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Saved eprj2 or V3 epro2 archive")
    parser.add_argument("--output", type=Path, required=True, help="Allowlisted inventory JSON")
    parser.add_argument(
        "--csv-dir", type=Path, help="Also write nets.csv, pins.csv and layers.csv"
    )
    args = parser.parse_args(argv)
    if args.project.resolve() == args.output.resolve():
        parser.error("Output must not overwrite the native project")
    try:
        result = inventory(args.project)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        if args.csv_dir:
            write_csv(result, args.csv_dir)
    except (InventoryError, OSError) as error:
        print(f"Inventory failed: {error}", file=sys.stderr)
        return 2
    for board in result["boards"]:
        print(
            f"{board['name']}: {len(board['net_names'])} nets, "
            f"{len(board['components'])} components"
        )
    print(f"Saved inventory: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
