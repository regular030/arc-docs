"""Offline native-binding and source-only mutation guards; no physics validation."""

import contextlib
import copy
import io
import json
import unittest

import siwave_gui_rail_cases as rail
import siwave_gui_source_sensitivity as move
from test_siwave_gui_rail_cases import RailDoc
from test_siwave_gui_reference import STAMP, Files, TextBuilder


class SensitivityDoc(RailDoc):
    def __init__(self, fs):
        super().__init__(fs)
        self.placements = []
        self.ground_nodes = {}
        self.operation_events = []
        self.corrupt_baseline = False
        with contextlib.redirect_stdout(io.StringIO()):
            prior = rail.prepare(self, fs, TextBuilder, STAMP)
        prior.update(
            status="DCIR_COMPLETED_NUMERIC_EXPORTS_REVIEWED",
            completed=True,
            adaptive_passes=6,
            final_error_percent=0.489550,
            temperature_c=100,
            load_voltages_v={"ARC_RAIL_L%02d" % i: 3.25 for i in range(1, 15)},
        )
        self.directory = move.SOURCE_DIR
        fs.files[move.SOURCE_FILE] = "synthetic solved baseline"
        fs.files[move.PRIOR_REPORT] = json.dumps(prior)
        fs.files[move.DC_LOG] = (
            'DC simulation "r" completed on host at Mon Dec 7 09:15:40 2026\n'
            "Solution converged after 6 passes"
        )
        fs.files[move.LOAD_TABLE] = "Ref\tCurrent\tVoltage\n" + "\n".join(
            "ARC_RAIL_L%02d\t0.214285714\t3.25" % i for i in range(1, 15)
        )
        fs.files[move.SOURCE_TABLE] = "ARC_RAIL_VRM\t3.3\t3"
        self.pins[("U29", "3")] = "LOGIC_3V3"
        self.pins[("U29", "4")] = "GND"
        self.solutions = {"r"}
        self.ground_nodes = {move.OLD_SOURCE: 1}
        self.mutations.clear()
        self.placements = []
        self.corrupt_baseline = False
        self.operation_events = []

    def ScrGetPinsOnNet(self, net, part, ref, pins, parts, refs):
        if ref != "U29":
            return super().ScrGetPinsOnNet(net, part, ref, pins, parts, refs)
        self.assert_plain_lists(pins, parts, refs)
        matches = [
            p
            for (r, p), value in self.pins.items()
            if r == ref and value == net and part in ("ANY", move.EXPECTED_PART)
        ]
        pins[:] = matches
        parts[:] = [move.EXPECTED_PART] * len(matches)
        refs[:] = [ref] * len(matches)
        return True

    @staticmethod
    def assert_plain_lists(*values):
        assert all(isinstance(value, list) for value in values)

    def ScrGetCktElemTerminalNetNames(self, name, kind, positive, negative):
        assert isinstance(positive, TextBuilder) and isinstance(negative, TextBuilder)
        assert kind == ("vsource" if name in (move.OLD_SOURCE, move.NEW_SOURCE) else "csource")
        p, n = self.port_terminals[name]
        positive.Append(p)
        negative.Append(n)
        return self.native_results.get("terminal_readback", 0)

    def IsSolutionDataAvailable(self, name):
        raise AssertionError("IsSolutionDataAvailable supports SYZ, not DC IR")

    def ScrActivateCktElem(self, name, kind, enabled):
        assert (name, kind, enabled) == (move.OLD_SOURCE, "vsource", False)
        self.operation_events.append(("deactivate", name, enabled))
        self.mutation("deactivate_old_vrm")
        self.active_excitations["Voltage Sources"] = []
        return 0

    def ScrPlaceCircuitElement(self, *args):
        self.placements.append(args)
        return super().ScrPlaceCircuitElement(*args)

    def ScrSetIdealGroundNodeInDcSimulation(self, source, terminal):
        active = any(
            source == entry.rsplit(None, 1)[-1]
            for category in ("Voltage Sources", "Current Sources")
            for entry in self.active_excitations.get(category, [])
        )
        self.operation_events.append(("ground", source, terminal, active))
        if not active:
            return False
        success = self.native_results.get("ideal_ground", True)
        if success:
            self.ground_nodes[source] = terminal
        return success

    def Save(self):
        if self.corrupt_baseline:
            self.fs.files[move.SOURCE_FILE] += "changed"
        return super().Save()


class SourceSensitivityTests(unittest.TestCase):
    def setUp(self):
        self.fs = Files()
        self.doc = SensitivityDoc(self.fs)

    def execute(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return move.prepare(self.doc, self.fs, TextBuilder, STAMP, vars(rail))

    def summary(self):
        path = next(p for p in self.fs.files if p.endswith("source-sensitivity-summary.json"))
        return json.loads(self.fs.files[path])

    def alter_prior(self, change):
        prior = json.loads(self.fs.files[move.PRIOR_REPORT])
        change(prior)
        self.fs.files[move.PRIOR_REPORT] = json.dumps(prior)

    def test_only_vrm_moves_with_original_current_objects_and_baseline_preserved(self):
        old_elements = copy.deepcopy(self.doc.elements)
        original_hash = self.fs.digest(move.SOURCE_FILE)
        result = self.execute()
        self.assertEqual(result["status"], "PREPARED_REQUIRES_GUI_REVIEW")
        self.assertFalse(result["solve_started"])
        self.assertFalse(result["board_pass"])
        self.assertFalse(result["old_solution_r_valid_for_new_source"])
        self.assertEqual(self.doc.solutions, {"r"})
        self.assertEqual(self.doc.simulation, ("dc", "u"))
        self.assertEqual(self.fs.digest(move.SOURCE_FILE), original_hash)
        self.assertNotEqual(self.doc.directory, move.SOURCE_DIR)
        self.assertEqual(self.doc.ground_nodes, {move.OLD_SOURCE: 0, move.NEW_SOURCE: 1})
        self.assertEqual(rail.active_refs(self.doc, "Voltage Sources"), [move.NEW_SOURCE])
        self.assertEqual(len(self.doc.placements), 1)
        actual = self.doc.placements[0]
        self.assertEqual(actual[2], 5)
        self.assertEqual(actual[5:7], ("U29", "3"))
        self.assertEqual(actual[9:11], ("U29", "4"))
        self.assertEqual(actual[11:], (0.0, 0.0, 0.0, 0.0, 3.3, 0.0))
        for name, args in old_elements.items():
            self.assertEqual(self.doc.elements[name], args)
        self.assertEqual(
            set(self.doc.mutations), {"save_as", "deactivate_old_vrm", "source_creation", "save"}
        )

    def test_unsolved_baseline_blocks_before_save(self):
        self.alter_prior(lambda p: p.update(completed=False))
        with self.assertRaisesRegex(RuntimeError, "Reviewed completed DC status missing"):
            self.execute()
        self.assertFalse(self.doc.mutations)

    def test_empty_selection_restored_only_after_save_as_with_baseline_preserved(self):
        self.doc.selected_nets.clear()
        original_hash = self.fs.digest(move.SOURCE_FILE)
        setter = self.doc.ScrNetSetSelected
        writes = []

        def derivative_only(net, enabled):
            self.assertNotEqual(self.doc.directory, move.SOURCE_DIR)
            writes.append((net, enabled))
            return setter(net, enabled)

        self.doc.ScrNetSetSelected = derivative_only
        result = self.execute()
        self.assertEqual(self.doc.selected_nets, move.NETS)
        self.assertEqual(writes, [("GND", True), ("LOGIC_3V3", True)])
        self.assertEqual(self.fs.digest(move.SOURCE_FILE), original_hash)
        self.assertEqual(result["analysis_selection_restoration"]["baseline_selected"], [])
        self.assertEqual(
            set(result["analysis_selection_restoration"]["derivative_selected"]), move.NETS
        )

    def test_partial_or_unexpected_selection_rejected_before_save_as(self):
        for selected in ({"GND"}, {"LOGIC_3V3", "GND", "DUMMY"}, {"+12V"}):
            with self.subTest(selected=selected):
                self.setUp()
                self.doc.net_states["+12V"] = False
                self.doc.selected_nets = selected
                with self.assertRaisesRegex(RuntimeError, "Selected nets differ"):
                    self.execute()
                self.assertFalse(self.doc.mutations)

    def test_dc_specific_evidence_must_agree_before_save(self):
        for wrong in ("log", "table", "missing", "infinite", "count"):
            with self.subTest(wrong=wrong):
                self.setUp()
                if wrong == "log":
                    self.fs.files[move.DC_LOG] = "DC simulation failed; 6 passes"
                elif wrong == "table":
                    self.fs.files[move.LOAD_TABLE] = self.fs.files[move.LOAD_TABLE].replace(
                        "3.25", "3.10", 1
                    )
                elif wrong == "missing":
                    del self.fs.files[move.SOURCE_TABLE]
                elif wrong == "infinite":
                    self.alter_prior(
                        lambda p: p["load_voltages_v"].update(ARC_RAIL_L01=float("inf"))
                    )
                else:
                    self.alter_prior(lambda p: p["load_voltages_v"].pop("ARC_RAIL_L01"))
                with self.assertRaises(RuntimeError):
                    self.execute()
                self.assertFalse(self.doc.mutations)

    def test_wrong_source_pad_or_current_provenance_blocks_before_save(self):
        changes = [
            lambda p: p["voltage_source"]["negative"].update(pin="4"),
            lambda p: p["current_loads"][0].update(magnitude=0.5),
            lambda p: p["current_loads"][0].update(target_id="imu_front"),
            lambda p: p["current_loads"][0]["positive"].update(pin="1"),
        ]
        for change in changes:
            with self.subTest(change=change):
                self.setUp()
                self.alter_prior(change)
                with self.assertRaises(RuntimeError):
                    self.execute()
                self.assertFalse(self.doc.mutations)

    def test_extra_current_or_passive_model_blocks_before_save(self):
        for category in ("Current Sources", "RLC", "Ports"):
            with self.subTest(category=category):
                self.setUp()
                if category == "RLC":
                    self.doc.active_rlc = ["unexpected R999"]
                else:
                    self.doc.active_excitations.setdefault(category, []).append("extra X999")
                with self.assertRaises(RuntimeError):
                    self.execute()
                self.assertFalse(self.doc.mutations)

    def test_wrong_native_u29_part_blocks_before_save(self):
        helper = dict(vars(rail))
        helper["endpoint"] = lambda *args: dict(rail.endpoint(*args), part="incorrect-part")
        with self.assertRaisesRegex(RuntimeError, "Native U29 part identity differs"):
            move.prepare(self.doc, self.fs, TextBuilder, STAMP, helper)
        self.assertFalse(self.doc.mutations)

    def test_pg_and_stack_guards_block_before_save(self):
        for wrong in ("pg", "layer"):
            with self.subTest(wrong=wrong):
                self.setUp()
                if wrong == "pg":
                    self.doc.power_ground_nets.append("+12V")
                else:
                    self.doc.layers[rail.STACK[0][0]] += 0.01
                with self.assertRaises(RuntimeError):
                    self.execute()
                self.assertFalse(self.doc.mutations)

    def test_baseline_integrity_rechecked_after_save(self):
        self.doc.corrupt_baseline = True
        with self.assertRaisesRegex(RuntimeError, "Preparation did not complete"):
            self.execute()
        self.assertEqual(self.summary()["error"], "Baseline source file changed")

    def test_failed_ground_setter_does_not_report_prepared(self):
        self.doc.native_results["ideal_ground"] = False
        with self.assertRaises(RuntimeError):
            self.execute()
        self.assertEqual(self.summary()["status"], "FAILED")
        self.assertEqual(rail.active_refs(self.doc, "Voltage Sources"), [move.OLD_SOURCE])
        self.assertEqual(self.doc.ground_nodes[move.OLD_SOURCE], 1)
        self.assertFalse(self.doc.placements)

    def test_old_reference_cleared_while_source_active_before_deactivation(self):
        self.execute()
        cleared = ("ground", move.OLD_SOURCE, 0, True)
        inactive = ("deactivate", move.OLD_SOURCE, False)
        self.assertLess(
            self.doc.operation_events.index(cleared), self.doc.operation_events.index(inactive)
        )

    def test_fixture_rejects_ground_reference_setter_for_inactive_source(self):
        self.doc.active_excitations["Voltage Sources"] = []
        self.assertFalse(self.doc.ScrSetIdealGroundNodeInDcSimulation(move.OLD_SOURCE, 0))
        self.assertEqual(self.doc.ground_nodes[move.OLD_SOURCE], 1)

    def test_loader_hash_failure_stops_before_executing_helper(self):
        class Rejected:
            def read_verified(self, name, digest):
                self.actual = name, digest
                raise RuntimeError("Pinned helper SHA256 mismatch")

        fs = Rejected()
        with self.assertRaisesRegex(RuntimeError, "SHA256 mismatch"):
            move.load_helper(fs)
        self.assertEqual(fs.actual, (move.HELPER_FILE, move.HELPER_SHA256))


if __name__ == "__main__":
    unittest.main()
