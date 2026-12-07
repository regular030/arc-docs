"""Offline input and execution-contract tests; these do not run Ansys simulations."""

from __future__ import annotations

import copy
import json
import subprocess
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import run_siwave as workflow


def endpoint(component, pin, net):
    return {"component": component, "pins": [str(pin)], "net": net}


def syz_case():
    return {
        "name": "channel",
        "enabled": True,
        "analysis": "syz",
        "sweep_hz": {"start": 1e6, "stop": 10e6, "step": 1e6},
        "ports": [
            {
                "positive": endpoint("J1", 1, "P"),
                "negative": endpoint("J1", 2, "N"),
                "impedance_ohm": 100,
            },
            {
                "positive": endpoint("J2", 1, "P"),
                "negative": endpoint("J2", 2, "N"),
                "impedance_ohm": 100,
            },
        ],
    }


def dc_case():
    return {
        "name": "rail",
        "enabled": True,
        "analysis": "dcir",
        "scope": "single_rail_copper",
        "passive_models_reviewed": True,
        "source": {
            "positive": endpoint("J1", 3, "+12V"),
            "negative": endpoint("J1", 4, "GND"),
            "voltage_v": 12,
        },
        "loads": [
            {
                "positive": endpoint("J2", 3, "+12V"),
                "negative": endpoint("J2", 4, "GND"),
                "current_a": 0.25,
            }
        ],
    }


def config(case=None):
    """Synthetic validation values, not a proposed motherboard stackup/load."""
    return {
        "schema_version": 1,
        "ansys_version": "2026.1",
        "stackup": {
            "confirmed": True,
            "reference": "synthetic unit-test fixture",
            "layers": [
                {
                    "name": "Top",
                    "type": "signal",
                    "thickness_m": 35e-6,
                    "conductivity_s_per_m": 58e6,
                    "dielectric_fill": {"relative_permittivity": 4.1, "loss_tangent": 0.02},
                },
                {
                    "name": "Core",
                    "type": "dielectric",
                    "thickness_m": 0.2e-3,
                    "relative_permittivity": 4.1,
                    "loss_tangent": 0.02,
                },
                {
                    "name": "Bottom",
                    "type": "signal",
                    "thickness_m": 35e-6,
                    "conductivity_s_per_m": 58e6,
                    "dielectric_fill": {"relative_permittivity": 4.1, "loss_tangent": 0.02},
                },
            ],
        },
        "cases": [case or syz_case()],
    }


def found_layout():
    pins = {"1": "P", "2": "N", "3": "+12V", "4": "GND"}
    return {
        "schema_version": 1,
        "net_names": ["P", "N", "+12V", "GND"],
        "components": {"J1": dict(pins), "J2": dict(pins)},
        "physical_stackup_top_to_bottom": [],
    }


class ConfigTests(unittest.TestCase):
    def test_complete_synthetic_configuration_is_valid(self):
        self.assertEqual(workflow.validate_config(config()), [])
        self.assertEqual(workflow.validate_config(config(dc_case())), [])

    def test_unconfirmed_or_missing_stackup_is_rejected(self):
        for value in ({}, {"confirmed": False}, None):
            with self.subTest(stackup=value):
                settings = config()
                settings["stackup"] = value
                self.assertTrue(workflow.validate_config(settings))

    def test_dc_load_is_required_and_cannot_be_guessed_from_missing_value(self):
        for loads in ([], None, [{"current_a": None}]):
            with self.subTest(loads=loads):
                case = dc_case()
                case["loads"] = loads
                self.assertTrue(workflow.validate_config(config(case)))

    def test_nonfinite_and_boolean_physical_values_are_rejected(self):
        for invalid in (float("nan"), float("inf"), -1, 0, True):
            with self.subTest(value=invalid):
                settings = config()
                settings["stackup"]["layers"][0]["thickness_m"] = invalid
                self.assertTrue(workflow.validate_config(settings))
                case = dc_case()
                case["loads"][0]["current_a"] = invalid
                self.assertTrue(workflow.validate_config(config(case)))

    def test_missing_or_duplicate_endpoint_pins_are_rejected(self):
        for pins in ([], ["1", "1"], [1], None):
            with self.subTest(pins=pins):
                case = syz_case()
                case["ports"][0]["positive"]["pins"] = pins
                self.assertTrue(workflow.validate_config(config(case)))

    def test_unknown_case_name_is_rejected(self):
        with self.assertRaisesRegex(workflow.WorkflowError, "Unknown case"):
            workflow.validate_config(config(), ["not-a-case"])


class InstallationTests(unittest.TestCase):
    def test_nested_full_installation_takes_priority_over_partial_candidate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            partial = root / "partial"
            partial.mkdir()
            (partial / "siwave_ng.exe").touch()
            full = root / "ANSYS Inc" / "v261" / "AnsysEM" / "Win64"
            full.mkdir(parents=True)
            for executable in ("siwave_ng.exe", "siwave.exe"):
                (full / executable).touch()

            with (
                mock.patch.dict(workflow.os.environ, {"ProgramFiles": directory}, clear=True),
                mock.patch.object(workflow.shutil, "which", return_value=None),
            ):
                self.assertEqual(workflow.find_installation(partial, "2026.1"), full.resolve())
                self.assertIsNone(workflow.find_installation(version="2026.2"))
                self.assertEqual(workflow.find_installation(partial, "2026.2"), partial.resolve())

                (partial / "siwave.exe").touch()
                self.assertEqual(workflow.find_installation(partial, "2026.1"), partial.resolve())


class LayoutInputTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def aedb(self):
        source = self.root / "source" / "board.aedb"
        source.mkdir(parents=True)
        (source / "edb.def").write_bytes(b"synthetic input, not a real EDB")
        return source

    def odb_zip(self, additional=()):
        source = self.root / "board.zip"
        with zipfile.ZipFile(source, "w") as archive:
            archive.writestr("job/matrix/matrix", "synthetic matrix")
            archive.writestr("job/steps/pcb/profile", "synthetic profile")
            for name, body in additional:
                archive.writestr(name, body)
        return source

    def test_preflight_accepts_odb_structure_without_claiming_it_is_simulated(self):
        source = self.odb_zip()
        self.assertEqual(workflow.check_layout(source), source.resolve())

    def test_zip_is_staged_with_the_wrapper_expected_by_pyedb(self):
        for wrapper in ("", "job/"):
            with self.subTest(wrapper=wrapper):
                source = self.root / "board.ZIP"
                with zipfile.ZipFile(source, "w") as archive:
                    if wrapper:
                        archive.writestr(wrapper, b"")
                    archive.writestr(wrapper + "matrix/matrix", b"matrix")
                    archive.writestr(wrapper + "steps/pcb/profile", b"profile")
                before = source.read_bytes()
                output = self.root / ("wrapped" if wrapper else "flat")
                target = workflow.copy_input(source, output)
                self.assertEqual(target.name, "layout.zip")
                with zipfile.ZipFile(target) as archive:
                    self.assertEqual(archive.read("layout/matrix/matrix"), b"matrix")
                    self.assertEqual(archive.read("layout/steps/pcb/profile"), b"profile")
                    roots = {name.split("/")[0] for name in archive.namelist()}
                    self.assertEqual(roots, {"layout"})
                self.assertEqual(source.read_bytes(), before)

    def test_translator_filenames_match_pinned_pyedb_extensions(self):
        for extension in (".TGZ", ".tar.gz"):
            with self.subTest(extension=extension):
                source = self.root / f"board{extension}"
                payload = self.root / "payload"
                payload.write_bytes(b"fixture")
                with tarfile.open(source, "w:gz") as archive:
                    archive.add(payload, arcname="job/matrix/matrix")
                    archive.add(payload, arcname="job/steps/pcb/profile")
                target = workflow.copy_input(source, self.root / f"run{extension}")
                self.assertEqual(target.name, "layout.tgz")
                self.assertEqual(target.read_bytes(), source.read_bytes())

        for extension in (".XML", ".CVG"):
            with self.subTest(extension=extension):
                source = self.root / f"board{extension}"
                source.write_bytes(b"<IPC-2581/>")
                target = workflow.copy_input(source, self.root / f"run{extension}")
                self.assertEqual(target.name, "layout.xml")
                self.assertEqual(target.read_bytes(), source.read_bytes())

    def test_gerber_zip_is_not_a_simulation_layout(self):
        source = self.root / "gerbers.zip"
        with zipfile.ZipFile(source, "w") as archive:
            archive.writestr("top.GTL", "G04 Test*")
        with self.assertRaisesRegex(workflow.WorkflowError, "Gerber ZIP"):
            workflow.check_layout(source)

    def test_archive_traversal_and_windows_drive_paths_are_rejected(self):
        for name in ("../outside.txt", "job/../../outside", "..\\outside", "C:/outside"):
            with self.subTest(name=name):
                source = self.odb_zip([(name, "do not extract")])
                with self.assertRaisesRegex(workflow.WorkflowError, "unsafe path"):
                    workflow.check_layout(source)

    def test_zip_symbolic_link_is_rejected(self):
        source = self.odb_zip()
        info = zipfile.ZipInfo("job/linked")
        info.create_system = 3
        info.external_attr = 0o120777 << 16
        with zipfile.ZipFile(source, "a") as archive:
            archive.writestr(info, "../../outside")
        with self.assertRaisesRegex(workflow.WorkflowError, "symbolic link"):
            workflow.check_layout(source)

    def test_windows_trailing_dot_and_space_aliases_are_rejected(self):
        for name in ("job/.. /outside", "job/.. ./outside", "job/folder./data"):
            with self.subTest(name=name):
                source = self.odb_zip([(name, "do not extract")])
                with self.assertRaisesRegex(workflow.WorkflowError, "unsafe path"):
                    workflow.check_layout(source)

    def test_xml_entity_declaration_after_a_long_comment_is_rejected(self):
        source = self.root / "board.xml"
        source.write_text(
            "<!-- IPC-2581 " + "x" * 100_000 + " -->\n"
            '<!DOCTYPE IPC-2581 [<!ENTITY external SYSTEM "file:///private">]>\n'
            "<IPC-2581/>"
        )
        with self.assertRaisesRegex(workflow.WorkflowError, "entities/DOCTYPE"):
            workflow.check_layout(source)

    def test_tar_symbolic_link_is_rejected(self):
        source = self.root / "board.tgz"
        with tarfile.open(source, "w:gz") as archive:
            info = tarfile.TarInfo("job/linked")
            info.type = tarfile.SYMTYPE
            info.linkname = "../../outside"
            archive.addfile(info)
        with self.assertRaisesRegex(workflow.WorkflowError, "link or special"):
            workflow.check_layout(source)

    def test_top_level_link_is_checked_before_resolving_it(self):
        source = self.aedb()
        alias = self.root / "linked.aedb"
        # Model a link without requiring Windows Developer Mode/admin privileges.
        with (
            mock.patch.object(Path, "resolve", return_value=source),
            mock.patch.object(
                Path, "is_symlink", autospec=True, side_effect=lambda candidate: candidate == alias
            ),
            self.assertRaisesRegex(workflow.WorkflowError, "symbolic link|junction"),
        ):
            workflow.check_layout(alias)

    def test_existing_output_is_not_overwritten(self):
        source = self.aedb()
        output = self.root / "existing"
        output.mkdir()
        sentinel = output / "keep.txt"
        sentinel.write_text("user data")
        with self.assertRaisesRegex(workflow.WorkflowError, "already exists"):
            workflow.copy_input(source, output)
        self.assertEqual(sentinel.read_text(), "user data")

    def test_output_inside_source_is_rejected(self):
        source = self.aedb()
        with self.assertRaisesRegex(workflow.WorkflowError, "non-nested"):
            workflow.copy_input(source, source / "results")

    def test_import_copy_is_separate_and_source_digest_is_unchanged(self):
        source = self.aedb()
        before = workflow.input_digest(source)
        target = workflow.copy_input(source, self.root / "isolated")
        (target / "edb.def").write_bytes(b"changes on copied fixture only")
        self.assertEqual(workflow.input_digest(source), before)
        self.assertNotEqual(target, source)

    def test_non_layout_xml_and_entity_expansion_are_rejected(self):
        source = self.root / "board.xml"
        for body in (b"<netlist />", b'<!DOCTYPE IPC-2581 SYSTEM "file:///secret"><IPC-2581/>'):
            with self.subTest(body=body):
                source.write_bytes(body)
                with self.assertRaises(workflow.WorkflowError):
                    workflow.check_layout(source)


class BindingTests(unittest.TestCase):
    def test_unknown_net_component_pin_and_wrong_net_binding_are_rejected(self):
        for key, value in (
            ("net", "UNKNOWN"),
            ("component", "J404"),
            ("pins", ["99"]),
            ("net", "GND"),
        ):
            with self.subTest(key=key, value=value):
                case = syz_case()
                case["ports"][0]["positive"][key] = value
                with self.assertRaises(workflow.WorkflowError):
                    workflow.check_bindings(case, found_layout())

    def test_dc_copper_case_cannot_span_different_rails(self):
        case = dc_case()
        case["loads"][0]["positive"] = endpoint("J2", 1, "P")
        with self.assertRaisesRegex(workflow.WorkflowError, "different rails"):
            workflow.check_bindings(case, found_layout())

    def test_two_port_terminals_cannot_be_on_the_same_net(self):
        case = syz_case()
        case["ports"][0]["negative"] = endpoint("J2", 1, "P")
        with self.assertRaisesRegex(workflow.WorkflowError, "different nets"):
            workflow.check_bindings(case, found_layout())


class FakeSiwave:
    """Call recorder for our adapter; not an electromagnetic solver."""

    def __init__(self):
        self.groups = []
        self.ports = []
        self.setups = []
        self.voltages = []
        self.currents = []

    def create_pin_group(self, component, pins, name):
        self.groups.append((component, list(pins), name))
        return name, object()

    def create_circuit_port_on_pin_group(self, positive, negative, impedance, name):
        self.ports.append((positive, negative, impedance, name))
        return True

    def add_siwave_syz_analysis(self, **kwargs):
        self.setups.append(kwargs)
        return object()

    def create_voltage_source_on_pin_group(self, positive, negative, magnitude, name):
        self.voltages.append((positive, negative, magnitude, name))
        return True

    def create_current_source_on_pin_group(self, positive, negative, magnitude, name):
        self.currents.append((positive, negative, magnitude, name))
        return True

    def add_siwave_dc_analysis(self, name):
        setup = FakeDcSetup()
        self.setups.append(setup)
        return setup


class FakeDcSetup:
    def __init__(self):
        self.dc_ir = type("DcIr", (), {"source_terms_to_ground": {}})()
        self.settings = SimpleNamespace(dc=SimpleNamespace(plot_jv=False))

    def add_source_terminal_to_ground(self, name, terminal):
        self.dc_ir.source_terms_to_ground[name] = terminal
        # PyEDB 0.88.0 returns None here, not a success Boolean.
        return None


class FakeEdb:
    def __init__(self, path):
        self.edbpath = str(path)
        self.setups = {}
        self.ports = {}
        self.siwave = FakeSiwave()
        self.closed = False

    def save(self):
        (Path(self.edbpath) / "adapter-test-changes.json").write_text("{}")
        return True

    save_edb = save

    def close_edb(self):
        self.closed = True
        return True


class ExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source" / "board.aedb"
        self.source.mkdir(parents=True)
        (self.source / "edb.def").write_bytes(b"synthetic source")
        self.before = workflow.input_digest(self.source)
        self.output = self.root / "job"
        self.opened = []

    def open_fake(self, path, root, version="2026.1"):
        edb = FakeEdb(path)
        self.opened.append(edb)
        return edb

    def prepare(self, **kwargs):
        case = kwargs.pop("case", None) or syz_case()
        with (
            mock.patch.object(workflow, "open_edb", side_effect=self.open_fake),
            mock.patch.object(workflow, "inventory", return_value=copy.deepcopy(found_layout())),
            mock.patch.object(workflow, "apply_stackup"),
        ):
            return workflow.prepare_case(
                self.source,
                config(case),
                case,
                self.output,
                kwargs.pop("root", None),
                **kwargs,
            )

    def runtime(self):
        root = self.root / "runtime"
        root.mkdir()
        for name in ("siwave.exe", "siwave_ng.exe"):
            (root / name).write_bytes(b"not an executable; tests never run this")
        return root

    def test_preparation_uses_copied_edb_pin_groups_and_does_not_claim_simulation(self):
        with mock.patch.object(workflow, "run_process") as process:
            result = self.prepare()
        self.assertEqual(result["status"], "prepared")
        self.assertIs(result["simulation_performed"], False)
        self.assertEqual(workflow.input_digest(self.source), self.before)
        self.assertTrue(self.opened[0].closed)
        self.assertEqual(len(self.opened[0].siwave.groups), 4)
        self.assertEqual([p[2] for p in self.opened[0].siwave.ports], [100, 100])
        self.assertEqual(self.opened[0].siwave.setups[0]["sweeptype"], 0)
        self.assertIn("ExecSyzSim", (self.output / "solve.exec").read_text())
        process.assert_not_called()

    def test_dc_preparation_checks_void_grounding_method_by_readback(self):
        result = self.prepare(case=dc_case())
        self.assertEqual(result["status"], "prepared")
        self.assertIs(result["simulation_performed"], False)
        siwave = self.opened[0].siwave
        self.assertEqual(siwave.setups[0].dc_ir.source_terms_to_ground, {"arc_vrm": 1})
        self.assertIs(siwave.setups[0].settings.dc.plot_jv, True)
        self.assertNotEqual(siwave.voltages[0][0], siwave.voltages[0][1])
        self.assertEqual(siwave.voltages[0][2], 12)
        self.assertEqual(siwave.currents[0][2], 0.25)
        self.assertEqual(workflow.input_digest(self.source), self.before)
        self.assertIn("ExecDcSim", (self.output / "solve.exec").read_text())

    def test_failed_solver_writes_failed_status_and_cannot_claim_solved(self):
        with mock.patch.object(
            workflow, "run_process", side_effect=workflow.WorkflowError("synthetic solver failure")
        ):
            with self.assertRaisesRegex(workflow.WorkflowError, "synthetic solver failure"):
                self.prepare(root=self.runtime(), solve=True)
        status = json.loads((self.output / "status.json").read_text())
        self.assertEqual(status["status"], "failed")
        self.assertIs(status["simulation_performed"], False)
        self.assertEqual(workflow.input_digest(self.source), self.before)

    def test_empty_numerical_export_cannot_claim_solved(self):
        def fake_process(arguments, output, log_name, timeout):
            if log_name == "solver.log":
                (output / "layout.siw").write_bytes(b"synthetic project")
            else:
                workflow.write_json(output / "export-ok.json", {"exported": True})
                (output / "channel.s2p").write_text(
                    "! Header-only fixture, not solved data\n# Hz S RI R 100\n"
                )

        with mock.patch.object(workflow, "run_process", side_effect=fake_process):
            with self.assertRaisesRegex(workflow.WorkflowError, "numerical"):
                self.prepare(root=self.runtime(), solve=True)
        status = json.loads((self.output / "status.json").read_text())
        self.assertEqual(status["status"], "failed")
        self.assertIs(status["simulation_performed"], False)

    def test_subprocess_failure_is_not_swallowed(self):
        self.output.mkdir()
        failure = subprocess.CalledProcessError(7, ["synthetic-solver"])
        with mock.patch.object(workflow.subprocess, "run", side_effect=failure):
            with self.assertRaisesRegex(workflow.WorkflowError, "process failed"):
                workflow.run_process(["synthetic-solver"], self.output, "solver.log", 1)
        self.assertTrue((self.output / "solver.log").is_file())


class ResultsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.output = Path(self.temp.name)
        workflow.write_json(self.output / "export-ok.json", {"exported": True})

    def test_header_only_touchstone_is_rejected(self):
        (self.output / "channel.s2p").write_text(
            "! Synthetic header-only export\n# Hz S RI R 100\n"
        )
        with self.assertRaisesRegex(workflow.WorkflowError, "numerical"):
            workflow.verify_results(syz_case(), self.output)

    def test_malformed_and_nonfinite_touchstone_data_are_rejected(self):
        for row in ("1000000 garbage\n", "1000000 NaN 0 0 0 0 0 0 0\n"):
            with self.subTest(row=row):
                (self.output / "channel.s2p").write_text(
                    "! Synthetic invalid data fixture\n# Hz S RI R 100\n" + row
                )
                with self.assertRaises(workflow.WorkflowError):
                    workflow.verify_results(syz_case(), self.output)

    def test_finite_two_port_record_is_accepted_as_export_data_not_em_validation(self):
        result = self.output / "channel.s2p"
        result.write_text(
            "! Synthetic numerical parser fixture\n# Hz S RI R 100\n"
            "1000000 0.1 0 0.9 0 0.9 0 0.1 0\n"
        )
        self.assertEqual(workflow.verify_results(syz_case(), self.output), [result])

    def test_export_success_marker_is_required_even_when_a_file_exists(self):
        (self.output / "export-ok.json").unlink()
        (self.output / "channel.s2p").write_text("# Hz S RI R 100\n1 0 0 1 0 1 0 0 0\n")
        with self.assertRaisesRegex(workflow.WorkflowError, "confirm"):
            workflow.verify_results(syz_case(), self.output)

    def test_header_only_dc_results_are_rejected(self):
        (self.output / "dcir.htm").write_text("<html>fixture</html>")
        for name in ("voltage_sources.txt", "current_sources.txt"):
            (self.output / name).write_text("Name\tVoltage\tCurrent\nNo solver data\n")
        with self.assertRaises(workflow.WorkflowError):
            workflow.verify_results(dc_case(), self.output)

    def test_dc_export_with_finite_numeric_rows_is_accepted(self):
        (self.output / "dcir.htm").write_text("<html>synthetic report fixture</html>")
        (self.output / "voltage_sources.txt").write_text(
            "Name\tVoltage\tCurrent\narc_vrm\t12\t.25\n"
        )
        (self.output / "current_sources.txt").write_text(
            "Name\tVoltage\tCurrent\narc_load1\t11.99\t.25\n"
        )
        self.assertEqual(len(workflow.verify_results(dc_case(), self.output)), 3)


if __name__ == "__main__":
    unittest.main()
