"""Tests for saved-state selection, deletion handling and private-data exclusion."""

import base64
import gzip
import hashlib
import json
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path

from easyeda_inventory import InventoryError, inventory, materialize, write_csv

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
except ImportError:
    AESGCM = None


def record(tag, record_id=None, payload=None, ticket=1):
    header = {"type": tag, "ticket": ticket}
    if record_id is not None:
        header["id"] = record_id
    return json.dumps(header) + "||" + json.dumps(payload) + "|\n"


def header(document="pcb", client="b", doc_type="PCB"):
    return record(
        "DOCHEAD",
        payload={
            "uuid": document,
            "client": client,
            "docType": doc_type,
            "user": {"password": "DO-NOT-EXPORT-HEADER-SECRET"},
        },
    )


def board_records(name="LV_RUN_RAW"):
    return "".join(
        [
            header(),
            record("META", '["META"]', {"title": "Test PCB"}),
            record("COMPONENT", "part", {"layerId": 1}),
            record(
                "ATTR",
                "reference",
                {"parentId": "part", "key": "Designator", "value": "U1"},
            ),
            record("NET", json.dumps(["NET", name], separators=(",", ":")), {}),
            record(
                "PAD_NET",
                '["PAD_NET","part","9","pad"]',
                {"padNet": name},
            ),
            record(
                "LAYER",
                '["LAYER",1]',
                {"layerId": 1, "layerType": "TOP", "layerName": "Top", "use": True},
            ),
            record(
                "LAYER_PHYS",
                '["LAYER_PHYS",361]',
                {"material": "FR4", "thickness": 4.2, "permittivity": 0, "zIndex": 2},
            ),
        ]
    )


def create_database(path, streams):
    """The last tuple may be an unreachable saved branch that must be ignored."""
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        CREATE TABLE projects(branch_uuid TEXT);
        CREATE TABLE branches(uuid TEXT, history_uuid TEXT);
        CREATE TABLE history_data(id INTEGER, uuid TEXT, history_uuid TEXT, dataStr TEXT);
        CREATE TABLE project_structures(id INTEGER, branch_uuid TEXT, structure TEXT);
        CREATE TABLE users(password TEXT);
        CREATE TABLE documents(dataStr TEXT);
        CREATE TABLE project_history_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
            (uuid TEXT, parent TEXT, key TEXT);
        """
    )
    connection.execute("INSERT INTO projects VALUES (?)", ("a" * 32,))
    connection.execute("INSERT INTO branches VALUES (?,?)", ("a" * 32, "h2"))
    connection.execute("INSERT INTO users VALUES (?)", ("DO-NOT-EXPORT-ACCOUNT-SECRET",))
    connection.execute("INSERT INTO documents VALUES (?)", (board_records("STALE_BASELINE"),))
    connection.execute(
        "INSERT INTO project_structures VALUES (1,?,?)",
        ("a" * 32, json.dumps({"pcbs": {"pcb": {}}})),
    )
    key = bytes(range(16))
    for index, (history_id, parent, stream) in enumerate(streams, 1):
        connection.execute(
            "INSERT INTO project_history_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa VALUES (?,?,?)",
            (history_id, parent, key.hex()),
        )
        record_id = f"{index:032x}"
        ciphertext = AESGCM(key).encrypt(
            bytes.fromhex(record_id), gzip.compress(stream.encode()), None
        )
        connection.execute(
            "INSERT INTO history_data VALUES (?,?,?,?)",
            (index, record_id, history_id, base64.b64encode(ciphertext).decode()),
        )
    connection.commit()
    connection.close()


class InventoryTests(unittest.TestCase):
    def test_documents_do_not_collide_and_concurrent_clients_have_defined_precedence(self):
        streams = [
            header("pcb-a", "z") + record("NET", '["NET","A"]', {"value": "z"}, 8),
            header("pcb-a", "a") + record("NET", '["NET","A"]', {"value": "a"}, 8),
            header("pcb-b", "z") + record("NET", '["NET","A"]', {"value": "other"}, 8),
        ]
        docs = materialize(streams)
        self.assertEqual(docs["pcb-a"].records[("NET", '["NET","A"]')][2]["value"], "a")
        self.assertEqual(docs["pcb-b"].records[("NET", '["NET","A"]')][2]["value"], "other")

    def test_multiple_document_sections_in_one_history_blob(self):
        docs = materialize(
            [
                header("library", doc_type="FOOTPRINT")
                + record("ATTR", "same-id", {"value": "library"})
                + header("pcb")
                + record("ATTR", "same-id", {"value": "board"})
            ]
        )
        self.assertEqual(docs["library"].records[("ATTR", "same-id")][2]["value"], "library")
        self.assertEqual(docs["pcb"].records[("ATTR", "same-id")][2]["value"], "board")

    def test_empty_deletion_and_same_client_conflicts(self):
        docs = materialize(
            [header() + record("NET", "net", {}, 1) + '{"type":"NET","id":"net","ticket":2}|||\n']
        )
        self.assertEqual(docs["pcb"].records[("NET", "net")][2], "")
        with self.assertRaisesRegex(InventoryError, "Conflicting same-ticket"):
            materialize(
                [header() + record("NET", "net", {"x": 1}) + record("NET", "net", {"x": 2})]
            )

    @unittest.skipIf(AESGCM is None, "cryptography is required for encrypted SQLite fixtures")
    def test_current_saved_branch_excludes_baseline_other_branches_and_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "board.eprj2"
            deleted = header() + record("NET", '["NET","OLD"]', "", 2)
            changed = header() + record(
                "PAD_NET", '["PAD_NET","part","9","pad"]', {"padNet": "NEW"}, 2
            )
            added = record("NET", '["NET","NEW"]', {}, 2)
            create_database(
                path,
                [
                    ("h1", None, board_records("OLD")),
                    ("h2", "h1", deleted + changed + added),
                    ("unreachable", "h1", board_records("OTHER_BRANCH")),
                ],
            )
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            result = inventory(path)
            board = result["boards"][0]
            self.assertEqual(board["net_names"], ["NEW"])
            self.assertEqual(board["nets"][0]["pins"][0]["component"], "U1")
            self.assertEqual(board["components"][0]["pins"][0]["net"], "NEW")
            encoded = json.dumps(result)
            self.assertNotIn("DO-NOT-EXPORT", encoded)
            self.assertNotIn("STALE_BASELINE", encoded)
            self.assertNotIn("OTHER_BRANCH", encoded)
            self.assertEqual(before, hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertIn("lack valid permittivity", board["warnings"][0])
            csv_dir = Path(directory) / "csv"
            write_csv(result, csv_dir)
            self.assertIn("U1,9,NEW", (csv_dir / "pins.csv").read_text())

    @unittest.skipIf(AESGCM is None, "cryptography is required for encrypted SQLite fixtures")
    def test_missing_head_never_falls_back_to_stale_documents(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "board.eprj2"
            create_database(path, [("h1", None, board_records())])
            with self.assertRaisesRegex(InventoryError, "Broken or cyclic"):
                inventory(path)

    def test_zip_does_not_extract_paths_or_export_account_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "board.epro2"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("pcbs/board.epcb", board_records())
                archive.writestr("../../account.json", '{"password":"DO-NOT-EXPORT"}')
            result = inventory(path)
            self.assertEqual(result["boards"][0]["net_names"], ["LV_RUN_RAW"])
            self.assertNotIn("DO-NOT-EXPORT", json.dumps(result))
            self.assertFalse((Path(directory) / "account.json").exists())


if __name__ == "__main__":
    unittest.main()
