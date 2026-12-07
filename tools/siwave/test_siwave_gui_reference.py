"""Offline guards with synthetic native-API fakes; no solver or physics validation."""

import contextlib
import copy
import hashlib
import io
import json
import unittest

import siwave_gui_reference as gui

STAMP = "20261207T1200001234567Z"


def touchstone():
    return "# MHz S RI R 100\n" + "\n".join(
        str(frequency) + " " + " ".join(["0"] * 128) for frequency in range(1, 201)
    )


class Ref:
    Value = None


class Files:
    def __init__(self):
        self.files = {gui.SOURCE_FILE: "synthetic source, not an SIwave project"}
        self.directories = set()

    def exists(self, path):
        return path in self.files or path in self.directories

    def mkdir(self, path):
        self.directories.add(path)

    def write(self, path, value):
        self.files[path] = value

    def read(self, path):
        return self.files[path]

    def digest(self, path):
        return hashlib.sha256(self.files[path].encode()).hexdigest()

    def summary(self):
        paths = [path for path in self.files if path.endswith("reference-summary.json")]
        return json.loads(self.files[paths[-1]])


class NativeDoc:
    def __init__(self, fs):
        self.fs = fs
        self.name = gui.SOURCE_STEM
        self.directory = gui.SOURCE_DIR
        self.layers = {name: thickness for name, thickness, _ in gui.STACKUP}
        self.materials = {name: "source material" for name in self.layers}
        self.fills = {}
        self.pins = {}
        for _, ends, prefix in gui.CASES:
            for component, positive, negative in ends:
                self.pins[(component, positive)] = prefix + "_P"
                self.pins[(component, negative)] = prefix + "_N"
        self.net_states = {
            net: False for net in gui.CRITICAL_NETS | set(gui.POWER_GROUND_NETS) | {"$NONE$"}
        }
        self.power_ground_nets = []
        self.selected_nets = set()
        self.solver_options = {}
        self.mutations = []
        self.port_names = []
        self.active_rlc = []
        self.active_excitations = {}
        self.native_results = {}
        self.export_text = touchstone()
        self.emit_export = True
        self.duplicate_endpoint = False
        self.bad_pin_net = False
        self.unit = "mm"

    def mutation(self, name, default=True):
        self.mutations.append(name)
        return self.native_results.get(name, default)

    def GetActiveProject(self):
        return self

    def GetName(self):
        return self.name

    def GetFileDir(self):
        return self.directory

    def ScrGetLayerNameList(self):
        return list(self.layers)

    def ScrGetLayoutLengthUnit(self):
        return self.unit

    def ScrGetLayerThickness(self, layer):
        return self.layers[layer]

    def ScrGetLayerMaterial(self, layer):
        return self.materials[layer]

    def ScrGetMetalLayerFillerMaterial(self, layer):
        return self.fills[layer]

    def ScrGetNetNameList(self):
        return list(self.net_states)

    def ScrNetIsDisjoint(self, net):
        value = self.net_states[net]
        if isinstance(value, Exception):
            raise value
        return value

    def ScrGetPinsOnNet(self, net, part, ref, pins, parts, refs):
        matches = [(r, p) for (r, p), value in self.pins.items() if r == ref and value == net]
        if self.duplicate_endpoint:
            matches *= 2
        pins.Value = [p for _, p in matches]
        parts.Value = ["actual-part-" + r for r, _ in matches]
        refs.Value = [r for r, _ in matches]
        return True

    def ScrGetPinsOnPart(self, part, ref, pins, nets):
        matches = [(p, net) for (r, p), net in self.pins.items() if r == ref]
        pins.Value = [p for p, _ in matches]
        nets.Value = ["WRONG_NET" if self.bad_pin_net else net for _, net in matches]
        return True

    def ScrGetActiveComponentList(self, category):
        return (
            list(self.active_rlc)
            if category == "RLC"
            else self.active_excitations.get(category, [])
        )

    def ScrSetPowerGroundNets(self, names, append):
        assert append is False
        self.power_ground_nets = list(names)
        return self.mutation("power_ground")

    def ScrGetPwrGndNetNameList(self):
        return self.power_ground_nets

    def ScrNetSetSelected(self, name, enabled):
        assert name != "$NONE$" and enabled is True
        self.selected_nets.add(name)
        return self.mutation("net_selection", None)

    def ScrNetIsSelected(self, name):
        return name in self.selected_nets

    def set_option(self, name, enabled):
        self.solver_options[name] = enabled
        return self.mutation(name, None)

    def ScrEnableTraceCoupling(self, enabled):
        return self.set_option("ScrEnableTraceCoupling", enabled)

    def ScrEnableCoPlaneCoupling(self, enabled):
        return self.set_option("ScrEnableCoPlaneCoupling", enabled)

    def ScrEnableSplitPlaneCoupling(self, enabled):
        return self.set_option("ScrEnableSplitPlaneCoupling", enabled)

    def ScrEnableCavityFieldCoupling(self, enabled):
        return self.set_option("ScrEnableCavityFieldCoupling", enabled)

    def ScrSIwaveEnableReturnCurrentDistribution(self, enabled):
        return self.set_option("ScrSIwaveEnableReturnCurrentDistribution", enabled)

    def ScrSetSyzInterpSweep(self, enabled):
        return self.set_option("ScrSetSyzInterpSweep", enabled)

    def ScrSIwaveSyzComputeExactDcPoint(self, enabled):
        return self.set_option("ScrSIwaveSyzComputeExactDcPoint", enabled)

    def ScrSIwaveSyzEnforceCausality(self, enabled):
        return self.set_option("ScrSIwaveSyzEnforceCausality", enabled)

    def ScrSIwaveSyzEnforcePassivity(self, enabled):
        return self.set_option("ScrSIwaveSyzEnforcePassivity", enabled)

    def ScrSaveProjectAs(self, destination):
        result = self.mutation("save_as")
        if result is True:
            self.name = destination.rsplit("/", 1)[1]
            self.directory = destination.rsplit("/", 1)[0]
            self.fs.files[destination + ".siw"] = copy.copy(self.fs.files[gui.SOURCE_FILE])
        return result

    def ScrActivateCktElem(self, name, kind, enabled):
        self.mutation("deactivate")
        if kind == "res":
            self.active_rlc.remove(name)
            return 0
        return 3

    def ScrAddMaterial(self, kind, name, dk, df):
        return self.mutation("add_material", 0)

    def ScrEditMaterial(self, kind, name, dk, df):
        return self.mutation("edit_material", 0)

    def ScrSetLayerMaterial(self, layer, material):
        self.materials[layer] = material
        return self.mutation("layer_material")

    def ScrSetMetalLayerFillerMaterial(self, layer, material):
        self.fills[layer] = material
        return self.mutation("fill_material")

    def ScrPlaceCircuitElement(
        self,
        name,
        part,
        kind,
        ptype,
        ppart,
        pref,
        ppin,
        ntype,
        npart,
        nref,
        npin,
        cap,
        ind,
        res,
        z,
        mag,
        phase,
    ):
        assert kind == 3 and ptype == ntype == 0 and z == 100.0
        assert ppart == "actual-part-" + pref and npart == "actual-part-" + nref
        assert self.pins[(pref, ppin)].endswith("_P")
        assert self.pins[(nref, npin)].endswith("_N")
        self.port_names.append(name)
        return self.mutation("create_port")

    def ScrClearAllSweeps(self, kind):
        assert kind == "syz"
        return self.mutation("clear_sweep")

    def ScrAppendSteppedSweep(self, kind, start, stop, step):
        assert (kind, start, stop, step) == ("syz", 1e6, 200e6, 1e6)
        return self.mutation("append_sweep")

    def ScrSetSimulationName(self, kind, name):
        return self.mutation("simulation_name")

    def ScrUseTouchstonePortRemapping(self, enabled):
        assert enabled is False
        return self.mutation("remapping")

    def ScrSetTouchstonePortOrder(self, names):
        assert names == self.port_names
        return self.mutation("port_order")

    def Save(self):
        self.mutation("save")
        return None

    def ScrRunSyzParameterSimulation(self):
        return self.mutation("solve", 0)

    def GetNetworkDataSolutionDefinition(self, simulation):
        return list(self.port_names)

    def ScrExportNamedSimToTouchstone(self, kind, simulation, prefix):
        result = self.mutation("export", 0)
        if self.emit_export:
            self.fs.write(prefix + ".s8p", self.export_text)
        return result


class ReferenceWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.fs = Files()
        self.doc = NativeDoc(self.fs)

    def execute(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return gui.run(self.doc, self.fs, Ref, STAMP)

    def rejected_before_mutation(self):
        with self.assertRaises(RuntimeError):
            self.execute()
        self.assertEqual(self.doc.mutations, [])

    def test_synthetic_success_is_explicitly_preliminary_shared_network(self):
        original = self.fs.digest(gui.SOURCE_FILE)
        summary = self.execute()
        self.assertEqual(summary["status"], "SOLVED_PRELIMINARY_REFERENCE_NETWORK")
        self.assertFalse(summary["board_pass"])
        self.assertEqual(len(summary["ports"]), 8)
        self.assertEqual(summary["numerical_export"]["frequency_points"], 200)
        self.assertEqual(len(summary["case_mapping"]), 4)
        self.assertTrue(
            all(
                item["status"] == "PART_OF_SHARED_8PORT_NETWORK"
                for item in summary["case_mapping"]
            )
        )
        self.assertTrue(
            all(value == "NOT_RUN" for value in summary["other_analysis_classes"].values())
        )
        self.assertEqual(original, self.fs.digest(gui.SOURCE_FILE))
        self.assertNotEqual(self.doc.directory, gui.SOURCE_DIR)

    def test_wrong_source_basename_rejected(self):
        self.doc.name = "another-board"
        self.rejected_before_mutation()

    def test_wrong_source_directory_rejected(self):
        self.doc.directory += "/other"
        self.rejected_before_mutation()

    def test_existing_run_directory_rejected(self):
        self.fs.directories.add(gui.SOURCE_DIR + "/arc-prelim-reference-" + STAMP)
        self.rejected_before_mutation()

    def test_thousandfold_copper_error_rejected(self):
        self.doc.layers["top_layer"] *= 1000
        self.rejected_before_mutation()

    def test_changed_dielectric_rejected(self):
        self.doc.layers["dielectric_2"] += 0.1
        self.rejected_before_mutation()

    def test_nan_thickness_rejected(self):
        self.doc.layers["top_layer"] = float("nan")
        self.rejected_before_mutation()

    def test_unknown_unit_rejected(self):
        self.doc.unit = "unknown"
        self.rejected_before_mutation()

    def test_explicit_meter_conversion(self):
        self.doc.unit = "m"
        self.doc.layers = {key: value / 1000 for key, value in self.doc.layers.items()}
        self.assertAlmostEqual(gui.geometry(self.doc)["total_mm"], 1.538351)

    def test_nonzero_mask_rejected(self):
        self.doc.layers["top_solder_mask_layer"] = 0.02
        self.rejected_before_mutation()

    def test_critical_disjoint_net_blocks_before_model_mutation(self):
        self.doc.net_states["KETH_RX_N"] = True
        self.rejected_before_mutation()
        self.assertEqual(self.fs.summary()["status"], "FAILED")
        self.assertEqual(len(self.fs.summary()["net_coverage"]), len(self.doc.net_states))

    def test_critical_unknown_connectivity_blocks(self):
        self.doc.net_states["ETH_TX_P"] = RuntimeError("native inspection failed")
        self.rejected_before_mutation()

    def test_noncritical_disjoint_net_recorded_without_false_board_pass(self):
        self.doc.net_states["LOGIC_3V3"] = True
        summary = self.execute()
        record = next(x for x in summary["net_coverage"] if x["net"] == "LOGIC_3V3")
        self.assertEqual(record["native_connectivity"], "DISJOINT")
        self.assertEqual(record["analysis_status"], "NOT_RUN")
        self.assertFalse(summary["board_pass"])

    def test_ambiguous_endpoint_blocks(self):
        self.doc.duplicate_endpoint = True
        self.rejected_before_mutation()

    def test_pin_net_mismatch_blocks(self):
        self.doc.bad_pin_net = True
        self.rejected_before_mutation()

    def test_missing_pin_blocks(self):
        del self.doc.pins[("U9", "21")]
        self.rejected_before_mutation()

    def test_existing_active_port_cannot_contaminate_network(self):
        self.doc.active_excitations["Ports"] = ["existing_port"]
        self.rejected_before_mutation()

    def test_unsuccessful_save_as_prevents_material_or_port_changes(self):
        self.doc.native_results["save_as"] = False
        with self.assertRaises(RuntimeError):
            self.execute()
        self.assertEqual(self.doc.mutations, ["save_as"])

    def test_source_change_cannot_claim_success(self):
        original_solve = self.doc.ScrRunSyzParameterSimulation

        def changing_source():
            self.fs.files[gui.SOURCE_FILE] += " changed externally"
            return original_solve()

        self.doc.ScrRunSyzParameterSimulation = changing_source
        with self.assertRaises(RuntimeError):
            self.execute()
        self.assertEqual(self.fs.summary()["status"], "FAILED")
        self.assertEqual(self.fs.summary()["error"], "Original source file changed")

    def test_native_false_is_not_integer_zero_success(self):
        self.doc.native_results["solve"] = False
        with self.assertRaisesRegex(RuntimeError, "integer return"):
            self.execute()
        self.assertNotIn("export", self.doc.mutations)
        self.assertEqual(self.fs.summary()["status"], "FAILED")

    def test_failed_solver_does_not_export(self):
        self.doc.native_results["solve"] = 1
        with self.assertRaises(RuntimeError):
            self.execute()
        self.assertNotIn("export", self.doc.mutations)

    def test_none_cannot_satisfy_boolean_api(self):
        self.doc.native_results["create_port"] = None
        with self.assertRaises(RuntimeError):
            self.execute()
        self.assertNotIn("solve", self.doc.mutations)

    def test_failed_export_cannot_claim_solved_even_if_file_present(self):
        self.doc.native_results["export"] = 2
        with self.assertRaises(RuntimeError):
            self.execute()
        self.assertEqual(self.fs.summary()["status"], "FAILED")

    def test_zero_export_result_without_file_rejected(self):
        self.doc.emit_export = False
        with self.assertRaises(RuntimeError):
            self.execute()

    def test_header_only_or_truncated_touchstone_rejected(self):
        for value in ("# MHz S RI R 100\n", touchstone()[:-4]):
            with self.subTest(value=value[:30]):
                with self.assertRaises(RuntimeError):
                    gui.parse_touchstone(value)

    def test_nan_touchstone_rejected(self):
        with self.assertRaises(RuntimeError):
            gui.parse_touchstone(touchstone().replace(" 0", " nan", 1))

    def test_wrong_frequency_or_reference_rejected(self):
        for value in (touchstone().replace("200 ", "201 "), touchstone().replace("R 100", "R 50")):
            with self.assertRaises(RuntimeError):
                gui.parse_touchstone(value)

    def test_integer_and_boolean_success_contracts_distinct(self):
        gui.ok_zero(0)
        gui.ok_bool(True)
        gui.ok_bool(1)
        for value in (None, False, True, "0", 0.0):
            with self.assertRaises(RuntimeError):
                gui.ok_zero(value)
        for value in (None, False, 0, "1", 1.0, 2):
            with self.assertRaises(RuntimeError):
                gui.ok_bool(value)

    def test_imported_passive_behavior_deactivated_in_copy(self):
        self.doc.active_rlc = ["R1"]
        summary = self.execute()
        self.assertEqual(summary["deactivated_imported_rlc"], ["R1"])
        self.assertLess(
            self.doc.mutations.index("save_as"), self.doc.mutations.index("deactivate")
        )

    def test_power_ground_and_solver_options_pinned_only_in_derivative(self):
        summary = self.execute()
        configuration = summary["solver_configuration"]
        self.assertEqual(
            set(configuration["power_ground_nets_readback"]), set(gui.POWER_GROUND_NETS)
        )
        self.assertEqual(self.doc.selected_nets, set(self.doc.net_states) - {"$NONE$"})
        self.assertEqual(
            self.doc.solver_options,
            {
                "ScrEnableTraceCoupling": True,
                "ScrEnableCoPlaneCoupling": True,
                "ScrEnableSplitPlaneCoupling": True,
                "ScrEnableCavityFieldCoupling": True,
                "ScrSIwaveEnableReturnCurrentDistribution": True,
                "ScrSetSyzInterpSweep": False,
                "ScrSIwaveSyzComputeExactDcPoint": False,
                "ScrSIwaveSyzEnforceCausality": False,
                "ScrSIwaveSyzEnforcePassivity": True,
            },
        )
        self.assertLess(
            self.doc.mutations.index("save_as"), self.doc.mutations.index("power_ground")
        )
        self.assertLess(
            self.doc.mutations.index("ScrSetSyzInterpSweep"), self.doc.mutations.index("solve")
        )

    def test_missing_reviewed_power_net_blocks_before_mutation(self):
        del self.doc.net_states["BOARD_PWR_RAW"]
        self.rejected_before_mutation()

    def test_failed_power_ground_assignment_blocks_solver(self):
        self.doc.native_results["power_ground"] = False
        with self.assertRaises(RuntimeError):
            self.execute()
        self.assertNotIn("solve", self.doc.mutations)

    def test_incomplete_power_ground_readback_blocks_solver(self):
        self.doc.ScrGetPwrGndNetNameList = lambda: ["GND"]
        with self.assertRaises(RuntimeError):
            self.execute()
        self.assertNotIn("solve", self.doc.mutations)

    def test_failed_net_selection_readback_blocks_solver(self):
        self.doc.ScrNetIsSelected = lambda name: False
        with self.assertRaises(RuntimeError):
            self.execute()
        self.assertNotIn("solve", self.doc.mutations)

    def test_unexpected_void_option_response_blocks_solver(self):
        self.doc.native_results["ScrEnableTraceCoupling"] = False
        with self.assertRaises(RuntimeError):
            self.execute()
        self.assertNotIn("solve", self.doc.mutations)


if __name__ == "__main__":
    unittest.main()
