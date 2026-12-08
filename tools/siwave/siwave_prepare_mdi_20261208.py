"""Prepare ONLY a fresh Dec8 local differential-impedance diagnostic.

native_main(oApp, config) Save As first, material/selection setup, then STOP.
No copper healing, trace/plane/thickness changes, port creation, or solver call.
Pair definitions/frequency/minimum-length/net-processing need native GUI review.
The saved model uses authorized preliminary JLC3313 referenceDk, Df0, no mask.
"""

import json
import math
import re

DUMMY_NORMALIZED_SHA256 = "23d7566c237128d1f556cabc68d0432995eab6ed80e6a86caaf2266da9ec64d4"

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
    require(len(p) == len(c) == len(r) == 80, "Native DUMMY pin count differs")
    labels = [
        ref + "." + ("0" if ref == "DC1" and pin == "0_1" else pin) for pin, ref in zip(p, r)
    ]
    normalized = sorted(set(labels))
    digest = fs.digest_text("\n".join(normalized))
    require(
        len(normalized) == 79 and digest == DUMMY_NORMALIZED_SHA256,
        "Native DUMMY pins do not match the reviewed ODB unconnected sentinel",
    )
    return {
        "native_name": "DUMMY",
        "odb_name": "$NONE$",
        "raw_pin_count": 80,
        "normalized_unique_pin_count": 79,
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


RAW_ODB_SHA256 = "7acf31608e751cdf3d922a3beb9214bbb7ae3ddc49efc22ffd8304dbe6d0b95d"
COMPAT_ODB_SHA256 = "ece2a537fafbdc7b8cdd515ddf934a8f99aeee2f85dec61de7c278a2861c743c"
EXPECTED_NET_NAMES = (
    "$15N1",
    "$15N2",
    "$15N3",
    "$15N7",
    "$15N8",
    "$15N9",
    "$2N1678",
    "$2N2173",
    "$2N2474",
    "$2N2902",
    "$2N2910",
    "$2N4179",
    "$2N4180",
    "$2N4183",
    "$2N581",
    "$3N1710",
    "$3N2012",
    "$3N2273",
    "$3N2488",
    "$3N2511",
    "$3N2516",
    "$3N3257",
    "$3N3262",
    "$3N3394",
    "$3N3827",
    "$3N3871",
    "$3N3963",
    "$3N4086",
    "$3N4156",
    "$3N4243",
    "$3N4368",
    "$3N4376",
    "$3N4529",
    "$3N5803",
    "$3N5804",
    "$3N5805",
    "$3N5806",
    "$3N5807",
    "$3N5812",
    "$3N5815",
    "$3N5819",
    "$3N5820",
    "$3N5821",
    "$3N5822",
    "$3N5825",
    "$3N5828",
    "$3N5829",
    "$3N5834",
    "$5N169",
    "$5N180",
    "$5N182",
    "$5N184",
    "$5N186",
    "$5N209",
    "$5N213",
    "$5N216",
    "$6N6",
    "$6N7",
    "$8N62",
    "$8N81",
    "$8N82",
    "$8N91",
    "$8N92",
    "$9N1504",
    "$9N1726",
    "$9N1875",
    "$9N2035",
    "$9N2229",
    "$9N2307",
    "$9N2975",
    "$9N3022",
    "$9N3067",
    "$9N3084",
    "$9N3099",
    "$9N3119",
    "$9N3124",
    "$9N3127",
    "$9N3129",
    "$9N3132",
    "$9N685",
    "+12V",
    "A50S_BL_ESTOP_N",
    "A50S_BR_ESTOP_N",
    "A50S_FL_ESTOP_N",
    "A50S_FR_ESTOP_N",
    "ANGLE_1_CS_N",
    "ANGLE_2_CS_N",
    "ANGLE_3_CS_N",
    "ANGLE_4_CS_N",
    "ANGLE_5_CS_N",
    "ANGLE_6_CS_N",
    "ANGLE_7_CS_N",
    "ANGLE_8_CS_N",
    "ANGLE_A_MISO",
    "ANGLE_A_MOSI",
    "ANGLE_A_SCK",
    "ANGLE_B_MISO",
    "ANGLE_B_MOSI",
    "ANGLE_B_SCK",
    "ARM_CLOCK",
    "ARM_Q",
    "BOARD_PWR_RAW",
    "BOOT0",
    "BRAKE_DISABLE",
    "COMP",
    "DN",
    "DNP",
    "DP",
    "DPP",
    "DRIVE_BL_RX",
    "DRIVE_BL_TX",
    "DRIVE_BR_RX",
    "DRIVE_BR_TX",
    "DRIVE_FL_RX",
    "DRIVE_FL_TX",
    "DRIVE_FR_RX",
    "DRIVE_FR_TX",
    "DUMMY",
    "ESTOP_NO_SENSE",
    "ETH_3V3A",
    "ETH_CABLE_TERM",
    "ETH_CRS_DV",
    "ETH_MDC",
    "ETH_MDIO",
    "ETH_REF_CLK",
    "ETH_RXD0",
    "ETH_RXD1",
    "ETH_RX_N",
    "ETH_RX_P",
    "ETH_SHIELD",
    "ETH_TXD0",
    "ETH_TXD1",
    "ETH_TX_EN",
    "ETH_TX_N",
    "ETH_TX_P",
    "GND",
    "HDRV1",
    "HDRV2",
    "HEALTH_OK",
    "HW_OK",
    "IMU_CG_CS_N",
    "IMU_CG_DRDY",
    "IMU_CG_MISO",
    "IMU_CG_MOSI",
    "IMU_CG_SCK",
    "IMU_FRONT_CS_N",
    "IMU_FRONT_DRDY",
    "IMU_FRONT_MISO",
    "IMU_FRONT_MOSI",
    "IMU_FRONT_SCK",
    "KETH_RX_N",
    "KETH_RX_P",
    "KETH_TX_N",
    "KETH_TX_P",
    "LED_ESTOP",
    "LED_PWR_FAULT",
    "LED_WATCHDOG",
    "LOGIC_3V3",
    "LOGIC_5V",
    "LOGIC_PWR_OK",
    "LOW_SENSE",
    "LVDR1",
    "LVDR2",
    "LV_OR_RAW",
    "LV_RUN_RAW",
    "MCU_RUN_OK",
    "MCU_SAFETY_WDI_SENSE",
    "MCU_SWCLK",
    "MCU_SWDIO",
    "NRST",
    "PHY_NRST",
    "PWR_I2C_SCL",
    "PWR_I2C_SDA",
    "RJ4_5",
    "RJ7_8",
    "RUN_PERMIT",
    "STEER_PWM",
    "STEER_UART_RX",
    "STEER_UART_TX",
    "STOP_LOOP_OK",
    "STOP_PRESSED",
    "STOP_SENSE",
    "SW1",
    "SW2",
    "SW_5V",
    "TOF_1_GPIO1",
    "TOF_1_SCL",
    "TOF_1_SDA",
    "TOF_1_XSHUT",
    "TOF_2_GPIO1",
    "TOF_2_SCL",
    "TOF_2_SDA",
    "TOF_2_XSHUT",
    "TOF_3_GPIO1",
    "TOF_3_SCL",
    "TOF_3_SDA",
    "TOF_3_XSHUT",
    "TOF_4_GPIO1",
    "TOF_4_SCL",
    "TOF_4_SDA",
    "TOF_4_XSHUT",
    "VBAT",
    "VBUS_USBC",
    "VCC",
    "VESC_COMM_RX",
    "VESC_COMM_TX",
    "VWALL",
    "WD_DIV",
    "WD_OK",
    "WD_QUAL_IN",
    "WD_QUAL_OK",
    "WD_SET",
    "XTAL1",
    "XTAL2",
)
EXPECTED_ACTIVE_RLC_COUNT = 197
NATIVE_NET_NAME_TRANSLATIONS = {"$NONE$": "DUMMY", "RJ4/5": "RJ4_5", "RJ7/8": "RJ7_8"}
PAIRS = tuple(("DIFF_" + prefix, prefix + "_P", prefix + "_N") for _, _, prefix in CASES)


def source_snapshot(doc, fs):
    names = [str(x) for x in doc.ScrGetNetNameList()]
    require(
        len(names) == 214 and len(set(names)) == 214 and sorted(names) == list(EXPECTED_NET_NAMES),
        "Wrong Dec8 native net inventory",
    )
    stack = geometry(doc)
    flags = dict((net, boolean_code(doc.ScrNetIsDisjoint(net))) for net in sorted(CRITICAL_NETS))
    require(not any(flags.values()), "A current MDI physical net is disjoint; do not heal/bypass")
    dummy = verify_dummy(doc, list, fs, names)
    for category in ("Ports", "Voltage Sources", "Current Sources"):
        require(not list(doc.ScrGetActiveComponentList(category)), "Unexpected source excitation")
    active = sorted(str(x) for x in doc.ScrGetActiveComponentList("RLC"))
    require(
        len(active) == len(set(active)) == EXPECTED_ACTIVE_RLC_COUNT,
        "Expected197 pristine imported passive identities",
    )
    endpoints = []
    for case, ends, prefix in CASES:
        for ref, positive, negative in ends:
            endpoints.append(
                {
                    "case": case,
                    "positive": endpoint(doc, list, prefix + "_P", ref, positive),
                    "negative": endpoint(doc, list, prefix + "_N", ref, negative),
                }
            )
    selected = dict((net, boolean_code(doc.ScrNetIsSelected(net))) for net in names)
    return {
        "net_names": sorted(names),
        "stackup": stack,
        "disjoint_flags": flags,
        "unassigned_sentinel": dummy,
        "active_imported_passives": active,
        "endpoints": endpoints,
        "selected_before": selected,
    }


def validate_config(config):
    require(
        re.match(r"^[0-9a-f]{64}$", config["source_sha256"]) is not None,
        "Native pristine SHA256 must be recorded after the actual Dec8 import",
    )
    require(
        re.match(r"^[0-9a-f]{64}$", COMPAT_ODB_SHA256) is not None,
        "Qualified Dec8 compatibility hash is not yet pinned",
    )
    require(
        config["compat_sha256"] == COMPAT_ODB_SHA256, "Wrong Dec8 qualified compatibility input"
    )
    source = str(config["source_file"]).replace(chr(92), "/")
    output = str(config["output_dir"]).replace(chr(92), "/").rstrip("/")
    require(
        re.search(r"/runs/n8[0-9a-f]{12}/p\.siw$", source, re.I) is not None,
        "Use a new Dec8 pristine runs/n8<12hex>/p.siw import",
    )
    root = source.rsplit("/", 2)[0]
    require(
        normalized_path(output.rsplit("/", 1)[0]) == normalized_path(root)
        and re.match(r"^z8[0-9a-f]{12}$", output.rsplit("/", 1)[1]) is not None,
        "Use a separate new sibling runs/z8<12hex> directory",
    )
    return source, output


def prepare(app, fs, config):
    source, output = validate_config(config)
    directory = source.rsplit("/", 1)[0]
    doc = app.GetActiveProject()
    require(
        doc is not None
        and str(doc.GetName()) in ("p", "p.siw")
        and normalized_path(doc.GetFileDir()) == normalized_path(directory),
        "Open the actual pristine Dec8 import first",
    )
    require(fs.digest(source) == config["source_sha256"], "Pristine Dec8 native hash differs")
    require(
        fs.digest(config["compat_file"]) == COMPAT_ODB_SHA256,
        "Actual qualified Dec8 input file hash differs",
    )
    require(not fs.exists(output), "Refuse an existing scan derivative directory")
    before = source_snapshot(doc, fs)
    fs.mkdir(output)
    summary_file = output + "/mdi-dec8-preparation.json"
    record = {
        "status": "NOT_RUN",
        "source_native_sha256": config["source_sha256"],
        "source_raw_odb_sha256": RAW_ODB_SHA256,
        "source_compat_odb_sha256": COMPAT_ODB_SHA256,
        "source_snapshot": before,
        "solver_started": False,
        "board_pass": False,
        "geometry_healed": False,
        "copper_or_thickness_changed": False,
        "old_impedance_results_reused": False,
        "native_net_name_translations": dict(NATIVE_NET_NAME_TRANSLATIONS),
        "cad_net_names_renamed": False,
    }

    def checkpoint(stage):
        record["stage"] = stage
        fs.write(summary_file, json.dumps(record, indent=2, sort_keys=True))
        print("Dec8 MDI scan preparation: " + stage)

    checkpoint("SOURCE_214_NETS_AND_ALL_EIGHT_MDI_ENDPOINTS_VERIFIED")
    try:
        ok_bool(doc.ScrSaveProjectAs(native_path(output + "/p")))
        require(
            str(doc.GetName()) in ("p", "p.siw")
            and normalized_path(doc.GetFileDir()) == normalized_path(output),
            "Save As did not switch to the isolated Dec8 derivative",
        )
        require(geometry(doc) == before["stackup"], "Copied stackup changed")
        checkpoint("ISOLATED_DERIVATIVE_SAVED_BEFORE_MODEL_CHANGES")
        prefix = "ARC_DEC8_Z0_" + fs.digest_text(output)[:10]
        materials = dict((key, prefix + "_" + key) for key in DK)
        for key in sorted(materials):
            ok_zero(doc.ScrAddMaterial("dielectric", materials[key], DK[key], 0.0))
        for name, _, key in STACKUP:
            if name.startswith("dielectric_") or name.endswith("_solder_mask_layer"):
                ok_bool(doc.ScrSetLayerMaterial(name, materials[key]))
                require(
                    str(doc.ScrGetLayerMaterial(name)) == materials[key],
                    "Dielectric material readback differs",
                )
            else:
                ok_bool(doc.ScrSetMetalLayerFillerMaterial(name, materials[key]))
                require(
                    str(doc.ScrGetMetalLayerFillerMaterial(name)) == materials[key],
                    "Conductor filler readback differs",
                )
                original = next(r for r in before["stackup"]["layers"] if r["name"] == name)
                require(
                    str(doc.ScrGetLayerMaterial(name)) == original["material_before"],
                    "Conductor material changed",
                )
        ok_bool(doc.ScrSetPowerGroundNets(list(POWER_GROUND_NETS), False))
        pg = [str(x) for x in doc.ScrGetPwrGndNetNameList()]
        require(
            len(pg) == len(POWER_GROUND_NETS) and set(pg) == set(POWER_GROUND_NETS),
            "Power/ground classification readback differs",
        )
        # Update only changed states, never call ambiguous ScrUnselectAll.
        for net in before["net_names"]:
            wanted = net != "DUMMY"
            if before["selected_before"][net] != wanted:
                require(
                    doc.ScrNetSetSelected(net, wanted) is None,
                    "Unexpected selection setter return",
                )
        selected = sorted(n for n in before["net_names"] if boolean_code(doc.ScrNetIsSelected(n)))
        require(
            selected == [n for n in before["net_names"] if n != "DUMMY"],
            "All213 physical net selections must read back exactly",
        )
        require(doc.ScrSetUniformTemperature("20cel") is None, "Temperature setter differs")
        require(doc.ScrSetNumCpusToUse(4) is None, "CPU setter differs")
        ok_bool(doc.ScrSetHpcLicenseType("workgroup"))
        ok_bool(doc.ScrSetSIwaveSolverMemLimit(75, "%"))
        ok_bool(doc.ScrSetZ0ScanParameters(100.0, 10.0, 20.0))
        require(
            sorted(str(x) for x in doc.ScrGetActiveComponentList("RLC"))
            == before["active_imported_passives"],
            "Imported passive identities changed",
        )
        for net in sorted(CRITICAL_NETS):
            require(not boolean_code(doc.ScrNetIsDisjoint(net)), "MDI connectivity changed")
        after_stack = geometry(doc)
        require(
            [r["thickness_mm"] for r in after_stack["layers"]]
            == [r["thickness_mm"] for r in before["stackup"]["layers"]],
            "Layer thickness changed",
        )
        doc.Save()
        record.update(
            status="PREPARED_LOCAL_ZDIFF_SCAN_REQUIRES_NATIVE_GUI_REVIEW_NOT_SOLVED",
            derivative_project=output + "/p.siw",
            selected_physical_nets=selected,
            requested_uniform_temperature_c=20,
            requested_cpu_count=4,
            requested_memory_percent=75,
            materials=dict((materials[k], {"dk": DK[k], "df": 0.0}) for k in materials),
            physical_solder_mask_included=False,
            requested_scan={
                "simulation_name": "z8",
                "frequency_hz": 1e8,
                "minimum_trace_length_mm": 0.1,
                "nominal_differential_ohm": 100.0,
                "diagnostic_warning_percent": 10.0,
                "diagnostic_violation_percent": 20.0,
            },
            required_differential_pairs=[
                {"name": n, "positive": p, "negative": m} for n, p, m in PAIRS
            ],
            pair_definition_and_selection_gui_verified=False,
            nearby_net_processing_gui_verified=False,
            api_global_parameters_do_not_verify_per_pair_gui_settings=True,
            scope="Native2D local cross-section Zdiff; not3Dlaunch/TDR/link acceptance",
            limitations=[
                "Authorized JLC06161H-3313 referenceDk, Df0; actual laminate unconfirmed",
                "Export mask thickness zero; no physical mask invented",
                "Existing copper/ground voids retained; no return plane added",
                "197 imported passive identities preserved; resistor-unit correctness "
                "is a separate circuit-model question",
                "100ohm target classifies results; it does not force trace impedance",
            ],
        )
        checkpoint("STOP_BEFORE_GUI_PAIR_REVIEW_AND_SOLVER")
    except Exception as error:
        record.update(status="STOPPED", error_type=type(error).__name__, error=str(error))
        raise
    finally:
        record["source_native_preserved"] = fs.digest(source) == config["source_sha256"]
        record["source_compat_preserved"] = fs.digest(config["compat_file"]) == COMPAT_ODB_SHA256
        fs.write(summary_file, json.dumps(record, indent=2, sort_keys=True))
    require(
        record["source_native_preserved"] and record["source_compat_preserved"],
        "An original source file changed",
    )
    return record


def native_main(app, config):
    from System import BitConverter
    from System.IO import Directory, File
    from System.Security.Cryptography import SHA256
    from System.Text import Encoding

    class NativeFiles(object):
        def exists(self, path):
            return File.Exists(path) or Directory.Exists(path)

        def mkdir(self, path):
            Directory.CreateDirectory(path)

        def write(self, path, value):
            File.WriteAllText(path, value)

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

    return prepare(app, NativeFiles(), config)
