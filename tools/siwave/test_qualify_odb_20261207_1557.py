"""Pinned re-export guards; fixtures do not establish native import correctness."""

import unittest
from unittest.mock import patch

import qualify_odb_20261207_1557 as job


def matches(changed=0):
    return [
        {"vertices_including_closure": count, "changed_coordinate_count": changed}
        for count in (26, 9, 12)
    ]


def miniature_archive(owner="LV_RUN_RAW", duplicate=False):
    eda = ["LYR " + " ".join(job.membership.CU), "NET " + owner, "SNT PLN S C 0"]
    data = {}
    for layer_id, layer in enumerate(job.membership.CU):
        count = 3 if layer_id == 0 else 1
        data["job/steps/pcb/layers/" + layer + "/features"] = ("S P 0\n" * count).encode()
        eda += ["FID C %d %d" % (layer_id, fid) for fid in range(count)]
    if duplicate:
        eda += ["NET ANOTHER_NET", "SNT PLN S C 0", "FID C 0 0"]
    data[job.membership.EDA] = ("\n".join(eda) + "\n").encode()
    return [], data


class Qualification1557Tests(unittest.TestCase):
    def test_uses_new_pinned_pair_and_exclusive_new_names(self):
        self.assertEqual(
            job.ODB_SHA256, "0e2dc43c90338ca04d2399c10538eb9e6928f913ef61ae4a39ded27dca2ee208"
        )
        self.assertEqual(
            job.CAD_SHA256, "b54efa126e952547669603cf462e88872a193ddbae7a431e7a5a1c1caeecf7aa"
        )
        paths = (
            job.SOURCE,
            job.CAD,
            job.QUALIFIED,
            job.QUALIFIED_MANIFEST,
            job.COMPATIBLE,
            job.COMPATIBLE_MANIFEST,
        )
        self.assertEqual(len(set(paths)), len(paths))
        self.assertTrue(all("-1557." in path.name for path in paths[2:]))

    def test_wrong_source_or_cad_hash_rejected_before_archive_read(self):
        for hashes in (("wrong",), (job.ODB_SHA256, "wrong")):
            with self.subTest(hashes=hashes):
                with patch.object(job.membership, "digest", side_effect=hashes):
                    with patch.object(job.membership, "read_archive") as read:
                        with self.assertRaisesRegex(ValueError, "hash changed"):
                            job.qualify_inputs()
                        read.assert_not_called()

    def test_only_exact_contours_accepted_for_this_updated_pair(self):
        for changed in (0, 1):
            with self.subTest(changed=changed):
                with patch.object(
                    job.membership, "digest", side_effect=(job.ODB_SHA256, job.CAD_SHA256)
                ):
                    with patch.object(job.membership, "read_archive", return_value=([], {})):
                        with patch.object(
                            job.membership, "qualify", return_value=(matches(changed), 3)
                        ):
                            if changed:
                                with self.assertRaisesRegex(ValueError, "three exact"):
                                    job.qualify_inputs()
                            else:
                                self.assertEqual(job.qualify_inputs(), (matches(), 3))

    def test_restored_ownership_requires_correct_net_and_single_owner(self):
        for owner, duplicate in (
            ("LV_RUN_RAW", False),
            ("WRONG_NET", False),
            ("LV_RUN_RAW", True),
        ):
            with self.subTest(owner=owner, duplicate=duplicate):
                with patch.object(
                    job.membership,
                    "read_archive",
                    return_value=miniature_archive(owner, duplicate),
                ):
                    if owner == "LV_RUN_RAW" and not duplicate:
                        job.check_restored_ownership()
                    else:
                        with self.assertRaises(ValueError):
                            job.check_restored_ownership()


if __name__ == "__main__":
    unittest.main()
