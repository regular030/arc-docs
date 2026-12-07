"""Conservation and refusal checks for the isolated import experiment."""

import hashlib
import io
import json
import os
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import normalize_odb_for_ansys as adapter


class NormalizerTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="arc-odb-compat-test-")
        resolved = Path(self.directory.name).resolve()
        self.assertEqual(resolved.parent, Path(tempfile.gettempdir()).resolve())
        self.assertTrue(resolved.name.startswith("arc-odb-compat-test-"))
        self.addCleanup(self.directory.cleanup)
        self.base = resolved
        self.source = self.base / "original.tgz"
        self.output = self.base / "ansys-only.tgz"
        self.manifest = self.base / "manifest.json"

    def fixture(self, mutation=None):
        files = {
            name: ("UNITS=MM\r\n.copper_weight = " + value +
                   "\r\n.dielectric_constant = 0\r\n.loss_tangent = 0\r\n").encode()
            for name, value in adapter.EXPECTED_MEMBERS.items()
        }
        for layer, value in enumerate(("0.0993902", "0.5500116", "0.1087882",
                                       "0.5500116", "0.0993902"), 1):
            files[f"job/steps/pcb/layers/dielectric_{layer}/attrlist"] = (
                "UNITS=MM\n.layer_dielectric=" + value +
                "\n.copper_weight=0\n.dielectric_constant=0\n").encode()
        # These independent categories must never change, even when they contain
        # text resembling the target token or arbitrary binary payloads.
        for name in ("eda/data", "layers/top_layer/features", "layers/drill_pth_through/tools",
                     "layers/drill_pth_through/features", "layers/comp_+_top/components",
                     "netlists/cadnet/netlist"):
            files["job/steps/pcb/" + name] = b"UNITS=MM\n.copper_weight=35.0012\n\x00\xff"
        if mutation:
            mutation(files)
        with tarfile.open(self.source, "w:gz") as archive:
            for name, data in files.items():
                member = tarfile.TarInfo(name)
                member.size = len(data)
                member.mode = 0o644
                member.mtime = 12345
                archive.addfile(member, io.BytesIO(data))
        return files

    def run_adapter(self):
        return adapter.normalize_archive(
            self.source, self.output, self.manifest,
            expected_source_sha256=adapter.sha256_file(self.source))

    def test_exactly_six_tokens_change_all_protected_members_survive(self):
        files = self.fixture()
        original = self.source.read_bytes()
        result = self.run_adapter()
        self.assertEqual(self.source.read_bytes(), original)
        with tarfile.open(self.output, "r:gz") as archive:
            for name, before in files.items():
                after = archive.extractfile(name).read()
                if name in adapter.EXPECTED_MEMBERS:
                    numeric = adapter.EXPECTED_MEMBERS[name].encode()
                    # Direct Decimal expectations distinguish outer and inner stock.
                    expected = before.replace(numeric, {
                        b"35.0012": b"0.0350012", b"15.1892": b"0.0151892"}[numeric], 1)
                    self.assertEqual(after, expected)
                else:
                    self.assertEqual(after, before, name)
        self.assertEqual(result["verification"]["changed_member_count"], 6)
        self.assertFalse(result["verification"]["native_import_performed"])
        self.assertIn("NOT FOR FABRICATION", result["warning"])
        self.assertEqual(result["expected_stackup_check"]["intended_native_total_mm"], "1.5383510")
        self.assertEqual(json.loads(self.manifest.read_text())["derivative"]["sha256"],
                         hashlib.sha256(self.output.read_bytes()).hexdigest())

    def test_wrong_source_hash_refused_without_output(self):
        self.fixture()
        with self.assertRaisesRegex(ValueError, "hash"):
            adapter.normalize_archive(self.source, self.output, self.manifest,
                                      expected_source_sha256="0" * 64)
        self.assertFalse(self.output.exists())
        self.assertFalse(self.manifest.exists())

    def test_unknown_copper_value_refused(self):
        self.fixture(lambda files: files.__setitem__(next(iter(adapter.EXPECTED_MEMBERS)),
                                                    b"UNITS=MM\n.copper_weight=70\n"))
        with self.assertRaisesRegex(ValueError, "Unexpected source copper"):
            self.run_adapter()
        self.assertFalse(self.output.exists())

    def test_units_change_refused(self):
        self.fixture(lambda files: files.__setitem__(next(iter(adapter.EXPECTED_MEMBERS)),
                                                    b"UNITS=INCH\n.copper_weight=35.0012\n"))
        with self.assertRaisesRegex(ValueError, "metric"):
            self.run_adapter()
        self.assertFalse(self.output.exists())

    def test_missing_layer_refused(self):
        self.fixture(lambda files: files.pop(next(iter(adapter.EXPECTED_MEMBERS))))
        with self.assertRaisesRegex(ValueError, "six known"):
            self.run_adapter()

    def test_duplicate_attribute_refused(self):
        self.fixture(lambda files: files.__setitem__(next(iter(adapter.EXPECTED_MEMBERS)),
                      b"UNITS=MM\n.copper_weight=35.0012\n.copper_weight=35.0012\n"))
        with self.assertRaisesRegex(ValueError, "one copper attribute"):
            self.run_adapter()

    def test_source_overwrite_refused(self):
        self.fixture()
        with self.assertRaisesRegex(ValueError, "different"):
            adapter.normalize_archive(self.source, self.source, self.manifest)

    def test_existing_output_refused(self):
        self.fixture()
        self.output.write_bytes(b"user-file")
        with self.assertRaisesRegex(ValueError, "overwrite"):
            self.run_adapter()
        self.assertEqual(self.output.read_bytes(), b"user-file")

    def test_reproducible_derivative_bytes(self):
        self.fixture()
        self.run_adapter()
        second = self.base / "second.tgz"
        adapter.normalize_archive(self.source, second, self.base / "second.json",
                                  expected_source_sha256=adapter.sha256_file(self.source))
        self.assertEqual(second.read_bytes(), self.output.read_bytes())

    def test_derivative_cannot_be_scaled_twice_even_if_hash_explicit(self):
        self.fixture()
        self.run_adapter()
        second = self.base / "second.tgz"
        with self.assertRaisesRegex(ValueError, "Unexpected source copper"):
            adapter.normalize_archive(self.output, second, self.base / "second.json",
                                      expected_source_sha256=adapter.sha256_file(self.output))
        self.assertFalse(second.exists())

    def test_unsafe_member_refused_without_extraction(self):
        self.fixture(lambda files: files.__setitem__("../outside", b"do-not-extract"))
        with self.assertRaisesRegex(ValueError, "Unsafe archive"):
            self.run_adapter()
        self.assertFalse(self.output.exists())

    def test_manifest_publication_failure_rolls_back_only_new_derivative(self):
        self.fixture()
        original = self.source.read_bytes()
        real_publish = adapter.publish_file

        def fail_manifest(source, target, owned):
            if Path(target) == self.manifest:
                raise OSError("injected manifest publication failure")
            return real_publish(source, target, owned)

        with patch.object(adapter, "publish_file", side_effect=fail_manifest):
            with self.assertRaisesRegex(OSError, "injected manifest"):
                self.run_adapter()
        self.assertFalse(self.output.exists())
        self.assertFalse(self.manifest.exists())
        self.assertEqual(self.source.read_bytes(), original)
        self.assertFalse(list(self.base.glob(".ansys-copper-*")))

    def test_partial_archive_copy_failure_removes_owned_partial_file(self):
        self.fixture()

        def fail_copy(source, destination):
            destination.write(b"partial")
            raise OSError("injected partial copy failure")

        with patch.object(adapter.shutil, "copyfileobj", side_effect=fail_copy):
            with self.assertRaisesRegex(OSError, "injected partial copy"):
                self.run_adapter()
        self.assertFalse(self.output.exists())
        self.assertFalse(self.manifest.exists())
        self.assertFalse(list(self.base.glob(".ansys-copper-*")))

    def test_failure_rollback_preserves_replacement_final(self):
        self.fixture()
        real_publish = adapter.publish_file

        def replace_then_fail_manifest(source, target, owned):
            if Path(target) == self.manifest:
                replacement = self.base / "replacement-user-file"
                replacement.write_bytes(b"external replacement")
                os.replace(replacement, self.output)
                raise OSError("injected failure after replacement")
            return real_publish(source, target, owned)

        with patch.object(adapter, "publish_file", side_effect=replace_then_fail_manifest):
            with self.assertRaisesRegex(OSError, "injected failure"):
                self.run_adapter()
        self.assertEqual(self.output.read_bytes(), b"external replacement")
        self.assertFalse(self.manifest.exists())

    def test_publication_race_does_not_overwrite_preexisting_final(self):
        self.fixture()
        real_publish = adapter.publish_file

        def create_competing_final(source, target, owned):
            if Path(target) == self.output:
                self.output.write_bytes(b"concurrent user file")
            return real_publish(source, target, owned)

        with patch.object(adapter, "publish_file", side_effect=create_competing_final):
            with self.assertRaises(FileExistsError):
                self.run_adapter()
        self.assertEqual(self.output.read_bytes(), b"concurrent user file")
        self.assertFalse(self.manifest.exists())


if __name__ == "__main__":
    unittest.main()
