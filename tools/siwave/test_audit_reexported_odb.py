"""Regression guards for drawing electrical-identity conclusions from archives."""

import io
import tarfile
import tempfile
import unittest
from pathlib import Path

import audit_reexported_odb as audit


class ExportComparisonTests(unittest.TestCase):
    def archive(self, entries):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path = Path(temporary.name) / "export.tgz"
        with tarfile.open(path, "w:gz") as stream:
            for name, content in entries:
                member = tarfile.TarInfo(name)
                member.size = len(content)
                stream.addfile(member, io.BytesIO(content))
        return path

    def test_metadata_changes_do_not_hide_added_or_removed_copper(self):
        left = {"info": {"sha256": "old"}, "copper-a": {"sha256": "a"}}
        right = {"info": {"sha256": "new"}, "copper-b": {"sha256": "b"}}
        result = audit.compare_members(left, right)
        self.assertEqual(result["changed_regular_members"], ["info"])
        self.assertEqual(result["added_regular_members"], ["copper-b"])
        self.assertEqual(result["removed_regular_members"], ["copper-a"])

    def test_byte_change_is_reported_even_at_equal_size(self):
        path_a = self.archive([("job/steps/pcb/layers/top/features", b"P 1 2")])
        path_b = self.archive([("job/steps/pcb/layers/top/features", b"P 1 3")])
        left, _, _ = audit.read_members(path_a)
        right, _, _ = audit.read_members(path_b)
        self.assertEqual(
            audit.compare_members(left, right)["changed_regular_members"],
            ["job/steps/pcb/layers/top/features"],
        )

    def test_duplicate_member_cannot_mask_electrical_difference(self):
        path = self.archive([("features", b"before"), ("features", b"after")])
        with self.assertRaisesRegex(ValueError, "Duplicate regular archive member"):
            audit.read_members(path)

    def test_account_metadata_is_not_retained(self):
        path = self.archive(
            [(audit.INFO, b"ODB_SOURCE=EasyEDA Pro\r\nSAVE_USER=private\r\nJOB_NAME=test\r\n")]
        )
        _, metadata, _ = audit.read_members(path)
        self.assertEqual(metadata, {"ODB_SOURCE": "EasyEDA Pro", "JOB_NAME": "test"})


if __name__ == "__main__":
    unittest.main()
