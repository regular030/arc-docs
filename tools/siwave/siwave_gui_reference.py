"""Run inside SIwave 2026 R1: Tools > Scripting > Run Script.

IronPython 2.7 compatible. PRELIMINARY copper-only reference, not board sign-off.
No process launching, terminal commands, installation, or external Python SDK.

Official native API reference (2026 R1), with method-name .htm pages:
https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIwave/Content/
ScrGetPinsOnNet, ScrGetCktElemTerminalNetNames, ScrNetIsDisjoint, ScrPlaceCircuitElement,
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
# Explicit native entry-point selection. Full mode continues to require all eight
# reviewed nets to be non-disjoint. TX-only is a separate two-port experiment.
RUN_MODE = "phy_tx_only"
REVIEWED_SOURCES = {
    SOURCE_STEM: "Original ODB import with reviewed copper-thickness correction",
    "arc-compat-import-20261207-0659-c3f5": (
        "Fresh compatibility ODB import; correct raw stackup; same four disjoint flags"
    ),
}
DUMMY_NORMALIZED_SHA256 = "34810c0ec90eb37cf3e02349e6ef9d004ba86cfc738708f8f6af126db44b18b6"
# Native solver exit 64 reported the legacy 260-character Windows path limit.
# Reserve this many characters for generated solver suffixes below its run path.
# This is a conservative preflight budget, not a claim about every Ansys filename.
GENERATED_SOLVER_SUFFIX_BUDGET = 128
MAX_LEGACY_PATH_CHARACTERS = 259  # Excludes the terminating NUL.
STACKUP = [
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


def native_path(value):
    return str(value).replace("/", chr(92))


def reference_paths(root, stamp, port_count, digest_text):
    key = digest_text(stamp)
    require(re.match(r"^[0-9a-f]{64}$", key) is not None, "Invalid run identifier hash")
    folder = root + "/r" + key[:12]
    derivative = folder + "/p"
    simulation = "tx" if port_count == 2 else "eth"
    solver_prefix = native_path(derivative + ".siwaveresults/" + simulation + "/")
    budgeted_length = len(solver_prefix) + GENERATED_SOLVER_SUFFIX_BUDGET
    require(
        budgeted_length <= MAX_LEGACY_PATH_CHARACTERS,
        "Native solver path budget exceeds the legacy Windows path limit",
    )
    return {
        "folder": folder,
        "derivative": derivative,
        "simulation": simulation,
        "solver_prefix": solver_prefix,
        "generated_suffix_budget": GENERATED_SOLVER_SUFFIX_BUDGET,
        "budgeted_characters": budgeted_length,
        "maximum_legacy_characters": MAX_LEGACY_PATH_CHARACTERS,
    }


def output_values(values):
    # The SIwave 2026 R1 native Structured Array binding populates Python lists
    # in place. CLR StrongBox[Object[]] fails native VARIANT packing here.
    require(isinstance(values, list), "Native output array must be a plain Python list")
    return [str(value) for value in values]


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
    vp, vc, vr = make_ref(), make_ref(), make_ref()
    ok_bool(doc.ScrGetPinsOnNet(net, part, ref, vp, vc, vr))
    p, c, r = output_values(vp), output_values(vc), output_values(vr)
    require(len(p) == len(c) == len(r), "Misaligned filtered native endpoint arrays")
    require(
        [(a, b, d) for a, b, d in zip(c, r, p) if b == ref and d == number]
        == [(part, ref, number)],
        "Filtered endpoint identity mismatch: " + refdes + "." + pin,
    )
    return {
        "part": part,
        "component": ref,
        "pin": number,
        "net": net,
        "verification": "Unique wildcard and exact-part queries through the same native API",
        "independent_part_query": "NOT_AVAILABLE: ScrGetPinsOnPart returned 0 in native 2026 R1",
    }


def verify_dummy(doc, make_ref, fs, names):
    require(
        "DUMMY" in names and "$NONE$" not in names,
        "Native unassigned-net naming differs from reviewed inventory",
    )
    pins, parts, refs = make_ref(), make_ref(), make_ref()
    ok_bool(doc.ScrGetPinsOnNet("DUMMY", "ANY", "ANY", pins, parts, refs))
    p, c, r = output_values(pins), output_values(parts), output_values(refs)
    require(len(p) == len(c) == len(r) == 81, "Native DUMMY pin count differs")
    labels = [
        ref + "." + ("0" if ref == "DC1" and pin == "0_1" else pin) for pin, ref in zip(p, r)
    ]
    normalized = sorted(set(labels))
    digest = fs.digest_text("\n".join(normalized))
    require(
        len(normalized) == 80 and digest == DUMMY_NORMALIZED_SHA256,
        "Native DUMMY pins do not match the reviewed ODB unconnected sentinel",
    )
    return {
        "native_name": "DUMMY",
        "odb_name": "$NONE$",
        "raw_pin_count": 81,
        "normalized_unique_pin_count": 80,
        "normalized_sha256": digest,
        "normalization": "Only DC1.0_1 maps to DC1.0",
        "electrical_tie": False,
    }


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


def parse_touchstone(text, port_count=8):
    """Accept complete finite two/eight-port v1 records, exactly 1..200 MHz."""
    require(port_count in (2, 8), "Unsupported reference network port count")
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
    record_width = 1 + 2 * port_count * port_count
    require(len(tokens) == 200 * record_width, "Missing or incomplete numerical records")
    values = [float(value.replace("D", "e").replace("d", "e")) for value in tokens]
    require(
        all(not math.isnan(x) and not math.isinf(x) for x in values),
        "Non-finite Touchstone numerical data",
    )
    frequencies = [values[index * record_width] * scales[options[0]] for index in range(200)]
    require(
        all(abs(value - (index + 1) * 1e6) <= 1.0 for index, value in enumerate(frequencies)),
        "Unexpected exported frequency grid",
    )
    return {
        "ports": port_count,
        "frequency_points": 200,
        "start_hz": frequencies[0],
        "stop_hz": frequencies[-1],
        "reference_ohm": 100.0,
        "data_format": options[2].upper(),
    }


def remove_passive_behavior(doc):
    active = list(doc.ScrGetActiveComponentList("RLC"))
    identifiers = []
    for value in active:
        require(
            isinstance(value, type("")) or type(value).__name__ in ("unicode", "String"),
            "Unexpected native active-RLC list format",
        )
        display = str(value)
        fields = display.rsplit(None, 1)
        require(
            len(fields) == 2 and fields[0].strip(),
            "Native passive display entry has no part/reference separator: " + display,
        )
        name = fields[1]
        require(
            re.match(r"^[A-Za-z][A-Za-z0-9]*(?:_[0-9]+)?$", name) is not None,
            "Unsupported native passive reference format: " + display,
        )
        identifiers.append((display, name))
    names = [name for _, name in identifiers]
    require(len(names) == len(set(names)), "Ambiguous duplicate native passive reference")
    removed = []
    for display, name in identifiers:
        results = [
            integer_code(doc.ScrActivateCktElem(name, kind, False))
            for kind in ("cap", "ind", "res")
        ]
        require(
            results.count(0) == 1 and all(code in (0, 3) for code in results),
            "Could not unambiguously deactivate imported passive: " + display,
        )
        removed.append(
            {
                "display_entry": display,
                "native_reference": name,
                "element_type": ("cap", "ind", "res")[results.index(0)],
                "return_codes": dict(zip(("cap", "ind", "res"), results)),
            }
        )
    require(
        not list(doc.ScrGetActiveComponentList("RLC")), "Imported passive models remain active"
    )
    return removed


def configure_reference_solver(doc, net_names, selected_signal_nets=None):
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
    # physical copper. The DUMMY exclusion is permitted only after verify_dummy.
    physical_nets = sorted(name for name in net_names if name != "DUMMY")
    selected = (
        set(physical_nets)
        if selected_signal_nets is None
        else (set(selected_signal_nets) | set(POWER_GROUND_NETS))
    )
    for name in sorted(net_names):
        enabled = name in selected and name != "DUMMY"
        require(
            doc.ScrNetSetSelected(name, enabled) is None,
            "Unexpected native net-selection return value",
        )
        require(
            boolean_code(doc.ScrNetIsSelected(name)) == enabled,
            "Net selection readback failed: " + name,
        )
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
        "selected_physical_nets_readback": sorted(selected),
        "requested_options": dict(settings),
        "option_evidence": (
            "Documented void setters completed; inspect solved simulation properties for readback"
        ),
        "selection_scope": (
            "All named copper selected in full mode; selected signals plus reviewed "
            "power/ground in TX-only mode. Not all-net functional simulation; "
            "unselected signal coupling is not qualified"
        ),
    }


def run(app, fs, make_ref, stamp, mode="all_ethernet", make_text=None):
    require(re.match(r"^\d{8}T\d{13}Z$", stamp) is not None, "Invalid unique run timestamp")
    require(callable(make_text), "A separate native output-text factory is required")
    require(mode in ("all_ethernet", "phy_tx_only"), "Unknown explicit extraction mode")
    cases = CASES if mode == "all_ethernet" else CASES[:1]
    selected_nets = set(prefix + suffix for _, _, prefix in cases for suffix in ("_P", "_N"))
    port_count = 2 * len(cases)
    doc = app.GetActiveProject()
    require(doc is not None, "No active native SIwave project")
    source_stem = str(doc.GetName())
    if source_stem.endswith(".siw"):
        source_stem = source_stem[:-4]
    require(
        source_stem in REVIEWED_SOURCES
        and normalized_path(doc.GetFileDir()) == normalized_path(SOURCE_DIR),
        "Active project differs from the reviewed corrected source",
    )
    source_file = SOURCE_DIR + "/" + source_stem + ".siw"
    require(fs.exists(source_file), "Reviewed saved source file is absent")
    source_hash = fs.digest(source_file)
    paths = reference_paths(SOURCE_DIR, stamp, port_count, fs.digest_text)
    folder = paths["folder"]
    require(not fs.exists(folder), "Run folder already exists; refusing overwrite")
    fs.mkdir(folder)
    summary_path = folder + "/reference-summary.json"
    summary = {
        "schema_version": 1,
        "status": "NOT_RUN",
        "source": source_file,
        "source_provenance": REVIEWED_SOURCES[source_stem],
        "extraction_mode": mode,
        "native_path_preflight": paths,
        "source_sha256": source_hash,
        "run_utc": stamp,
        "board_pass": False,
        "scope": (
            "One shared eight-balanced-port copper network, not four independent solves"
            if port_count == 8
            else "One two-balanced-port PHY TX copper network only"
        ),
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
            "Zero-thickness dielectric mask placeholders use air (Dk=1,Df=0) for validation; "
            "physical solder mask remains omitted; no manufacturing-match claim",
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
        summary["unassigned_sentinel"] = verify_dummy(doc, make_ref, fs, coverage)
        summary["case_mapping"] = [
            {
                "case": case,
                "status": "NOT_RUN",
                "selected": case in [x[0] for x in cases],
                "native_connectivity": dict(
                    (
                        prefix + suffix,
                        coverage.get(prefix + suffix, {}).get("native_connectivity", "MISSING"),
                    )
                    for suffix in ("_P", "_N")
                ),
            }
            for case, _, prefix in CASES
        ]
        fs.write(summary_path, json.dumps(summary, indent=2, sort_keys=True))
        require(
            set(POWER_GROUND_NETS).issubset(set(coverage)), "A reviewed power/ground net is absent"
        )
        require(
            all(
                name in coverage and coverage[name]["native_connectivity"] == "NOT_DISJOINT"
                for name in selected_nets
            ),
            "Critical Ethernet net is missing, disjoint or unknown",
        )
        ports = []
        for case, ends, prefix in cases:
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
        derivative = paths["derivative"]
        require(not fs.exists(derivative + ".siw"), "Derivative already exists")
        ok_bool(doc.ScrSaveProjectAs(native_path(derivative)))
        require(
            str(doc.GetName()) in ("p", "p.siw")
            and normalized_path(doc.GetFileDir()) == normalized_path(folder),
            "Save As did not switch to the isolated derivative",
        )
        summary["project"] = derivative + ".siw"
        summary["solver_configuration"] = configure_reference_solver(
            doc, list(coverage), None if mode == "all_ethernet" else selected_nets
        )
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
            if name.startswith("dielectric_") or name.endswith("_solder_mask_layer"):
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
            # Unlike Structured Array pin queries, this native 2026 R1 binding
            # requires System.Text.StringBuilder output arguments, not lists.
            positive, negative = make_text(), make_text()
            ok_zero(doc.ScrGetCktElemTerminalNetNames(port["name"], "port", positive, negative))
            require(
                str(positive) == p["net"] and str(negative) == n["net"],
                "Native port terminal net readback differs: " + port["name"],
            )
            port["terminal_net_readback"] = {"positive": p["net"], "negative": n["net"]}
        simulation = paths["simulation"]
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
            len(actual) == port_count and set(actual) == set(x["name"] for x in ports),
            "Solved port inventory differs from the prepared network",
        )
        export = folder + "/reference_copper.s%dp" % port_count
        require(not fs.exists(export), "Touchstone destination already exists")
        ok_zero(
            doc.ScrExportNamedSimToTouchstone(
                "syz", simulation, native_path(folder + "/reference_copper")
            )
        )
        require(fs.exists(export), "No actual Touchstone export was created")
        summary["numerical_export"] = parse_touchstone(fs.read(export), port_count)
        summary.update(
            status="SOLVED_PRELIMINARY_REFERENCE_NETWORK",
            touchstone=export,
            touchstone_sha256=fs.digest(export),
            solved_port_names=actual,
        )
        for item in summary["case_mapping"]:
            if item["selected"]:
                item["status"] = (
                    "PART_OF_SHARED_8PORT_NETWORK"
                    if port_count == 8
                    else "PRELIM_REFERENCE_2PORT_NETWORK_ONLY"
                )
                item["touchstone_ports"] = [
                    i + 1 for i, p in enumerate(ports) if p["case"] == item["case"]
                ]
        for record in summary["net_coverage"]:
            if record["net"] in selected_nets:
                record["analysis_status"] = "PRELIM_REFERENCE_COPPER_NETWORK_ONLY"
        doc.Save()
    except Exception as error:
        summary.update(status="FAILED", error=str(error))
        raise
    finally:
        if fs.digest(source_file) != source_hash:
            summary.update(status="FAILED", error="Original source file changed")
        fs.write(summary_path, json.dumps(summary, indent=2, sort_keys=True))
        print("Reference run status: " + summary["status"] + "; summary: " + summary_path)
    require(summary["status"] == "SOLVED_PRELIMINARY_REFERENCE_NETWORK", "Run did not complete")
    return summary


def native_main(app):
    # Native .NET runtime helpers only: ordinary files and SHA-256.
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

    run(
        app,
        NativeFiles(),
        list,
        str(DateTime.UtcNow.ToString("yyyyMMddTHHmmssfffffffZ")),
        RUN_MODE,
        StringBuilder,
    )


if "oApp" in globals():
    native_main(globals()["oApp"])
