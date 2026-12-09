"""Eight balanced-port/source-isolation guards for current 23:35 copper only."""

import pathlib
import subprocess
import unittest
from unittest.mock import patch

import siwave_prepare_mdi_syz_2335 as m
import test_siwave_prepare_mdi_0620_v2 as source_fixture
from test_siwave_gui_reference import TextBuilder


class EightPortTests(unittest.TestCase):
    refresh_record = source_fixture.FreshMdiTests.refresh_record

    def setUp(self):
        source_fixture.FreshMdiTests.setUp(self)
        self.config["output_dir"] = "C:/Native/runs/ethabcdef012345"
        self.record.update(status="PRISTINE_2335_IMPORT_VERIFIED_NO_SOLVE", input_odb_sha256=m.MDI["RAW_SHA256"], cad_sha256=m.MDI["CAD_SHA256"])
        self.refresh_record()
        nested = patch.dict(m.MDI["MDI"], {"COMPAT_ODB_SHA256":self.compat_hash})
        nested.start()
        self.addCleanup(nested.stop)
        context = patch.dict(m.MDI, {"COMPAT_SHA256": self.compat_hash})
        context.start()
        self.addCleanup(context.stop)

    def test_eight_balanced_ports_all199_off_only_in_new_copy_no_solver(self):
        original_hash = self.fs.digest(self.config["source_file"])
        result = m.prepare(self.doc, self.fs, TextBuilder, self.config)
        self.assertEqual(len(result["ports"]), 8)
        self.assertEqual(len(result["disabled_passives"]), 199)
        self.assertEqual(result["reference_impedance_ohm"], 100)
        self.assertFalse(result["normalization_is_measured_trace_impedance"])
        self.assertEqual(
            result["sweep_hz"], {"start": 1e6, "stop": 200e6, "step": 1e6, "points": 200}
        )
        self.assertFalse(result["solver_started"])
        self.assertEqual(self.doc.mutations[0], "save_as")
        self.assertEqual(self.doc.active_rlc, [])
        self.assertEqual(self.fs.digest(self.config["source_file"]), original_hash)
        self.assertEqual(len(result["selected_copper_nets"]), 213)
        for port in result["ports"]:
            self.assertTrue(port["positive"]["net"].endswith("_P"))
            self.assertTrue(port["negative"]["net"].endswith("_N"))

    def test_disjoint_or_changed_source_record_fails_before_derivative(self):
        self.doc.net_states["KETH_RX_N"] = True
        with self.assertRaisesRegex(RuntimeError, "disjoint"):
            m.prepare(self.doc, self.fs, TextBuilder, self.config)
        self.assertFalse(self.doc.mutations)
        self.doc.net_states["KETH_RX_N"] = False
        self.fs.files[self.record_path] += " "
        with self.assertRaisesRegex(RuntimeError, "ImportrecordSHA"):
            m.prepare(self.doc, self.fs, TextBuilder, self.config)
        self.assertFalse(self.doc.mutations)

    def test_wrong_physical_port_endpoint_is_not_synthesized(self):
        self.doc.pins[("U9", "21")] = "ETH_TX_N"
        with self.assertRaisesRegex(RuntimeError, "endpoint"):
            m.prepare(self.doc, self.fs, TextBuilder, self.config)
        self.assertFalse(self.doc.mutations)

    def test_actual_native_IP2_loads_both_reviewed_sources(self):
        ipy = pathlib.Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.is_file():
            self.skipTest("Actual Ansys IronPython unavailable")
        path = str(pathlib.Path(m.__file__).resolve())
        code = (
            "p=" + repr(path) + ";n={};exec(compile(open(p,'rb').read(),p,'exec'),n);print('PASS')"
        )
        out = subprocess.run([str(ipy), "-c", code], check=True, capture_output=True, text=True)
        self.assertIn("PASS", out.stdout)


if __name__ == "__main__":
    unittest.main()
