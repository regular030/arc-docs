"""Offline guard tests; no Ansys application or solver is launched."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

import aedt_run_refinement_case as runner


def netlist(s2p, candidate=False):
    connect = (
        "R_DAMP n1 " + runner.DRIVER_NODE + " 33"
        if candidate
        else ("Vcnct1 n1 " + runner.DRIVER_NODE + " DC 0")
    )
    return "\n".join(
        [
            '.model ModelTS S TSTONEFILE="' + str(s2p) + '" enforce_passivity=1',
            "S1 " + runner.RECEIVER_NODE + " " + runner.DRIVER_NODE + ' FQMODEL="ModelTS"',
            "b_io8_1 unc1 unc2 n1 logic unc4 unc5 unc6 unc7",
            '+ model="io8_ft_hs_3v3" comp_name=stm32h723_730_733_lqfp144 pin_name=128',
            "+ buffer=input_output buffer_mode=__output__ "
            "use_buffer_mode=true pkg_selector=2 typ=typ",
            connect,
            "b_io8_2 unc1 unc2 n2 unc3 unc4 unc5 unc6 unc7",
            '+ model="diosh8_pupd_3vo_3p3i" comp_name=lan8742i pin_name=17',
            "+ buffer=input_output buffer_mode=__input__ "
            "use_buffer_mode=true pkg_selector=2 typ=typ",
            "Vcnct2 n2 " + runner.RECEIVER_NODE + " DC 0",
            "AEYESOURCEEYESRC0 logic COMPONENT=EYE_SOURCE UI=20ns datalist=#10101010",
            ".option maxstep=5E-11",
            ".TRAN 1E-11 4E-07",
        ]
    )


GOOD_LOG = (
    "models:s_element(status): s1 - Fit is passive\n"
    "models:s_element(status): s1 - Final error: 0.0030592\n"
    "analysis:tran(status): converged=1, timesteps=8001, maxstep=5e-11\n"
    "(info): Simulation succeeded.\n"
)


class FakeReport:
    def __init__(self):
        self.reports = []

    def GetAllReportNames(self):
        return self.reports

    def CreateReport(self, name, *args):
        self.reports.append(name)

    def ExportToFile(self, name, path):
        Path(path).write_text('"Time [ns]","V(node) [V]"\n' + "0,0\n" * 30)


class FakeDesign:
    def __init__(self, project):
        self.project = project
        self.module = FakeReport()
        self.fail = False
        self.results_api = False

    def GetDesignType(self):
        return "Circuit Netlist"

    def Analyze(self):
        if self.fail:
            raise RuntimeError("Native solver failed")
        folder = Path(str(self.project.target) + "results")
        folder.mkdir()
        (folder / "circuit-DV2_S0_V0.cir.log").write_text(GOOD_LOG)

    def GetResultsDirectory(self):
        if not self.results_api:
            raise AttributeError("Not exposed in this build")
        return str(self.project.target) + "results"

    def GetModule(self, name):
        assert name == "ReportSetup"
        return self.module


class FakeProject:
    def __init__(self, folder, name):
        self.folder, self.name = str(folder), name
        self.design = FakeDesign(self)
        self.saved_as = []
        self.target = None

    def GetName(self):
        return self.name

    def GetPath(self):
        return self.folder

    def GetActiveDesign(self):
        return self.design

    def SaveAs(self, target, overwrite):
        assert overwrite is False
        assert not Path(target).exists()
        self.saved_as.append((target, overwrite))
        self.target = Path(target)
        self.target.write_text("isolated diagnostic project")
        self.name, self.folder = self.target.stem, str(self.target.parent)

    def Save(self):
        pass


class FakeDesktop:
    def __init__(self, project):
        self.project = project

    def GetActiveProject(self):
        return self.project


class RefinementTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.s2p = self.folder / "t04.s2p"
        self.s2p.write_text("reviewed native Touchstone fixture")

    def case(self, candidate=False):
        stem = "t04r" if candidate else "t04q"
        path = self.folder / (stem + ".sp")
        path.write_text(netlist(self.s2p, candidate))
        return {
            "case_stem": stem,
            "netlist_path": str(path),
            "netlist_sha256": runner.sha256(path),
            "s2p_path": str(self.s2p),
            "s2p_sha256": runner.sha256(self.s2p),
            "output_dir": str(self.folder / "new-run"),
            "expected_maxstep_s": 5e-11,
            "driver_resistance_ohm": 33 if candidate else 0,
        }

    def test_baseline_only_saves_new_project_and_exports_both_nodes(self):
        config = self.case()
        project = FakeProject(self.folder, "t04q")
        result = runner.run_case(FakeDesktop(project), config)
        self.assertEqual(result["status"], "NATIVE_TRANSIENT_AND_EXPORTS_COMPLETED_NO_ACCEPTANCE")
        self.assertTrue(result["source_netlist_preserved"])
        self.assertTrue(result["source_s2p_preserved"])
        self.assertEqual(len(result["exports"]), 2)
        self.assertFalse(project.saved_as[0][1])
        self.assertFalse(result["board_pass"])

    def test_candidate_requires_only_reviewed_33_ohm_change(self):
        config = self.case(True)
        text = Path(config["netlist_path"]).read_text()
        self.assertEqual(runner.verify_netlist(text, config)["driver_resistance_ohm"], 33)
        for changed in [text.replace(" 33\n", " 22\n"), text + "\nCextra x 0 1p"]:
            with self.assertRaises(ValueError):
                runner.verify_netlist(changed, config)

    def test_wrong_active_project_stops_before_output_or_save(self):
        config = self.case()
        project = FakeProject(self.folder, "t04")
        with self.assertRaisesRegex(ValueError, "Wrong active project"):
            runner.run_case(FakeDesktop(project), config)
        self.assertFalse(Path(config["output_dir"]).exists())
        self.assertEqual(project.saved_as, [])

    def test_hash_mismatch_or_existing_output_is_rejected(self):
        config = self.case()
        project = FakeProject(self.folder, "t04q")
        bad = copy.copy(config)
        bad["s2p_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Touchstone hash"):
            runner.run_case(FakeDesktop(project), bad)
        Path(config["output_dir"]).mkdir()
        with self.assertRaisesRegex(ValueError, "already exists"):
            runner.run_case(FakeDesktop(project), config)
        self.assertEqual(project.saved_as, [])

    def test_wrong_receiver_mode_pin_passivity_and_relref_are_rejected(self):
        config = self.case()
        text = Path(config["netlist_path"]).read_text()
        for changed in [
            text.replace("__input__", "__output__"),
            text.replace("pin_name=17", "pin_name=18"),
            text.replace("enforce_passivity=1", "enforce_passivity=0"),
            text + "\n.option relref=alllocal",
        ]:
            with self.assertRaises(ValueError):
                runner.verify_netlist(changed, config)

    def test_nonpassive_or_wrong_native_step_cannot_pass_log_check(self):
        self.assertTrue(runner.parse_log(GOOD_LOG, 5e-11)["fit_passive"])
        for text in [
            GOOD_LOG.replace("Fit is passive", "Fit is not passive"),
            GOOD_LOG.replace("5e-11", "1.5e-9"),
            GOOD_LOG.replace("Simulation succeeded.", "Simulation failed."),
        ]:
            with self.assertRaises(ValueError):
                runner.parse_log(text, 5e-11)

    def test_solver_failure_leaves_summary_and_original_files(self):
        config = self.case()
        project = FakeProject(self.folder, "t04q")
        project.design.fail = True
        with self.assertRaisesRegex(RuntimeError, "solver failed"):
            runner.run_case(FakeDesktop(project), config)
        summary = json.loads((Path(config["output_dir"]) / "t04q-run-summary.json").read_text())
        self.assertEqual(summary["status"], "STOPPED")
        self.assertEqual(summary["failure_stage"], "DERIVATIVE_SAVED")
        self.assertTrue(summary["source_netlist_preserved"])
        self.assertEqual(project.design.module.reports, [])


if __name__ == "__main__":
    unittest.main()
