"""Meaningful preparation guards with synthetic native bindings, not physics tests."""

import hashlib
import unittest
from unittest import mock

import siwave_gui_reference as reference
import siwave_prepare_fresh_mdi as mdi
from test_siwave_gui_reference import Files, NativeDoc, TextBuilder

OUTPUT = mdi.SOURCE_DIRECTORY.rsplit("/", 1)[0] + "/eth0123456789ab"


class FreshNative(NativeDoc):
    def __init__(self, fs):
        super().__init__(fs)
        self.directory = mdi.SOURCE_DIRECTORY
        self.name = "p"
        for i in range(209 - len(self.net_states)):
            self.net_states["OTHER_" + str(i)] = False
        self.active_rlc = (
            ["Imported C" + str(i) for i in range(1, 89)]
            + ["Imported R" + str(i) for i in range(1, 91)]
            + ["Imported L" + str(i) for i in range(1, 4)]
            + ["Imported U10_" + str(i) for i in range(1, 12)]
        )
        self.selected_nets = {"GND"}

    def ScrGetActiveComponentList(self, category):
        if category == "Ports":
            return ["ARC_BALANCED_PORT " + name for name in self.port_names]
        return super().ScrGetActiveComponentList(category)

    def ScrSetUniformTemperature(self, value):
        assert value == "20cel"
        return self.set_option("temperature", value)

    def ScrSetNumCpusToUse(self, value):
        assert value == 4
        return self.set_option("cpus", value)

    def ScrSetHpcLicenseType(self, value):
        assert value == "workgroup"
        return self.mutation("hpc_workgroup")

    def ScrSetSIwaveSolverMemLimit(self, value, unit):
        assert (value, unit) == (75, "%")
        return self.mutation("memory")

    def ScrRunSyzParameterSimulation(self):
        raise AssertionError("Prepare-only wrapper must not launch the solver")


class FreshMdiTests(unittest.TestCase):
    def setUp(self):
        self.fs = Files()
        self.fs.files[mdi.SOURCE_FILE] = self.fs.files[reference.SOURCE_FILE]
        self.doc = FreshNative(self.fs)
        self.source_hash = self.fs.digest(mdi.SOURCE_FILE)
        self.patch = mock.patch.object(mdi, "SOURCE_SHA256", self.source_hash)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def run_prepare(self):
        return mdi.prepare(self.doc, self.fs, TextBuilder, OUTPUT)

    def test_prepares_eight_balanced_ports_and_sweep_but_never_solves(self):
        result = self.run_prepare()
        self.assertEqual(result["status"], "PREPARED_GUI_REVIEW_REQUIRED_NOT_SOLVED")
        self.assertEqual(len(result["ports"]), 8)
        self.assertEqual(len(result["disabled_passives"]), 192)
        self.assertEqual(len(result["selected_copper_nets"]), 208)
        self.assertLess(self.doc.mutations.count("net_selection"), 209)
        self.assertEqual(result["sweep_hz"]["points"], 200)
        self.assertEqual(result["reference_impedance_ohm"], 100)
        self.assertTrue(result["source_preserved"])
        self.assertEqual(self.fs.digest(mdi.SOURCE_FILE), self.source_hash)
        self.assertFalse(result["solver_started"])
        self.assertFalse(result["board_pass"])
        self.assertEqual(self.doc.active_rlc, [])

    def test_each_disjoint_mdi_net_stops_before_mutations(self):
        for net in reference.CRITICAL_NETS:
            self.doc.net_states[net] = True
            with self.assertRaisesRegex(RuntimeError, "eight MDI"):
                self.run_prepare()
            self.assertEqual(self.doc.mutations, [])
            self.assertNotIn(OUTPUT, self.fs.directories)
            self.doc.net_states[net] = False

    def test_wrong_source_hash_stops_without_copy(self):
        self.fs.files[mdi.SOURCE_FILE] += "changed"
        with self.assertRaisesRegex(RuntimeError, "source hash"):
            self.run_prepare()
        self.assertEqual(self.doc.mutations, [])

    def test_wrong_passive_count_or_existing_output_is_rejected(self):
        self.doc.active_rlc.pop()
        with self.assertRaisesRegex(RuntimeError, "192"):
            self.run_prepare()
        self.doc.active_rlc.append("Imported U10_11")
        self.fs.directories.add(OUTPUT)
        with self.assertRaisesRegex(RuntimeError, "existing MDI"):
            self.run_prepare()
        self.assertEqual(self.doc.mutations, [])

    def test_embedded_reviewed_helper_is_hash_pinned_and_has_no_application(self):
        self.assertEqual(hashlib.sha256(mdi.HELPER_SOURCE.encode()).hexdigest(), mdi.HELPER_SHA256)
        self.assertNotIn("oApp", mdi.load_helper())


if __name__ == "__main__":
    unittest.main()
