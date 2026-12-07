"""Prepare simultaneous ideal-output copper DCIR; NEVER launch a solver.

IronPython 2.7. Execute only the hash-pinned reviewed rail helper. Preserve the
solved 3 A baseline and its fourteen current objects, then prepare simulation c
on a new short-path copy. This is not a regulator, harness or whole-board pass.
Only the 12 V source negative is the ideal reference; no ground bridges are added.
"""

import json
import math
import re

RUNS = "C:/Users/kunshpreetbaweja/arc/arc-docs/hardware/motherboard/simulation/runs"
SOURCE_DIR = RUNS + "/m611a4ad5bc6d"
SOURCE_FILE = SOURCE_DIR + "/p.siw"
PRIOR_REPORT = SOURCE_DIR + "/rail-case-summary.json"
DC_LOG = SOURCE_DIR + "/p.siwaveresults/0002_r/0002_r.simlog"
LOAD_TABLE = SOURCE_DIR + "/loads.dc"
SOURCE_TABLE = SOURCE_DIR + "/sources.dc"
HELPER_FILE = (
    "C:/Users/kunshpreetbaweja/arc/arc-docs/tools/siwave/siwave_gui_rail_cases_76ac53f.py"
)
HELPER_SHA256 = "31a98d25e2c2e03f704a464c70c6a9965e5ac23a6e57428661c0a34c9d1abfe7"
BASELINE_CASE_ID = "3v3_external_equal_3a"
FIVE_VOLT_CASE_ID = "5v_captured_healthy_branch_bound"
OLD_SOURCE = "ARC_RAIL_VRM"
SIMULATION = "c"
CURRENT_PARALLEL_OHM = 50000000.0
SELECTED_NETS = {"LOGIC_3V3", "LOGIC_5V", "+12V", "ETH_3V3A", "GND"}
UNEXCITED_NETS = ("VBAT", "VWALL", "LV_OR_RAW", "BOARD_PWR_RAW", "LV_RUN_RAW", "VBUS_USBC")
SOURCES = (
    ("ARC_C_V12", 12.0, "+12V", "QH2", "5", "U7", "1"),
    ("ARC_C_V33", 3.3, "LOGIC_3V3", "U29", "3", "U29", "4"),
    ("ARC_C_V5", 5.0, "LOGIC_5V", "L2", "2", "R41", "2"),
)
JETSON = ("ARC_C_JETSON", "+12V", "DC1", "1", "DC1", "2", 5.0)
U29_INPUT = ("ARC_C_U29_IN", "+12V", "U29", "1", "U29", "4", 9.9 / 0.90 / 12.0)
BEAD_REF = "ARC_C_L3_DCR"
BEAD_OHM = 0.045


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def finite(value):
    value = float(value)
    require(not math.isnan(value) and not math.isinf(value), "Nonfinite DC evidence")
    return value


def load_helper(fs):
    code = fs.read_verified(HELPER_FILE, HELPER_SHA256)
    namespace = {"__name__": "arc_pinned_rail_helpers"}
    exec(compile(code, HELPER_FILE, "exec"), namespace)
    require("oApp" not in namespace, "Helper unexpectedly contains active application")
    return namespace


def snapshot(doc, h):
    require(str(doc.ScrGetLayoutLengthUnit()).strip().lower() == "mm", "Expected mm layout")
    names = [str(value) for value in doc.ScrGetNetNameList()]
    require(SELECTED_NETS <= set(names), "Combined-output net missing")
    selected = sorted(name for name in names if h["as_bool"](doc.ScrNetIsSelected(name)))
    require("DUMMY" not in selected, "Unassigned net selected")
    layers = []
    actual_layers = [str(value) for value in doc.ScrGetLayerNameList()]
    require(set(actual_layers) == set(row[0] for row in h["STACK"]), "Layer set differs")
    for name, expected in h["STACK"]:
        thickness = finite(doc.ScrGetLayerThickness(name))
        require(abs(thickness - expected) <= 0.000005, "Corrected layer thickness differs")
        layers.append((name, thickness, str(doc.ScrGetLayerMaterial(name))))
    return {"nets": sorted(names), "layers": layers, "selected": selected}


def check_completed_dc(fs, prior):
    # IsSolutionDataAvailable is documented for SYZ only, not DC IR.
    require(
        prior.get("status") == "DCIR_COMPLETED_NUMERIC_EXPORTS_REVIEWED"
        and prior.get("completed") is True,
        "Reviewed completed DC status missing",
    )
    require(
        prior.get("adaptive_passes") == 6 and prior.get("temperature_c") == 100,
        "Reviewed DC conditions differ",
    )
    error = finite(prior["final_error_percent"])
    require(0 <= error <= 0.5, "Reviewed DC convergence error invalid")
    require(abs(finite(prior["load_current_a"]) - 3.0) < 1e-12, "DC total differs")
    expected = ["ARC_RAIL_L%02d" % i for i in range(1, 15)]
    volts = prior["load_voltages_v"]
    require(set(volts) == set(expected), "Reviewed DC voltage inventory differs")
    for value in volts.values():
        require(0 < finite(value) <= 3.3, "Reviewed DC load voltage invalid")
    for path in (DC_LOG, LOAD_TABLE, SOURCE_TABLE):
        require(fs.exists(path) and fs.read(path).strip(), "DC evidence missing: " + path)
    log = fs.read(DC_LOG).lower()
    completed = [
        line
        for line in log.splitlines()
        if "completed" in line and "dc" in line and ("'r'" in line or '"r"' in line)
    ]
    require(
        completed and re.search(r"solution converged after\s+6\s+passes", log),
        "DC log does not prove completed and converged r",
    )
    observed = {}
    for line in fs.read(LOAD_TABLE).splitlines():
        refs = [ref for ref in expected if re.search(r"\b" + ref + r"\b", line)]
        if not refs:
            continue
        require(len(refs) == 1 and refs[0] not in observed, "DC table identity ambiguous")
        fields = line.strip().split("\t")
        require(len(fields) >= 3, "DC table voltage column missing")
        value = finite(fields[2])
        require(abs(value - float(volts[refs[0]])) < 0.0001, "DC voltage evidence differs")
        observed[refs[0]] = value
    require(set(observed) == set(expected), "DC table lacks fourteen load voltages")
    return {
        "log": DC_LOG,
        "loads": LOAD_TABLE,
        "sources": SOURCE_TABLE,
        "adaptive_passes": 6,
        "final_error_percent": error,
        "load_voltages_v": observed,
    }


def check_baseline(doc, h, make_text, prior, before):
    require(prior["case_id"] == BASELINE_CASE_ID, "Baseline case differs")
    case = h["select_case"](BASELINE_CASE_ID)
    require(
        len(case["loads"]) == 14 and abs(case["total_current_a"] - 3) < 1e-12,
        "Pinned external-load allocation differs",
    )
    require(len(prior["current_loads"]) == 14, "Recorded baseline load count differs")
    old = prior["voltage_source"]
    require(
        old["reference"] == OLD_SOURCE
        and old["magnitude"] == 3.3
        and old["parasitic_resistance_ohm"] == 0.0,
        "Old VRM record differs",
    )
    for side, pin in (("positive", "2"), ("negative", "1")):
        require(
            (old[side]["reference"], old[side]["pin"]) == ("C53", pin),
            "Old source physical creation record differs",
        )
        h["endpoint"](doc, old[side]["net"], "C53", pin)
    require(h["active_refs"](doc, "Voltage Sources") == [OLD_SOURCE], "Old VRM differs")
    require(
        h["terminal_nets"](doc, OLD_SOURCE, "vsource", make_text) == ("LOGIC_3V3", "GND"),
        "Old VRM net terminals differ",
    )
    expected = ["ARC_RAIL_L%02d" % i for i in range(1, 15)]
    require(
        sorted(h["active_refs"](doc, "Current Sources")) == expected,
        "Expected exactly fourteen baseline current loads",
    )
    require(
        not h["active_refs"](doc, "Ports") and not h["active_refs"](doc, "RLC"),
        "Unexpected ports or passive models",
    )
    pg = [str(v) for v in doc.ScrGetPwrGndNetNameList()]
    selected = before["selected"]
    require(
        len(pg) == 2
        and set(pg) == {"LOGIC_3V3", "GND"}
        and set(selected) in (set(), {"LOGIC_3V3", "GND"}),
        "Baseline net selection differs",
    )
    for i, (record, load) in enumerate(zip(prior["current_loads"], case["loads"]), 1):
        ref = "ARC_RAIL_L%02d" % i
        require(
            record["reference"] == ref and record["target_id"] == load["target_id"],
            "Recorded baseline load identity differs",
        )
        target = h["EMBEDDED_FACTS"]["targets"][load["target_id"]]
        for side in ("positive", "negative"):
            require(
                (record[side]["reference"], record[side]["pin"], record[side]["net"])
                == (target[side]["component"], target[side]["pin"], target[side]["net"]),
                "Recorded baseline load endpoint differs",
            )
            h["endpoint"](doc, target[side]["net"], target[side]["component"], target[side]["pin"])
        require(
            abs(finite(record["magnitude"]) - load["current_a"]) < 1e-12
            and record["parasitic_resistance_ohm"] == CURRENT_PARALLEL_OHM,
            "Recorded baseline current magnitude differs",
        )
        require(
            h["terminal_nets"](doc, ref, "csource", make_text) == ("LOGIC_3V3", "GND"),
            "Baseline current terminal nets differ",
        )
    return expected


def pair(doc, h, rail, positive_ref, positive_pin, negative_ref, negative_pin):
    return (
        h["endpoint"](doc, rail, positive_ref, positive_pin),
        h["endpoint"](doc, "GND", negative_ref, negative_pin),
    )


def prepare(app, fs, make_text, stamp, h):
    require(re.match(r"^\d{8}T\d{13}Z$", stamp) is not None, "Invalid timestamp")
    doc = app.GetActiveProject()
    require(
        doc is not None
        and str(doc.GetName()) in ("p", "p.siw")
        and h["normalized"](doc.GetFileDir()) == h["normalized"](SOURCE_DIR),
        "Open solved m611a4ad5bc6d/p.siw before combined preparation",
    )
    require(fs.exists(SOURCE_FILE) and fs.exists(PRIOR_REPORT), "Baseline files missing")
    source_hash = fs.digest(SOURCE_FILE)
    prior = json.loads(fs.read(PRIOR_REPORT))
    dc_evidence = check_completed_dc(fs, prior)
    before = snapshot(doc, h)
    currents = check_baseline(doc, h, make_text, prior, before)
    baseline_selection = before["selected"]
    for net in SELECTED_NETS:
        require(not h["as_bool"](doc.ScrNetIsDisjoint(net)), "DC path net is disjoint: " + net)
    vrms = [(row, pair(doc, h, *row[2:])) for row in SOURCES]
    require(
        all(point["part"] == "TPSM863253RDXR" for point in vrms[1][1]), "Native U29 part differs"
    )
    extra_loads = [(row, pair(doc, h, *row[1:6])) for row in (JETSON, U29_INPUT)]
    five = h["select_case"](FIVE_VOLT_CASE_ID)
    require(
        len(five["loads"]) == 2
        and five.get("collapsed_branch_models") is True
        and five.get("must_deactivate_imported_RLC") is True
        and abs(five["total_current_a"] - 0.002699724517906336) < 1e-15,
        "Captured 5 V branch allocation differs",
    )
    five_points = []
    for load in five["loads"]:
        target = h["EMBEDDED_FACTS"]["targets"][load["target_id"]]
        require(
            target["positive"]["net"] == "LOGIC_5V" and target["negative"]["net"] == "GND",
            "5 V target rail differs",
        )
        five_points.append(
            tuple(
                h["endpoint"](doc, target[s]["net"], target[s]["component"], target[s]["pin"])
                for s in ("positive", "negative")
            )
        )
    bead = (h["endpoint"](doc, "LOGIC_3V3", "L3", "1"), h["endpoint"](doc, "ETH_3V3A", "L3", "2"))
    require(all(p["part"] == "BLM21PG221SN1D" for p in bead), "Native L3 part differs")
    key = fs.digest_text(stamp + ":combined_outputs")
    require(re.match(r"^[0-9a-f]{64}$", key) is not None, "Invalid output identifier")
    folder = RUNS + "/c" + key[:12]
    destination = folder + "/p"
    require(
        len(h["native_path"](destination + ".siwaveresults/c/")) + 128 <= 259,
        "Legacy native path budget exceeded",
    )
    require(not fs.exists(folder), "Refusing existing output folder")
    fs.mkdir(folder)
    report = folder + "/combined-output-summary.json"
    summary = {
        "status": "NOT_RUN",
        "solve_started": False,
        "board_pass": False,
        "source": SOURCE_FILE,
        "source_sha256": source_hash,
        "helper_sha256": HELPER_SHA256,
        "run_utc": stamp,
        "simulation": SIMULATION,
        "baseline_completed_dc_evidence": dc_evidence,
        "baseline_current_selection": baseline_selection,
        "baseline_selection_note": "An empty reopened postprocessing selection is accepted only "
        "with exact baseline PG classification and verified completed DC evidence. "
        "The five declared output nets are selected only on the derivative.",
        "baseline_loads_retained": prior["current_loads"],
        "baseline_solution_valid_for_new_case": False,
        "selected_nets": sorted(SELECTED_NETS),
        "source_fixture_warning": "QH2.5 is a single drain pad, not a validated pin group; "
        "review current crowding and source-location sensitivity.",
        "u29_input_equivalent": {
            "output_current_a": 3.0,
            "nominal_output_v": 3.3,
            "power_w": 9.9,
            "assumed_efficiency_tbc": 0.90,
            "nominal_input_v": 12.0,
            "constant_current_a": U29_INPUT[-1],
            "not_a_regulator_model": True,
        },
        "bead_model": {
            "resistance_ohm": BEAD_OHM,
            "condition": "Initial maximum DCR only; "
            "not 220 ohm RF impedance or post-test 90 milliohm condition",
        },
        "unexcited_not_qualified": list(UNEXCITED_NETS),
        "unallocated_loads": h["EMBEDDED_FACTS"]["unassigned_loads"],
        "limitations": [
            "Simultaneous ideal-output copper characterization; no regulator or harness model",
            "Retained 3 A external stress excludes unallocated MCU/PHY demand",
            "5 A Jetson stimulus does not include its external cable or contact losses",
            "5 V collapsed loads omit unallocated future loads and regulator behaviour",
            "U29 input uses nominal voltages and TBC 90% efficiency; not a worst-case bound",
            "ETH_3V3A has no allocated PHY analog load; unloaded voltage cannot qualify it",
            "Input, gate, FET and switching nets remain unexcited; no copper is healed",
            "Shared GND copper couples rail returns; no ideal interconnect ground wires are added",
            "Uniform 100 C is requested electrical stress, not solved operating temperature",
        ],
        "temperature_c": None,
        "temperature_status": "REQUIRES_GUI_VERIFY_100_C_AND_CONDUCTIVITY",
        "dc_adaptive_settings": "REQUIRES_GUI_REVIEW_WITH_CURRENT_DENSITY_AND_VOLTAGE_PLOTS",
    }

    def checkpoint(stage):
        summary["stage"] = stage
        fs.write(report, json.dumps(summary, indent=2, sort_keys=True))
        print("Combined outputs: " + stage)

    checkpoint("BASELINE_AND_ALL_ENDPOINTS_VERIFIED")
    try:
        h["ok_bool"](doc.ScrSaveProjectAs(h["native_path"](destination)))
        require(
            str(doc.GetName()) in ("p", "p.siw")
            and h["normalized"](doc.GetFileDir()) == h["normalized"](folder),
            "Save As did not switch",
        )
        summary["project"] = destination + ".siw"
        # Native ground-reference lookup requires the source to remain active.
        h["ok_bool"](doc.ScrSetIdealGroundNodeInDcSimulation(OLD_SOURCE, 0))
        h["ok_zero"](doc.ScrActivateCktElem(OLD_SOURCE, "vsource", False))
        for ref in currents:
            h["ok_bool"](doc.ScrSetIdealGroundNodeInDcSimulation(ref, 0))
        summary["voltage_sources"] = []
        for row, points in vrms:
            source = h["place_source"](
                doc, row[0], 5, "vsource", points[0], points[1], 0.0, row[1], make_text
            )
            summary["voltage_sources"].append(source)
            h["ok_bool"](
                doc.ScrSetIdealGroundNodeInDcSimulation(row[0], 1 if row[0] == "ARC_C_V12" else 0)
            )
        summary["new_current_loads"] = []
        for row, points in extra_loads:
            summary["new_current_loads"].append(
                h["place_source"](
                    doc,
                    row[0],
                    4,
                    "csource",
                    points[0],
                    points[1],
                    CURRENT_PARALLEL_OHM,
                    row[-1],
                    make_text,
                )
            )
        for i, (load, points) in enumerate(zip(five["loads"], five_points), 1):
            summary["new_current_loads"].append(
                h["place_source"](
                    doc,
                    "ARC_C_5V_L%02d" % i,
                    4,
                    "csource",
                    points[0],
                    points[1],
                    CURRENT_PARALLEL_OHM,
                    load["current_a"],
                    make_text,
                )
            )
        for record in summary["new_current_loads"]:
            h["ok_bool"](doc.ScrSetIdealGroundNodeInDcSimulation(record["reference"], 0))
        summary["bead_model"]["creation_record"] = h["place_source"](
            doc, BEAD_REF, 2, "res", bead[0], bead[1], BEAD_OHM, 0.0, make_text
        )
        h["ok_bool"](doc.ScrSetPowerGroundNets(sorted(SELECTED_NETS), False))
        pg = [str(v) for v in doc.ScrGetPwrGndNetNameList()]
        require(
            len(pg) == len(SELECTED_NETS) and set(pg) == SELECTED_NETS,
            "Combined power/ground classification differs",
        )
        # Native setters redraw; only change cached states that need changing.
        selection_changes = sorted(set(baseline_selection) ^ SELECTED_NETS)
        for name in selection_changes:
            doc.ScrNetSetSelected(name, name in SELECTED_NETS)
        summary["selection_changes_applied"] = selection_changes
        h["ok_bool"](doc.ScrSetSimulationName("dc", SIMULATION))
        require(
            set(h["active_refs"](doc, "Voltage Sources")) == set(row[0] for row in SOURCES),
            "Combined voltage-source inventory differs",
        )
        expected_currents = set(currents) | set(
            r["reference"] for r in summary["new_current_loads"]
        )
        require(
            set(h["active_refs"](doc, "Current Sources")) == expected_currents,
            "Combined current-source inventory differs",
        )
        require(
            not h["active_refs"](doc, "Ports") and h["active_refs"](doc, "RLC") == [BEAD_REF],
            "Unexpected imported passive/port model active",
        )
        for ref in currents:
            require(
                h["terminal_nets"](doc, ref, "csource", make_text) == ("LOGIC_3V3", "GND"),
                "Retained current terminal changed",
            )
        after = snapshot(doc, h)
        require(set(after["selected"]) == SELECTED_NETS, "Combined selected nets differ")
        require(
            all(after[key] == before[key] for key in ("nets", "layers")),
            "Net inventory, layer thickness or material changed",
        )
        summary["unchanged_geometry_material_readback"] = {
            key: before[key] for key in ("nets", "layers")
        }
        summary["final_selected_net_readback"] = after["selected"]
        summary["gui_review_required"] = [
            "Only ARC_C_V12 negative node is ideal reference; all other sources/currents Neither",
            "Inspect all three VRM fixtures, retained 14 loads and four additional current loads",
            "Review QH2.5 point-source crowding; actual source pin group remains unverified",
            "Keep imported L3 and all other RLC inactive; only explicit 45 milliohm model active",
            "Verify conductor 100 C, conductivity, shared GND and selected copper",
            "Enable current-density and voltage plots; review mesh before launching c",
            "Stored r is baseline only; collect new voltage tables, convergence and V/J maps",
            "Input rails, unloaded PHY/MCU and complete regulator system remain unqualified",
        ]
        doc.Save()
        summary["status"] = "PREPARED_REQUIRES_GUI_REVIEW"
        checkpoint("STOPPED_BEFORE_SOLVE")
    except Exception as error:
        summary.update(status="FAILED", error=str(error))
        raise
    finally:
        if fs.digest(SOURCE_FILE) != source_hash:
            summary.update(status="FAILED", error="Baseline source file changed")
        fs.write(report, json.dumps(summary, indent=2, sort_keys=True))
    require(summary["status"] == "PREPARED_REQUIRES_GUI_REVIEW", "Preparation did not complete")
    return summary


def native_main(app):
    from System import BitConverter, DateTime
    from System.IO import Directory, File
    from System.Security.Cryptography import SHA256
    from System.Text import Encoding, StringBuilder

    class Files(object):
        def exists(self, name):
            return File.Exists(name) or Directory.Exists(name)

        def mkdir(self, name):
            Directory.CreateDirectory(name)

        def read(self, name):
            return str(File.ReadAllText(name))

        def write(self, name, text):
            File.WriteAllText(name, text)

        def hash_bytes(self, data):
            algorithm = SHA256.Create()
            try:
                return (
                    str(BitConverter.ToString(algorithm.ComputeHash(data)))
                    .replace("-", "")
                    .lower()
                )
            finally:
                algorithm.Dispose()

        def digest(self, name):
            return self.hash_bytes(File.ReadAllBytes(name))

        def digest_text(self, text):
            return self.hash_bytes(Encoding.UTF8.GetBytes(text))

        def read_verified(self, name, expected):
            require(name == HELPER_FILE, "Unapproved helper path")
            data = File.ReadAllBytes(name)
            require(self.hash_bytes(data) == expected, "Pinned helper SHA256 mismatch")
            return str(Encoding.UTF8.GetString(data))

    fs = Files()
    return prepare(
        app,
        fs,
        StringBuilder,
        str(DateTime.UtcNow.ToString("yyyyMMddTHHmmssfffffffZ")),
        load_helper(fs),
    )


if "oApp" in globals():
    native_main(globals()["oApp"])
