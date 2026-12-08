"""New Dec8 source/geometry/endpoint/isolation guards, not simulated physics."""

import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

import siwave_gui_reference as reference
import siwave_prepare_mdi_20261208 as prep
from test_siwave_gui_reference import Files
from test_siwave_prepare_fresh_mdi import FreshNative

SOURCE = "C:/Native/runs/n80123456789ab/p.siw"
OUTPUT = "C:/Native/runs/z8abcdef012345"
COMPAT = "C:/Native/input/dec8-qualified-compat.tgz"


class Dec8Native(FreshNative):
    def __init__(self, fs):
        super().__init__(fs)
        self.directory = SOURCE.rsplit("/", 1)[0]
        self.net_states = dict((name, False) for name in prep.EXPECTED_NET_NAMES)
        assert self.pins.pop(("U1", "73")) == "DUMMY"
        self.pins[("U1", "128")] = "DUMMY"
        self.pins[("U14", "4")] = "A50S_BL_ESTOP_N"
        self.selected_nets = {"GND"}
        self.active_rlc += ["Imported R" + str(i) for i in range(100, 105)]

    def ScrSetZ0ScanParameters(self, nominal, warning, violation):
        assert (nominal, warning, violation) == (100, 10, 20)
        return self.mutation("z0_parameters")

    def ScrRunSimulation(self, *_):
        raise AssertionError("Preparation must never solve")

    def ScrSetLayerThickness(self, *_):
        raise AssertionError("No copper/dielectric thickness alteration")


class Dec8MdiPreparationTests(unittest.TestCase):
    def setUp(self):
        self.fs = Files()
        self.fs.files[SOURCE] = self.fs.files[reference.SOURCE_FILE]
        self.fs.files[COMPAT] = "synthetic pinned compatibility input"
        self.doc = Dec8Native(self.fs)
        self.source_hash = self.fs.digest(SOURCE)
        self.compat_hash = self.fs.digest(COMPAT)
        self.config = {
            "source_file": SOURCE,
            "source_sha256": self.source_hash,
            "compat_file": COMPAT,
            "compat_sha256": self.compat_hash,
            "output_dir": OUTPUT,
        }
        self.patch = patch.object(prep, "COMPAT_ODB_SHA256", self.compat_hash)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_isolated214net_preparation_preserves197rlc_and_never_solves(self):
        active, layers = self.doc.active_rlc[:], self.doc.layers.copy()
        result = prep.prepare(self.doc, self.fs, self.config)
        self.assertEqual(
            result["status"], "PREPARED_LOCAL_ZDIFF_SCAN_REQUIRES_NATIVE_GUI_REVIEW_NOT_SOLVED"
        )
        self.assertEqual(len(result["selected_physical_nets"]), 213)
        self.assertEqual(len(result["required_differential_pairs"]), 4)
        self.assertEqual(self.doc.active_rlc, active)
        self.assertEqual(self.doc.layers, layers)
        self.assertEqual(self.doc.mutations[0], "save_as")
        self.assertFalse(result["solver_started"])
        self.assertFalse(result["pair_definition_and_selection_gui_verified"])
        self.assertFalse(result["physical_solder_mask_included"])
        self.assertTrue(result["source_native_preserved"])
        self.assertTrue(result["source_compat_preserved"])
        self.assertEqual(self.fs.digest(SOURCE), self.source_hash)

    def test_wrong_source_compat_netset_or_passive_count_stop_before_save(self):
        for kind in ("source", "compat", "nets", "rlc"):
            self.setUp()
            if kind == "source":
                self.fs.files[SOURCE] += "changed"
            elif kind == "compat":
                self.fs.files[COMPAT] += "changed"
            elif kind == "nets":
                self.doc.net_states["UNEXPECTED"] = self.doc.net_states.pop("ETH_MDC")
            else:
                self.doc.active_rlc.pop()
            with self.assertRaises(RuntimeError):
                prep.prepare(self.doc, self.fs, self.config)
            self.assertEqual(self.doc.mutations, [])
            self.assertNotIn(OUTPUT, self.fs.directories)

    def test_disjoint_each_of8_mdi_nets_stops_before_save_or_healing(self):
        for net in prep.CRITICAL_NETS:
            self.doc.net_states[net] = True
            with self.assertRaisesRegex(RuntimeError, "disjoint"):
                prep.prepare(self.doc, self.fs, self.config)
            self.assertEqual(self.doc.mutations, [])
            self.doc.net_states[net] = False

    def test_wrong_thickness_endpoint_or_existing_output_is_rejected(self):
        self.doc.layers["top_layer"] *= 1000
        with self.assertRaisesRegex(RuntimeError, "thickness"):
            prep.prepare(self.doc, self.fs, self.config)
        self.doc.layers["top_layer"] /= 1000
        self.doc.duplicate_endpoint = True
        with self.assertRaisesRegex(RuntimeError, "endpoint"):
            prep.prepare(self.doc, self.fs, self.config)
        self.doc.duplicate_endpoint = False
        self.fs.directories.add(OUTPUT)
        with self.assertRaisesRegex(RuntimeError, "existing"):
            prep.prepare(self.doc, self.fs, self.config)
        self.assertEqual(self.doc.mutations, [])

    def test_failed_native_parameter_setter_stops_without_success_claim(self):
        self.doc.native_results["z0_parameters"] = False
        with self.assertRaisesRegex(RuntimeError, "failure"):
            prep.prepare(self.doc, self.fs, self.config)
        summary = self.fs.read(OUTPUT + "/mdi-dec8-preparation.json")
        self.assertIn('"status": "STOPPED"', summary)
        self.assertNotIn("SOLVED", summary)
        self.assertEqual(self.fs.digest(SOURCE), self.source_hash)

    def test_actual_ironpython27_compiles_complete_standalone_helper(self):
        ipy = Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.is_file():
            self.skipTest("Actual native interpreter unavailable")
        path = str(Path(prep.__file__).resolve())
        result = subprocess.run(
            [
                str(ipy),
                "-c",
                "compile(open(%r,'rb').read(),%r,'exec');print('NATIVE_OK')" % (path, path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("NATIVE_OK", result.stdout)

    def test_only_observed_native_slash_translations_are_accepted(self):
        self.assertIn("RJ4_5", prep.EXPECTED_NET_NAMES)
        self.assertIn("RJ7_8", prep.EXPECTED_NET_NAMES)
        self.assertEqual(prep.NATIVE_NET_NAME_TRANSLATIONS,
                         {"$NONE$": "DUMMY", "RJ4/5": "RJ4_5", "RJ7/8": "RJ7_8"})
        self.doc.net_states["RJ4/5"] = self.doc.net_states.pop("RJ4_5")
        with self.assertRaisesRegex(RuntimeError, "net inventory"):
            prep.prepare(self.doc, self.fs, self.config)
        self.assertEqual(self.doc.mutations, [])
        self.assertNotIn(OUTPUT, self.fs.directories)

    def test_current_dummy_labels_require_exact_80_raw_79_unique_source_digest(self):
        result = prep.prepare(self.doc, self.fs, self.config)
        proof = result["source_snapshot"]["unassigned_sentinel"]
        self.assertEqual(proof["raw_pin_count"], 80)
        self.assertEqual(proof["normalized_unique_pin_count"], 79)
        self.assertEqual(proof["normalized_sha256"],
                         "23d7566c237128d1f556cabc68d0432995eab6ed80e6a86caaf2266da9ec64d4")
        self.assertFalse(proof["electrical_tie"])
        self.setUp()
        self.doc.pins.pop(("U1", "128"))
        self.doc.pins[("WRONG", "1")] = "DUMMY"
        with self.assertRaisesRegex(RuntimeError, "reviewed ODB"):
            prep.prepare(self.doc, self.fs, self.config)
        self.assertEqual(self.doc.mutations, [])


if __name__ == "__main__":
    unittest.main()
