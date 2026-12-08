"""Validate source-preserving Dec8 membership/unit qualification boundaries."""

import json
import unittest
from unittest import mock

import qualify_odb_20261208_0215 as q


class QualificationTests(unittest.TestCase):
    def test_current_raw_and_private_saved_snapshot_are_pinned(self):
        if not q.SNAPSHOT.exists():
            self.skipTest("Private source qualification snapshot is not distributed")
        self.assertEqual(q.membership.digest(q.SOURCE), q.ODB_SHA256)
        self.assertEqual(q.membership.digest(q.SNAPSHOT), q.CAD_SHA256)
        proof = json.loads(q.QUALIFIED_MANIFEST.read_text())
        self.assertEqual(
            [x["changed_coordinate_count"] for x in proof["surface_matches"]], [0, 0, 0]
        )
        self.assertEqual(
            [x["vertices_including_closure"] for x in proof["surface_matches"]], [26, 9, 12]
        )

    def test_source_change_rejects_before_cad_decode_or_output(self):
        with (
            mock.patch.object(q.membership, "digest", return_value="0" * 64),
            mock.patch.object(q.membership, "read_archive") as read,
        ):
            with self.assertRaisesRegex(ValueError, "raw ODB changed"):
                q.qualify_inputs()
            read.assert_not_called()

    def test_exact_member_changes_and_unique_copper_owners(self):
        if not all(p.exists() for p in (q.SOURCE, q.QUALIFIED, q.COMPATIBLE)):
            self.skipTest("Source qualification archive fixtures are unavailable")
        _, raw = q.membership.read_archive(q.SOURCE)
        _, qualified = q.membership.read_archive(q.QUALIFIED)
        _, compat = q.membership.read_archive(q.COMPATIBLE)
        self.assertEqual(set(raw), set(qualified))
        self.assertEqual(set(raw), set(compat))
        self.assertEqual([k for k in raw if raw[k] != qualified[k]], [q.membership.EDA])
        changed = [k for k in qualified if qualified[k] != compat[k]]
        self.assertEqual(
            set(changed), {"job/steps/pcb/layers/" + c + "/attrlist" for c in q.membership.CU}
        )
        q.check_ownership()
        for c in q.membership.CU:
            name = "job/steps/pcb/layers/" + c + "/features"
            self.assertEqual(raw[name], compat[name])

    def test_main_refuses_existing_derivative_before_any_write(self):
        with mock.patch.object(q, "qualify_inputs") as qualify:
            with self.assertRaisesRegex(ValueError, "existing Dec8 output"):
                q.main()
            qualify.assert_not_called()


if __name__ == "__main__":
    unittest.main()
