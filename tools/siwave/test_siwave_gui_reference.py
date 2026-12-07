"""Offline guards with synthetic native-API fakes; no solver or physics validation."""

import contextlib
import copy
import hashlib
import io
import json
import unittest

import siwave_gui_reference as gui

STAMP = "20261207T1200001234567Z"
# Reviewed ODB $NONE$ component-pin labels, before native DC1 pin aliasing.
DUMMY_LABELS = (
    "CN3.2 CN3.3 DC1.0 SCREW1.1 SCREW2.1 SCREW3.1 "
    "U1.2 U1.3 U1.4 U1.5 U1.7 U1.8 U1.9 U1.13 U1.14 U1.15 U1.18 U1.19 U1.20 "
    "U1.21 U1.22 U1.23 U1.24 U1.26 U1.28 U1.29 U1.34 U1.37 U1.40 U1.46 U1.47 "
    "U1.48 U1.49 U1.50 U1.53 U1.73 U1.77 U1.78 U1.81 U1.82 U1.85 U1.86 U1.91 "
    "U1.93 U1.96 U1.110 U1.116 U1.125 U1.127 U1.132 U1.133 U1.134 U1.136 "
    "U10.4 U10.5 U10.12 U10.13 U11.7 U12.7 U13.7 U14.4 U15.2 U16.5 U16.7 "
    "U29.2 U29.5 U3.7 U32.6 U32.8 U32.9 U33.8 U33.12 U38.3 U4.13 U8.7 U8.9 "
    "U8.10 U8.16 USBC1.A8 USBC1.B8 DC1.0_1"
).split()


def touchstone(port_count=8):
    return "# MHz S RI R 100\n" + "\n".join(
        str(frequency) + " " + " ".join(["0"] * (2 * port_count * port_count))
        for frequency in range(1, 201)
    )


class TextBuilder:
    """Synthetic mutable text output; models the observed StringBuilder binder."""

    def __init__(self):
        self.value = ""

    def Append(self, value):
        self.value += str(value)
        return self

    def __str__(self):
        return self.value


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

    def digest_text(self, text):
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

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
        for label in DUMMY_LABELS:
            ref, pin = label.rsplit(".", 1)
            self.pins[(ref, pin)] = "DUMMY"
        self.net_states = {
            net: False for net in gui.CRITICAL_NETS | set(gui.POWER_GROUND_NETS) | {"DUMMY"}
        }
        self.power_ground_nets = []
        self.selected_nets = set()
        self.solver_options = {}
        self.mutations = []
        self.port_names = []
        self.port_terminals = {}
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
        assert all(isinstance(value, list) for value in (pins, parts, refs))
        matches = [
            (r, p)
            for (r, p), value in self.pins.items()
            if (ref == "ANY" or r == ref)
            and value == net
            and (part == "ANY" or part == "actual-part-" + r)
        ]
        if self.duplicate_endpoint and net != "DUMMY":
            matches *= 2
        if self.bad_pin_net and part != "ANY":
            matches = []
        pins[:] = [p for _, p in matches]
        parts[:] = ["actual-part-" + r for r, _ in matches]
        refs[:] = [r for r, _ in matches]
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
        if enabled:
            assert name != "DUMMY"
            self.selected_nets.add(name)
        else:
            self.selected_nets.discard(name)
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
        assert "/" not in destination and chr(92) in destination
        destination = destination.replace(chr(92), "/")
        result = self.mutation("save_as")
        if result is True:
            self.name = destination.rsplit("/", 1)[1]
            self.directory = destination.rsplit("/", 1)[0]
            self.fs.files[destination + ".siw"] = copy.copy(self.fs.files[gui.SOURCE_FILE])
        return result

    def ScrActivateCktElem(self, name, kind, enabled):
        self.mutation("deactivate")
        assert not enabled
        for display in self.active_rlc:
            ref = display.rsplit(None, 1)[-1]
            expected = (
                "cap"
                if ref.startswith("C")
                else ("ind" if ref.startswith(("U10_", "L")) else "res")
            )
            if name == ref and kind == expected:
                self.active_rlc.remove(display)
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
        self.port_terminals[name] = (self.pins[(pref, ppin)], self.pins[(nref, npin)])
        return self.mutation("create_port")

    def ScrGetCktElemTerminalNetNames(self, name, kind, positive, negative):
        assert kind == "port"
        if not isinstance(positive, TextBuilder) or not isinstance(negative, TextBuilder):
            raise TypeError("Native terminal outputs require StringBuilder, not list")
        p, n = self.port_terminals[name]
        positive.Append(p)
        negative.Append(n)
        return self.native_results.get("terminal_readback", 0)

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
        assert "/" not in prefix and chr(92) in prefix
        prefix = prefix.replace(chr(92), "/")
        result = self.mutation("export", 0)
        if self.emit_export:
            self.fs.write(prefix + ".s%dp" % len(self.port_names), self.export_text)
        return result


class ReferenceWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.fs = Files()
        self.doc = NativeDoc(self.fs)

    def execute(self, mode="all_ethernet"):
        with contextlib.redirect_stdout(io.StringIO()):
            return gui.run(self.doc, self.fs, list, STAMP, mode, TextBuilder)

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
        self.fs.directories.add(
            gui.reference_paths(gui.SOURCE_DIR, STAMP, 8, self.fs.digest_text)["folder"]
        )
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

    def test_zero_thickness_mask_placeholders_receive_valid_air_material(self):
        summary = self.execute()
        for name in ("top_solder_mask_layer", "bottom_solder_mask_layer"):
            self.assertEqual(self.doc.layers[name], 0.0)
            self.assertEqual(self.doc.materials[name], "ARC_PRELIM_REF_AIR_DF0")
            self.assertNotIn(name, self.doc.fills)
            actual = next(layer for layer in summary["stackup"]["layers"] if layer["name"] == name)
            self.assertEqual(actual["thickness_mm"], 0.0)
        self.assertEqual(
            summary["material_model"]["ARC_PRELIM_REF_AIR_DF0"],
            {"relative_permittivity": 1.0, "loss_tangent": 0.0},
        )
        self.assertTrue(
            any(
                "physical solder mask remains omitted" in assumption
                for assumption in summary["assumptions"]
            )
        )

    def test_mask_material_readback_mismatch_blocks_solver(self):
        original = self.doc.ScrSetLayerMaterial

        def unchanged(name, material):
            if name == "bottom_solder_mask_layer":
                return True
            return original(name, material)

        self.doc.ScrSetLayerMaterial = unchanged
        with self.assertRaisesRegex(RuntimeError, "Layer material readback failed"):
            self.execute()
        self.assertNotIn("solve", self.doc.mutations)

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

    def test_native_endpoint_arrays_are_plain_lists_populated_in_place(self):
        arrays = []

        def make_array():
            value = []
            arrays.append(value)
            return value

        result = gui.endpoint(self.doc, make_array, "ETH_TX_P", "U9", "21")
        self.assertEqual(len(arrays), 6)
        self.assertTrue(all(isinstance(value, list) and value for value in arrays))
        self.assertEqual(arrays[:3], [["21"], ["actual-part-U9"], ["U9"]])
        self.assertEqual(result["net"], "ETH_TX_P")
        self.assertEqual(result["pin"], "21")

    def test_output_array_rejects_old_reference_wrapper(self):
        class ReferenceWrapper:
            Value = ["21"]

        with self.assertRaisesRegex(RuntimeError, "plain Python list"):
            gui.output_values(ReferenceWrapper())

    def test_misaligned_mutated_endpoint_arrays_block(self):
        original = self.doc.ScrGetPinsOnNet

        def inconsistent(net, part, ref, pins, parts, refs):
            result = original(net, part, ref, pins, parts, refs)
            parts[:] = []
            return result

        self.doc.ScrGetPinsOnNet = inconsistent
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
        self.doc.active_rlc = ["SYNTHETIC_RESISTOR R1"]
        summary = self.execute()
        self.assertEqual(
            summary["deactivated_imported_rlc"],
            [
                {
                    "display_entry": "SYNTHETIC_RESISTOR R1",
                    "native_reference": "R1",
                    "element_type": "res",
                    "return_codes": {"cap": 3, "ind": 3, "res": 0},
                }
            ],
        )
        self.assertLess(
            self.doc.mutations.index("save_as"), self.doc.mutations.index("deactivate")
        )

    def test_real_full_display_capacitor_uses_reference_only(self):
        self.doc.active_rlc = ["CGA3E2C0G1H120J070N C1"]
        summary = self.execute()
        removed = summary["deactivated_imported_rlc"][0]
        self.assertEqual(removed["display_entry"], "CGA3E2C0G1H120J070N C1")
        self.assertEqual(removed["native_reference"], "C1")
        self.assertEqual(removed["element_type"], "cap")
        self.assertEqual(removed["return_codes"], {"cap": 0, "ind": 3, "res": 3})

    def test_split_transformer_inductor_references_preserved(self):
        self.doc.active_rlc = ["KMS-1102NL U10_%d" % i for i in range(8)]
        summary = self.execute()
        removed = summary["deactivated_imported_rlc"]
        self.assertEqual(
            [x["native_reference"] for x in removed], ["U10_%d" % i for i in range(8)]
        )
        self.assertEqual([x["element_type"] for x in removed], ["ind"] * 8)

    def test_duplicate_passive_reference_rejected_before_deactivation(self):
        self.doc.active_rlc = ["PART_A C1", "PART_B C1"]
        with self.assertRaisesRegex(RuntimeError, "duplicate native passive"):
            self.execute()
        self.assertNotIn("deactivate", self.doc.mutations)
        self.assertNotIn("solve", self.doc.mutations)

    def test_malformed_passive_display_rejected_before_deactivation(self):
        for display in ("C1", "PART C1/OTHER", "PART _0"):
            with self.subTest(display=display):
                doc = NativeDoc(self.fs)
                doc.active_rlc = [display]
                with self.assertRaises(RuntimeError):
                    gui.remove_passive_behavior(doc)
                self.assertEqual(doc.mutations, [])

    def test_power_ground_and_solver_options_pinned_only_in_derivative(self):
        summary = self.execute()
        configuration = summary["solver_configuration"]
        self.assertEqual(
            set(configuration["power_ground_nets_readback"]), set(gui.POWER_GROUND_NETS)
        )
        self.assertEqual(self.doc.selected_nets, set(self.doc.net_states) - {"DUMMY"})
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

    def test_tx_only_solves_two_ports_and_keeps_three_cases_not_run(self):
        for name in ("KETH_RX_P", "KETH_RX_N", "KETH_TX_N", "ETH_RX_N"):
            self.doc.net_states[name] = True
        self.doc.export_text = touchstone(2)
        summary = self.execute("phy_tx_only")
        self.assertEqual(summary["numerical_export"]["ports"], 2)
        self.assertEqual(summary["extraction_mode"], "phy_tx_only")
        self.assertEqual(
            summary["case_mapping"][0]["status"], "PRELIM_REFERENCE_2PORT_NETWORK_ONLY"
        )
        self.assertEqual([x["status"] for x in summary["case_mapping"][1:]], ["NOT_RUN"] * 3)
        self.assertEqual(
            self.doc.selected_nets, {"ETH_TX_P", "ETH_TX_N"} | set(gui.POWER_GROUND_NETS)
        )
        self.assertTrue(summary["touchstone"].endswith(".s2p"))
        self.assertFalse(summary["board_pass"])

    def test_tx_only_cannot_bypass_selected_tx_disjoint_guard(self):
        self.doc.net_states["ETH_TX_N"] = True
        with self.assertRaises(RuntimeError):
            self.execute("phy_tx_only")
        self.assertEqual(self.doc.mutations, [])
        self.assertEqual(self.fs.summary()["case_mapping"][0]["status"], "NOT_RUN")

    def test_full_mode_still_rejects_other_disjoint_channel(self):
        self.doc.net_states["KETH_RX_N"] = True
        self.rejected_before_mutation()
        self.assertEqual(len(self.fs.summary()["case_mapping"]), 4)

    def test_reviewed_compatibility_source_allowed_with_its_own_hash(self):
        self.doc.name = "arc-compat-import-20261207-0659-c3f5"
        source = gui.SOURCE_DIR + "/" + self.doc.name + ".siw"
        self.fs.files[source] = "synthetic compatibility source"
        summary = self.execute()
        self.assertEqual(summary["source"], source)
        self.assertEqual(summary["source_sha256"], self.fs.digest(source))
        self.assertIn("Fresh compatibility ODB import", summary["source_provenance"])

    def test_dummy_reconciles_actual_reviewed_pin_identity_hash(self):
        summary = self.execute()
        self.assertEqual(
            summary["unassigned_sentinel"]["normalized_sha256"], gui.DUMMY_NORMALIZED_SHA256
        )
        self.assertFalse(summary["unassigned_sentinel"]["electrical_tie"])
        self.assertNotIn("DUMMY", self.doc.selected_nets)

    def test_changed_dummy_membership_cannot_be_excluded_silently(self):
        del self.doc.pins[("CN3", "2")]
        self.doc.pins[("CN3", "99")] = "DUMMY"
        self.rejected_before_mutation()

    def test_port_terminal_readback_failure_blocks_solver(self):
        self.doc.native_results["terminal_readback"] = 4
        with self.assertRaises(RuntimeError):
            self.execute()
        self.assertNotIn("solve", self.doc.mutations)

    def test_port_terminal_net_swap_blocks_solver(self):
        original = self.doc.ScrGetCktElemTerminalNetNames

        def swapped(name, kind, positive, negative):
            result = original(name, kind, positive, negative)
            positive.value, negative.value = negative.value, positive.value
            return result

        self.doc.ScrGetCktElemTerminalNetNames = swapped
        with self.assertRaises(RuntimeError):
            self.execute()
        self.assertNotIn("solve", self.doc.mutations)

    def test_dynamic_touchstone_parser_rejects_wrong_network_size(self):
        self.assertEqual(gui.parse_touchstone(touchstone(2), 2)["ports"], 2)
        with self.assertRaises(RuntimeError):
            gui.parse_touchstone(touchstone(8), 2)
        with self.assertRaises(RuntimeError):
            gui.parse_touchstone(touchstone(2), 8)

    def test_terminal_text_factory_is_distinct_from_pin_list_factory(self):
        summary = self.execute()
        self.assertEqual(
            summary["ports"][0]["terminal_net_readback"],
            {"positive": "ETH_TX_P", "negative": "ETH_TX_N"},
        )
        with self.assertRaisesRegex(TypeError, "StringBuilder"):
            self.doc.ScrGetCktElemTerminalNetNames(self.doc.port_names[0], "port", [], [])

    def test_missing_text_factory_rejected_before_model_changes(self):
        with self.assertRaisesRegex(RuntimeError, "output-text factory"):
            gui.run(self.doc, self.fs, list, STAMP)
        self.assertEqual(self.doc.mutations, [])

    def test_native_solver_names_are_short_and_path_budget_is_recorded(self):
        summary = self.execute()
        paths = summary["native_path_preflight"]
        self.assertRegex(paths["folder"].rsplit("/", 1)[1], r"^r[0-9a-f]{12}$")
        self.assertTrue(summary["project"].endswith("/p.siw"))
        self.assertEqual(summary["simulation_name"], "eth")
        self.assertEqual(
            paths["budgeted_characters"],
            len(paths["solver_prefix"]) + paths["generated_suffix_budget"],
        )
        self.assertLessEqual(paths["budgeted_characters"], 259)

    def test_long_solver_path_fails_before_creating_output_or_changing_model(self):
        original = gui.SOURCE_DIR
        try:
            gui.SOURCE_DIR = original + "/" + ("long_project_path" * 15)
            self.doc.directory = gui.SOURCE_DIR
            source = gui.SOURCE_DIR + "/" + gui.SOURCE_STEM + ".siw"
            self.fs.files[source] = "synthetic source under an overlong root"
            with self.assertRaisesRegex(RuntimeError, "solver path budget"):
                self.execute()
            self.assertEqual(self.doc.mutations, [])
            self.assertEqual(self.fs.directories, set())
        finally:
            gui.SOURCE_DIR = original

    def test_run_directory_hash_is_unique_and_does_not_overwrite(self):
        first = gui.reference_paths(gui.SOURCE_DIR, STAMP, 2, self.fs.digest_text)
        later = gui.reference_paths(
            gui.SOURCE_DIR, "20261207T1200011234567Z", 2, self.fs.digest_text
        )
        self.assertNotEqual(first["folder"], later["folder"])
        self.assertEqual(first["simulation"], "tx")


if __name__ == "__main__":
    unittest.main()
