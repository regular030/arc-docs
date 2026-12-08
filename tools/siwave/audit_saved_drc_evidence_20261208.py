"""Read-only search for persisted DRC/unrouted evidence in pinned saved CAD.

Outputs only document types, record tags, schema names and matching property
paths/types. No account fields, document identifiers or history keys are emitted.
Absence of a saved result is not proof that interactive DRC has never run.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sqlite3

import easyeda_inventory as inventory

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hardware/motherboard/easyeda/ARC Motherboard.eprj2"
EXPECTED = "078496bae71a983015f252ce203d78ac7e586e66020c46fb93c35c5aa8c5058d"
OUT = ROOT / "hardware/motherboard/simulation/saved-cad-drc-evidence-screen-2026-12-08.json"
PATTERN = re.compile(r"drc|unrout|air.?wire|r[ae]t.?line|connectivity|check.?result|violation|error|last.?check", re.I)


def digest():
    return hashlib.sha256(SOURCE.read_bytes()).hexdigest()


def property_hits(value, path=""):
    if isinstance(value, dict):
        for key, child in value.items():
            # Only schema/property names are retained, never arbitrary values.
            current = path + "." + str(key) if path else str(key)
            if PATTERN.search(str(key)):
                yield current, type(child).__name__
            yield from property_hits(child, current)
    elif isinstance(value, list):
        for child in value:
            yield from property_hits(child, path + "[]")
    elif isinstance(value, str) and value.lstrip().startswith(("{", "[")):
        try:
            decoded = json.loads(value)
        except ValueError:
            return
        yield from property_hits(decoded, path + ".<json>")


def main():
    assert digest() == EXPECTED, "Saved source changed"
    streams, active = inventory._sqlite_streams(SOURCE)
    documents = inventory.materialize(streams)
    assert len(active) == 1
    pcb = documents[next(iter(active))]
    tag_counts = Counter(tag for (tag, _), (_, _, payload) in pcb.records.items() if isinstance(payload, dict))
    hits = Counter()
    non_pcb_hits = Counter()
    all_record_type_hits = Counter()
    for doc in documents.values():
        for (tag, _), (_, _, payload) in doc.records.items():
            if not isinstance(payload, dict) or tag in {"DOCHEAD", "EDIT_HEAD"}:
                continue
            if PATTERN.search(tag):
                all_record_type_hits[(doc.doc_type, tag)] += 1
            if doc is pcb:
                for path, kind in property_hits(payload):
                    hits[(tag, path, kind)] += 1
            elif doc.doc_type in {"BOARD", "CONFIG", "SCH", "SCH_PAGE"}:
                for path, kind in property_hits(payload):
                    non_pcb_hits[(doc.doc_type, tag, path, kind)] += 1
    connection = sqlite3.connect(SOURCE.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        connection.execute("PRAGMA query_only=ON")
        connection.execute("BEGIN")
        table_names = [row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        schema_matches = []
        for table in table_names:
            # SQLite schema identifiers are quoted, never used as executable input.
            columns = [row[1] for row in connection.execute('PRAGMA table_info("' + table.replace('"', '""') + '")')]
            safe_table = "project_history_*" if re.fullmatch(r"project_history_[0-9a-fA-F]{32}", table) else table
            matching_columns = [column for column in columns if PATTERN.search(column)]
            if PATTERN.search(table) or matching_columns:
                schema_matches.append({"table": safe_table, "matching_columns": matching_columns})
    finally:
        connection.close()
    assert digest() == EXPECTED, "Saved source changed during read"
    result = {
        "recorded_on": "2026-12-08",
        "saved_cad_sha256": EXPECTED,
        "source_preserved": True,
        "read_only": True,
        "native_drc_ran_by_this_audit": False,
        "board_pass": False,
        "document_types": dict(sorted(Counter(d.doc_type for d in documents.values()).items())),
        "active_pcb_record_type_counts": dict(sorted(tag_counts.items())),
        "drc_unrouted_named_record_types_all_documents": [
            {"document_type": doc_type, "record_type": tag, "count": count}
            for (doc_type, tag), count in sorted(all_record_type_hits.items())
        ],
        "drc_unrouted_schema_matches": schema_matches,
        "active_pcb_matching_property_paths": [
            {"record_type": tag, "path": path, "value_type": kind, "count": count}
            for (tag, path, kind), count in sorted(hits.items())
        ],
        "other_design_document_matching_property_paths": [
            {"document_type": doc_type, "record_type": tag, "path": path, "value_type": kind, "count": count}
            for (doc_type, tag, path, kind), count in sorted(non_pcb_hits.items())
        ],
        "active_NET_retLine_boolean_distribution": dict(Counter(str(payload["retLine"]) for _, payload in inventory._active_items(pcb, "NET") if "retLine" in payload)),
        "persisted_authoritative_drc_or_unrouted_result_identified": False,
        "conclusion": "No persisted authoritative native DRC pass, violation result set or unrouted count was identified. Matched rule/preferences and per-net retLine display settings are not check results. This does not prove that interactive DRC has never run; a current native result/export is still needed for board-wide release.",
        "excluded": "Account/user metadata, history/document identifiers, arbitrary record values and project contents are not emitted.",
    }
    with OUT.open("w", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2); handle.write("\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
