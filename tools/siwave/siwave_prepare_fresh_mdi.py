"""Prepare one fresh coupled eight-balanced-port MDI copper case; NEVER solve.

Standalone IronPython2.7. Reuses exact reviewed native API helpers, not their
old source guards or runner. Original n688 import stays unchanged. Only a new
short-path derivative loses its192 imported passive models. No geometry healing.
Call native_main(oApp, NEW_OUTPUT_DIR), then review GUI before running SYZ.
"""

import hashlib
import json
import re

SOURCE_DIRECTORY = (
    "C:/Users/kunshpreetbaweja/arc/arc-docs/hardware/motherboard/simulation/runs/n688a79830e79"
)
SOURCE_FILE = SOURCE_DIRECTORY + "/p.siw"
SOURCE_SHA256 = "202ab97cb197e67f6575567d67aea4c8a000f2cea9d08466aa55e2f8c7a13314"
INPUT_COMPAT_SHA256 = "b4de2fb1299f578cfbc070ba3f7ce140d15c6cffde51159fdc22792603a0cc7e"
INPUT_RAW_SHA256 = "0e2dc43c90338ca04d2399c10538eb9e6928f913ef61ae4a39ded27dca2ee208"
HELPER_SHA256 = "d98aafa8a8f405e69199c5785bbd63bff4af93ee0b199cf8f231a12d5fbee2ee"
HELPER_SOURCE = '"""Run inside SIwave 2026 R1: Tools > Scripting > Run Script.\n\nIronPython 2.7 compatible. PRELIMINARY copper-only reference, not board sign-off.\nNo process launching, terminal commands, installation, or external Python SDK.\n\nOfficial native API reference (2026 R1), with method-name .htm pages:\nhttps://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIwave/Content/\nScrGetPinsOnNet, ScrGetCktElemTerminalNetNames, ScrNetIsDisjoint, ScrPlaceCircuitElement,\nScrAddMaterial, ScrEditMaterial, ScrSetLayerMaterial, ScrSetMetalLayerFillerMaterial,\nScrActivateCktElem, ScrAppendSteppedSweep, ScrRunSyzParameterSimulation,\nScrSetTouchstonePortOrder, ScrUseTouchstonePortRemapping, ScrExportNamedSimToTouchstone.\nJLC reference Dk only; stackup code does not guarantee actual laminate:\nhttps://jlcpcb.com/help/article/user-guide-to-the-jlcpcb-impedance-calculator\nhttps://jlcpcb.com/certifications\n"""\n\nimport json\nimport math\nimport re\n\nSOURCE_DIR = "C:/Users/kunshpreetbaweja/arc/arc-docs/hardware/motherboard/simulation/runs"\nSOURCE_STEM = "arc-gui-import-2026-12-07-0029"\nSOURCE_FILE = SOURCE_DIR + "/" + SOURCE_STEM + ".siw"\n# Explicit native entry-point selection. Full mode continues to require all eight\n# reviewed nets to be non-disjoint. TX-only is a separate two-port experiment.\nRUN_MODE = "phy_tx_only"\nREVIEWED_SOURCES = {\n    SOURCE_STEM: "Original ODB import with reviewed copper-thickness correction",\n    "arc-compat-import-20261207-0659-c3f5": (\n        "Fresh compatibility ODB import; correct raw stackup; same four disjoint flags"\n    ),\n}\nDUMMY_NORMALIZED_SHA256 = "34810c0ec90eb37cf3e02349e6ef9d004ba86cfc738708f8f6af126db44b18b6"\n# Native solver exit 64 reported the legacy 260-character Windows path limit.\n# Reserve this many characters for generated solver suffixes below its run path.\n# This is a conservative preflight budget, not a claim about every Ansys filename.\nGENERATED_SOLVER_SUFFIX_BUDGET = 128\nMAX_LEGACY_PATH_CHARACTERS = 259  # Excludes the terminating NUL.\nSTACKUP = [\n    ("top_solder_mask_layer", 0.0, "AIR"),\n    ("top_layer", 0.0350012, "AIR"),\n    ("dielectric_1", 0.0993902, "3313"),\n    ("inner_layer1", 0.0151892, "3313"),\n    ("dielectric_2", 0.5500116, "CORE"),\n    ("inner_layer2", 0.0151892, "2116"),\n    ("dielectric_3", 0.1087882, "2116"),\n    ("inner_layer3", 0.0151892, "2116"),\n    ("dielectric_4", 0.5500116, "CORE"),\n    ("inner_layer4", 0.0151892, "3313"),\n    ("dielectric_5", 0.0993902, "3313"),\n    ("bottom_layer", 0.0350012, "AIR"),\n    ("bottom_solder_mask_layer", 0.0, "AIR"),\n]\nDK = {"AIR": 1.0, "3313": 4.10, "2116": 4.16, "CORE": 4.41}\nPOWER_GROUND_NETS = (\n    "LOGIC_3V3",\n    "GND",\n    "LV_RUN_RAW",\n    "+12V",\n    "LOGIC_5V",\n    "LV_OR_RAW",\n    "VBUS_USBC",\n    "ETH_3V3A",\n    "VBAT",\n    "VWALL",\n    "BOARD_PWR_RAW",\n)\n# Endpoint map copied from motherboard.example.json; revalidated against native pins.\nCASES = [\n    ("ethernet_phy_tx", [("U9", "21", "20"), ("U10", "1", "3")], "ETH_TX"),\n    ("ethernet_phy_rx", [("U9", "23", "22"), ("U10", "6", "8")], "ETH_RX"),\n    ("ethernet_cable_tx", [("U10", "16", "14"), ("RJ1", "1", "2")], "KETH_TX"),\n    ("ethernet_cable_rx", [("U10", "11", "9"), ("RJ1", "3", "6")], "KETH_RX"),\n]\nCRITICAL_NETS = set(prefix + suffix for _, _, prefix in CASES for suffix in ("_P", "_N"))\nINTEGER_TYPES = ("int", "long", "Int16", "Int32", "Int64", "UInt16", "UInt32")\nMM_PER_UNIT = {\n    "mm": 1.0,\n    "um": 0.001,\n    "microns": 0.001,\n    "mil": 0.0254,\n    "mils": 0.0254,\n    "cm": 10.0,\n    "m": 1000.0,\n    "meters": 1000.0,\n    "in": 25.4,\n    "inches": 25.4,\n}\n\n\ndef require(condition, message):\n    if not condition:\n        raise RuntimeError(message)\n\n\ndef integer_code(value):\n    require(type(value).__name__ in INTEGER_TYPES, "Expected native integer return code")\n    return int(value)\n\n\ndef boolean_code(value):\n    require(\n        type(value).__name__ in INTEGER_TYPES + ("bool", "Boolean"),\n        "Expected native boolean return value",\n    )\n    require(int(value) in (0, 1), "Invalid native boolean return value")\n    return int(value) == 1\n\n\ndef ok_bool(value):\n    require(boolean_code(value), "Native API reported failure")\n\n\ndef ok_zero(value):\n    require(integer_code(value) == 0, "Native API reported nonzero failure")\n\n\ndef normalized_path(value):\n    return str(value).replace("\\\\", "/").rstrip("/").lower()\n\n\ndef native_path(value):\n    return str(value).replace("/", chr(92))\n\n\ndef reference_paths(root, stamp, port_count, digest_text):\n    key = digest_text(stamp)\n    require(re.match(r"^[0-9a-f]{64}$", key) is not None, "Invalid run identifier hash")\n    folder = root + "/r" + key[:12]\n    derivative = folder + "/p"\n    simulation = "tx" if port_count == 2 else "eth"\n    solver_prefix = native_path(derivative + ".siwaveresults/" + simulation + "/")\n    budgeted_length = len(solver_prefix) + GENERATED_SOLVER_SUFFIX_BUDGET\n    require(\n        budgeted_length <= MAX_LEGACY_PATH_CHARACTERS,\n        "Native solver path budget exceeds the legacy Windows path limit",\n    )\n    return {\n        "folder": folder,\n        "derivative": derivative,\n        "simulation": simulation,\n        "solver_prefix": solver_prefix,\n        "generated_suffix_budget": GENERATED_SOLVER_SUFFIX_BUDGET,\n        "budgeted_characters": budgeted_length,\n        "maximum_legacy_characters": MAX_LEGACY_PATH_CHARACTERS,\n    }\n\n\ndef output_values(values):\n    # The SIwave 2026 R1 native Structured Array binding populates Python lists\n    # in place. CLR StrongBox[Object[]] fails native VARIANT packing here.\n    require(isinstance(values, list), "Native output array must be a plain Python list")\n    return [str(value) for value in values]\n\n\ndef endpoint(doc, make_ref, net, refdes, pin):\n    pins, parts, refs = make_ref(), make_ref(), make_ref()\n    ok_bool(doc.ScrGetPinsOnNet(net, "ANY", refdes, pins, parts, refs))\n    p, c, r = output_values(pins), output_values(parts), output_values(refs)\n    require(len(p) == len(c) == len(r), "Misaligned native endpoint arrays")\n    matches = [\n        (part, ref, number)\n        for number, part, ref in zip(p, c, r)\n        if ref == refdes and number == pin\n    ]\n    require(len(matches) == 1, "Missing or ambiguous endpoint: " + refdes + "." + pin)\n    part, ref, number = matches[0]\n    require(part and ref and number, "Native endpoint identifier is empty")\n    vp, vc, vr = make_ref(), make_ref(), make_ref()\n    ok_bool(doc.ScrGetPinsOnNet(net, part, ref, vp, vc, vr))\n    p, c, r = output_values(vp), output_values(vc), output_values(vr)\n    require(len(p) == len(c) == len(r), "Misaligned filtered native endpoint arrays")\n    require(\n        [(a, b, d) for a, b, d in zip(c, r, p) if b == ref and d == number]\n        == [(part, ref, number)],\n        "Filtered endpoint identity mismatch: " + refdes + "." + pin,\n    )\n    return {\n        "part": part,\n        "component": ref,\n        "pin": number,\n        "net": net,\n        "verification": "Unique wildcard and exact-part queries through the same native API",\n        "independent_part_query": "NOT_AVAILABLE: ScrGetPinsOnPart returned 0 in native 2026 R1",\n    }\n\n\ndef verify_dummy(doc, make_ref, fs, names):\n    require(\n        "DUMMY" in names and "$NONE$" not in names,\n        "Native unassigned-net naming differs from reviewed inventory",\n    )\n    pins, parts, refs = make_ref(), make_ref(), make_ref()\n    ok_bool(doc.ScrGetPinsOnNet("DUMMY", "ANY", "ANY", pins, parts, refs))\n    p, c, r = output_values(pins), output_values(parts), output_values(refs)\n    require(len(p) == len(c) == len(r) == 81, "Native DUMMY pin count differs")\n    labels = [\n        ref + "." + ("0" if ref == "DC1" and pin == "0_1" else pin) for pin, ref in zip(p, r)\n    ]\n    normalized = sorted(set(labels))\n    digest = fs.digest_text("\\n".join(normalized))\n    require(\n        len(normalized) == 80 and digest == DUMMY_NORMALIZED_SHA256,\n        "Native DUMMY pins do not match the reviewed ODB unconnected sentinel",\n    )\n    return {\n        "native_name": "DUMMY",\n        "odb_name": "$NONE$",\n        "raw_pin_count": 81,\n        "normalized_unique_pin_count": 80,\n        "normalized_sha256": digest,\n        "normalization": "Only DC1.0_1 maps to DC1.0",\n        "electrical_tie": False,\n    }\n\n\ndef geometry(doc):\n    names = [str(value) for value in doc.ScrGetLayerNameList()]\n    require(\n        len(names) == len(STACKUP) and set(names) == set(x[0] for x in STACKUP),\n        "Native stackup layer set differs from reviewed imported board",\n    )\n    unit = str(doc.ScrGetLayoutLengthUnit()).lower().strip()\n    require(unit in MM_PER_UNIT, "Unknown native length unit: " + unit)\n    result = []\n    for name, expected, _ in STACKUP:\n        value = doc.ScrGetLayerThickness(name)\n        require(type(value).__name__ not in ("bool", "Boolean"), "Boolean thickness")\n        value = float(value) * MM_PER_UNIT[unit]\n        require(\n            not math.isnan(value) and not math.isinf(value) and abs(value - expected) <= 0.000005,\n            "Unfixed or changed layer thickness: " + name,\n        )\n        result.append(\n            {\n                "name": name,\n                "thickness_mm": value,\n                "material_before": str(doc.ScrGetLayerMaterial(name)),\n            }\n        )\n    return {\n        "native_unit": unit,\n        "total_mm": sum(x["thickness_mm"] for x in result),\n        "layers": result,\n        "order_source": "Owner-verified native GUI order",\n    }\n\n\ndef inspect_nets(doc):\n    names = [str(value) for value in doc.ScrGetNetNameList()]\n    require(names and len(names) == len(set(names)), "Empty or duplicate native net inventory")\n    records = []\n    for name in sorted(names):\n        record = {"net": name, "analysis_status": "NOT_RUN"}\n        try:\n            disjoint = boolean_code(doc.ScrNetIsDisjoint(name))\n            record["native_connectivity"] = "DISJOINT" if disjoint else "NOT_DISJOINT"\n        except Exception as error:\n            record.update(native_connectivity="UNKNOWN", inspection_error=str(error))\n        records.append(record)\n    return records\n\n\ndef parse_touchstone(text, port_count=8):\n    """Accept complete finite two/eight-port v1 records, exactly 1..200 MHz."""\n    require(port_count in (2, 8), "Unsupported reference network port count")\n    tokens, options = [], None\n    for raw in text.splitlines():\n        line = raw.split("!", 1)[0].strip()\n        if not line:\n            continue\n        require(not line.startswith("["), "Touchstone v2 needs a separate reviewed parser")\n        if line.startswith("#"):\n            require(options is None and not tokens, "Unexpected Touchstone option line")\n            options = line[1:].lower().split()\n        else:\n            require(options is not None, "Touchstone numerical data has no option line")\n            tokens.extend(line.split())\n    require(\n        options is not None\n        and len(options) == 5\n        and options[1] == "s"\n        and options[2] in ("ri", "ma", "db")\n        and options[3] == "r",\n        "Unsupported or missing Touchstone options",\n    )\n    scales = {"hz": 1.0, "khz": 1e3, "mhz": 1e6, "ghz": 1e9}\n    require(\n        options[0] in scales and float(options[4]) == 100.0,\n        "Unexpected Touchstone frequency unit or reference impedance",\n    )\n    record_width = 1 + 2 * port_count * port_count\n    require(len(tokens) == 200 * record_width, "Missing or incomplete numerical records")\n    values = [float(value.replace("D", "e").replace("d", "e")) for value in tokens]\n    require(\n        all(not math.isnan(x) and not math.isinf(x) for x in values),\n        "Non-finite Touchstone numerical data",\n    )\n    frequencies = [values[index * record_width] * scales[options[0]] for index in range(200)]\n    require(\n        all(abs(value - (index + 1) * 1e6) <= 1.0 for index, value in enumerate(frequencies)),\n        "Unexpected exported frequency grid",\n    )\n    return {\n        "ports": port_count,\n        "frequency_points": 200,\n        "start_hz": frequencies[0],\n        "stop_hz": frequencies[-1],\n        "reference_ohm": 100.0,\n        "data_format": options[2].upper(),\n    }\n\n\ndef remove_passive_behavior(doc):\n    active = list(doc.ScrGetActiveComponentList("RLC"))\n    identifiers = []\n    for value in active:\n        require(\n            isinstance(value, type("")) or type(value).__name__ in ("unicode", "String"),\n            "Unexpected native active-RLC list format",\n        )\n        display = str(value)\n        fields = display.rsplit(None, 1)\n        require(\n            len(fields) == 2 and fields[0].strip(),\n            "Native passive display entry has no part/reference separator: " + display,\n        )\n        name = fields[1]\n        require(\n            re.match(r"^[A-Za-z][A-Za-z0-9]*(?:_[0-9]+)?$", name) is not None,\n            "Unsupported native passive reference format: " + display,\n        )\n        identifiers.append((display, name))\n    names = [name for _, name in identifiers]\n    require(len(names) == len(set(names)), "Ambiguous duplicate native passive reference")\n    removed = []\n    for display, name in identifiers:\n        results = [\n            integer_code(doc.ScrActivateCktElem(name, kind, False))\n            for kind in ("cap", "ind", "res")\n        ]\n        require(\n            results.count(0) == 1 and all(code in (0, 3) for code in results),\n            "Could not unambiguously deactivate imported passive: " + display,\n        )\n        removed.append(\n            {\n                "display_entry": display,\n                "native_reference": name,\n                "element_type": ("cap", "ind", "res")[results.index(0)],\n                "return_codes": dict(zip(("cap", "ind", "res"), results)),\n            }\n        )\n    require(\n        not list(doc.ScrGetActiveComponentList("RLC")), "Imported passive models remain active"\n    )\n    return removed\n\n\ndef configure_reference_solver(doc, net_names, selected_signal_nets=None):\n    """Set documented native options in the derivative; setters return None."""\n    require(\n        set(POWER_GROUND_NETS).issubset(set(net_names)), "A reviewed power/ground net is absent"\n    )\n    ok_bool(doc.ScrSetPowerGroundNets(list(POWER_GROUND_NETS), False))\n    actual = [str(value) for value in doc.ScrGetPwrGndNetNameList()]\n    require(\n        len(actual) == len(POWER_GROUND_NETS) and set(actual) == set(POWER_GROUND_NETS),\n        "Power/ground identification readback differs from reviewed inventory",\n    )\n    # Both auto-selection and current-selection modes must include the actual\n    # physical copper. The DUMMY exclusion is permitted only after verify_dummy.\n    physical_nets = sorted(name for name in net_names if name != "DUMMY")\n    selected = (\n        set(physical_nets)\n        if selected_signal_nets is None\n        else (set(selected_signal_nets) | set(POWER_GROUND_NETS))\n    )\n    for name in sorted(net_names):\n        enabled = name in selected and name != "DUMMY"\n        require(\n            doc.ScrNetSetSelected(name, enabled) is None,\n            "Unexpected native net-selection return value",\n        )\n        require(\n            boolean_code(doc.ScrNetIsSelected(name)) == enabled,\n            "Net selection readback failed: " + name,\n        )\n    settings = (\n        ("ScrEnableTraceCoupling", True),\n        ("ScrEnableCoPlaneCoupling", True),\n        ("ScrEnableSplitPlaneCoupling", True),\n        ("ScrEnableCavityFieldCoupling", True),\n        ("ScrSIwaveEnableReturnCurrentDistribution", True),\n        ("ScrSetSyzInterpSweep", False),\n        ("ScrSIwaveSyzComputeExactDcPoint", False),\n        ("ScrSIwaveSyzEnforceCausality", False),\n        ("ScrSIwaveSyzEnforcePassivity", True),\n    )\n    for method, enabled in settings:\n        require(\n            getattr(doc, method)(enabled) is None,\n            "Unexpected native option-setter return value: " + method,\n        )\n    return {\n        "power_ground_nets_readback": sorted(actual),\n        "selected_physical_nets_readback": sorted(selected),\n        "requested_options": dict(settings),\n        "option_evidence": (\n            "Documented void setters completed; inspect solved simulation properties for readback"\n        ),\n        "selection_scope": (\n            "All named copper selected in full mode; selected signals plus reviewed "\n            "power/ground in TX-only mode. Not all-net functional simulation; "\n            "unselected signal coupling is not qualified"\n        ),\n    }\n\n\ndef run(app, fs, make_ref, stamp, mode="all_ethernet", make_text=None):\n    require(re.match(r"^\\d{8}T\\d{13}Z$", stamp) is not None, "Invalid unique run timestamp")\n    require(callable(make_text), "A separate native output-text factory is required")\n    require(mode in ("all_ethernet", "phy_tx_only"), "Unknown explicit extraction mode")\n    cases = CASES if mode == "all_ethernet" else CASES[:1]\n    selected_nets = set(prefix + suffix for _, _, prefix in cases for suffix in ("_P", "_N"))\n    port_count = 2 * len(cases)\n    doc = app.GetActiveProject()\n    require(doc is not None, "No active native SIwave project")\n    source_stem = str(doc.GetName())\n    if source_stem.endswith(".siw"):\n        source_stem = source_stem[:-4]\n    require(\n        source_stem in REVIEWED_SOURCES\n        and normalized_path(doc.GetFileDir()) == normalized_path(SOURCE_DIR),\n        "Active project differs from the reviewed corrected source",\n    )\n    source_file = SOURCE_DIR + "/" + source_stem + ".siw"\n    require(fs.exists(source_file), "Reviewed saved source file is absent")\n    source_hash = fs.digest(source_file)\n    paths = reference_paths(SOURCE_DIR, stamp, port_count, fs.digest_text)\n    folder = paths["folder"]\n    require(not fs.exists(folder), "Run folder already exists; refusing overwrite")\n    fs.mkdir(folder)\n    summary_path = folder + "/reference-summary.json"\n    summary = {\n        "schema_version": 1,\n        "status": "NOT_RUN",\n        "source": source_file,\n        "source_provenance": REVIEWED_SOURCES[source_stem],\n        "extraction_mode": mode,\n        "native_path_preflight": paths,\n        "source_sha256": source_hash,\n        "run_utc": stamp,\n        "board_pass": False,\n        "scope": (\n            "One shared eight-balanced-port copper network, not four independent solves"\n            if port_count == 8\n            else "One two-balanced-port PHY TX copper network only"\n        ),\n        "inspection_scope": (\n            "All-net native disjointness inspection only; "\n            "not DRC, shorts, clearance or timing sign-off"\n        ),\n        "references": [\n            "https://jlcpcb.com/help/article/user-guide-to-the-jlcpcb-impedance-calculator",\n            "https://jlcpcb.com/certifications",\n            "https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIwave/Content/",\n        ],\n        "assumptions": [\n            "JLC06161H-3313 reference Dk; laminate identity is unconfirmed",\n            "Dielectric loss omitted (Df=0); no real attenuation claim",\n            "Zero-thickness dielectric mask placeholders use air (Dk=1,Df=0) for validation; "\n            "physical solder mask remains omitted; no manufacturing-match claim",\n            "Outer copper fill is air; L2/L5 fill uses 3313; L3/L4 uses 2116",\n            "No PHY, transformer, ESD, cable, driver, receiver or IBIS behavior",\n        ],\n        "other_analysis_classes": {\n            key: "NOT_RUN"\n            for key in (\n                "stm32_ibis",\n                "dcir_power",\n                "ac_power_impedance",\n                "near_field_emissions",\n                "eye_diagrams",\n                "timing",\n                "functional_safety",\n            )\n        },\n    }\n    fs.write(summary_path, json.dumps(summary, indent=2, sort_keys=True))\n    try:\n        summary["net_coverage"] = inspect_nets(doc)\n        summary["native_net_count"] = len(summary["net_coverage"])\n        summary["net_inspection_counts"] = dict(\n            (state, sum(x["native_connectivity"] == state for x in summary["net_coverage"]))\n            for state in ("DISJOINT", "NOT_DISJOINT", "UNKNOWN")\n        )\n        summary["stackup"] = geometry(doc)\n        coverage = dict((x["net"], x) for x in summary["net_coverage"])\n        summary["unassigned_sentinel"] = verify_dummy(doc, make_ref, fs, coverage)\n        summary["case_mapping"] = [\n            {\n                "case": case,\n                "status": "NOT_RUN",\n                "selected": case in [x[0] for x in cases],\n                "native_connectivity": dict(\n                    (\n                        prefix + suffix,\n                        coverage.get(prefix + suffix, {}).get("native_connectivity", "MISSING"),\n                    )\n                    for suffix in ("_P", "_N")\n                ),\n            }\n            for case, _, prefix in CASES\n        ]\n        fs.write(summary_path, json.dumps(summary, indent=2, sort_keys=True))\n        require(\n            set(POWER_GROUND_NETS).issubset(set(coverage)), "A reviewed power/ground net is absent"\n        )\n        require(\n            all(\n                name in coverage and coverage[name]["native_connectivity"] == "NOT_DISJOINT"\n                for name in selected_nets\n            ),\n            "Critical Ethernet net is missing, disjoint or unknown",\n        )\n        ports = []\n        for case, ends, prefix in cases:\n            for end_index, (ref, positive, negative) in enumerate(ends):\n                ports.append(\n                    {\n                        "name": "ARC_P%02d_%s_%d" % (len(ports) + 1, case, end_index + 1),\n                        "case": case,\n                        "positive": endpoint(doc, make_ref, prefix + "_P", ref, positive),\n                        "negative": endpoint(doc, make_ref, prefix + "_N", ref, negative),\n                    }\n                )\n        summary["ports"] = ports\n        for category in ("Ports", "Voltage Sources", "Current Sources"):\n            require(\n                not list(doc.ScrGetActiveComponentList(category)),\n                "Existing active excitation would contaminate extraction: " + category,\n            )\n        fs.write(summary_path, json.dumps(summary, indent=2, sort_keys=True))\n        derivative = paths["derivative"]\n        require(not fs.exists(derivative + ".siw"), "Derivative already exists")\n        ok_bool(doc.ScrSaveProjectAs(native_path(derivative)))\n        require(\n            str(doc.GetName()) in ("p", "p.siw")\n            and normalized_path(doc.GetFileDir()) == normalized_path(folder),\n            "Save As did not switch to the isolated derivative",\n        )\n        summary["project"] = derivative + ".siw"\n        summary["solver_configuration"] = configure_reference_solver(\n            doc, list(coverage), None if mode == "all_ethernet" else selected_nets\n        )\n        summary["deactivated_imported_rlc"] = remove_passive_behavior(doc)\n        materials = dict((key, "ARC_PRELIM_REF_" + key + "_DF0") for key in DK)\n        for key in sorted(DK):\n            code = integer_code(doc.ScrAddMaterial("dielectric", materials[key], DK[key], 0.0))\n            if code == 2:\n                code = integer_code(\n                    doc.ScrEditMaterial("dielectric", materials[key], DK[key], 0.0)\n                )\n            require(code == 0, "Cannot create reference material: " + key)\n        for name, _, key in STACKUP:\n            if key is None:\n                continue\n            if name.startswith("dielectric_") or name.endswith("_solder_mask_layer"):\n                ok_bool(doc.ScrSetLayerMaterial(name, materials[key]))\n                require(\n                    str(doc.ScrGetLayerMaterial(name)) == materials[key],\n                    "Layer material readback failed",\n                )\n            else:\n                ok_bool(doc.ScrSetMetalLayerFillerMaterial(name, materials[key]))\n                require(\n                    str(doc.ScrGetMetalLayerFillerMaterial(name)) == materials[key],\n                    "Fill readback failed",\n                )\n        summary["material_model"] = dict(\n            (materials[key], {"relative_permittivity": DK[key], "loss_tangent": 0.0}) for key in DK\n        )\n        for port in ports:\n            p, n = port["positive"], port["negative"]\n            ok_bool(\n                doc.ScrPlaceCircuitElement(\n                    port["name"],\n                    "ARC_BALANCED_PORT",\n                    3,\n                    0,\n                    p["part"],\n                    p["component"],\n                    p["pin"],\n                    0,\n                    n["part"],\n                    n["component"],\n                    n["pin"],\n                    0.0,\n                    0.0,\n                    0.0,\n                    100.0,\n                    0.0,\n                    0.0,\n                )\n            )\n            # Unlike Structured Array pin queries, this native 2026 R1 binding\n            # requires System.Text.StringBuilder output arguments, not lists.\n            positive, negative = make_text(), make_text()\n            ok_zero(doc.ScrGetCktElemTerminalNetNames(port["name"], "port", positive, negative))\n            require(\n                str(positive) == p["net"] and str(negative) == n["net"],\n                "Native port terminal net readback differs: " + port["name"],\n            )\n            port["terminal_net_readback"] = {"positive": p["net"], "negative": n["net"]}\n        simulation = paths["simulation"]\n        ok_bool(doc.ScrClearAllSweeps("syz"))\n        ok_bool(doc.ScrAppendSteppedSweep("syz", 1e6, 200e6, 1e6))\n        ok_bool(doc.ScrSetSimulationName("syz", simulation))\n        ok_bool(doc.ScrUseTouchstonePortRemapping(False))\n        ok_bool(doc.ScrSetTouchstonePortOrder([port["name"] for port in ports]))\n        doc.Save()  # Documented None return; derivative identity was checked above.\n        summary.update(status="PREPARED_NOT_SOLVED", simulation_name=simulation)\n        fs.write(summary_path, json.dumps(summary, indent=2, sort_keys=True))\n        print("Prepared preliminary model. Starting native SYZ extraction.")\n        ok_zero(doc.ScrRunSyzParameterSimulation())\n        actual = [str(x) for x in doc.GetNetworkDataSolutionDefinition(simulation)]\n        require(\n            len(actual) == port_count and set(actual) == set(x["name"] for x in ports),\n            "Solved port inventory differs from the prepared network",\n        )\n        export = folder + "/reference_copper.s%dp" % port_count\n        require(not fs.exists(export), "Touchstone destination already exists")\n        ok_zero(\n            doc.ScrExportNamedSimToTouchstone(\n                "syz", simulation, native_path(folder + "/reference_copper")\n            )\n        )\n        require(fs.exists(export), "No actual Touchstone export was created")\n        summary["numerical_export"] = parse_touchstone(fs.read(export), port_count)\n        summary.update(\n            status="SOLVED_PRELIMINARY_REFERENCE_NETWORK",\n            touchstone=export,\n            touchstone_sha256=fs.digest(export),\n            solved_port_names=actual,\n        )\n        for item in summary["case_mapping"]:\n            if item["selected"]:\n                item["status"] = (\n                    "PART_OF_SHARED_8PORT_NETWORK"\n                    if port_count == 8\n                    else "PRELIM_REFERENCE_2PORT_NETWORK_ONLY"\n                )\n                item["touchstone_ports"] = [\n                    i + 1 for i, p in enumerate(ports) if p["case"] == item["case"]\n                ]\n        for record in summary["net_coverage"]:\n            if record["net"] in selected_nets:\n                record["analysis_status"] = "PRELIM_REFERENCE_COPPER_NETWORK_ONLY"\n        doc.Save()\n    except Exception as error:\n        summary.update(status="FAILED", error=str(error))\n        raise\n    finally:\n        if fs.digest(source_file) != source_hash:\n            summary.update(status="FAILED", error="Original source file changed")\n        fs.write(summary_path, json.dumps(summary, indent=2, sort_keys=True))\n        print("Reference run status: " + summary["status"] + "; summary: " + summary_path)\n    require(summary["status"] == "SOLVED_PRELIMINARY_REFERENCE_NETWORK", "Run did not complete")\n    return summary\n\n\ndef native_main(app):\n    # Native .NET runtime helpers only: ordinary files and SHA-256.\n    from System import BitConverter, DateTime\n    from System.IO import Directory, File\n    from System.Security.Cryptography import SHA256\n    from System.Text import Encoding, StringBuilder\n\n    class NativeFiles(object):\n        def exists(self, path):\n            return File.Exists(path) or Directory.Exists(path)\n\n        def mkdir(self, path):\n            Directory.CreateDirectory(path)\n\n        def write(self, path, text):\n            File.WriteAllText(path, text)\n\n        def read(self, path):\n            return str(File.ReadAllText(path))\n\n        def digest(self, path):\n            stream = File.OpenRead(path)\n            algorithm = SHA256.Create()\n            try:\n                return (\n                    str(BitConverter.ToString(algorithm.ComputeHash(stream)))\n                    .replace("-", "")\n                    .lower()\n                )\n            finally:\n                stream.Dispose()\n                algorithm.Dispose()\n\n        def digest_text(self, text):\n            algorithm = SHA256.Create()\n            try:\n                return (\n                    str(BitConverter.ToString(algorithm.ComputeHash(Encoding.UTF8.GetBytes(text))))\n                    .replace("-", "")\n                    .lower()\n                )\n            finally:\n                algorithm.Dispose()\n\n    run(\n        app,\n        NativeFiles(),\n        list,\n        str(DateTime.UtcNow.ToString("yyyyMMddTHHmmssfffffffZ")),\n        RUN_MODE,\n        StringBuilder,\n    )\n\n\nif "oApp" in globals():\n    native_main(globals()["oApp"])\n'  # noqa: E501


def load_helper():
    digest = hashlib.sha256(HELPER_SOURCE.encode("utf-8")).hexdigest()
    if digest != HELPER_SHA256:
        raise RuntimeError("Embedded reviewed helper source hash differs")
    scope = {"__name__": "arc_mdi_reviewed_api_helpers"}
    exec(compile(HELPER_SOURCE, "reviewed_siwave_gui_reference.py", "exec"), scope)
    if "oApp" in scope:
        raise RuntimeError("Embedded helper unexpectedly has an application")
    return scope


def source_snapshot(doc, h):
    names = [str(x) for x in doc.ScrGetNetNameList()]
    h["require"](
        len(names) == 209 and len(set(names)) == 209 and "DUMMY" in names,
        "Expected the fresh209-net import",
    )
    stack = h["geometry"](doc)
    flags = dict(
        (net, h["boolean_code"](doc.ScrNetIsDisjoint(net))) for net in sorted(h["CRITICAL_NETS"])
    )
    h["require"](
        len(flags) == 8 and not any(flags.values()),
        "All eight MDI signal nets must be non-disjoint before preparing",
    )
    for category in ("Ports", "Voltage Sources", "Current Sources"):
        h["require"](
            not list(doc.ScrGetActiveComponentList(category)),
            "Active excitation contaminates source: " + category,
        )
    passive = sorted(str(x) for x in doc.ScrGetActiveComponentList("RLC"))
    h["require"](
        len(passive) == len(set(passive)) == 192,
        "Expected exactly192 imported passive model identities",
    )
    ports = []
    for case, ends, prefix in h["CASES"]:
        for index, (ref, positive, negative) in enumerate(ends):
            ports.append(
                {
                    "name": "ARC_P%02d_%s_%d" % (len(ports) + 1, case, index + 1),
                    "case": case,
                    "positive": h["endpoint"](doc, list, prefix + "_P", ref, positive),
                    "negative": h["endpoint"](doc, list, prefix + "_N", ref, negative),
                }
            )
    return {
        "net_names": sorted(names),
        "stackup": stack,
        "mdi_disjoint_flags": flags,
        "active_imported_passives": passive,
        "ports": ports,
    }


def prepare(app, fs, make_text, output_dir):
    h = load_helper()
    require, ok_bool = h["require"], h["ok_bool"]
    doc = app.GetActiveProject()
    require(
        doc is not None
        and str(doc.GetName()) in ("p", "p.siw")
        and h["normalized_path"](doc.GetFileDir()) == h["normalized_path"](SOURCE_DIRECTORY),
        "Reopen pristine n688 import for this separate MDI case",
    )
    require(fs.digest(SOURCE_FILE) == SOURCE_SHA256, "Pristine native source hash differs")
    before = source_snapshot(doc, h)
    cached_selection = dict(
        (net, h["boolean_code"](doc.ScrNetIsSelected(net))) for net in before["net_names"]
    )
    require(
        re.search(r"/eth[0-9a-f]{12}$", output_dir) is not None,
        "Use a new short runs/eth<12hex> directory",
    )
    require(not fs.exists(output_dir), "Refuse an existing MDI output directory")
    target = output_dir + "/p"
    simulation = "eth73"
    budget = len(h["native_path"](target + ".siwaveresults/" + simulation + "/")) + 128
    require(budget <= 259, "Native solver path budget exceeds259 characters")
    fs.mkdir(output_dir)
    summary_file = output_dir + "/fresh-mdi-preparation.json"
    record = {
        "status": "NOT_RUN",
        "source_sha256": SOURCE_SHA256,
        "input_raw_sha256": INPUT_RAW_SHA256,
        "import_compat_sha256": INPUT_COMPAT_SHA256,
        "source_snapshot": before,
        "board_pass": False,
        "solver_started": False,
        "geometry_healed": False,
        "normalization_is_measured_trace_impedance": False,
    }

    def checkpoint(stage):
        record["stage"] = stage
        fs.write(summary_file, json.dumps(record, indent=2, sort_keys=True))
        print("Fresh MDI preparation: " + stage)

    checkpoint("SOURCE_ALL_EIGHT_NETS_AND_ENDPOINTS_VERIFIED")
    try:
        ok_bool(doc.ScrSaveProjectAs(h["native_path"](target)))
        require(
            str(doc.GetName()) in ("p", "p.siw")
            and h["normalized_path"](doc.GetFileDir()) == h["normalized_path"](output_dir),
            "Native Save As did not switch to new derivative",
        )
        require(h["geometry"](doc) == before["stackup"], "Stack changed while copying")
        require(
            sorted(str(x) for x in doc.ScrGetActiveComponentList("RLC"))
            == before["active_imported_passives"],
            "Copied passive identities differ",
        )
        checkpoint("NEW_DERIVATIVE_CREATED")
        record["disabled_passives"] = h["remove_passive_behavior"](doc)
        require(len(record["disabled_passives"]) == 192, "Unexpected deactivation count")
        checkpoint("ONLY_DERIVATIVE_192_PASSIVES_DISABLED")
        prefix = "ARC_MDI73_" + fs.digest_text(output_dir)[:10]
        materials = dict((key, prefix + "_" + key) for key in h["DK"])
        for key in sorted(materials):
            code = h["integer_code"](
                doc.ScrAddMaterial("dielectric", materials[key], h["DK"][key], 0.0)
            )
            require(code == 0, "Fresh preliminary dielectric material failed/collided")
        for name, _, key in h["STACKUP"]:
            if name.startswith("dielectric_") or name.endswith("_solder_mask_layer"):
                ok_bool(doc.ScrSetLayerMaterial(name, materials[key]))
                require(
                    str(doc.ScrGetLayerMaterial(name)) == materials[key],
                    "Dk layer readback differs",
                )
            else:
                ok_bool(doc.ScrSetMetalLayerFillerMaterial(name, materials[key]))
                require(
                    str(doc.ScrGetMetalLayerFillerMaterial(name)) == materials[key],
                    "Dk filler readback differs",
                )
                old = next(row for row in before["stackup"]["layers"] if row["name"] == name)
                require(
                    str(doc.ScrGetLayerMaterial(name)) == old["material_before"],
                    "Conductor material changed",
                )
        ok_bool(doc.ScrSetPowerGroundNets(list(h["POWER_GROUND_NETS"]), False))
        pg = [str(x) for x in doc.ScrGetPwrGndNetNameList()]
        require(
            len(pg) == len(h["POWER_GROUND_NETS"]) and set(pg) == set(h["POWER_GROUND_NETS"]),
            "Power/ground readback differs",
        )
        # Select all named physical copper so the four segments share one coupled extraction.
        for net, selected in cached_selection.items():
            wanted = net != "DUMMY"
            if selected != wanted:
                require(doc.ScrNetSetSelected(net, wanted) is None, "Unexpected net setter return")
        selected = sorted(
            net for net in before["net_names"] if h["boolean_code"](doc.ScrNetIsSelected(net))
        )
        require(
            selected == sorted(net for net in before["net_names"] if net != "DUMMY"),
            "All-physical-copper selection readback differs",
        )
        options = [
            ("ScrEnableTraceCoupling", True),
            ("ScrEnableCoPlaneCoupling", True),
            ("ScrEnableSplitPlaneCoupling", True),
            ("ScrEnableCavityFieldCoupling", True),
            ("ScrSIwaveEnableReturnCurrentDistribution", True),
            ("ScrSetSyzInterpSweep", False),
            ("ScrSIwaveSyzComputeExactDcPoint", False),
            ("ScrSIwaveSyzEnforceCausality", False),
            ("ScrSIwaveSyzEnforcePassivity", True),
        ]
        for method, enabled in options:
            require(getattr(doc, method)(enabled) is None, "Unexpected option setter return")
        require(doc.ScrSetUniformTemperature("20cel") is None, "Temperature setter differs")
        require(doc.ScrSetNumCpusToUse(4) is None, "CPU setter differs")
        ok_bool(doc.ScrSetHpcLicenseType("workgroup"))
        ok_bool(doc.ScrSetSIwaveSolverMemLimit(75, "%"))
        for net in sorted(h["CRITICAL_NETS"]):
            require(
                not h["boolean_code"](doc.ScrNetIsDisjoint(net)),
                "An MDI net became disjoint after preparation: " + net,
            )
        checkpoint("PRELIMINARY_MATERIALS_AND_COUPLING_SET")
        prepared_ports = [dict(port) for port in before["ports"]]
        for port in prepared_ports:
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
            positive, negative = make_text(), make_text()
            h["ok_zero"](
                doc.ScrGetCktElemTerminalNetNames(port["name"], "port", positive, negative)
            )
            require(
                str(positive) == p["net"] and str(negative) == n["net"],
                "Balanced port terminal readback differs",
            )
            port["terminal_net_readback"] = {"positive": str(positive), "negative": str(negative)}
        active_ports = list(doc.ScrGetActiveComponentList("Ports"))
        require(len(active_ports) == 8, "Expected exactly eight active balanced ports")
        ok_bool(doc.ScrClearAllSweeps("syz"))
        ok_bool(doc.ScrAppendSteppedSweep("syz", 1e6, 200e6, 1e6))
        ok_bool(doc.ScrSetSimulationName("syz", simulation))
        ok_bool(doc.ScrUseTouchstonePortRemapping(False))
        ok_bool(doc.ScrSetTouchstonePortOrder([port["name"] for port in prepared_ports]))
        require(not list(doc.ScrGetActiveComponentList("RLC")), "Passive model remained active")
        for category in ("Voltage Sources", "Current Sources"):
            require(not list(doc.ScrGetActiveComponentList(category)), "Unexpected active source")
        doc.Save()
        record.update(
            status="PREPARED_GUI_REVIEW_REQUIRED_NOT_SOLVED",
            simulation_name=simulation,
            ports=prepared_ports,
            selected_copper_nets=selected,
            reference_impedance_ohm=100.0,
            requested_options=dict(options),
            sweep_hz={"start": 1e6, "stop": 200e6, "step": 1e6, "points": 200},
            requested_uniform_temperature_c=20,
            requested_cpu_count=4,
            requested_hpc="workgroup",
            requested_memory_percent=75,
            materials=dict((materials[key], {"dk": h["DK"][key], "df": 0.0}) for key in materials),
            scope=(
                "One shared eight-balanced-port copper network, with all imported RLC behavior "
                "disabled; no PHY/magnetics/ESD/cable/IBIS or real-frame model"
            ),
        )
        checkpoint("PREPARED_STOP_BEFORE_SOLVER")
    except Exception as error:
        record.update(status="STOPPED", error_type=type(error).__name__, error=str(error))
        raise
    finally:
        record["source_preserved"] = fs.digest(SOURCE_FILE) == SOURCE_SHA256
        fs.write(summary_file, json.dumps(record, indent=2, sort_keys=True))
    require(record["source_preserved"], "Pristine source file changed")
    return record


def native_main(app, output_dir):
    from System.IO import Directory, File
    from System.Text import StringBuilder

    class Files(object):
        def exists(self, path):
            return File.Exists(path) or Directory.Exists(path)

        def mkdir(self, path):
            Directory.CreateDirectory(path)

        def write(self, path, text):
            File.WriteAllText(path, text)

        def digest(self, path):
            with open(path, "rb") as stream:
                return hashlib.sha256(stream.read()).hexdigest()

        def digest_text(self, text):
            return hashlib.sha256(text.encode("utf-8")).hexdigest()

    return prepare(app, Files(), StringBuilder, output_dir)
