"""Prepare CURRENT15:57 three-rail near fields at10mm; NEVER run a solver.

Self-contained, readable native IronPython2.7. Fresh source is hash-pinned;
only a new derivative changes. Full supply/current AC phasors at1MHz are an
explicit diagnostic, not actual ripple, an emissions limit, or board approval.
No copper healing, conductor/thickness changes, or invented AC capacitors.
GUI review of project-defined sources and the manual2mm observation mesh is
required before launch. Old5mm case used older copper: comparison is qualitative.
"""

import json
import math
import re

RUNS = "C:/Users/kunshpreetbaweja/arc/arc-docs/hardware/motherboard/simulation/runs"
SOURCE_DIR = RUNS + "/n688a79830e79"
SOURCE_FILE = SOURCE_DIR + "/p.siw"
SOURCE_SHA256 = "202ab97cb197e67f6575567d67aea4c8a000f2cea9d08466aa55e2f8c7a13314"
RAW_SHA256 = "0e2dc43c90338ca04d2399c10538eb9e6928f913ef61ae4a39ded27dca2ee208"
CAD_SHA256 = "b54efa126e952547669603cf462e88872a193ddbae7a431e7a5a1c1caeecf7aa"
COMPAT_SHA256 = "b4de2fb1299f578cfbc070ba3f7ce140d15c6cffde51159fdc22792603a0cc7e"
PG = ("+12V", "GND", "LOGIC_3V3", "LOGIC_5V", "ETH_3V3A")
INTEGERS = ("int", "long", "Int16", "Int32", "Int64", "UInt16", "UInt32")
STACK = (
    ("top_solder_mask_layer", 0.0, "AIR"),
    ("top_layer", 0.0350012, "AIR"),
    ("dielectric_1", 0.0993902, "3313"),
    ("inner_layer1", 0.0151892, "3313"),
    ("dielectric_2", 0.5500116, "CORE"),
    ("inner_layer2", 0.0151892, "2116"),
    ("dielectric_3", 0.1087882, "2116"),
    ("inner_layer3", 0.0151892, "2116"),
    ("dielectric_4", 0.5500116, "CORE"),
    ("inner_layer4", 0.0151892, "3313"),
    ("dielectric_5", 0.0993902, "3313"),
    ("bottom_layer", 0.0350012, "AIR"),
    ("bottom_solder_mask_layer", 0.0, "AIR"),
)
DK = {"AIR": 1.0, "3313": 4.10, "2116": 4.16, "CORE": 4.41}
# name, rail, positive ref/pin, negative ref/pin, voltage amplitude
VRMS = (
    ("ARC_C_V12", "+12V", "QH2", "5", "U7", "1", 12.0),
    ("ARC_C_V33", "LOGIC_3V3", "U29", "3", "U29", "4", 3.3),
    ("ARC_C_V5", "LOGIC_5V", "L2", "2", "R41", "2", 5.0),
)
# These are exactly the earlier18 stress/equivalent loads, not real demand.
LOADS = (
    tuple(
        (
            "ARC_RAIL_L%02d" % i,
            "LOGIC_3V3",
            "U%d" % (i + 16),
            "6",
            "U%d" % (i + 16),
            "1",
            3.0 / 14.0,
        )
        for i in range(1, 9)
    )
    + tuple(
        (
            "ARC_RAIL_L%02d" % (i + 8),
            "LOGIC_3V3",
            "U%d" % (i + 24),
            "2",
            "U%d" % (i + 24),
            "1",
            3.0 / 14.0,
        )
        for i in range(1, 5)
    )
    + (
        ("ARC_RAIL_L13", "LOGIC_3V3", "CN1", "2", "CN1", "1", 3.0 / 14.0),
        ("ARC_RAIL_L14", "LOGIC_3V3", "CN2", "2", "CN2", "1", 3.0 / 14.0),
        ("ARC_C_JETSON", "+12V", "DC1", "1", "DC1", "2", 5.0),
        ("ARC_C_U29_IN", "+12V", "U29", "1", "U29", "4", 11.0 / 12.0),
        ("ARC_C_5V_L01", "LOGIC_5V", "R74", "2", "5V0", "2", 0.002295684113865932),
        ("ARC_C_5V_L02", "LOGIC_5V", "R46", "1", "R47", "1", 0.00040404040404040404),
    )
)
BEAD = ("ARC_C_L3_DCR", "LOGIC_3V3", "L3", "1", "ETH_3V3A", "L3", "2", 0.045)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def integer(value):
    require(type(value).__name__ in INTEGERS, "Expected native integer")
    return int(value)


def boolean(value):
    require(type(value).__name__ in INTEGERS + ("bool", "Boolean"), "Expected native Boolean")
    require(int(value) in (0, 1), "Invalid native Boolean")
    return int(value) == 1


def ok(value):
    require(boolean(value), "Native Boolean call failed")


def norm(path):
    return str(path).replace(chr(92), "/").rstrip("/").lower()


def native(path):
    return str(path).replace("/", chr(92))


def active(doc, category):
    entries = [str(x) for x in doc.ScrGetActiveComponentList(category)]
    refs = [entry.rsplit(None, 1)[-1] for entry in entries]
    require(all(refs) and len(refs) == len(set(refs)), "Ambiguous active " + category)
    return sorted(refs)


def geometry(doc):
    require(str(doc.ScrGetLayoutLengthUnit()).strip().lower() == "mm", "Expected millimetres")
    names = [str(x) for x in doc.ScrGetNetNameList()]
    require(len(names) == len(set(names)) == 209 and "DUMMY" in names, "209-net census differs")
    layers = [str(x) for x in doc.ScrGetLayerNameList()]
    require(
        len(layers) == 13 and set(layers) == set(x[0] for x in STACK), "13-layer stack differs"
    )
    result = []
    for name, expected, _ in STACK:
        value = float(doc.ScrGetLayerThickness(name))
        require(
            not math.isnan(value) and not math.isinf(value) and abs(value - expected) <= 0.000005,
            "Layer thickness differs: " + name,
        )
        material = str(doc.ScrGetLayerMaterial(name))
        require(material, "Empty layer material")
        result.append((name, value, material))
    return {"net_names": sorted(names), "layers": result}


def endpoint(doc, net, ref, pin):
    pins, parts, refs = [], [], []
    ok(doc.ScrGetPinsOnNet(net, "ANY", ref, pins, parts, refs))
    require(len(pins) == len(parts) == len(refs), "Unaligned native endpoint arrays")
    matches = [
        (str(part), str(r), str(p))
        for p, part, r in zip(pins, parts, refs)
        if str(r) == ref and str(p) == pin
    ]
    require(len(matches) == 1, "Missing/ambiguous endpoint " + ref + "." + pin)
    part = matches[0][0]
    pp, cc, rr = [], [], []
    ok(doc.ScrGetPinsOnNet(net, part, ref, pp, cc, rr))
    require(len(pp) == len(cc) == len(rr), "Unaligned filtered endpoint arrays")
    require(
        [
            (str(c), str(r), str(p))
            for p, c, r in zip(pp, cc, rr)
            if str(r) == ref and str(p) == pin
        ]
        == matches,
        "Filtered endpoint differs",
    )
    return {"part": part, "reference": ref, "pin": pin, "net": net}


def terminal_nets(doc, name, kind, make_text):
    positive, negative = make_text(), make_text()
    require(
        integer(doc.ScrGetCktElemTerminalNetNames(name, kind, positive, negative)) == 0,
        "Terminal readback failed",
    )
    return str(positive), str(negative)


def place(doc, name, type_id, kind, positive, negative, resistance, magnitude, make_text):
    ok(
        doc.ScrPlaceCircuitElement(
            name,
            "ARC_POWER_FIELD_10MM",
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
        terminal_nets(doc, name, kind, make_text) == (positive["net"], negative["net"]),
        "Created model terminal nets differ",
    )
    return {
        "name": name,
        "type": kind,
        "positive": positive,
        "negative": negative,
        "resistance_ohm": resistance,
        "magnitude": magnitude,
        "phase_degrees": 0.0,
    }


def material_setup(doc, before):
    expected_names = {name: "ARC_PRELIM_REF_" + name + "_DF0" for name in DK}
    for key in sorted(DK):
        code = integer(doc.ScrAddMaterial("dielectric", expected_names[key], DK[key], 0.0))
        if code == 2:
            code = integer(doc.ScrEditMaterial("dielectric", expected_names[key], DK[key], 0.0))
        require(code == 0, "Cannot create/edit preliminary dielectric")
    for name, _, key in STACK:
        if "dielectric" in name or "solder_mask" in name:
            ok(doc.ScrSetLayerMaterial(name, expected_names[key]))
            require(
                str(doc.ScrGetLayerMaterial(name)) == expected_names[key], "Dk readback differs"
            )
        else:
            ok(doc.ScrSetMetalLayerFillerMaterial(name, expected_names[key]))
            require(
                str(doc.ScrGetMetalLayerFillerMaterial(name)) == expected_names[key],
                "Filler readback differs",
            )
    after = geometry(doc)
    require(before["net_names"] == after["net_names"], "Net census changed")
    for old, new in zip(before["layers"], after["layers"]):
        require(old[:2] == new[:2], "Layer name/thickness changed")
        if "dielectric" not in old[0] and "solder_mask" not in old[0]:
            require(old[2] == new[2] == "copper", "Conductor material changed or unexpected")
    return after


def prepare(app, fs, make_text, stamp):
    require(re.match(r"^\d{8}T\d{13}Z$", stamp) is not None, "Invalid unique timestamp")
    doc = app.GetActiveProject()
    require(
        doc is not None
        and str(doc.GetName()) in ("p", "p.siw")
        and norm(doc.GetFileDir()) == norm(SOURCE_DIR),
        "Reopen pristine current n688/p.siw",
    )
    require(
        fs.exists(SOURCE_FILE) and fs.digest(SOURCE_FILE) == SOURCE_SHA256,
        "Pristine current source hash differs",
    )
    before = geometry(doc)
    for category in ("Ports", "Voltage Sources", "Current Sources"):
        require(not active(doc, category), "Unexpected active source profile: " + category)
    imported = active(doc, "RLC")
    require(
        len(imported) == 192
        and all(
            re.match(r"^[A-Za-z][A-Za-z0-9_]*$", r) and not r.startswith("ARC_") for r in imported
        ),
        "Imported192 passive profile differs",
    )
    for net in PG:
        require(
            net in before["net_names"] and not boolean(doc.ScrNetIsDisjoint(net)),
            "Participating power net missing/disjoint: " + net,
        )
    ends = {}
    for row in VRMS + LOADS:
        for net, ref, pin in ((row[1], row[2], row[3]), ("GND", row[4], row[5])):
            if (net, ref, pin) not in ends:
                ends[net, ref, pin] = endpoint(doc, net, ref, pin)
    for net, ref, pin in ((BEAD[1], BEAD[2], BEAD[3]), (BEAD[4], BEAD[5], BEAD[6])):
        ends[net, ref, pin] = endpoint(doc, net, ref, pin)
    key = fs.digest_text("power-fields10mm:" + stamp)
    require(re.match(r"^[0-9a-f]{64}$", key) is not None, "Invalid run key")
    folder = RUNS + "/n" + key[:12]
    require(not fs.exists(folder), "Refuse existing10mm derivative")
    fs.mkdir(folder)
    report_path = folder + "/power-field-10mm-preparation.json"
    report = {
        "status": "NOT_RUN",
        "solver_ran": False,
        "board_pass": False,
        "source": SOURCE_FILE,
        "source_sha256": SOURCE_SHA256,
        "source_preserved": False,
        "source_raw_sha256": RAW_SHA256,
        "source_cad_sha256": CAD_SHA256,
        "source_compat_sha256": COMPAT_SHA256,
        "run_utc": stamp,
        "scope": "Current three-rail copper full-amplitude AC phasor diagnostic; not real ripple",
        "geometry_changed": False,
        "healing_or_boolean_unite_called": False,
        "conductor_or_thickness_setter_called": False,
        "fitted_ac_decoupler_models": False,
        "source_geometry": before,
        "imported_passives": imported,
        "frequency_hz": 1000000,
        "offsets_mm": [10.0] * 6,
        "offset_order": [
            "positive_x",
            "negative_x",
            "positive_y",
            "negative_y",
            "positive_z",
            "negative_z",
        ],
        "requested_manual_maximum_mesh_edge_mm": 2.0,
        "requested_adaptive": {"minimum_passes": 1, "maximum_passes": 10, "error_percent": 3.0},
        "requested_temperature_c": 100,
        "actual_sigma_or_final_convergence_verified": False,
        "amplitude_convention": "Same specified amplitudes as5mm case; RMS/peak not inferred",
        "actual_device_load_claim": False,
        "limitations": [
            "Full supply/current co-phasal amplitudes at 1 MHz are artificial; "
            "not actual converter ripple.",
            "No guarantee over phase, frequency, operating demand or emissions compliance.",
            "No fitted AC capacitors, active regulators, external cables, harness "
            "or battery/wall excitation.",
            "The 3 A sensor allocation is equal across 14 connectors; "
            "MCU/PHY demand remains unallocated.",
            "Bead 0.045 ohm is a static initial DCR reference, not its 1 MHz complex impedance.",
            "Old 5 mm case used earlier copper and lacked independent selected-net "
            "readback: qualitative comparison only.",
            "Observation cuboid is 10 mm outside design bounds; "
            "not copper surface or far-field compliance.",
            "100 C is imposed conductor stress, not a thermal solution; "
            "verify actual sigma and convergence after solve.",
            "Creation magnitudes/phases recorded; GUI source-property review remains required.",
        ],
    }

    def checkpoint(stage):
        report["stage"] = stage
        fs.write(report_path, json.dumps(report, indent=2, sort_keys=True))
        print("10mm power fields: " + stage)

    checkpoint("CURRENT_SOURCE_STACK_AND_ALL_ENDPOINTS_VERIFIED")
    try:
        ok(doc.ScrSaveProjectAs(native(folder + "/p")))
        require(norm(doc.GetFileDir()) == norm(folder), "SaveAs did not switch derivative")
        report["project"] = folder + "/p.siw"
        checkpoint("NEW_DERIVATIVE_CREATED")
        for count, ref in enumerate(imported, 1):
            codes = [
                integer(doc.ScrActivateCktElem(ref, kind, False)) for kind in ("cap", "ind", "res")
            ]
            require(
                codes.count(0) == 1 and all(code in (0, 3) for code in codes),
                "Could not uniquely deactivate imported passive " + ref,
            )
            if count % 32 == 0:
                checkpoint("DEACTIVATED_%03d_OF_192" % count)
        require(not active(doc, "RLC"), "Imported passive models remain active")
        require(geometry(doc) == before, "Deactivation changed stack/net/material state")
        ok(doc.ScrSetPowerGroundNets(list(PG), False))
        actual_pg = [str(x) for x in doc.ScrGetPwrGndNetNameList()]
        require(len(actual_pg) == 5 and set(actual_pg) == set(PG), "PG readback differs")
        old_selected = set(
            name for name in before["net_names"] if boolean(doc.ScrNetIsSelected(name))
        )
        for name in sorted(old_selected.symmetric_difference(set(PG))):
            doc.ScrNetSetSelected(name, name in PG)
        selected = [name for name in before["net_names"] if boolean(doc.ScrNetIsSelected(name))]
        require(len(selected) == 5 and set(selected) == set(PG), "Selected-net readback differs")
        report["selected_nets"] = selected
        checkpoint("ONLY_REVIEWED_POWER_NETS_SELECTED")
        report["voltage_sources"], report["current_sources"] = [], []
        for rows, type_id, kind, resistance, key_name in (
            (VRMS, 5, "vsource", 0.0, "voltage_sources"),
            (LOADS, 4, "csource", 50000000.0, "current_sources"),
        ):
            for row in rows:
                report[key_name].append(
                    place(
                        doc,
                        row[0],
                        type_id,
                        kind,
                        ends[row[1], row[2], row[3]],
                        ends["GND", row[4], row[5]],
                        resistance,
                        row[6],
                        make_text,
                    )
                )
        report["bead_reference"] = place(
            doc,
            BEAD[0],
            2,
            "res",
            ends[BEAD[1], BEAD[2], BEAD[3]],
            ends[BEAD[4], BEAD[5], BEAD[6]],
            BEAD[7],
            0.0,
            make_text,
        )
        require(
            active(doc, "Voltage Sources") == sorted(row[0] for row in VRMS)
            and active(doc, "Current Sources") == sorted(row[0] for row in LOADS)
            and active(doc, "RLC") == [BEAD[0]]
            and not active(doc, "Ports"),
            "Created3VRM/18load/1bead profile differs",
        )
        for row in VRMS:
            ok(doc.ScrSetIdealGroundNodeInDcSimulation(row[0], 1 if row[0] == "ARC_C_V12" else 0))
        for row in LOADS:
            ok(doc.ScrSetIdealGroundNodeInDcSimulation(row[0], 0))
        checkpoint("THREE_VRMS_EIGHTEEN_LOADS_AND_BEAD_CREATED")
        report["prepared_geometry"] = material_setup(doc, before)
        require(doc.ScrSetUniformTemperature("100cel") is None, "Temperature contract differs")
        require(doc.ScrSetNumCpusToUse(4) is None, "CPU contract differs")
        ok(doc.ScrSetHpcLicenseType("workgroup"))
        ok(doc.ScrSetSIwaveSolverMemLimit(75, "%"))
        ok(doc.ScrClearAllSweeps("nf"))
        ok(doc.ScrAppendSweep("nf", 1000000.0, 1000000.0, 1, False))
        ok(doc.ScrSetSimulationName("nf", "n"))
        ok(doc.ScrSetNearFieldSurfaceOffset(10.0, 10.0, 10.0, 10.0, 10.0, 10.0))
        ok(doc.ScrSetNearFieldSamplePointSpacing(2.0))
        ok(doc.ScrSetNearFieldMeshingFrequencyPoints(["1000000"]))
        ok(doc.ScrSetNearFieldSolverOptions(1, 10, 3.0))
        ok(doc.ScrSetNearFieldExportDataPath(native(folder + "/n.and")))
        for net in PG:
            require(not boolean(doc.ScrNetIsDisjoint(net)), "A prepared power net became disjoint")
        doc.Save()
        report["status"] = "PREPARED_GUI_REVIEW_REQUIRED_NOT_SOLVED"
        report["source_preserved"] = fs.digest(SOURCE_FILE) == SOURCE_SHA256
        require(report["source_preserved"], "Original current source changed")
        report["gui_review"] = [
            "Select project-defined sources: verify 3 VRMs, 18 current sources, 0-degree phases.",
            "Verify manual 2 mm observation edge, 10 mm on all six cuboid faces, 1 MHz sweep.",
            "Review 1 minimum/10 maximum passes and 3 percent target; record actual final error.",
            "Verify 100 C adjusted copper conductivity and exported sample-plane coordinates.",
            "Use 4 Workgroup CPUs/75 percent RAM. No solver was launched by this script.",
        ]
        checkpoint("STOPPED_BEFORE_NEAR_FIELD_SOLVER")
        return report
    except Exception as error:
        report.update(status="FAILED", error=str(error))
        checkpoint("FAILED_BEFORE_SOLVER")
        raise
    finally:
        report["source_preserved"] = fs.digest(SOURCE_FILE) == SOURCE_SHA256
        if not report["source_preserved"]:
            report.update(status="FAILED", error="Original source changed")
        fs.write(report_path, json.dumps(report, indent=2, sort_keys=True))
        require(report["source_preserved"], "Original source changed")


def native_main(app):
    from System import BitConverter, DateTime
    from System.IO import Directory, File
    from System.Security.Cryptography import SHA256
    from System.Text import Encoding, StringBuilder

    class NativeFiles(object):
        def exists(self, path):
            return File.Exists(path) or Directory.Exists(path)

        def mkdir(self, path):
            Directory.CreateDirectory(path)

        def write(self, path, text):
            File.WriteAllText(path, text)

        def digest(self, path):
            stream, algorithm = File.OpenRead(path), SHA256.Create()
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

    return prepare(
        app, NativeFiles(), StringBuilder, str(DateTime.UtcNow.ToString("yyyyMMddTHHmmssfffffffZ"))
    )


if "oApp" in globals():
    native_main(globals()["oApp"])
