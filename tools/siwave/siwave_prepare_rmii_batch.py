"""Prepare a NEW thirteen-physical-net RMII/SMI source for manual SIwizard.

IronPython2.7 compatible. Does not import, heal, place models/ports or solve.
Call prepare(oApp, config) in native SIwave. Required config: source_file,
source_sha256, input_odb_file, output_dir. This specific updated ODB is pinned.
Source must be reopened from disk with exactly192 imported RLC entries and no
ports/voltage/current sources. Imported RLC states are preserved, never disabled.
Native component IBIS matching and five-step SIwizard setup remain GUI actions;
the documented2026R1 scripting list does not expose SIwizard configuration/run.
"""

import hashlib
import json
import os

ODB_SHA256 = "0e2dc43c90338ca04d2399c10538eb9e6928f913ef61ae4a39ded27dca2ee208"
ODB_BYTES = 519509
COMPAT_SHA256 = "b4de2fb1299f578cfbc070ba3f7ce140d15c6cffde51159fdc22792603a0cc7e"
COMPAT_BYTES = 514165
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
DK = {"AIR": 1.0, "3313": 4.1, "2116": 4.16, "CORE": 4.41}
POWER_GROUND = [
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
]
EXPECTED_NET_PINS = {
    "ETH_TXD0": {("U1", "73"), ("U9", "17")},
    "ETH_TXD1": {("U1", "74"), ("U9", "18")},
    "ETH_TX_EN": {("U9", "16"), ("U1", "126")},
    "ETH_MDC": {("U1", "27"), ("U9", "13")},
    "ETH_MDIO": {("U1", "36"), ("R28", "1"), ("U9", "12")},
    "ETH_REF_CLK": {("R21", "2"), ("U1", "35")},
    "$9N2035": {("U9", "14"), ("R21", "1")},
    "ETH_RXD0": {("R31", "1"), ("U1", "44")},
    "$9N3022": {("U9", "8"), ("R25", "1"), ("R31", "2")},
    "ETH_RXD1": {("U1", "45"), ("R30", "1")},
    "$9N2975": {("R27", "1"), ("R30", "2"), ("U9", "7")},
    "ETH_CRS_DV": {("U1", "43"), ("R32", "1")},
    "$9N3119": {("R26", "1"), ("U9", "11"), ("R32", "2")},
}
MDI_NETS = [
    "ETH_TX_P",
    "ETH_TX_N",
    "ETH_RX_P",
    "ETH_RX_N",
    "KETH_TX_P",
    "KETH_TX_N",
    "KETH_RX_P",
    "KETH_RX_N",
]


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


def pins_on_net(doc, net):
    pins, parts, refs = [], [], []
    require(
        boolean(doc.ScrGetPinsOnNet(net, "ANY", "", pins, parts, refs)),
        "Could not inspect native net " + net,
    )
    require(len(pins) == len(parts) == len(refs), "Misaligned native pin arrays")
    result = sorted((str(ref), str(pin), str(part)) for pin, part, ref in zip(pins, parts, refs))
    require(len(result) == len(set(result)), "Duplicate native endpoint")
    return result


def layers(doc):
    actual = [str(x) for x in doc.ScrGetLayerNameList()]
    require(
        len(actual) == 13 and set(actual) == set(x[0] for x in STACKUP),
        "Expected the reviewed13-layer physical stack",
    )
    result = []
    for name, thickness, key in STACKUP:
        value = doc.ScrGetLayerThickness(name)
        require(type(value).__name__ not in ("bool", "Boolean"), "Boolean layer thickness")
        measured = float(value)
        require(abs(measured - thickness) <= 0.000005, "Unqualified thickness: " + name)
        metal = not name.startswith("dielectric_") and not name.endswith("_solder_mask_layer")
        result.append(
            {
                "name": name,
                "thickness_mm": measured,
                "material": str(doc.ScrGetLayerMaterial(name)),
                "filler": str(doc.ScrGetMetalLayerFillerMaterial(name)) if metal else None,
                "preliminary_dk_key": key,
            }
        )
    return result


def inspect(doc):
    names = [str(x) for x in doc.ScrGetNetNameList()]
    require(
        len(names) == 209 and len(names) == len(set(names)) and "DUMMY" in names,
        "Expected209-net native inventory",
    )
    require(
        str(doc.ScrGetLayoutLengthUnit()).strip().lower() == "mm", "Expected qualified mm units"
    )
    required = set(EXPECTED_NET_PINS) | set(MDI_NETS) | {"LOGIC_3V3", "ETH_3V3A", "GND"}
    require(required.issubset(set(names)), "Missing expected SI net")
    endpoints = {}
    for net, expected in EXPECTED_NET_PINS.items():
        rows = pins_on_net(doc, net)
        require(
            set((ref, pin) for ref, pin, _ in rows) == expected,
            "Latest RMII endpoint map differs on " + net,
        )
        endpoints[net] = [{"reference": ref, "pin": pin, "part": part} for ref, pin, part in rows]
    for net in sorted(EXPECTED_NET_PINS):
        require(not boolean(doc.ScrNetIsDisjoint(net)), "RMII physical net is disjoint: " + net)
    active = {}
    for category in ["Ports", "Voltage Sources", "Current Sources"]:
        active[category] = [str(x) for x in doc.ScrGetActiveComponentList(category)]
        require(not active[category], "SI source has active circuit elements: " + category)
    imported = sorted(str(x) for x in doc.ScrGetActiveComponentList("RLC"))
    require(
        len(imported) == 192 and len(set(imported)) == 192,
        "Expected exactly192 distinct imported RLC entries",
    )
    refs = [entry.rsplit(None, 1)[-1] for entry in imported]
    require(
        len(set(refs)) == 192 and all(" " in entry for entry in imported),
        "Imported RLC part/reference identities are ambiguous",
    )
    require(not any(ref.startswith("ARC_") for ref in refs), "Artificial circuit fixture found")
    active["RLC"] = imported
    pg = [str(x) for x in doc.ScrGetPwrGndNetNameList()]
    require("DUMMY" not in pg, "DUMMY must not be a power/ground reference")
    return {
        "native_net_count": len(names),
        "layers": layers(doc),
        "signal_endpoints": endpoints,
        "active_circuit_elements": active,
        "power_ground_nets": sorted(pg),
        "mdi_native_disjoint_flags": dict(
            (net, boolean(doc.ScrNetIsDisjoint(net))) for net in MDI_NETS
        ),
    }


def prepare(app, config):
    """Save an isolated SI copy and select thirteen RMII physical nets; never solve."""
    source, odb = canonical(config["source_file"]), canonical(config["input_odb_file"])
    require(
        (digest(odb), os.path.getsize(odb))
        in [(ODB_SHA256, ODB_BYTES), (COMPAT_SHA256, COMPAT_BYTES)],
        "Not the owner's updated15:57 ODB or its audited compatibility derivative",
    )
    require(digest(source) == config["source_sha256"], "Qualified native source hash differs")
    doc = app.GetActiveProject()
    require(doc is not None, "No active native project")
    require(
        canonical(str(doc.GetFileDir())) == canonical(os.path.dirname(source)),
        "Wrong active source directory",
    )
    require(
        str(doc.GetName())
        in (os.path.basename(source), os.path.splitext(os.path.basename(source))[0]),
        "Wrong active source name",
    )
    before = inspect(doc)
    selected_before = dict(
        (str(n), boolean(doc.ScrNetIsSelected(str(n)))) for n in doc.ScrGetNetNameList()
    )
    output = canonical(config["output_dir"])
    require(not os.path.exists(output), "Refuse an existing output directory")
    require(os.path.isdir(os.path.dirname(output)), "Output parent does not exist")
    os.mkdir(output)
    record = {
        "status": "NOT_RUN",
        "source_sha256": config["source_sha256"],
        "input_odb_sha256": ODB_SHA256,
        "actual_import_archive_sha256": digest(odb),
        "source_snapshot": before,
        "solver_started": False,
        "board_pass": False,
    }
    try:
        target_stem = os.path.join(output, "p")
        require(boolean(doc.ScrSaveProjectAs(target_stem)), "Native Save As failed")
        require(canonical(str(doc.GetFileDir())) == output, "Save As directory readback differs")
        require(str(doc.GetName()) in ("p", "p.siw"), "Save As name readback differs")
        require(inspect(doc) == before, "Copied SI source differs before setup")
        material_prefix = (
            "ARC_RMII_BATCH_" + hashlib.sha256(output.encode("utf-8")).hexdigest()[:10]
        )
        materials = dict((key, material_prefix + "_" + key) for key in DK)
        for key in sorted(DK):
            code = doc.ScrAddMaterial("dielectric", materials[key], DK[key], 0.0)
            require(
                type(code).__name__ in ("int", "long", "Int16", "Int32") and int(code) == 0,
                "New preliminary material creation failed/collided: " + key,
            )
        for name, _, key in STACKUP:
            if name.startswith("dielectric_") or name.endswith("_solder_mask_layer"):
                require(
                    boolean(doc.ScrSetLayerMaterial(name, materials[key])), "Material set failed"
                )
                require(
                    str(doc.ScrGetLayerMaterial(name)) == materials[key],
                    "Dielectric material readback differs",
                )
            else:
                original = next(row for row in before["layers"] if row["name"] == name)
                require(
                    boolean(doc.ScrSetMetalLayerFillerMaterial(name, materials[key])),
                    "Metal filler assignment failed",
                )
                require(
                    str(doc.ScrGetMetalLayerFillerMaterial(name)) == materials[key],
                    "Metal filler readback differs",
                )
                require(
                    str(doc.ScrGetLayerMaterial(name)) == original["material"],
                    "Conductor material unexpectedly changed",
                )
        require(boolean(doc.ScrSetPowerGroundNets(POWER_GROUND, False)), "Power/ground set failed")
        require(
            set(str(x) for x in doc.ScrGetPwrGndNetNameList()) == set(POWER_GROUND),
            "Power/ground readback differs",
        )
        for net, selected in selected_before.items():
            wanted = net in EXPECTED_NET_PINS
            if selected != wanted:
                doc.ScrNetSetSelected(net, wanted)
        actual = [str(n) for n in doc.ScrGetNetNameList() if boolean(doc.ScrNetIsSelected(str(n)))]
        require(
            set(actual) == set(EXPECTED_NET_PINS) and len(actual) == 13,
            "Selected-net readback differs",
        )
        # These are documented setters; actual CPU use still requires native log evidence.
        require(
            doc.ScrSetUniformTemperature("20cel") is None,
            "Unexpected uniform-temperature setter return",
        )
        doc.ScrSetNumCpusToUse(4)
        require(boolean(doc.ScrSetHpcLicenseType("workgroup")), "Workgroup setting failed")
        require(boolean(doc.ScrSetSIwaveSolverMemLimit(75, "%")), "Memory limit setting failed")
        final = inspect(doc)
        require(
            final["active_circuit_elements"] == before["active_circuit_elements"],
            "Imported RLC/excitation states changed",
        )
        require(
            final["signal_endpoints"] == before["signal_endpoints"], "Endpoint identity changed"
        )
        record["derivative_snapshot"] = final
        record["preliminary_materials"] = dict(
            (materials[key], {"dk": DK[key], "df": 0.0}) for key in DK
        )
        record["physical_mask_omitted"] = True
        record["conductor_materials_preserved"] = True
        doc.Save()
        record.update(
            status="PREPARED_MANUAL_SIWIZARD_AND_MATERIAL_REVIEW_REQUIRED",
            selected_nets=actual,
            requested_cpus=4,
            requested_memory_percent=75,
            requested_hpc="workgroup",
            requested_uniform_temperature_c=20,
            source_preserved=digest(source) == config["source_sha256"],
        )
        require(record["source_preserved"], "Original native source changed")
    except Exception as error:
        record.update(status="STOPPED", error_type=type(error).__name__, error=str(error))
        raise
    finally:
        path = os.path.join(output, "rmii-batch-preparation.json")
        with open(path, "wb") as stream:
            stream.write((json.dumps(record, indent=2) + "\n").encode("utf-8"))
    return record
