"""Publish an EasyEDA SQLite snapshot without its cached account password.

The source is opened read-only and is never modified. This deliberately removes
only the identified ``users.password`` field; it is not a general-purpose secret
scanner. All other table contents and the database schema must remain unchanged.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class SnapshotError(ValueError):
    """The project could not be copied and verified safely."""


def _quote_identifier(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _encode_value(value: Any) -> list[Any]:
    if value is None:
        return ["null"]
    if isinstance(value, bytes):
        return ["blob", value.hex()]
    if isinstance(value, str):
        return ["text", value]
    if isinstance(value, int):
        return ["integer", str(value)]
    if isinstance(value, float):
        return ["real", value.hex()]
    raise SnapshotError("An unsupported SQLite value type was found.")


def _table_summaries(connection: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    tables = connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
    ).fetchall()
    result = {}
    for (name,) in tables:
        columns = [
            row[1] for row in connection.execute(f"PRAGMA table_info({_quote_identifier(name)})")
        ]
        retained = [column for column in columns if not (name == "users" and column == "password")]
        # No reliance on implicit rowids: VACUUM can change them. Sorting encoded
        # rows also supports WITHOUT ROWID tables and retains duplicate counts.
        selection = ", ".join(_quote_identifier(column) for column in retained)
        if not selection:
            selection = "1"
        rows = connection.execute(f"SELECT {selection} FROM {_quote_identifier(name)}")
        encoded_rows = sorted(
            json.dumps([_encode_value(value) for value in row], ensure_ascii=True).encode("ascii")
            for row in rows
        )
        digest = hashlib.sha256()
        for encoded in encoded_rows:
            digest.update(len(encoded).to_bytes(8, "big"))
            digest.update(encoded)
        result[name] = {
            "row_count": len(encoded_rows),
            "columns": retained,
            "logical_sha256": digest.hexdigest(),
        }
    return result


def _schema_digest(connection: sqlite3.Connection) -> str:
    schema = connection.execute(
        "SELECT type, name, tbl_name, sql FROM sqlite_master ORDER BY type, name"
    ).fetchall()
    return hashlib.sha256(json.dumps(schema, ensure_ascii=True).encode("ascii")).hexdigest()


def _credential_values(connection: sqlite3.Connection) -> list[bytes]:
    columns = [row[1] for row in connection.execute('PRAGMA table_info("users")')]
    if "password" not in columns:
        raise SnapshotError("Expected EasyEDA users.password column was not found.")
    values = []
    for (value,) in connection.execute('SELECT "password" FROM "users"'):
        if value in (None, "", b""):
            continue
        if isinstance(value, str):
            values.append(value.encode("utf-8"))
        elif isinstance(value, bytes):
            values.append(value)
        else:
            raise SnapshotError("The cached password has an unsupported SQLite type.")
    return values


def _metadata_placeholder_verified(connection: sqlite3.Connection) -> bool:
    """Recognize an explicitly allowed export placeholder, without logging it.

    It must be the same literal in all three account fields and occur in an
    attribute key. An actual duplicated token in a design value does not qualify.
    Callers still have to opt into this exception; it is never inferred silently.
    """
    user_columns = {row[1] for row in connection.execute('PRAGMA table_info("users")')}
    attribute_columns = {row[1] for row in connection.execute('PRAGMA table_info("attributes")')}
    if not {"username", "nickname", "password"} <= user_columns:
        return False
    if "key" not in attribute_columns:
        return False
    passwords = connection.execute(
        'SELECT "password", "username", "nickname" FROM "users" '
        'WHERE "password" IS NOT NULL AND length("password") > 0'
    ).fetchall()
    if not passwords:
        return False
    for password, username, nickname in passwords:
        if not isinstance(password, str) or password != username or password != nickname:
            return False
        found = connection.execute(
            'SELECT 1 FROM "attributes" WHERE instr("key", ?) > 0 LIMIT 1', (password,)
        ).fetchone()
        if found is None:
            return False
    return True


def snapshot_project(
    source: str | Path,
    destination: str | Path,
    *,
    allow_metadata_placeholder: bool = False,
) -> dict[str, Any]:
    """Create a new credential-cleared copy and return its verification manifest.

    ``destination`` must not exist. On verification failure, only the newly
    created destination file is removed. Neither the source nor any existing
    destination is modified. The returned manifest never contains credentials.
    """
    source = Path(source).resolve(strict=True)
    destination = Path(destination).absolute()
    if destination.is_symlink():
        raise FileExistsError(f"Destination is an existing symlink: {destination}")
    destination = destination.resolve()
    if not source.is_file():
        raise SnapshotError("Source must be a saved SQLite project file.")
    if source == destination:
        raise SnapshotError("Source and destination must be different files.")
    if destination.exists():
        raise FileExistsError(f"Destination already exists: {destination}")
    if source.read_bytes()[:16] != b"SQLite format 3\x00":
        raise SnapshotError("Source is not a SQLite EasyEDA project.")

    source_hash = _sha256_file(source)
    destination.parent.mkdir(parents=True, exist_ok=True)
    created = False
    try:
        # Exclusive creation protects existing files, including a destination
        # created by another process between validation and this operation.
        descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.close(descriptor)
        created = True
        source_uri = source.as_uri() + "?mode=ro"
        with closing(sqlite3.connect(source_uri, uri=True)) as original:
            original.execute("PRAGMA query_only = ON")
            original.execute("BEGIN")
            credentials = _credential_values(original)
            placeholder_verified = allow_metadata_placeholder and _metadata_placeholder_verified(
                original
            )
            source_schema = _schema_digest(original)
            source_tables = _table_summaries(original)
            with closing(sqlite3.connect(destination)) as copied:
                original.backup(copied)
                copied.execute("PRAGMA secure_delete = ON")
                copied.execute('UPDATE "users" SET "password" = ?', ("",))
                copied.commit()
                copied.execute("VACUUM")
                if copied.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise SnapshotError("Copied database failed its integrity check.")
                if _schema_digest(copied) != source_schema:
                    raise SnapshotError("Snapshot unexpectedly changed the database schema.")
                if _table_summaries(copied) != source_tables:
                    raise SnapshotError("Snapshot unexpectedly changed other project contents.")
                if _credential_values(copied):
                    raise SnapshotError("Snapshot still contains a cached account password.")
            original.rollback()

        if _sha256_file(source) != source_hash:
            raise SnapshotError("Source changed during the snapshot; save and retry.")
        payload = destination.read_bytes()
        credential_bytes_absent = not any(credential in payload for credential in credentials)
        if not credential_bytes_absent and not placeholder_verified:
            raise SnapshotError("Cached credential bytes remain in the snapshot; not publishable.")
        return {
            "schema_version": 1,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "source": {
                "name": source.name,
                "sha256": source_hash,
                "size_bytes": source.stat().st_size,
            },
            "snapshot": {
                "name": destination.name,
                "sha256": hashlib.sha256(payload).hexdigest(),
                "size_bytes": len(payload),
            },
            "sanitization": {
                "cleared_columns": ["users.password"],
                "nonempty_credentials_removed": len(credentials),
                "original_credential_bytes_absent": credential_bytes_absent,
                "metadata_placeholder_exception_verified": placeholder_verified,
                "password_field_empty": True,
                "other_contents_verified_unchanged": True,
                "scope": "Known cached password only; other user metadata is preserved.",
            },
            "schema_sha256": source_schema,
            "tables": source_tables,
        }
    except BaseException:
        if created:
            destination.unlink(missing_ok=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--manifest", type=Path, help="Write a new verification JSON file.")
    parser.add_argument(
        "--allow-metadata-placeholder",
        action="store_true",
        help=(
            "Allow the same export-placeholder text to remain in ordinary metadata, "
            "only when password=username=nickname and it occurs in an attribute key."
        ),
    )
    arguments = parser.parse_args()
    if arguments.manifest and arguments.manifest.exists():
        parser.error("Manifest already exists; choose a new path.")
    try:
        manifest = snapshot_project(
            arguments.source,
            arguments.destination,
            allow_metadata_placeholder=arguments.allow_metadata_placeholder,
        )
        text = json.dumps(manifest, indent=2) + "\n"
        if arguments.manifest:
            arguments.manifest.parent.mkdir(parents=True, exist_ok=True)
            with arguments.manifest.open("x", encoding="utf-8") as stream:
                stream.write(text)
        print(text, end="")
        return 0
    except (OSError, sqlite3.Error, SnapshotError) as error:
        # Do not expose SQL rows or exception values containing credentials.
        print(f"Snapshot failed: {type(error).__name__}. No source changes were made.")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
