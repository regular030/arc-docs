"""Run inside SIwave 2026 R1: Tools > Scripting > Run Script.

IronPython 2.7 compatible. PRELIMINARY copper-only reference, not board sign-off.
No process launching, terminal commands, installation, or external Python SDK.

Official native API reference (2026 R1), with method-name .htm pages:
https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIwave/Content/
ScrGetPinsOnNet, ScrGetPinsOnPart, ScrNetIsDisjoint, ScrPlaceCircuitElement,
ScrAddMaterial, ScrEditMaterial, ScrSetLayerMaterial, ScrSetMetalLayerFillerMaterial,
ScrActivateCktElem, ScrAppendSteppedSweep, ScrRunSyzParameterSimulation,
ScrSetTouchstonePortOrder, ScrUseTouchstonePortRemapping, ScrExportNamedSimToTouchstone.
JLC reference Dk only; stackup code does not guarantee actual laminate:
https://jlcpcb.com/help/article/user-guide-to-the-jlcpcb-impedance-calculator
https://jlcpcb.com/certifications
"""

import json
import math
import re

SOURCE_DIR = "C:/Users/kunshpreetbaweja/arc/arc-docs/hardware/motherboard/simulation/runs"
SOURCE_STEM = "arc-gui-import-2026-12-07-0029"
SOURCE_FILE = SOURCE_DIR + "/" + SOURCE_STEM + ".siw"
STACKUP = [
    ("top_solder_mask_layer", 0.0, None),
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
    ("bottom_solder_mask_layer", 0.0, None),
]
DK = {"AIR": 1.0, "3313": 4.10, "2116": 4.16, "CORE": 4.41}
POWER_GROUND_NETS = (
    "LOGIC_3V3",
    "GND",
    "LV_RUN_RAW",
    "+12V",
    "LOGIC_5V",
    "LV_OR_RAW",
    "VBUS_USBC",
    "ETH_3V3A",
    "VBAT",
    "VWALL",
    "BOARD_PWR_RAW",
)
# Endpoint map copied from motherboard.example.json; revalidated against native pins.
CASES = [
    ("ethernet_phy_tx", [("U9", "21", "20"), ("U10", "1", "3")], "ETH_TX"),
    ("ethernet_phy_rx", [("U9", "23", "22"), ("U10", "6", "8")], "ETH_RX"),
    ("ethernet_cable_tx", [("U10", "16", "14"), ("RJ1", "1", "2")], "KETH_TX"),
    ("ethernet_cable_rx", [("U10", "11", "9"), ("RJ1", "3", "6")], "KETH_RX"),
]
CRITICAL_NETS = set(prefix + suffix for _, _, prefix in CASES for suffix in ("_P", "_N"))
INTEGER_TYPES = ("int", "long", "Int16", "Int32", "Int64", "UInt16", "UInt32")
MM_PER_UNIT = {
    "mm": 1.0,
    "um": 0.001,
    "microns": 0.001,
    "mil": 0.0254,
    "mils": 0.0254,
    "cm": 10.0,
    "m": 1000.0,
    "meters": 1000.0,
    "in": 25.4,
    "inches": 25.4,
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def integer_code(value):
    require(type(value).__name__ in INTEGER_TYPES, "Expected native integer return code")
    return int(value)


def boolean_code(value):
    require(
        type(value).__name__ in INTEGER_TYPES + ("bool", "Boolean"),
        "Expected native boolean return value",
    )
    require(int(value) in (0, 1), "Invalid native boolean return value")
    return int(value) == 1


def ok_bool(value):
    require(boolean_code(value), "Native API reported failure")


def ok_zero(value):
    require(integer_code(value) == 0, "Native API reported nonzero failure")


def normalized_path(value):
    return str(value).replace("\\", "/").rstrip("/").lower()


def output_values(reference):
    require(reference.Value is not None, "Native output array was not populated")
    return [str(value) for value in reference.Value]


def endpoint(doc, make_ref, net, refdes, pin):
    pins, parts, refs = make_ref(), make_ref(), make_ref()
    ok_bool(doc.ScrGetPinsOnNet(net, "ANY", refdes, pins, parts, refs))
    p, c, r = output_values(pins), output_values(parts), output_values(refs)
    require(len(p) == len(c) == len(r), "Misaligned native endpoint arrays")
    matches = [
        (part, ref, number)
        for number, part, ref in zip(p, c, r)
        if ref == refdes and number == pin
    ]
    require(len(matches) == 1, "Missing or ambiguous endpoint: " + refdes + "." + pin)
    part, ref, number = matches[0]
    require(part and ref and number, "Native endpoint identifier is empty")
    vp, vn = make_ref(), make_ref()
    ok_bool(doc.ScrGetPinsOnPart(part, ref, vp, vn))
    p, n = output_values(vp), output_values(vn)
    require(len(p) == len(n), "Misaligned native component-pin arrays")
    require(
        [value for key, value in zip(p, n) if key == number] == [net],
        "Endpoint pin/net mismatch: " + refdes + "." + pin,
    )
    return {"part": part, "component": ref, "pin": number, "net": net}


def geometry(doc):
    names = [str(value) for value in doc.ScrGetLayerNameList()]
    require(
        len(names) == len(STACKUP) and set(names) == set(x[0] for x in STACKUP),
        "Native stackup layer set differs from reviewed imported board",
    )
    unit = str(doc.ScrGetLayoutLengthUnit()).lower().strip()
    require(unit in MM_PER_UNIT, "Unknown native length unit: " + unit)
    result = []
    for name, expected, _ in STACKUP:
        value = doc.ScrGetLayerThickness(name)
        require(type(value).__name__ not in ("bool", "Boolean"), "Boolean thickness")
        value = float(value) * MM_PER_UNIT[unit]
        require(
            not math.isnan(value) and not math.isinf(value) and abs(value - expected) <= 0.000005,
            "Unfixed or changed layer thickness: " + name,
        )
        result.append(
            {
                "name": name,
                "thickness_mm": value,
                "material_before": str(doc.ScrGetLayerMaterial(name)),
            }
        )
    return {
        "native_unit": unit,
        "total_mm": sum(x["thickness_mm"] for x in result),
        "layers": result,
        "order_source": "Owner-verified native GUI order",
    }


def inspect_nets(doc):
    names = [str(value) for value in doc.ScrGetNetNameList()]
    require(names and len(names) == len(set(names)), "Empty or duplicate native net inventory")
    records = []
    for name in sorted(names):
        record = {"net": name, "analysis_status": "NOT_RUN"}
        try:
            disjoint = boolean_code(doc.ScrNetIsDisjoint(name))
            record["native_connectivity"] = "DISJOINT" if disjoint else "NOT_DISJOINT"
        except Exception as error:
            record.update(native_connectivity="UNKNOWN", inspection_error=str(error))
        records.append(record)
    return records


def parse_touchstone(text):
    """Accept complete finite 8-port Touchstone v1 records, exactly 1..200 MHz."""
    tokens, options = [], None
    for raw in text.splitlines():
        line = raw.split("!", 1)[0].strip()
        if not line:
            continue
        require(not line.startswith("["), "Touchstone v2 needs a separate reviewed parser")
        if line.startswith("#"):
            require(options is None and not tokens, "Unexpected Touchstone option line")
            options = line[1:].lower().split()
        else:
            require(options is not None, "Touchstone numerical data has no option line")
            tokens.extend(line.split())
    require(
        options is not None
        and len(options) == 5
        and options[1] == "s"
        and options[2] in ("ri", "ma", "db")
        and options[3] == "r",
        "Unsupported or missing Touchstone options",
    )
    scales = {"hz": 1.0, "khz": 1e3, "mhz": 1e6, "ghz": 1e9}
    require(
        options[0] in scales and float(options[4]) == 100.0,
        "Unexpected Touchstone frequency unit or reference impedance",
    )
    require(len(tokens) == 200 * 129, "Missing or incomplete 8-port numerical records")
    values = [float(value.replace("D", "e").replace("d", "e")) for value in tokens]
    require(
        all(not math.isnan(x) and not math.isinf(x) for x in values),
        "Non-finite Touchstone numerical data",
    )
    frequencies = [values[index * 129] * scales[options[0]] for index in range(200)]
    require(
        all(abs(value - (index + 1) * 1e6) <= 1.0 for index, value in enumerate(frequencies)),
        "Unexpected exported frequency grid",
    )
    return {
        "ports": 8,
        "frequency_points": 200,
        "start_hz": frequencies[0],
        "stop_hz": frequencies[-1],
        "reference_ohm": 100.0,
        "data_format": options[2].upper(),
    }


def remove_passive_behavior(doc):
    active = list(doc.ScrGetActiveComponentList("RLC"))
    removed = []
    for value in active:
        require(
            isinstance(value, type("")) or type(value).__name__ in ("unicode", "String"),
            "Unexpected native active-RLC list format",
        )
        name = str(value)
        results = [
            integer_code(doc.ScrActivateCktElem(name, kind, False))
            for kind in ("cap", "ind", "res")
        ]
        require(
            results.count(0) == 1 and all(code in (0, 3) for code in results),
            "Could not unambiguously deactivate imported passive: " + name,
        )
        removed.append(name)
    require(
        not list(doc.ScrGetActiveComponentList("RLC")), "Imported passive models remain active"
    )
    return removed


def configure_reference_solver(doc, net_names):
    """Set documented native options in the derivative; setters return None."""
    require(
        set(POWER_GROUND_NETS).issubset(set(net_names)), "A reviewed power/ground net is absent"
    )
    ok_bool(doc.ScrSetPowerGroundNets(list(POWER_GROUND_NETS), False))
    actual = [str(value) for value in doc.ScrGetPwrGndNetNameList()]
    require(
        len(actual) == len(POWER_GROUND_NETS) and set(actual) == set(POWER_GROUND_NETS),
        "Power/ground identification readback differs from reviewed inventory",
    )
    # Both auto-selection and current-selection modes must include the actual
    # physical copper. $NONE$ is an unconnected export sentinel, never a net tie.
    physical_nets = sorted(name for name in net_names if name != "$NONE$")
    for name in physical_nets:
        require(
            doc.ScrNetSetSelected(name, True) is None,
            "Unexpected native net-selection return value",
        )
        require(boolean_code(doc.ScrNetIsSelected(name)), "Net selection readback failed: " + name)
    settings = (
        ("ScrEnableTraceCoupling", True),
        ("ScrEnableCoPlaneCoupling", True),
        ("ScrEnableSplitPlaneCoupling", True),
        ("ScrEnableCavityFieldCoupling", True),
        ("ScrSIwaveEnableReturnCurrentDistribution", True),
        ("ScrSetSyzInterpSweep", False),
        ("ScrSIwaveSyzComputeExactDcPoint", False),
        ("ScrSIwaveSyzEnforceCausality", False),
        ("ScrSIwaveSyzEnforcePassivity", True),
    )
    for method, enabled in settings:
        require(
            getattr(doc, method)(enabled) is None,
            "Unexpected native option-setter return value: " + method,
        )
    return {
        "power_ground_nets_readback": sorted(actual),
        "selected_physical_nets_readback": physical_nets,
        "requested_options": dict(settings),
        "option_evidence": (
            "Documented void setters completed; inspect solved simulation properties for readback"
        ),
        "selection_scope": (
            "All physical named copper selected; eight ports only, "
            "not all-net functional simulation"
        ),
    }


def run(app, fs, make_ref, stamp):
    require(re.match(r"^\d{8}T\d{13}Z$", stamp) is not None, "Invalid unique run timestamp")
    doc = app.GetActiveProject()
    require(doc is not None, "No active native SIwave project")
    require(
        str(doc.GetName()) in (SOURCE_STEM, SOURCE_STEM + ".siw")
        and normalized_path(doc.GetFileDir()) == normalized_path(SOURCE_DIR),
        "Active project differs from the reviewed corrected source",
    )
    require(fs.exists(SOURCE_FILE), "Reviewed saved source file is absent")
    source_hash = fs.digest(SOURCE_FILE)
    folder = SOURCE_DIR + "/arc-prelim-reference-" + stamp
    require(not fs.exists(folder), "Run folder already exists; refusing overwrite")
    fs.mkdir(folder)
    summary_path = folder + "/reference-summary.json"
    summary = {
        "schema_version": 1,
        "status": "NOT_RUN",
        "source": SOURCE_FILE,
        "source_sha256": source_hash,
        "run_utc": stamp,
        "board_pass": False,
        "scope": "One shared eight-balanced-port copper network, not four independent solves",
        "inspection_scope": (
            "All-net native disjointness inspection only; "
            "not DRC, shorts, clearance or timing sign-off"
        ),
        "references": [
            "https://jlcpcb.com/help/article/user-guide-to-the-jlcpcb-impedance-calculator",
            "https://jlcpcb.com/certifications",
            "https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIwave/Content/",
        ],
        "assumptions": [
            "JLC06161H-3313 reference Dk; laminate identity is unconfirmed",
            "Dielectric loss omitted (Df=0); no real attenuation claim",
            "Zero-thickness solder masks omitted; no manufacturing-match claim",
            "Outer copper fill is air; L2/L5 fill uses 3313; L3/L4 uses 2116",
            "No PHY, transformer, ESD, cable, driver, receiver or IBIS behavior",
        ],
        "other_analysis_classes": {
            key: "NOT_RUN"
            for key in (
                "stm32_ibis",
                "dcir_power",
                "ac_power_impedance",
                "near_field_emissions",
                "eye_diagrams",
                "timing",
                "functional_safety",
            )
        },
    }
    fs.write(summary_path, json.dumps(summary, indent=2, sort_keys=True))
    try:
        summary["net_coverage"] = inspect_nets(doc)
        summary["native_net_count"] = len(summary["net_coverage"])
        summary["net_inspection_counts"] = dict(
            (state, sum(x["native_connectivity"] == state for x in summary["net_coverage"]))
            for state in ("DISJOINT", "NOT_DISJOINT", "UNKNOWN")
        )
        summary["stackup"] = geometry(doc)
        coverage = dict((x["net"], x) for x in summary["net_coverage"])
        require(
            set(POWER_GROUND_NETS).issubset(set(coverage)), "A reviewed power/ground net is absent"
        )
        require(
            all(
                name in coverage and coverage[name]["native_connectivity"] == "NOT_DISJOINT"
                for name in CRITICAL_NETS
            ),
            "Critical Ethernet net is missing, disjoint or unknown",
        )
        ports = []
        for case, ends, prefix in CASES:
            for end_index, (ref, positive, negative) in enumerate(ends):
                ports.append(
                    {
                        "name": "ARC_P%02d_%s_%d" % (len(ports) + 1, case, end_index + 1),
                        "case": case,
                        "positive": endpoint(doc, make_ref, prefix + "_P", ref, positive),
                        "negative": endpoint(doc, make_ref, prefix + "_N", ref, negative),
                    }
                )
        summary["ports"] = ports
        for category in ("Ports", "Voltage Sources", "Current Sources"):
            require(
                not list(doc.ScrGetActiveComponentList(category)),
                "Existing active excitation would contaminate extraction: " + category,
            )
        fs.write(summary_path, json.dumps(summary, indent=2, sort_keys=True))
        derivative = folder + "/PRELIM_REFERENCE"
        require(not fs.exists(derivative + ".siw"), "Derivative already exists")
        ok_bool(doc.ScrSaveProjectAs(derivative))
        require(
            str(doc.GetName()) in ("PRELIM_REFERENCE", "PRELIM_REFERENCE.siw")
            and normalized_path(doc.GetFileDir()) == normalized_path(folder),
            "Save As did not switch to the isolated derivative",
        )
        summary["project"] = derivative + ".siw"
        summary["solver_configuration"] = configure_reference_solver(doc, list(coverage))
        summary["deactivated_imported_rlc"] = remove_passive_behavior(doc)
        materials = dict((key, "ARC_PRELIM_REF_" + key + "_DF0") for key in DK)
        for key in sorted(DK):
            code = integer_code(doc.ScrAddMaterial("dielectric", materials[key], DK[key], 0.0))
            if code == 2:
                code = integer_code(
                    doc.ScrEditMaterial("dielectric", materials[key], DK[key], 0.0)
                )
            require(code == 0, "Cannot create reference material: " + key)
        for name, _, key in STACKUP:
            if key is None:
                continue
            if name.startswith("dielectric_"):
                ok_bool(doc.ScrSetLayerMaterial(name, materials[key]))
                require(
                    str(doc.ScrGetLayerMaterial(name)) == materials[key],
                    "Layer material readback failed",
                )
            else:
                ok_bool(doc.ScrSetMetalLayerFillerMaterial(name, materials[key]))
                require(
                    str(doc.ScrGetMetalLayerFillerMaterial(name)) == materials[key],
                    "Fill readback failed",
                )
        summary["material_model"] = dict(
            (materials[key], {"relative_permittivity": DK[key], "loss_tangent": 0.0}) for key in DK
        )
        for port in ports:
            p, n = port["positive"], port["negative"]
            ok_bool(
                doc.ScrPlaceCircuitElement(
                    port["name"],
                    "ARC_BALANCED_PORT",
                    3,
                    0,
                    p["part"],
                    p["component"],
                    p["pin"],
                    0,
                    n["part"],
                    n["component"],
                    n["pin"],
                    0.0,
                    0.0,
                    0.0,
                    100.0,
                    0.0,
                    0.0,
                )
            )
        simulation = "PRELIM_REFERENCE_LOSS_OMITTED_8PORT"
        ok_bool(doc.ScrClearAllSweeps("syz"))
        ok_bool(doc.ScrAppendSteppedSweep("syz", 1e6, 200e6, 1e6))
        ok_bool(doc.ScrSetSimulationName("syz", simulation))
        ok_bool(doc.ScrUseTouchstonePortRemapping(False))
        ok_bool(doc.ScrSetTouchstonePortOrder([port["name"] for port in ports]))
        doc.Save()  # Documented None return; derivative identity was checked above.
        summary.update(status="PREPARED_NOT_SOLVED", simulation_name=simulation)
        fs.write(summary_path, json.dumps(summary, indent=2, sort_keys=True))
        print("Prepared preliminary model. Starting native SYZ extraction.")
        ok_zero(doc.ScrRunSyzParameterSimulation())
        actual = [str(x) for x in doc.GetNetworkDataSolutionDefinition(simulation)]
        require(
            len(actual) == 8 and set(actual) == set(x["name"] for x in ports),
            "Solved port inventory differs from the prepared eight-port network",
        )
        export = folder + "/reference_copper.s8p"
        require(not fs.exists(export), "Touchstone destination already exists")
        ok_zero(doc.ScrExportNamedSimToTouchstone("syz", simulation, folder + "/reference_copper"))
        require(fs.exists(export), "No actual Touchstone export was created")
        summary["numerical_export"] = parse_touchstone(fs.read(export))
        summary.update(
            status="SOLVED_PRELIMINARY_REFERENCE_NETWORK",
            touchstone=export,
            touchstone_sha256=fs.digest(export),
            solved_port_names=actual,
        )
        summary["case_mapping"] = [
            {
                "case": case,
                "status": "PART_OF_SHARED_8PORT_NETWORK",
                "touchstone_ports": [i + 1 for i, p in enumerate(ports) if p["case"] == case],
            }
            for case, _, _ in CASES
        ]
        for record in summary["net_coverage"]:
            if record["net"] in CRITICAL_NETS:
                record["analysis_status"] = "PRELIM_REFERENCE_COPPER_NETWORK_ONLY"
        doc.Save()
    except Exception as error:
        summary.update(status="FAILED", error=str(error))
        raise
    finally:
        if fs.digest(SOURCE_FILE) != source_hash:
            summary.update(status="FAILED", error="Original source file changed")
        fs.write(summary_path, json.dumps(summary, indent=2, sort_keys=True))
        print("Reference run status: " + summary["status"] + "; summary: " + summary_path)
    require(summary["status"] == "SOLVED_PRELIMINARY_REFERENCE_NETWORK", "Run did not complete")
    return summary


def native_main(app):
    # Native .NET runtime helpers only: reference arrays, ordinary files, SHA-256.
    import clr
    from System import Array, BitConverter, DateTime, Object
    from System.IO import Directory, File
    from System.Security.Cryptography import SHA256

    class NativeFiles(object):
        def exists(self, path):
            return File.Exists(path) or Directory.Exists(path)

        def mkdir(self, path):
            Directory.CreateDirectory(path)

        def write(self, path, text):
            File.WriteAllText(path, text)

        def read(self, path):
            return str(File.ReadAllText(path))

        def digest(self, path):
            stream = File.OpenRead(path)
            algorithm = SHA256.Create()
            try:
                return (
                    str(BitConverter.ToString(algorithm.ComputeHash(stream)))
                    .replace("-", "")
                    .lower()
                )
            finally:
                stream.Dispose()
                algorithm.Dispose()

    run(
        app,
        NativeFiles(),
        lambda: clr.Reference[Array[Object]](),
        str(DateTime.UtcNow.ToString("yyyyMMddTHHmmssfffffffZ")),
    )


if "oApp" in globals():
    native_main(globals()["oApp"])
