"""Dec8 import guards prevent stale endpoint/stack substitution without geometry healing."""

import pathlib
import subprocess
import unittest
import tempfile
import hashlib

import siwave_import_dec8 as m


class Doc:
    def __init__(self):
        self.nets = list(m.EXPECTED_NETS)
        self.pins = dict((n, list(v)) for n, v in m.EXPECTED_PINS.items())
        self.pins.update((n, list(v)) for n, v in m.ALIAS_PINS.items())
        self.thickness = dict((n, t) for n, t, k in m.STACKUP)
        self.flagged = {"ETH_REF_CLK"}
        refs = ["R21", "R30", "R31", "R32", "R82", "R91", "R92", "R93", "R94"]
        self.entries = ["Part " + r for r in refs] + [
            "Imported X" + str(i) for i in range(197 - len(refs))
        ]

    def ScrGetNetNameList(self):
        return self.nets

    def ScrGetLayoutLengthUnit(self):
        return "mm"

    def ScrGetLayerNameList(self):
        return list(self.thickness)

    def ScrGetLayerThickness(self, n):
        return self.thickness[n]

    def ScrGetLayerMaterial(self, n):
        return "Original copper" if "layer" in n else "Original dielectric"

    def ScrGetPinsOnNet(self, n, a, b, pins, parts, refs):
        for r, p in self.pins[n]:
            pins.append(p)
            parts.append("Original part")
            refs.append(r)
        return True

    def ScrGetActiveComponentList(self, c):
        return self.entries if c == "RLC" else []

    def ScrGetPwrGndNetNameList(self):
        return ["GND"]

    def ScrNetIsDisjoint(self, n):
        return n in self.flagged


class Dec8ImportTests(unittest.TestCase):
    def test_new_physical_resistors_and_orphan_via_are_observations(self):
        r = m.inspect(Doc())
        self.assertEqual(r["native_net_count"], 214)
        self.assertTrue(r["rmii_disjoint_flags"]["ETH_REF_CLK"])
        self.assertIn(("R93", "1"), m.EXPECTED_PINS["ETH_MDIO"])
        self.assertIn(("R93", "2"), m.EXPECTED_PINS["$9N685"])
        self.assertNotIn(("U9", "17"), m.EXPECTED_PINS["ETH_TXD0"])

    def test_old_direct_route_rejected(self):
        d = Doc()
        d.pins["ETH_TXD0"] = [("U1", "73"), ("U9", "17")]
        with self.assertRaisesRegex(RuntimeError, "pin mapping"):
            m.inspect(d)

    def test_bad_names_model_census_and_copper_unit_regression_rejected(self):
        for change in ["names", "rlc", "thickness"]:
            d = Doc()
            if change == "names":
                d.nets[-1] = "Foreign"
            if change == "rlc":
                d.entries.pop()
            if change == "thickness":
                d.thickness["top_layer"] = 35.0012
            with self.assertRaises(RuntimeError):
                m.inspect(d)

    def test_real_ironpython27_compiles_whole_helper(self):
        ipy = pathlib.Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.exists():
            self.skipTest("Ansys IronPython not installed")
        path = str(pathlib.Path(m.__file__).resolve()).replace("\\", "/")
        result = subprocess.run(
            [
                str(ipy),
                "-c",
                "p=" + repr(path) + "; compile(open(p).read(),p,'exec'); print('PASS')",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("PASS", result.stdout)


class RecoveryTests(unittest.TestCase):
    def test_loaded_import_saved_without_calling_import_again(self):
        with tempfile.TemporaryDirectory() as root:
            runs = pathlib.Path(root) / "runs"
            old = runs / "rmc425c95f56b8e" / "p.siw"
            old.parent.mkdir(parents=True)
            old.write_bytes(b"preserved previous project")
            ew = runs / "ethwork4ae3db832e5c"
            ew.mkdir()
            output = runs / ("n8" + "a" * 12)

            class Loaded(Doc):
                def __init__(self):
                    super().__init__()
                    self.directory = str(ew)
                    self.name = "pcb"

                def GetFileDir(self):
                    return self.directory

                def GetName(self):
                    return self.name

                def ScrSaveProjectAs(self, stem):
                    self.directory = str(output)
                    self.name = "p"
                    pathlib.Path(stem + ".siw").write_bytes(b"new pristine imported source")
                    return True

            doc = Loaded()

            class App:
                def GetActiveProject(self):
                    return doc

                def ImportOdb(self, *a):
                    raise AssertionError("Recovery must not reimport")

            archive = (
                pathlib.Path(m.__file__).resolve().parents[2]
                / "hardware/motherboard/simulation/input/odb++_pcb_2026-12-08-0215.fill-net-qualified.ansys-compat.tgz"
            )
            result = m.recover_loaded_import(App(), str(archive), str(output))
            self.assertEqual(
                result["source_sha256"],
                hashlib.sha256((output / "p.siw").read_bytes()).hexdigest(),
            )
            self.assertEqual(old.read_bytes(), b"preserved previous project")
            self.assertFalse(result["reimport_called"])
            self.assertFalse(result["solver_started"])
            self.assertEqual(result["source_snapshot"]["native_net_aliases"], m.NATIVE_NET_ALIASES)

    def test_alias_cannot_hide_different_cable_pin_assignment(self):
        d = Doc()
        d.pins["RJ4_5"][0] = ("R38", "1")
        with self.assertRaisesRegex(RuntimeError, "different source endpoints"):
            m.inspect(d)


if __name__ == "__main__":
    unittest.main()
