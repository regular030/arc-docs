"""Prepare a 12 V copper-only DCIR characterization in native SIwave 2026 R1.

Run inside Tools > Scripting > Run Script (IronPython 2.7). The reviewed source
is preserved; a new short-path derivative is prepared, then this script stops.
5 A is a diagnostic load, NOT a validated whole-motherboard worst-case demand.
There is no solver call here. Review temperature, conductivity, source/load
properties, DC adaptive options and actual path participation in the GUI first.

Official native contracts (method-name pages under this directory):
https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIwave/Content/
ScrPlaceCircuitElement.htm, ScrGetCktElemTerminalNetNames.htm,
ScrSetIdealGroundNodeInDcSimulation.htm, ScrSetSimulationName.htm.
Current sources flow positive to negative; their parasitic R is parallel.
"""

import json
import math
import re

RUNS = "C:/Users/kunshpreetbaweja/arc/arc-docs/hardware/motherboard/simulation/runs"
SOURCE_DIRECTORY = RUNS + "/t0740a"
SOURCE_FILE = SOURCE_DIRECTORY + "/p.siw"
PORTS = ("ARC_P01_ethernet_phy_tx_1", "ARC_P02_ethernet_phy_tx_2")
REVIEWED_SOURCES = {
    "t0740a": PORTS,
    # Owner-run isolated inspection derivative: all excitations deactivated.
    "i0824a": (),
}
SOURCE_REF = "ARC_DC_VRM"
LOAD_REF = "ARC_DC_LOAD"
VOLTAGE_V = 12.0
CHARACTERIZATION_CURRENT_A = 5.0
CURRENT_SOURCE_PARALLEL_OHM = 50000000.0
STACK = (
    ("top_solder_mask_layer", 0.0),
    ("top_layer", 0.0350012),
    ("dielectric_1", 0.0993902),
    ("inner_layer1", 0.0151892),
    ("dielectric_2", 0.5500116),
    ("inner_layer2", 0.0151892),
    ("dielectric_3", 0.1087882),
    ("inner_layer3", 0.0151892),
    ("dielectric_4", 0.5500116),
    ("inner_layer4", 0.0151892),
    ("dielectric_5", 0.0993902),
    ("bottom_layer", 0.0350012),
    ("bottom_solder_mask_layer", 0.0),
)
INTEGERS = ("int", "long", "Int16", "Int32", "Int64", "UInt16", "UInt32")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def ok_zero(value):
    require(type(value).__name__ in INTEGERS, "Expected native integer return code")
    require(int(value) == 0, "Native API reported nonzero failure")


def as_bool(value):
    require(type(value).__name__ in INTEGERS + ("bool", "Boolean"), "Expected boolean")
    require(int(value) in (0, 1), "Invalid native boolean result")
    return int(value) == 1


def ok_bool(value):
    require(as_bool(value), "Native API reported failure")


def native_path(value):
    return str(value).replace("/", chr(92))


def normalized(value):
    return str(value).replace(chr(92), "/").rstrip("/").lower()


def active_refs(doc, category):
    entries = [str(value) for value in doc.ScrGetActiveComponentList(category)]
    refs = [entry.rsplit(None, 1)[-1] if entry.strip() else "" for entry in entries]
    require(all(refs) and len(refs) == len(set(refs)), "Ambiguous active " + category)
    return refs


def terminal_nets(doc, name, kind, make_text):
    positive, negative = make_text(), make_text()
    ok_zero(doc.ScrGetCktElemTerminalNetNames(name, kind, positive, negative))
    return str(positive), str(negative)


def endpoint(doc, net, ref, pin):
    pins, parts, refs = [], [], []
    ok_bool(doc.ScrGetPinsOnNet(net, "ANY", ref, pins, parts, refs))
    require(len(pins) == len(parts) == len(refs), "Misaligned native endpoint arrays")
    matches = [
        (str(part), str(actual_ref), str(number))
        for number, part, actual_ref in zip(pins, parts, refs)
        if str(actual_ref) == ref and str(number) == pin
    ]
    require(len(matches) == 1, "Missing or ambiguous endpoint " + ref + "." + pin)
    part, actual_ref, number = matches[0]
    require(part and actual_ref and number, "Empty endpoint identity")
    vp, vc, vr = [], [], []
    ok_bool(doc.ScrGetPinsOnNet(net, part, actual_ref, vp, vc, vr))
    require(len(vp) == len(vc) == len(vr), "Misaligned filtered endpoint arrays")
    require(
        [
            (str(c), str(r), str(p))
            for p, c, r in zip(vp, vc, vr)
            if str(r) == ref and str(p) == pin
        ]
        == matches,
        "Filtered native endpoint identity differs",
    )
    return {"part": part, "reference": actual_ref, "pin": number, "net": net}


def place_source(
    doc, name, type_id, type_name, positive, negative, resistance, magnitude, make_text
):
    # Last six arguments: capacitance, inductance, resistance, ref Z, magnitude, phase.
    ok_bool(
        doc.ScrPlaceCircuitElement(
            name,
            "ARC_DC_CHARACTERIZATION",
            type_id,
            0,
            positive["part"],
            positive["reference"],
            positive["pin"],
            0,
            negative["part"],
            negative["reference"],
            negative["pin"],
            0.0,
            0.0,
            resistance,
            0.0,
            magnitude,
            0.0,
        )
    )
    require(
        terminal_nets(doc, name, type_name, make_text) == (positive["net"], negative["net"]),
        "Created source terminal readback differs",
    )
    return {
        "reference": name,
        "type": type_name,
        "positive": positive,
        "negative": negative,
        "magnitude": magnitude,
        "parasitic_resistance_ohm": resistance,
    }


def inspect(doc, make_text, expected_ports):
    require(str(doc.ScrGetLayoutLengthUnit()).strip().lower() == "mm", "Expected mm layout")
    names = [str(value) for value in doc.ScrGetLayerNameList()]
    require(
        len(names) == len(STACK) and set(names) == set(row[0] for row in STACK),
        "Reviewed stack layer set differs",
    )
    for name, expected in STACK:
        thickness = float(doc.ScrGetLayerThickness(name))
        require(
            not math.isnan(thickness)
            and not math.isinf(thickness)
            and abs(thickness - expected) <= 0.000005,
            "Layer thickness differs: " + name,
        )
    for net in ("+12V", "GND"):
        require(not as_bool(doc.ScrNetIsDisjoint(net)), "DC path net is disjoint: " + net)
    require(not as_bool(doc.ScrNetIsSelected("DUMMY")), "Unassigned net selected")
    require(
        set(active_refs(doc, "Ports")) == set(expected_ports),
        "Active ports differ from the reviewed source profile",
    )
    for category in ("RLC", "Voltage Sources", "Current Sources"):
        require(not active_refs(doc, category), "Unexpected active " + category)
    for port in expected_ports:
        require(
            terminal_nets(doc, port, "port", make_text) == ("ETH_TX_P", "ETH_TX_N"),
            "Reviewed port terminals differ",
        )
    return [
        endpoint(doc, net, ref, pin)
        for net, ref, pin in (
            ("+12V", "C27", "2"),
            ("GND", "C27", "1"),
            ("+12V", "DC1", "1"),
            ("GND", "DC1", "2"),
        )
    ]


def prepare(app, fs, make_text, stamp):
    require(re.match(r"^\d{8}T\d{13}Z$", stamp) is not None, "Invalid unique timestamp")
    doc = app.GetActiveProject()
    source_directory = normalized(doc.GetFileDir()) if doc is not None else ""
    matching_sources = [
        name for name in REVIEWED_SOURCES if source_directory == normalized(RUNS + "/" + name)
    ]
    require(
        doc is not None and str(doc.GetName()) in ("p", "p.siw") and len(matching_sources) == 1,
        "Open a reviewed t0740a/p.siw or i0824a/p.siw source before preparing DCIR",
    )
    source_name = matching_sources[0]
    source_file = RUNS + "/" + source_name + "/p.siw"
    expected_ports = REVIEWED_SOURCES[source_name]
    require(fs.exists(source_file), "Reviewed source file absent")
    source_hash = fs.digest(source_file)
    key = fs.digest_text(stamp)
    require(re.match(r"^[0-9a-f]{64}$", key) is not None, "Invalid run hash")
    folder = RUNS + "/d" + key[:12]
    project = folder + "/p"
    require(
        len(native_path(project + ".siwaveresults/d/")) + 128 <= 259,
        "Conservative legacy native path budget exceeded",
    )
    require(not fs.exists(folder), "Refusing existing DCIR folder")
    fs.mkdir(folder)
    report = folder + "/dcir-summary.json"
    summary = {
        "status": "NOT_RUN",
        "solve_started": False,
        "board_pass": False,
        "source": source_file,
        "source_sha256": source_hash,
        "run_utc": stamp,
        "scope": "12 V converter-output-to-Jetson copper characterization only",
        "source_voltage_v": VOLTAGE_V,
        "load_current_a": CHARACTERIZATION_CURRENT_A,
        "load_status": "Characterization stimulus; not measured or verified worst-case demand",
        "temperature_c": None,
        "temperature_status": "REQUIRES_GUI_SET_AND_RECORD",
        "conductivity_status": "REQUIRES_GUI_VERIFY_MATERIAL_AND_TEMPERATURE",
        "dc_adaptive_settings": "REQUIRES_GUI_RECORD_AND_CONVERGENCE_REVIEW",
        "current_source_parallel_resistance_ohm": CURRENT_SOURCE_PARALLEL_OHM,
        "limitations": [
            "Does not simulate converter regulation, current limiting, ripple or stability",
            "Excludes input harness, 2 A battery connector, fuses and upstream OR-ing path",
            "Excludes Jetson jack contact resistance and external cable resistance",
            "No 5 V or 3.3 V load is inferred from their current ratings",
            "Does not include the 3.3 V module input current or unallocated extra loads",
            "Uniform-temperature electrical characterization is not a thermal solution",
            "Terminal checks use two filters of the same pin API, not independent APIs",
        ],
    }

    def checkpoint(stage):
        summary["stage"] = stage
        fs.write(report, json.dumps(summary, indent=2, sort_keys=True))
        print("12 V DCIR characterization: " + stage)

    checkpoint("SOURCE_IDENTIFIED")
    try:
        ends = inspect(doc, make_text, expected_ports)
        checkpoint("SOURCE_STACK_AND_ENDPOINTS_VERIFIED")
        ok_bool(doc.ScrSaveProjectAs(native_path(project)))
        require(
            str(doc.GetName()) in ("p", "p.siw")
            and normalized(doc.GetFileDir()) == normalized(folder),
            "Save As did not switch",
        )
        summary["project"] = project + ".siw"
        for ref in expected_ports:
            ok_zero(doc.ScrActivateCktElem(ref, "port", False))
        require(not active_refs(doc, "Ports"), "SYZ ports remain active")
        ok_bool(doc.ScrSetPowerGroundNets(["+12V", "GND"], False))
        power_ground = [str(name) for name in doc.ScrGetPwrGndNetNameList()]
        require(
            len(power_ground) == 2 and set(power_ground) == {"+12V", "GND"},
            "DC power/ground classification readback differs",
        )
        summary["power_ground_nets"] = power_ground
        for name in doc.ScrGetNetNameList():
            doc.ScrNetSetSelected(str(name), str(name) in ("+12V", "GND"))
        selected = [
            str(name)
            for name in doc.ScrGetNetNameList()
            if as_bool(doc.ScrNetIsSelected(str(name)))
        ]
        require(set(selected) == {"+12V", "GND"}, "DC selected-net readback differs")
        summary["selected_nets"] = selected
        summary["voltage_source"] = place_source(
            doc, SOURCE_REF, 5, "vsource", ends[0], ends[1], 0.0, VOLTAGE_V, make_text
        )
        summary["current_load"] = place_source(
            doc,
            LOAD_REF,
            4,
            "csource",
            ends[2],
            ends[3],
            CURRENT_SOURCE_PARALLEL_OHM,
            CHARACTERIZATION_CURRENT_A,
            make_text,
        )
        require(active_refs(doc, "Voltage Sources") == [SOURCE_REF], "Unexpected voltage sources")
        require(active_refs(doc, "Current Sources") == [LOAD_REF], "Unexpected current sources")
        require(not active_refs(doc, "RLC"), "Unexpected passive models")
        ok_bool(doc.ScrSetIdealGroundNodeInDcSimulation(SOURCE_REF, 1))
        ok_bool(doc.ScrSetSimulationName("dc", "d"))
        summary["gui_steps_required"] = [
            "Inspect 12 V source: C27.2 positive / C27.1 negative, magnitude 12 V, series R=0",
            "Inspect 5 A sink: DC1.1 positive / DC1.2 negative, parallel R=50 megaohm",
            "Simulation > Compute DC IR: use project-defined sources; negative VRM terminal=0 V",
            "Set and record uniform conductor temperature; verify metal conductivity and units",
            "Record adaptive mesh/refinement settings and voltage/current-density plot options",
            "Review current sources, selected copper and component participation before launch",
            "This is a 5 A copper characterization, not complete power-rail verification",
            "After solving, verify native completion, solver convergence, source/load currents, "
            "load terminal voltage difference, ground rise and mesh/current-density results",
        ]
        doc.Save()
        summary["status"] = "PREPARED_REQUIRES_GUI_REVIEW"
        checkpoint("STOPPED_BEFORE_DCIR_SOLVE")
    except Exception as error:
        summary.update(status="FAILED", error=str(error))
        raise
    finally:
        if fs.digest(source_file) != source_hash:
            summary.update(status="FAILED", error="Reviewed source file changed")
        fs.write(report, json.dumps(summary, indent=2, sort_keys=True))
        print("DCIR status: " + summary["status"] + "; report: " + report)
    require(summary["status"] == "PREPARED_REQUIRES_GUI_REVIEW", "Preparation did not complete")
    return summary


def native_main(app):
    from System import BitConverter, DateTime
    from System.IO import Directory, File
    from System.Security.Cryptography import SHA256
    from System.Text import Encoding, StringBuilder

    class NativeFiles(object):
        def exists(self, name):
            return File.Exists(name) or Directory.Exists(name)

        def mkdir(self, name):
            Directory.CreateDirectory(name)

        def write(self, name, text):
            File.WriteAllText(name, text)

        def digest(self, name):
            stream, algorithm = File.OpenRead(name), SHA256.Create()
            try:
                return (
                    str(BitConverter.ToString(algorithm.ComputeHash(stream)))
                    .replace("-", "")
                    .lower()
                )
            finally:
                stream.Dispose()
                algorithm.Dispose()

        def digest_text(self, text):
            algorithm = SHA256.Create()
            try:
                return (
                    str(BitConverter.ToString(algorithm.ComputeHash(Encoding.UTF8.GetBytes(text))))
                    .replace("-", "")
                    .lower()
                )
            finally:
                algorithm.Dispose()

    prepare(
        app, NativeFiles(), StringBuilder, str(DateTime.UtcNow.ToString("yyyyMMddTHHmmssfffffffZ"))
    )


if "oApp" in globals():
    native_main(globals()["oApp"])
