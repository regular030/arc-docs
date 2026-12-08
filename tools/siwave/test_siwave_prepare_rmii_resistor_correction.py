"""Mock native identities, exact replacement scope, failure gates and IP2.7 syntax."""

import hashlib
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import siwave_prepare_rmii_batch as batch
import siwave_prepare_rmii_resistor_correction as correction
from test_siwave_prepare_rmii_batch import BatchDoc


class Text:
    def __init__(self):
        self.value = ""

    def __str__(self):
        return self.value


class Doc(BatchDoc):
    def __init__(self, source):
        super().__init__()
        self.directory = str(source.parent)
        self.copied = False
        self.events = []
        self.imports = {"R" + str(i): "Imported" for i in range(192)}
        self.terminals = {}
        self.new = {}
        self.active_refs = set(self.imports)
        for ref, part, _, positive, negative in correction.FIXES:
            self.imports[ref] = part
            self.terminals[ref] = (positive, negative)
            for net, rows in self.endpoints.items():
                self.endpoints[net] = [(r, p, part if r == ref else name) for r, p, name in rows]

    def GetFileDir(self):
        return self.directory

    def GetName(self):
        return "p"

    def ScrGetActiveComponentList(self, category):
        if category != "RLC":
            return []
        return [self.imports.get(r, self.new.get(r)) + " " + r for r in self.active_refs]

    def ScrGetCktElemTerminalNetNames(self, ref, kind, positive, negative):
        self.assert_kind(kind)
        positive.value, negative.value = self.terminals[ref]
        return 0

    def assert_kind(self, kind):
        if kind != "res":
            raise AssertionError("Only resistors are allowed")

    def ScrNetIsSelected(self, net):
        return net in batch.EXPECTED_NET_PINS

    def ScrActivateCktElem(self, ref, kind, value):
        self.assert_kind(kind)
        if not self.copied or value:
            raise AssertionError("Mutation before SaveAs, or reactivation")
        self.active_refs.remove(ref)
        self.events.append(("disable", ref))
        return 0

    def ScrPlaceCircuitElement(self, *args):
        if not self.copied:
            raise AssertionError("Mutation before SaveAs")
        ref, part, kind, pc, pp, pr, pn, nc, np, nr, nn, c, inductance, r, z, mag, phase = args
        if kind != 2 or pc != 0 or nc != 0 or pr != nr or pp != np or (pn, nn) != ("2", "1"):
            raise AssertionError("Wrong circuit or terminal attachment")
        if any((c, inductance, z, mag, phase)):
            raise AssertionError("Non-ideal unreviewed added circuit property")
        self.new[ref] = part
        self.active_refs.add(ref)
        self.terminals[ref] = self.terminals[pr]
        self.events.append(("place", ref, r))
        return True

    def Save(self):
        if not self.copied:
            raise AssertionError("Source save attempted")
        self.events.append(("save",))


class CorrectionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "n688a79830e79/p.siw"
        self.source.parent.mkdir()
        self.source.write_bytes(b"PRESERVE-PRISTINE-SIW")
        self.sha = hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.doc = Doc(self.source)
        self.app = type("App", (), {"GetActiveProject": lambda app: self.doc})()
        self.config = {
            "source_file": str(self.source),
            "source_sha256": self.sha,
            "input_odb_file": "unused-by-preparer-mock",
            "output_dir": str(self.root / "rmc0123456789ab"),
            "rmii_helper_file": "reviewed-file",
        }
        helper = dict(vars(batch))

        def reviewed_prepare(app, config):
            batch.inspect(app.GetActiveProject())
            os.mkdir(config["output_dir"])
            self.doc.events.append(("SaveAs",))
            self.doc.copied = True
            self.doc.directory = config["output_dir"]
            return {"status": "PREPARED_MANUAL_SIWIZARD_AND_MATERIAL_REVIEW_REQUIRED"}

        helper["prepare"] = reviewed_prepare
        for item in (
            patch.object(correction, "SOURCE_FILE", str(self.source)),
            patch.object(correction, "RUNS", str(self.root)),
            patch.object(correction, "SOURCE_SHA256", self.sha),
            patch.object(correction, "load_helper", return_value=helper),
        ):
            item.start()
            self.addCleanup(item.stop)

    def run_prepare(self):
        return correction.prepare(self.app, self.config, Text)

    def test_exact_four_replacements_keep192_active_and_pending_numeric_review(self):
        result = self.run_prepare()
        self.assertEqual(result["status"], "REQUIRES_CE_NUMERIC_READBACK_AND_GUI_REVIEW")
        self.assertFalse(result["ready_for_extraction"])
        self.assertFalse(result["numeric_resistance_readback_verified"])
        self.assertFalse(result["solver_started"])
        self.assertEqual(len(result["final_active_rlcs"]), 192)
        self.assertEqual(self.doc.events[0], ("SaveAs",))
        places = [event for event in self.doc.events if event[0] == "place"]
        self.assertEqual(
            places,
            [
                ("place", "ARC_RMII_R21", 33),
                ("place", "ARC_RMII_R30", 10),
                ("place", "ARC_RMII_R31", 10),
                ("place", "ARC_RMII_R32", 10),
            ],
        )
        self.assertEqual(self.source.read_bytes(), b"PRESERVE-PRISTINE-SIW")

    def test_wrong_source_or_ref_identity_stops_before_saveas(self):
        self.doc.imports["R21"] = "Wrong Part"
        with self.assertRaisesRegex(RuntimeError, "uniquely active"):
            self.run_prepare()
        self.assertFalse(self.doc.copied)
        self.doc.imports["R21"] = correction.FIXES[0][1]
        self.source.write_bytes(b"changed")
        with self.assertRaisesRegex(RuntimeError, "Pristine source changed"):
            self.run_prepare()
        self.assertFalse(self.doc.copied)

    def test_original_endpoint_or_terminal_net_mismatch_stops_before_copy(self):
        self.doc.terminals["R21"] = ("OTHER", "$9N2035")
        with self.assertRaisesRegex(RuntimeError, "terminal-net order"):
            self.run_prepare()
        self.doc.terminals["R21"] = ("ETH_REF_CLK", "$9N2035")
        self.doc.endpoints["ETH_REF_CLK"][0] = ("R21", "1", correction.FIXES[0][1])
        with self.assertRaises(RuntimeError):
            self.run_prepare()
        self.assertFalse(self.doc.copied)

    def test_unrelated_rlc_change_is_rejected(self):
        original = self.doc.ScrPlaceCircuitElement

        def stray(*args):
            result = original(*args)
            self.doc.active_refs.discard("R0")
            return result

        self.doc.ScrPlaceCircuitElement = stray
        with self.assertRaisesRegex(RuntimeError, "beyond the four"):
            self.run_prepare()
        self.assertEqual(self.source.read_bytes(), b"PRESERVE-PRISTINE-SIW")

    def test_layer_identity_change_is_rejected(self):
        original = self.doc.ScrPlaceCircuitElement

        def changed_layer(*args):
            result = original(*args)
            self.doc.ScrGetLayerThickness = lambda name: 0.254
            return result

        self.doc.ScrPlaceCircuitElement = changed_layer
        with self.assertRaisesRegex(RuntimeError, "thickness"):
            self.run_prepare()
        self.assertEqual(self.source.read_bytes(), b"PRESERVE-PRISTINE-SIW")

    def test_replacement_terminal_readback_or_native_return_failure_stops(self):
        original = self.doc.ScrPlaceCircuitElement

        def wrong(*args):
            result = original(*args)
            self.doc.terminals[args[0]] = ("WRONG", "WRONG")
            return result

        self.doc.ScrPlaceCircuitElement = wrong
        with self.assertRaisesRegex(RuntimeError, "terminal readback"):
            self.run_prepare()
        with self.assertRaises(RuntimeError):
            correction.zero(False)
        with self.assertRaises(RuntimeError):
            correction.zero(3)

    def test_actual_ironpython27_compiles_and_reviewed_helper_hash_matches(self):
        path = Path(correction.__file__)
        ipy = Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.is_file():
            self.skipTest("Actual Ansys IronPython2.7 is unavailable")
        result = subprocess.run(
            [
                str(ipy),
                "-c",
                "compile(open({!r},'rb').read(),{!r},'exec')".format(str(path), str(path)),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        helper = Path(batch.__file__)
        self.assertEqual(correction.digest(helper), correction.HELPER_SHA256)


if __name__ == "__main__":
    unittest.main()
