"""Fresh-source wrapper guard tests; synthetic APIs are not solver validation."""

import contextlib
import hashlib
import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import siwave_gui_fresh_input_path as fresh
from test_siwave_gui_input_path import InputDoc
from test_siwave_gui_reference import STAMP, Files, TextBuilder


class FreshDoc(InputDoc):
    def __init__(self, fs):
        super().__init__(fs)
        self.directory = fresh.SOURCE_DIRECTORY
        fs.files[fresh.SOURCE_FILE] = "synthetic pristine qualified07 import"
        self.active_rlc = ["imported-cap C%d" % number for number in range(1, 193)]
        while len(self.net_states) < 209:
            self.net_states["SYNTHETIC_NET_%03d" % len(self.net_states)] = False
        self.deactivation_works = True
        self.corrupt_original_at_save = False
        self.change_material_during_deactivate = False

    def ScrSaveProjectAs(self, destination):
        path = destination.replace(chr(92), "/")
        previous = self.directory + "/" + self.name + ".siw"
        self.mutation("save_as")
        if self.native_results.get("save_as", True):
            self.fs.files[path + ".siw"] = self.fs.files[previous]
            self.directory, self.name = path.rsplit("/", 1)
            return True
        return False

    def ScrActivateCktElem(self, name, kind, enabled):
        if not self.deactivation_works:
            return 0 if kind == "cap" else 3
        if self.change_material_during_deactivate:
            self.materials["top_layer"] = "unexpected material"
        return super().ScrActivateCktElem(name, kind, enabled)

    def Save(self):
        if self.corrupt_original_at_save:
            self.fs.files[fresh.SOURCE_FILE] = "unexpected mutation"
        return super().Save()

    def ScrBooleanUnite(self, *args):
        raise AssertionError("Fresh wrapper must not unite geometry")

    def ScrSanitizeNets(self, *args):
        raise AssertionError("Fresh wrapper must not heal geometry")

    def ScrNetSeparate(self, *args):
        raise AssertionError("Fresh wrapper must not split topology")


class FreshInputTests(unittest.TestCase):
    def setUp(self):
        self.fs = Files()
        self.doc = FreshDoc(self.fs)
        self.source_hash = self.fs.digest(fresh.SOURCE_FILE)

    def execute(self):
        with (
            patch.object(fresh, "SOURCE_SHA256", self.source_hash),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            return fresh.prepare(self.doc, self.fs, TextBuilder, STAMP)

    def assert_no_models(self):
        self.assertEqual(self.doc.elements, {})
        self.assertNotIn("source_creation", self.doc.mutations)

    def test_embedded_helper_is_exact_hash_pinned_reviewed_file(self):
        original = (Path(__file__).parent / "siwave_gui_input_path.py").read_bytes()
        self.assertEqual(original, fresh.HELPER_SOURCE.encode("ascii"))
        self.assertEqual(hashlib.sha256(original).hexdigest(), fresh.HELPER_SHA256)

    def test_only_new_derivatives_changed_and_default_case_guarded(self):
        result = self.execute()
        self.assertEqual(result["status"], "PREPARED_REQUIRES_GUI_REVIEW")
        self.assertEqual(result["case_id"], fresh.DEFAULT_CASE)
        self.assertEqual(self.fs.digest(fresh.SOURCE_FILE), self.source_hash)
        self.assertTrue(result["original_pristine_source_preserved"])
        self.assertFalse(result["solve_started"])
        self.assertFalse(result["board_pass"])
        self.assertEqual(self.doc.mutations.count("save_as"), 2)
        self.assertEqual(len(self.doc.elements), 7)
        self.assertEqual(len(self.doc.active_rlc), 4)
        self.assertNotIn("DUMMY", self.doc.selected_nets)
        provenance = result["source_provenance"]
        self.assertEqual(provenance["original_imported_passives_deactivated"], 192)
        self.assertEqual(provenance["original_pristine_project"], fresh.SOURCE_FILE)
        self.assertNotIn("2026-12-06", json.dumps(provenance))
        self.assertEqual(
            provenance["source_odb_sha256"],
            "1a402e1a66f5b0269676b904c1f71ec97718b42354568c4438971f7b7b9495f0",
        )
        report = json.loads(self.fs.files[result["fresh_import_preparation_report"]])
        self.assertEqual(len(report["deactivated_imported_refs"]), 192)
        self.assertTrue(report["source_preserved"])
        self.assertTrue(report["empty_derivative_preserved"])
        self.assertFalse(report["geometry_healed_or_bridged"])
        self.assertFalse(report["boolean_unite_performed"])
        self.assertAlmostEqual(report["nominal_total_raw_input_reference_w"], 78.90388735843281)

    def test_hash_and_source_directory_rejected_before_mutation(self):
        self.fs.files[fresh.SOURCE_FILE] = "different saved import"
        with self.assertRaisesRegex(RuntimeError, "hash differs"):
            self.execute()
        self.assertEqual(self.doc.mutations, [])
        self.setUp()
        self.doc.directory = fresh.RUNS + "/united"
        with self.assertRaisesRegex(RuntimeError, "Reopen pristine"):
            self.execute()
        self.assertEqual(self.doc.mutations, [])

    def test_bad_count_ambiguous_reference_or_active_source_blocks(self):
        for variant in ("count", "duplicate", "prepared", "source"):
            with self.subTest(variant=variant):
                self.setUp()
                if variant == "count":
                    self.doc.active_rlc.pop()
                elif variant == "duplicate":
                    self.doc.active_rlc[-1] = self.doc.active_rlc[0]
                elif variant == "prepared":
                    self.doc.active_rlc[-1] = "unexpected ARC_R1"
                else:
                    self.doc.active_excitations["Voltage Sources"] = ["unexpected SOURCE1"]
                with self.assertRaises(RuntimeError):
                    self.execute()
                self.assertEqual(self.doc.mutations, [])

    def test_disjoint_or_stack_guard_not_bypassed(self):
        for variant in ("disjoint", "stack"):
            with self.subTest(variant=variant):
                self.setUp()
                if variant == "disjoint":
                    self.doc.net_states["BOARD_PWR_RAW"] = True
                else:
                    self.doc.layers["top_layer"] = 35.0
                with self.assertRaises(RuntimeError):
                    self.execute()
                self.assertEqual(self.doc.mutations, [])

    def test_false_deactivation_and_material_change_block_before_models(self):
        for variant in ("deactivation", "material"):
            with self.subTest(variant=variant):
                self.setUp()
                if variant == "deactivation":
                    self.doc.deactivation_works = False
                else:
                    self.doc.change_material_during_deactivate = True
                with self.assertRaises(RuntimeError):
                    self.execute()
                self.assert_no_models()
                self.assertEqual(self.fs.digest(fresh.SOURCE_FILE), self.source_hash)

    def test_original_source_mutation_fails_before_models(self):
        self.doc.corrupt_original_at_save = True
        with self.assertRaisesRegex(RuntimeError, "Pristine source changed"):
            self.execute()
        self.assert_no_models()

    def test_missing_native_endpoint_keeps_unchanged_helper_guard(self):
        del self.doc.pins[("QH1", "5")]
        with self.assertRaisesRegex(RuntimeError, "Missing or ambiguous endpoint"):
            self.execute()
        self.assert_no_models()


if __name__ == "__main__":
    unittest.main()
