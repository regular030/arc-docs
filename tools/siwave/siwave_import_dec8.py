"""Import the pinned Dec8 simulation-only ODB in native SIwave; never solve.
Call prepare(oApp, archive_file, new_output_dir). No source/geometry/material edits.
Native import return values are recorded, not interpreted as geometry proof. A fresh n8<12hex> project is saved only after strict
units, physical-stack, net inventory, endpoint and imported-model checks.
Disjoint flags are observations, not terminal-connectivity verdicts: the source
ETH_REF_CLK has a disconnected unused via stack while R21.2/U1.35 are connected.
"""

import hashlib
import json
import os
import re

ARCHIVE_SHA256 = "ece2a537fafbdc7b8cdd515ddf934a8f99aeee2f85dec61de7c278a2861c743c"
ARCHIVE_BYTES = 519861
RAW_SHA256 = "7acf31608e751cdf3d922a3beb9214bbb7ae3ddc49efc22ffd8304dbe6d0b95d"
CAD_SHA256 = "078496bae71a983015f252ce203d78ac7e586e66020c46fb93c35c5aa8c5058d"
EXPECTED_NETS = [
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
    "DUMMY",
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
]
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
EXPECTED_PINS = {
    "ETH_TXD0": [("R91", "2"), ("U1", "73")],
    "ETH_TXD1": [("R82", "2"), ("U1", "74")],
    "ETH_TX_EN": [("R94", "2"), ("U1", "126")],
    "ETH_MDC": [("R92", "2"), ("U1", "27")],
    "ETH_MDIO": [("R93", "1"), ("U1", "36")],
    "ETH_REF_CLK": [("R21", "2"), ("U1", "35")],
    "ETH_RXD0": [("R31", "1"), ("U1", "44")],
    "ETH_RXD1": [("R30", "1"), ("U1", "45")],
    "ETH_CRS_DV": [("R32", "1"), ("U1", "43")],
    "$9N2035": [("R21", "1"), ("U9", "14")],
    "$9N2975": [("R27", "1"), ("R30", "2"), ("U9", "7")],
    "$9N3022": [("R25", "1"), ("R31", "2"), ("U9", "8")],
    "$9N3119": [("R26", "1"), ("R32", "2"), ("U9", "11")],
    "$9N3124": [("R82", "1"), ("U9", "18")],
    "$9N3127": [("R91", "1"), ("U9", "17")],
    "$9N3129": [("R92", "1"), ("U9", "13")],
    "$9N685": [("R28", "1"), ("R93", "2"), ("U9", "12")],
    "$9N3132": [("R94", "1"), ("U9", "16")],
}

NATIVE_NET_ALIASES = {"RJ4/5": "RJ4_5", "RJ7/8": "RJ7_8"}
ALIAS_PINS = {
    "RJ4_5": [("R39", "1"), ("RJ1", "4"), ("RJ1", "5")],
    "RJ7_8": [("R38", "1"), ("RJ1", "7"), ("RJ1", "8")],
}


def require(value, message):
    if not value:
        raise RuntimeError(message)


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.sha256(stream.read()).hexdigest()


def canonical(path):
    return os.path.normcase(os.path.realpath(os.path.abspath(path)))


def boolean(value):
    require(
        type(value).__name__ in ("bool", "Boolean", "int", "long", "Int16", "Int32"),
        "Unexpected native boolean type",
    )
    require(int(value) in (0, 1), "Unexpected native boolean code")
    return bool(value)


def inspect(doc):
    names = [str(x) for x in doc.ScrGetNetNameList()]
    require(
        len(names) == len(set(names)) and sorted(names) == sorted(EXPECTED_NETS),
        "Dec8 exact214-net inventory differs",
    )
    require(
        str(doc.ScrGetLayoutLengthUnit()).strip().lower() == "mm", "Import length units are not mm"
    )
    layer_names = [str(x) for x in doc.ScrGetLayerNameList()]
    require(
        len(layer_names) == 13 and set(layer_names) == set(x[0] for x in STACKUP),
        "Dec8 physical layer inventory differs",
    )
    layers = []
    for name, expected, _ in STACKUP:
        thickness = doc.ScrGetLayerThickness(name)
        require(type(thickness).__name__ not in ("bool", "Boolean"), "Boolean thickness")
        measured = float(thickness)
        require(abs(measured - expected) <= 0.000005, "Unqualified imported thickness: " + name)
        layers.append(
            {
                "name": name,
                "thickness_mm": measured,
                "material": str(doc.ScrGetLayerMaterial(name)),
            }
        )
    endpoints = {}
    for net in sorted(EXPECTED_PINS):
        pins, parts, refs = [], [], []
        require(
            boolean(doc.ScrGetPinsOnNet(net, "ANY", "", pins, parts, refs)),
            "Cannot inspect pins: " + net,
        )
        require(len(pins) == len(parts) == len(refs), "Misaligned pin arrays")
        actual = sorted((str(ref), str(pin)) for pin, ref in zip(pins, refs))
        require(actual == EXPECTED_PINS[net], "Wrong Dec8 pin mapping: " + net)
        endpoints[net] = [
            {"reference": str(ref), "pin": str(pin), "part": str(part)}
            for pin, part, ref in zip(pins, parts, refs)
        ]
    alias_endpoints = {}
    for net, expected in ALIAS_PINS.items():
        pins, parts, refs = [], [], []
        require(
            boolean(doc.ScrGetPinsOnNet(net, "ANY", "", pins, parts, refs)),
            "Alias endpoint readback failed",
        )
        require(len(pins) == len(parts) == len(refs), "Alias arrays differ")
        require(
            sorted((str(r), str(p)) for p, r in zip(pins, refs)) == expected,
            "Sanitized RJ native label has different source endpoints: " + net,
        )
        alias_endpoints[net] = [
            {"reference": str(r), "pin": str(p), "part": str(v)}
            for p, v, r in zip(pins, parts, refs)
        ]
    active = {}
    for category in ("Ports", "Voltage Sources", "Current Sources", "RLC"):
        active[category] = sorted(str(x) for x in doc.ScrGetActiveComponentList(category))
        if category != "RLC":
            require(not active[category], "Unexpected imported excitation: " + category)
    entries = active["RLC"]
    references = [x.rsplit(None, 1)[-1] for x in entries]
    require(
        len(entries) == len(set(entries)) == len(set(references)) == 197,
        "Expected197 distinct original imported RLC entries",
    )
    require(
        all(" " in x for x in entries) and not any(x.startswith("ARC_") for x in references),
        "Artificial/ambiguous RLC identity",
    )
    require(
        set(("R21", "R30", "R31", "R32", "R82", "R91", "R92", "R93", "R94")).issubset(
            set(references)
        ),
        "Missing physical RMII series resistor",
    )
    return {
        "net_names": sorted(names),
        "native_net_count": len(names),
        "layers": layers,
        "rmii_endpoints": endpoints,
        "native_net_aliases": NATIVE_NET_ALIASES,
        "native_alias_endpoints": alias_endpoints,
        "active_circuit_elements": active,
        "rmii_disjoint_flags": dict(
            (n, boolean(doc.ScrNetIsDisjoint(n))) for n in sorted(EXPECTED_PINS)
        ),
        "power_ground_nets": sorted(str(x) for x in doc.ScrGetPwrGndNetNameList()),
    }


def prepare(app, archive_file, output_dir):
    archive = os.path.abspath(os.path.normpath(archive_file))
    output = canonical(output_dir)
    require(
        os.path.isfile(archive)
        and os.path.getsize(archive) == ARCHIVE_BYTES
        and digest(archive) == ARCHIVE_SHA256,
        "Wrong Dec8 compatibility archive",
    )
    require(
        not os.path.exists(output) and os.path.isdir(os.path.dirname(output)),
        "Output must be a new directory under existing runs",
    )
    require(
        os.path.basename(os.path.dirname(output)).lower() == "runs"
        and re.match(r"^n8[0-9a-f]{12}$", os.path.basename(output)),
        "Output must be runs/n8<12hex>",
    )
    old_doc = app.GetActiveProject()
    previous_file, previous_sha = None, None
    if old_doc is not None:
        previous_file = os.path.join(str(old_doc.GetFileDir()), "p.siw")
        require(
            os.path.isfile(previous_file), "Previous active project must already be saved as p.siw"
        )
        previous_sha = digest(previous_file)
    record = {
        "status": "IMPORT_NOT_STARTED",
        "input_odb_sha256": RAW_SHA256,
        "cad_sha256": CAD_SHA256,
        "actual_import_archive_sha256": ARCHIVE_SHA256,
        "solver_started": False,
        "geometry_changed": False,
        "material_qualified": False,
        "board_pass": False,
        "series_resistor_numeric_readback_verified": False,
    }
    print("DEC8_ARCHIVE_AND_OUTPUT_VERIFIED")
    result = app.ImportOdb(archive, "")
    record["native_import_return"] = {
        "type": type(result).__name__,
        "representation": repr(result),
    }
    record["native_import_return_is_acceptance_gate"] = False
    doc = app.GetActiveProject()
    require(doc is not None and doc is not old_doc, "No new imported active project")
    before = inspect(doc)
    print("DEC8_IMPORTED_INVENTORY_STACK_AND_ENDPOINTS_VERIFIED")
    os.mkdir(output)
    try:
        require(boolean(doc.ScrSaveProjectAs(os.path.join(output, "p"))), "Native Save As failed")
        require(
            canonical(str(doc.GetFileDir())) == output and str(doc.GetName()) in ("p", "p.siw"),
            "Saved native source differs",
        )
        require(inspect(doc) == before, "Imported readbacks changed after Save As")
        project = os.path.join(output, "p.siw")
        require(os.path.isfile(project), "Missing saved native project")
        require(digest(archive) == ARCHIVE_SHA256, "Input archive changed")
        require(
            previous_file is None or digest(previous_file) == previous_sha,
            "Previous project was modified",
        )
        record.update(
            {
                "status": "PRISTINE_DEC8_IMPORT_VERIFIED_NO_SOLVE",
                "project": project,
                "source_sha256": digest(project),
                "source_snapshot": before,
                "previous_project_preserved": True,
                "known_orphan_clock_via_mm": [22.86123952, -168.21233566],
                "clock_terminal_contact_audit": (
                    "R21.2 and U1.35 connected in source; isolated via can flag the net"
                ),
                "required_next_checks": [
                    "Correct and verify actual nine plain-ohm RLC values "
                    "without duplicating physical resistor copper",
                    "Preliminary dielectric assignment in a separate analysis derivative",
                    "Fresh extraction and receiver timing analysis; no inherited Dec7 acceptance",
                ],
            }
        )
    except Exception as error:
        record.update({"status": "STOPPED_IMPORT_READINESS_GUARD", "error": str(error)})
        raise
    finally:
        with open(os.path.join(output, "dec8-import-readiness.json"), "w") as stream:
            json.dump(record, stream, indent=2, sort_keys=True)
            stream.write("\n")
    print("DEC8_PRISTINE_SOURCE_READY " + project + " SHA256 " + record["source_sha256"])
    return record


def recover_loaded_import(app, archive_file, output_dir):
    """Save ONLY the already-imported pcb from the known native task directory.

    Recovery performs NO ImportOdb call and NO geometry/material/model changes.
    The previous059 helper rejected its unknown API return before any save; the
    two RJ slash-label aliases are now independently endpoint-qualified.
    """
    archive = os.path.abspath(os.path.normpath(archive_file))
    output = canonical(output_dir)
    require(
        os.path.isfile(archive)
        and os.path.getsize(archive) == ARCHIVE_BYTES
        and digest(archive) == ARCHIVE_SHA256,
        "Wrong Dec8 compatibility archive",
    )
    require(
        not os.path.exists(output) and os.path.isdir(os.path.dirname(output)),
        "Recovery requires a new output directory",
    )
    require(
        os.path.basename(os.path.dirname(output)).lower() == "runs"
        and re.match(r"^n8[0-9a-f]{12}$", os.path.basename(output)),
        "Wrong recovery output",
    )
    doc = app.GetActiveProject()
    expected_directory = os.path.join(os.path.dirname(output), "ethwork4ae3db832e5c")
    require(
        doc is not None
        and str(doc.GetName()) == "pcb"
        and canonical(str(doc.GetFileDir())) == canonical(expected_directory),
        "Recovery only accepts the actual loaded Dec8 pcb in the known task directory",
    )
    before = inspect(doc)
    original_file = os.path.join(os.path.dirname(output), "rmc425c95f56b8e", "p.siw")
    require(os.path.isfile(original_file), "Prior original saved project not found")
    old_hash = digest(original_file)
    print("DEC8_LOADED_IMPORT_AND_SANITIZED_ENDPOINTS_VERIFIED")
    os.mkdir(output)
    require(boolean(doc.ScrSaveProjectAs(os.path.join(output, "p"))), "Recovery Save As failed")
    require(
        canonical(str(doc.GetFileDir())) == output and str(doc.GetName()) in ("p", "p.siw"),
        "Recovery Save As readback differs",
    )
    require(inspect(doc) == before, "Recovery changed native source readbacks")
    project = os.path.join(output, "p.siw")
    require(os.path.isfile(project), "Recovery native source not saved")
    require(
        digest(archive) == ARCHIVE_SHA256 and digest(original_file) == old_hash,
        "Recovery modified an original file",
    )
    record = {
        "status": "PRISTINE_DEC8_IMPORT_VERIFIED_NO_SOLVE",
        "project": project,
        "source_sha256": digest(project),
        "input_odb_sha256": RAW_SHA256,
        "cad_sha256": CAD_SHA256,
        "actual_import_archive_sha256": ARCHIVE_SHA256,
        "source_snapshot": before,
        "previous_project_preserved": True,
        "native_import_return": "NOT_CAPTURED_BY_ORIGINAL059_HELPER",
        "native_import_return_is_acceptance_gate": False,
        "reimport_called": False,
        "geometry_changed": False,
        "solver_started": False,
        "board_pass": False,
        "material_qualified": False,
        "series_resistor_numeric_readback_verified": False,
        "known_orphan_clock_via_mm": [22.86123952, -168.21233566],
        "clock_terminal_contact_audit": "R21.2 and U1.35 connected in saved source; isolated via can flag net",
        "required_next_checks": [
            "Nine physical resistor numeric CE proof in separate r8 derivative",
            "Preliminary material assignment in separate analysis derivative",
            "Fresh extraction/receiver analysis; no inherited waveform acceptance",
        ],
    }
    with open(os.path.join(output, "dec8-import-readiness.json"), "w") as stream:
        json.dump(record, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print("DEC8_RECOVERED_PRISTINE_SOURCE_READY " + project + " SHA256 " + record["source_sha256"])
    return record
