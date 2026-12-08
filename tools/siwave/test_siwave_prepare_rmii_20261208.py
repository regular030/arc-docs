"""Exercise Dec8 physical-resistor correction without touching native geometry."""

import hashlib
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import siwave_import_dec8 as source
import siwave_prepare_rmii_20261208 as prep
from test_siwave_import_dec8 import Doc


class Text:
    def __init__(self):
        self.value = ""

    def __str__(self):
        return self.value


class Native(Doc):
    def __init__(self, source_file):
        super().__init__()
        self.directory = os.path.dirname(source_file)
        self.materials = {n: "Original_" + n for n, _, _ in source.STACKUP}
        self.fillers = {n: "Filler_" + n for n, _, _ in source.STACKUP}
        self.pg = ["GND"]
        self.selected = set(self.nets)
        self.calls = []
        self.active_models = {}
        self.pair = {}
        self.part_by_ref = {}
        for ref, part, res, p, n in prep.FIXES:
            self.active_models[ref] = part
            self.pair[ref] = (p, n)
            self.part_by_ref[ref] = part
        for i in range(188):
            self.active_models["X" + str(i)] = "Imported"

    def GetFileDir(self):
        return self.directory

    def GetName(self):
        return "p"

    def ScrGetActiveComponentList(self, c):
        return sorted(p + " " + r for r, p in self.active_models.items()) if c == "RLC" else []

    def ScrGetLayerMaterial(self, n):
        return self.materials[n]

    def ScrGetMetalLayerFillerMaterial(self, n):
        return self.fillers[n]

    def ScrGetPinsOnNet(self, n, a, b, pins, parts, refs):
        for r, p in self.pins[n]:
            pins.append(p)
            parts.append(self.part_by_ref.get(r, "Other"))
            refs.append(r)
        return True

    def ScrGetPwrGndNetNameList(self):
        return self.pg

    def ScrNetIsSelected(self, n):
        return n in self.selected

    def ScrGetCktElemTerminalNetNames(self, r, t, p, n):
        p.value, n.value = self.pair[r]
        return 0

    def ScrSaveProjectAs(self, stem):
        self.calls.append(("SaveAs", stem))
        self.directory = os.path.dirname(stem)
        Path(stem + ".siw").write_bytes(b"new isolated native project")
        return True

    def ScrAddMaterial(self, *args):
        self.calls.append(("Material",) + args)
        return 0

    def ScrSetLayerMaterial(self, n, v):
        self.materials[n] = v
        return True

    def ScrSetMetalLayerFillerMaterial(self, n, v):
        self.fillers[n] = v
        return True

    def ScrSetPowerGroundNets(self, nets, flag):
        self.pg = nets
        return True

    def ScrNetSetSelected(self, n, v):
        if v:
            self.selected.add(n)
        else:
            self.selected.discard(n)

    def ScrSetUniformTemperature(self, v):
        self.calls.append(("Temperature", v))

    def ScrSetNumCpusToUse(self, v):
        self.calls.append(("CPU", v))

    def ScrSetHpcLicenseType(self, v):
        return True

    def ScrSetSIwaveSolverMemLimit(self, *v):
        return True

    def ScrActivateCktElem(self, r, t, v):
        self.calls.append(("Deactivate", r))
        del self.active_models[r]
        return 0

    def ScrPlaceCircuitElement(self, *a):
        self.calls.append(("Place",) + a)
        ref, part = a[:2]
        self.active_models[ref] = part
        p_ref, p_pin, n_ref, n_pin = a[5], a[6], a[9], a[10]

        def net_for(r, p):
            return next(n for n, values in self.pins.items() if (r, p) in values)

        self.pair[ref] = (net_for(p_ref, p_pin), net_for(n_ref, n_pin))
        return True

    def Save(self):
        self.calls.append(("Save",))


class App:
    def __init__(self, doc):
        self.doc = doc

    def GetActiveProject(self):
        return self.doc


class Dec8RmiiTests(unittest.TestCase):
    def run_fake(self, mutate=None):
        with tempfile.TemporaryDirectory() as root:
            runs = Path(root) / "runs"
            directory = runs / ("n8" + "a" * 12)
            directory.mkdir(parents=True)
            file = directory / "p.siw"
            file.write_bytes(b"pristine source")
            doc = Native(str(file))
            if mutate:
                mutate(doc)
            config = {
                "source_file": str(file),
                "source_sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
                "output_dir": str(runs / ("r8" + "b" * 12)),
                "import_helper_file": source.__file__,
            }
            with mock.patch.object(prep, "load_helper", return_value=vars(source)):
                result = prep.prepare(App(doc), config, Text)
            self.assertEqual(file.read_bytes(), b"pristine source")
            return doc, result

    def test_exact_nine_once_on_same_pads_saveas_first(self):
        doc, result = self.run_fake()
        places = [x for x in doc.calls if x[0] == "Place"]
        self.assertEqual(len(places), 9)
        self.assertEqual([x[14] for x in places], [33, 10, 10, 10, 68, 68, 68, 68, 47])
        self.assertEqual(doc.calls[0][0], "SaveAs")
        self.assertEqual(len(doc.active_models), 197)
        self.assertEqual(doc.pair["ARC_DEC8_R93"], ("$9N685", "ETH_MDIO"))
        self.assertTrue(result["physical_series_resistors_in_extraction"])
        self.assertFalse(result["add_extra_series_resistance_after_extraction"])
        self.assertFalse(result["numeric_resistance_readback_verified"])
        self.assertFalse(result["solver_started"])
        self.assertTrue(result["immutable_snapshot"]["flags"]["ETH_REF_CLK"])

    def test_wrong_pad_order_stops_before_saveas(self):
        holder = []

        def change(doc):
            holder.append(doc)
            doc.pair["R93"] = ("ETH_MDIO", "$9N685")

        with self.assertRaisesRegex(RuntimeError, "terminal-net order"):
            self.run_fake(change)
        self.assertEqual(holder[0].calls, [])

    def test_other_disjoint_net_is_not_silently_accepted(self):
        with self.assertRaisesRegex(RuntimeError, "Unexpected disjoint"):
            self.run_fake(lambda doc: doc.flagged.add("ETH_TXD0"))

    def test_wrong_pinned_dependency_is_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / "helper.py"
            p.write_text('raise RuntimeError("do not execute")')
            with self.assertRaisesRegex(RuntimeError, "helper differs"):
                prep.load_helper(str(p))

    def test_real_ironpython27_compiles(self):
        ipy = Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.exists():
            self.skipTest("Ansys IronPython unavailable")
        p = str(Path(prep.__file__).resolve()).replace("\\", "/")
        subprocess.run(
            [str(ipy), "-c", "p=" + repr(p) + ";compile(open(p).read(),p,'exec')"],
            check=True,
            capture_output=True,
        )


if __name__ == "__main__":
    unittest.main()
