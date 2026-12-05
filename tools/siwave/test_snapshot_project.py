"""Checks for preserving native design data while removing cached credentials."""

import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from snapshot_project import SnapshotError, snapshot_project


class SnapshotProjectTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.folder = Path(self.temporary.name)
        self.source = self.folder / "source.eprj2"
        self.destination = self.folder / "snapshot.eprj2"
        self.credential = "FAKE-ACCOUNT-CREDENTIAL-9f4720fd-not-for-publication"
        with closing(sqlite3.connect(self.source)) as connection, connection:
            connection.executescript(
                "CREATE TABLE users(uuid TEXT PRIMARY KEY, username TEXT, password TEXT);"
                "CREATE TABLE documents(uuid TEXT PRIMARY KEY, data BLOB);"
                "CREATE TABLE nets(name TEXT, value REAL);"
                'CREATE TABLE "odd table"("odd column" TEXT);'
                "CREATE INDEX document_id ON documents(uuid);"
            )
            connection.execute(
                "INSERT INTO users VALUES (?, ?, ?)", ("user-1", "designer", self.credential)
            )
            connection.execute(
                "INSERT INTO documents VALUES (?, ?)", ("board-1", b"PCB geometry\x00\xff")
            )
            connection.executemany(
                "INSERT INTO nets VALUES (?, ?)", [("LV_RUN_RAW", 12.0), ("GND", 0.0)]
            )
            connection.execute('INSERT INTO "odd table" VALUES (?)', ("quoted identifier",))

    def test_clear_password_preserve_design_and_original_bytes(self):
        before = self.source.read_bytes()
        manifest = snapshot_project(self.source, self.destination)

        self.assertEqual(before, self.source.read_bytes())
        self.assertNotIn(self.credential.encode(), self.destination.read_bytes())
        self.assertNotIn(self.credential, json.dumps(manifest))
        with closing(sqlite3.connect(self.destination)) as connection:
            self.assertEqual(
                connection.execute("SELECT * FROM users").fetchall(),
                [("user-1", "designer", "")],
            )
            self.assertEqual(
                connection.execute("SELECT * FROM documents").fetchall(),
                [("board-1", b"PCB geometry\x00\xff")],
            )
            self.assertEqual(
                connection.execute("SELECT * FROM nets").fetchall(),
                [("LV_RUN_RAW", 12.0), ("GND", 0.0)],
            )
            self.assertEqual(connection.execute("PRAGMA freelist_count").fetchone()[0], 0)
        self.assertTrue(manifest["sanitization"]["other_contents_verified_unchanged"])
        self.assertEqual(manifest["sanitization"]["nonempty_credentials_removed"], 1)
        self.assertEqual(manifest["tables"]["documents"]["row_count"], 1)

    def test_reject_same_path(self):
        before = self.source.read_bytes()
        with self.assertRaises(SnapshotError):
            snapshot_project(self.source, self.source)
        self.assertEqual(before, self.source.read_bytes())

    def test_reject_existing_destination(self):
        self.destination.write_bytes(b"existing user file")
        with self.assertRaises(FileExistsError):
            snapshot_project(self.source, self.destination)
        self.assertEqual(self.destination.read_bytes(), b"existing user file")

    def test_reject_non_sqlite_input(self):
        self.source.write_bytes(b"not a sqlite project")
        with self.assertRaises(SnapshotError):
            snapshot_project(self.source, self.destination)
        self.assertFalse(self.destination.exists())

    def test_fail_if_credential_is_duplicated_in_design_data(self):
        with closing(sqlite3.connect(self.source)) as connection, connection:
            connection.execute("INSERT INTO nets VALUES (?, ?)", (self.credential, 0.0))
        before = self.source.read_bytes()
        with self.assertRaisesRegex(SnapshotError, "credential bytes remain"):
            snapshot_project(self.source, self.destination)
        self.assertFalse(self.destination.exists())
        self.assertEqual(self.source.read_bytes(), before)

    def test_fail_if_update_trigger_changes_design(self):
        with closing(sqlite3.connect(self.source)) as connection, connection:
            connection.executescript(
                "CREATE TRIGGER malicious_trigger AFTER UPDATE OF password ON users "
                "BEGIN UPDATE nets SET value = 999; END;"
            )
        before = self.source.read_bytes()
        with self.assertRaisesRegex(SnapshotError, "other project contents"):
            snapshot_project(self.source, self.destination)
        self.assertFalse(self.destination.exists())
        self.assertEqual(self.source.read_bytes(), before)

    def test_missing_password_column_is_rejected(self):
        with closing(sqlite3.connect(self.source)) as connection, connection:
            connection.execute("DROP TABLE users")
        with self.assertRaisesRegex(SnapshotError, "users.password"):
            snapshot_project(self.source, self.destination)
        self.assertFalse(self.destination.exists())

    def test_explicit_metadata_placeholder_preserves_design_word(self):
        with closing(sqlite3.connect(self.source)) as connection, connection:
            connection.execute("ALTER TABLE users ADD COLUMN nickname TEXT")
            connection.execute("CREATE TABLE attributes(key TEXT, value TEXT)")
            connection.execute("INSERT INTO attributes VALUES (?, ?)", ("Name", "Name"))
            connection.execute(
                "UPDATE users SET username = ?, nickname = ?, password = ?",
                ("Name", "Name", "Name"),
            )
        with self.assertRaises(SnapshotError):
            snapshot_project(self.source, self.destination)
        manifest = snapshot_project(self.source, self.destination, allow_metadata_placeholder=True)
        self.assertFalse(manifest["sanitization"]["original_credential_bytes_absent"])
        self.assertTrue(manifest["sanitization"]["metadata_placeholder_exception_verified"])
        self.assertTrue(manifest["sanitization"]["password_field_empty"])
        with closing(sqlite3.connect(self.destination)) as connection:
            self.assertEqual(
                connection.execute("SELECT * FROM attributes").fetchall(),
                [("Name", "Name")],
            )

    def test_placeholder_option_does_not_allow_arbitrary_duplicated_token(self):
        with closing(sqlite3.connect(self.source)) as connection, connection:
            connection.execute("INSERT INTO nets VALUES (?, ?)", (self.credential, 0.0))
        with self.assertRaises(SnapshotError):
            snapshot_project(self.source, self.destination, allow_metadata_placeholder=True)
        self.assertFalse(self.destination.exists())


if __name__ == "__main__":
    unittest.main()
