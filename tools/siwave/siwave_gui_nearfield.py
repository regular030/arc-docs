"""Prepare a normalized E/H diagnostic inside SIwave 2026 R1 (IronPython 2.7).

Run with Tools > Scripting > Run Script. This prepares a NEW derivative and
stops before solving: the GUI must confirm project-defined excitations and
record the actual adaptive settings. No process launching or external SDK.
The native edge-spacing setter changes the numeric value but did not select
the Manual Maximum Edge Length radio in the observed 2026 R1 GUI; select it
explicitly before launch. Material checks read names, not numeric Dk/Df, and
the complete selected-net set is inherited rather than independently verified.

Native API contracts:
https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIwave/Content/ScrPlaceCircuitElement.htm
https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIwave/Content/ScrGetCktElemTerminalNetNames.htm
https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIwave/Content/ComputingNearFields.htm
Surface-offset and spacing methods are in the v261 command index; parameter
units are also documented on their corresponding v252 method pages.
"""

import json
import math
import re

RUNS = "C:/Users/kunshpreetbaweja/arc/arc-docs/hardware/motherboard/simulation/runs"
SOURCE_DIRECTORY = RUNS + "/t0740a"
SOURCE_FILE = SOURCE_DIRECTORY + "/p.siw"
PORTS = ("ARC_P01_ethernet_phy_tx_1", "ARC_P02_ethernet_phy_tx_2")
FREQUENCIES = (25000000.0, 100000000.0, 200000000.0)
SOURCE_REF = "ARC_NF_SRC"
LOAD_REF = "ARC_NF_LOAD"
STACK = (
    ("top_solder_mask_layer", 0.0, "AIR", False),
    ("top_layer", 0.0350012, "AIR", True),
    ("dielectric_1", 0.0993902, "3313", False),
    ("inner_layer1", 0.0151892, "3313", True),
    ("dielectric_2", 0.5500116, "CORE", False),
    ("inner_layer2", 0.0151892, "2116", True),
    ("dielectric_3", 0.1087882, "2116", False),
    ("inner_layer3", 0.0151892, "2116", True),
    ("dielectric_4", 0.5500116, "CORE", False),
    ("inner_layer4", 0.0151892, "3313", True),
    ("dielectric_5", 0.0993902, "3313", False),
    ("bottom_layer", 0.0350012, "AIR", True),
    ("bottom_solder_mask_layer", 0.0, "AIR", False),
)
INTEGERS = ("int", "long", "Int16", "Int32", "Int64", "UInt16", "UInt32")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def code(value):
    require(type(value).__name__ in INTEGERS, "Expected native integer return code")
    return int(value)


def ok_zero(value):
    require(code(value) == 0, "Native API reported nonzero failure")


def as_bool(value):
    require(
        type(value).__name__ in INTEGERS + ("bool", "Boolean"), "Expected native boolean result"
    )
    require(int(value) in (0, 1), "Invalid native boolean result")
    return int(value) == 1


def ok_bool(value):
    require(as_bool(value), "Native API reported failure")


def path(value):
    return str(value).replace("/", chr(92))


def normalized(value):
    return str(value).replace(chr(92), "/").rstrip("/").lower()


def active_refs(doc, category):
    entries = [str(value) for value in doc.ScrGetActiveComponentList(category)]
    refs = [value.rsplit(None, 1)[-1] if value.strip() else "" for value in entries]
    require(
        all(refs) and len(refs) == len(set(refs)),
        "Empty or ambiguous active component identity: " + category,
    )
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
    require(len(matches) == 1, "Missing or ambiguous endpoint: " + ref + "." + pin)
    actual_part, actual_ref, number = matches[0]
    require(actual_part and actual_ref and number, "Empty native endpoint identity")
    vp, vc, vr = [], [], []
    ok_bool(doc.ScrGetPinsOnNet(net, actual_part, actual_ref, vp, vc, vr))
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
    return {
        "part": actual_part,
        "reference": actual_ref,
        "pin": number,
        "net": net,
        "verification": "Two filters of ScrGetPinsOnNet, not independent APIs",
    }


def inspect_model(doc, make_text):
    require(
        str(doc.ScrGetLayoutLengthUnit()).lower().strip() == "mm",
        "Reviewed near-field model must use native millimeters",
    )
    names = [str(value) for value in doc.ScrGetLayerNameList()]
    require(
        len(names) == len(STACK) and set(names) == set(row[0] for row in STACK),
        "Reviewed stackup layer set differs",
    )
    layers = []
    for name, expected, key, metal in STACK:
        thickness = float(doc.ScrGetLayerThickness(name))
        require(
            not math.isnan(thickness)
            and not math.isinf(thickness)
            and abs(thickness - expected) <= 0.000005,
            "Reviewed layer thickness differs: " + name,
        )
        material = str(
            doc.ScrGetMetalLayerFillerMaterial(name) if metal else doc.ScrGetLayerMaterial(name)
        )
        require(
            material == "ARC_PRELIM_REF_" + key + "_DF0",
            "Reviewed reference material name differs: " + name,
        )
        layers.append(
            {
                "name": name,
                "thickness_mm": thickness,
                "reference_material_name": material,
                "metal_fill": metal,
            }
        )
    for net in ("ETH_TX_P", "ETH_TX_N"):
        require(not as_bool(doc.ScrNetIsDisjoint(net)), "PHY TX net is disjoint: " + net)
    require(not as_bool(doc.ScrNetIsSelected("DUMMY")), "Unassigned DUMMY net is selected")
    require(
        set(active_refs(doc, "Ports")) == set(PORTS), "Expected exactly the two reviewed ports"
    )
    for category in ("RLC", "Voltage Sources", "Current Sources"):
        require(not active_refs(doc, category), "Unexpected active components: " + category)
    for port in PORTS:
        require(
            terminal_nets(doc, port, "port", make_text) == ("ETH_TX_P", "ETH_TX_N"),
            "Existing reviewed port terminal nets differ",
        )
    bbox = []
    ok_bool(doc.ScrGetDesignBoundingBox("mm", bbox))
    if len(bbox) == 2 and all(hasattr(corner, "__len__") and len(corner) == 3 for corner in bbox):
        bbox = list(bbox[0]) + list(bbox[1])
    require(len(bbox) == 6, "Unexpected native bounding-box output shape")
    bbox = [float(value) for value in bbox]
    require(
        all(not math.isnan(value) and not math.isinf(value) for value in bbox),
        "Nonfinite native bounding box",
    )
    require(
        all(bbox[index + 3] > bbox[index] for index in range(3)),
        "Invalid native bounding-box corner order",
    )
    return {
        "layers": layers,
        "bounding_box_mm": bbox,
        "top_observation_z_m": (bbox[5] + 5.0) / 1000.0,
        "bottom_observation_z_m": (bbox[2] - 5.0) / 1000.0,
        "material_verification_limit": (
            "Reference material names read back; numeric Dk/Df were not independently queried"
        ),
        "net_selection_verification_limit": (
            "DUMMY unselected and PHY TX connectivity checked; "
            "complete selected-net set not queried"
        ),
    }


def add_element(doc, name, kind_number, kind_name, positive, negative, values, make_text):
    # Native final six parameters: capVal, indVal, resVal, refZRe, mag, phase.
    ok_bool(
        doc.ScrPlaceCircuitElement(
            name,
            "ARC_NORMALIZED_NF",
            kind_number,
            0,
            positive["part"],
            positive["reference"],
            positive["pin"],
            0,
            negative["part"],
            negative["reference"],
            negative["pin"],
            values[0],
            values[1],
            values[2],
            values[3],
            values[4],
            values[5],
        )
    )
    require(
        terminal_nets(doc, name, kind_name, make_text) == (positive["net"], negative["net"]),
        "New element terminal readback differs",
    )
    return {
        "reference": name,
        "type": kind_name,
        "positive": positive,
        "negative": negative,
        "capacitance_f": values[0],
        "inductance_h": values[1],
        "resistance_ohm": values[2],
        "reference_impedance_ohm": values[3],
        "magnitude": values[4],
        "phase_degrees": values[5],
    }


def prepare(app, fs, make_text, stamp):
    require(re.match(r"^\d{8}T\d{13}Z$", stamp) is not None, "Invalid unique run timestamp")
    doc = app.GetActiveProject()
    require(
        doc is not None
        and str(doc.GetName()) in ("p", "p.siw")
        and normalized(doc.GetFileDir()) == normalized(SOURCE_DIRECTORY),
        "Active project is not the reviewed completed t0740a/p.siw",
    )
    require(fs.exists(SOURCE_FILE), "Reviewed source file is absent")
    source_hash = fs.digest(SOURCE_FILE)
    key = fs.digest_text(stamp)
    require(re.match(r"^[0-9a-f]{64}$", key) is not None, "Invalid run identifier hash")
    folder = RUNS + "/n" + key[:12]
    derivative = folder + "/p"
    require(
        len(path(derivative + ".siwaveresults/n/")) + 128 <= 259,
        "Conservative native solver path budget exceeds legacy Windows limit",
    )
    require(not fs.exists(folder), "Diagnostic run folder already exists; refusing overwrite")
    fs.mkdir(folder)
    summary_path = folder + "/nearfield-summary.json"
    summary = {
        "status": "NOT_RUN",
        "board_pass": False,
        "solve_started": False,
        "source": SOURCE_FILE,
        "source_sha256": source_hash,
        "run_utc": stamp,
        "scope": "Normalized PHY TX copper diagnostic, not actual device emissions",
        "frequencies_hz": list(FREQUENCIES),
        "cuboid_offsets_mm": [5.0] * 6,
        "maximum_observation_mesh_edge_mm": 2.0,
        "observation_mesh_edge_selection": "REQUIRES_GUI_SELECT_MANUAL",
        "assumptions": [
            "Ideal 1 V differential phasor source, phase 0 degrees",
            "No RMS/peak convention inferred; not 1 W incident power",
            "100 ohm load; no real PHY, cable, transformer or ESD behavior",
            "JLC reference dielectric names retained, Df=0; no real attenuation claim",
            "Zero-thickness air mask placeholders; physical solder mask omitted",
            "Intended PHY TX and reviewed power/ground selection inherited; "
            "complete selected-net set not independently verified",
        ],
        "adaptive_settings": {
            "status": "REQUIRES_GUI_RECORD",
            "minimum_passes": None,
            "maximum_passes": None,
            "global_error_tolerance": None,
        },
        "excitation_selection": "REQUIRES_GUI_CONFIRM_PROJECT_DEFINED_SOURCES",
        "path_budget": "Conservative 128-character generated-suffix allowance, not exact filename",
    }

    def checkpoint(stage):
        summary["stage"] = stage
        fs.write(summary_path, json.dumps(summary, indent=2, sort_keys=True))
        print("Normalized near-field preparation: " + stage)

    checkpoint("SOURCE_IDENTIFIED")
    try:
        summary["reviewed_model"] = inspect_model(doc, make_text)
        ends = [
            endpoint(doc, net, ref, pin)
            for net, ref, pin in (
                ("ETH_TX_P", "U9", "21"),
                ("ETH_TX_N", "U9", "20"),
                ("ETH_TX_P", "U10", "1"),
                ("ETH_TX_N", "U10", "3"),
            )
        ]
        checkpoint("MODEL_AND_ENDPOINTS_VERIFIED")
        ok_bool(doc.ScrSaveProjectAs(path(derivative)))
        require(
            str(doc.GetName()) in ("p", "p.siw")
            and normalized(doc.GetFileDir()) == normalized(folder),
            "Save As did not switch to the isolated near-field derivative",
        )
        summary["project"] = derivative + ".siw"
        for ref in PORTS:
            ok_zero(doc.ScrActivateCktElem(ref, "port", False))
        require(not active_refs(doc, "Ports"), "Original SYZ ports remain active")
        checkpoint("DERIVATIVE_SAVED_PORTS_DEACTIVATED")
        summary["source_element"] = add_element(
            doc,
            SOURCE_REF,
            5,
            "vsource",
            ends[0],
            ends[1],
            (0.0, 0.0, 0.0, 0.0, 1.0, 0.0),
            make_text,
        )
        summary["load_element"] = add_element(
            doc, LOAD_REF, 2, "res", ends[2], ends[3], (0.0, 0.0, 100.0, 0.0, 0.0, 0.0), make_text
        )
        require(
            active_refs(doc, "Voltage Sources") == [SOURCE_REF],
            "Unexpected native voltage-source inventory",
        )
        require(active_refs(doc, "RLC") == [LOAD_REF], "Unexpected native passive inventory")
        require(not active_refs(doc, "Current Sources"), "Unexpected active current source")
        checkpoint("NORMALIZED_SOURCE_AND_LOAD_VERIFIED")
        ok_bool(doc.ScrClearAllSweeps("nf"))
        for frequency in FREQUENCIES:
            ok_bool(doc.ScrAppendSweep("nf", frequency, frequency, 1, False))
        ok_bool(doc.ScrSetSimulationName("nf", "n"))
        ok_bool(doc.ScrSetNearFieldSurfaceOffset(5.0, 5.0, 5.0, 5.0, 5.0, 5.0))
        ok_bool(doc.ScrSetNearFieldSamplePointSpacing(2.0))
        require(
            code(doc.ScrSetNearFieldMeshingFrequencyPoints(["25000000", "100000000", "200000000"]))
            == 1,
            "Native observation-mesh frequency setup failed",
        )
        export_path = folder + "/n.and"
        ok_bool(doc.ScrSetNearFieldExportDataPath(path(export_path)))
        summary["export_path"] = export_path
        summary["gui_steps_required"] = [
            "Simulation > Compute Near Field: select Use sources defined in the project",
            "Verify n: 25/100/200 MHz, six offsets of 5 mm, maximum mesh edge 2 mm",
            "Select Manual Maximum Edge Length radio and verify 2 mm; "
            "native spacing setter only sets the numeric value",
            "Record actual Min/Max Adapt Passes and Global Error Tolerance from the GUI",
            "Confirm export path from this report; save settings and launch only after review",
            "After solve: verify return code/convergence and exported frequencies/top/bottom Z",
            "Results > Near Field > n > Plot Fields at Frequency: separate |E|/|H| and Top/Bottom",
        ]
        doc.Save()
        summary["status"] = "PREPARED_REQUIRES_GUI_REVIEW"
        checkpoint("STOPPED_BEFORE_NEAR_FIELD_SOLVE")
    except Exception as error:
        summary.update(status="FAILED", error=str(error))
        raise
    finally:
        if fs.digest(SOURCE_FILE) != source_hash:
            summary.update(status="FAILED", error="Reviewed source file changed")
        fs.write(summary_path, json.dumps(summary, indent=2, sort_keys=True))
        print("Near-field status: " + summary["status"] + "; report: " + summary_path)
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
