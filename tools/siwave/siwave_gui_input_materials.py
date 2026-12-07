"""Material-only characterization derivative of prepared input case; NEVER solve.

Standalone IronPython2.7. Uses the previously authorized JLC reference Dk and
DF0 model. Does not set conductor material/conductivity, thickness, geometry,
model values, selection, ground references or solver mesh/refinement options.
"""

import json
import math
import re

RUNS = "C:/Users/kunshpreetbaweja/arc/arc-docs/hardware/motherboard/simulation/runs"
SOURCE_DIRECTORY = RUNS + "/b0b7a3c09f8ad"
SOURCE_FILE = SOURCE_DIRECTORY + "/p.siw"
SOURCE_REPORT = SOURCE_DIRECTORY + "/input-case-summary.json"
ORIGINAL_PRISTINE_SHA256 = "48804de46781170d25090b7949c066e79085b860163b63d7595c952cf71ebbc3"
CASE_ID = "battery_12v_cold_reference"
INVALID_IMPORTED_DIELECTRIC = "ODB_DIEL_top_solder_mask_layer"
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
NETS = {"$2N4183", "BOARD_PWR_RAW", "GND", "LV_OR_RAW", "LV_RUN_RAW", "VBAT"}
MODELS = (
    ("ARC_IN_R01", "res", "VBAT", "$2N4183"),
    ("ARC_IN_R02", "res", "$2N4183", "LV_OR_RAW"),
    ("ARC_IN_R03", "res", "LV_OR_RAW", "BOARD_PWR_RAW"),
    ("ARC_IN_R04", "res", "BOARD_PWR_RAW", "LV_RUN_RAW"),
    ("ARC_IN_SOURCE", "vsource", "VBAT", "GND"),
    ("ARC_IN_12V_INPUT", "csource", "LV_RUN_RAW", "GND"),
    ("ARC_IN_5V_INPUT", "csource", "LV_RUN_RAW", "GND"),
)
INTEGERS = ("int", "long", "Int16", "Int32", "Int64", "UInt16", "UInt32")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def native_path(path):
    return str(path).replace("/", chr(92))


def normalized(path):
    return str(path).replace(chr(92), "/").rstrip("/").lower()


def integer(value):
    require(type(value).__name__ in INTEGERS, "Expected native integer code")
    return int(value)


def boolean(value):
    require(type(value).__name__ in INTEGERS + ("bool", "Boolean"), "Expected native boolean")
    require(int(value) in (0, 1), "Invalid native boolean")
    return int(value) == 1


def ok(value):
    require(boolean(value), "Native API reported failure")


def is_dielectric(name):
    return name.startswith("dielectric_") or name.endswith("_solder_mask_layer")


def snapshot(doc, make_text):
    require(str(doc.ScrGetLayoutLengthUnit()).strip().lower() == "mm", "Expected mm layout")
    names = [str(value) for value in doc.ScrGetNetNameList()]
    require(
        len(names) == 209 and len(set(names)) == 209 and "DUMMY" in names,
        "209-net inventory differs",
    )
    selected = sorted(name for name in names if boolean(doc.ScrNetIsSelected(name)))
    pg = sorted(str(value) for value in doc.ScrGetPwrGndNetNameList())
    require(
        len(selected) == len(pg) == 6 and set(selected) == set(pg) == NETS,
        "Input-only participation/PG classification differs",
    )
    flags = {}
    for name in sorted(NETS):
        flags[name] = boolean(doc.ScrNetIsDisjoint(name))
        require(not flags[name], "Input net is disjoint: " + name)
    actual_layers = [str(value) for value in doc.ScrGetLayerNameList()]
    require(
        len(actual_layers) == 13 and set(actual_layers) == set(row[0] for row in STACK),
        "13-layer stack differs",
    )
    layers = []
    for name, expected, key in STACK:
        thickness = float(doc.ScrGetLayerThickness(name))
        require(
            not math.isnan(thickness)
            and not math.isinf(thickness)
            and abs(thickness - expected) <= 0.000005,
            "Layer thickness differs: " + name,
        )
        material = str(doc.ScrGetLayerMaterial(name))
        require(material, "Empty native layer material")
        item = {
            "name": name,
            "thickness_mm": thickness,
            "material": material,
            "reference_key": key,
        }
        if not is_dielectric(name):
            item["filler"] = str(doc.ScrGetMetalLayerFillerMaterial(name))
        layers.append(item)
    active = {}
    for category, expected in (
        ("RLC", [row[0] for row in MODELS if row[1] == "res"]),
        ("Voltage Sources", ["ARC_IN_SOURCE"]),
        ("Current Sources", ["ARC_IN_12V_INPUT", "ARC_IN_5V_INPUT"]),
        ("Ports", []),
    ):
        refs = [
            str(value).rsplit(None, 1)[-1] for value in doc.ScrGetActiveComponentList(category)
        ]
        require(
            len(refs) == len(expected) and set(refs) == set(expected),
            "Active model set differs: " + category,
        )
        active[category] = sorted(refs)
    terminals = []
    for reference, kind, positive, negative in MODELS:
        pnet, nnet = make_text(), make_text()
        require(
            integer(doc.ScrGetCktElemTerminalNetNames(reference, kind, pnet, nnet)) == 0,
            "Terminal readback failed",
        )
        require(
            (str(pnet), str(nnet)) == (positive, negative),
            "Model terminal binding differs: " + reference,
        )
        terminals.append([reference, kind, str(pnet), str(nnet)])
    return {
        "nets": sorted(names),
        "selected": selected,
        "power_ground": pg,
        "disjoint_flags": flags,
        "layers": layers,
        "active_models": active,
        "model_terminal_nets": terminals,
    }


def prepare(app, fs, make_text, stamp):
    require(re.match(r"^\d{8}T\d{13}Z$", stamp) is not None, "Invalid timestamp")
    doc = app.GetActiveProject()
    require(
        doc is not None
        and str(doc.GetName()) in ("p", "p.siw")
        and normalized(doc.GetFileDir()) == normalized(SOURCE_DIRECTORY),
        "Open prepared b0b7a3c09f8ad/p.siw before material-only preparation",
    )
    require(fs.exists(SOURCE_FILE) and fs.exists(SOURCE_REPORT), "Prepared source/report absent")
    source_hash = fs.digest(SOURCE_FILE)
    prior = fs.read_json(SOURCE_REPORT)
    require(
        prior.get("status") == "PREPARED_REQUIRES_GUI_REVIEW"
        and prior.get("case_id") == CASE_ID
        and prior.get("solve_started") is False
        and prior.get("board_pass") is False,
        "Prepared input metadata differs",
    )
    require(
        prior.get("source_provenance", {}).get("original_pristine_sha256")
        == ORIGINAL_PRISTINE_SHA256,
        "Qualified import provenance differs",
    )
    require(
        prior.get("source_preserved") is True
        and prior.get("original_pristine_source_preserved") is True,
        "Source preservation evidence absent",
    )
    before = snapshot(doc, make_text)
    require(
        all(
            row["material"] == INVALID_IMPORTED_DIELECTRIC
            for row in before["layers"]
            if is_dielectric(row["name"])
        ),
        "Expected imported zero-Dk dielectric assignment differs",
    )
    require(
        all(
            row["material"] == "copper"
            for row in before["layers"]
            if not is_dielectric(row["name"])
        ),
        "Conductor material differs; do not replace it",
    )
    key = fs.digest_text("input-materials:" + stamp)
    require(re.match(r"^[0-9a-f]{64}$", key) is not None, "Invalid derivative key")
    folder = RUNS + "/m" + key[:12]
    require(not fs.exists(folder), "Refuse existing material-derivative folder")
    fs.mkdir(folder)
    report_file = folder + "/input-material-summary.json"
    summary = {
        "status": "NOT_RUN",
        "source": SOURCE_FILE,
        "source_sha256": source_hash,
        "source_case_report": SOURCE_REPORT,
        "case_id": CASE_ID,
        "run_utc": stamp,
        "solve_started": False,
        "board_pass": False,
        "before": before,
        "source_preserved": False,
        "material_scope": (
            "Previously authorized preliminary JLC reference permittivity; dielectric "
            "loss omitted (DF0). Zero-thickness mask assigned AIR because no physical "
            "mask model is qualified. Not attenuation/material-production qualification."
        ),
        "material_model": dict(
            (
                "ARC_PRELIM_REF_" + name + "_DF0",
                {"relative_permittivity": DK[name], "loss_tangent": 0.0},
            )
            for name in DK
        ),
        "geometry_changed": False,
        "conductivity_or_conductor_material_setter_called": False,
        "loads": prior.get("current_loads"),
        "voltage_source": prior.get("voltage_source"),
        "reference_resistors": prior.get("added_reference_resistors"),
        "model_value_scope": (
            "No model value, activation, grounding or endpoint setters are called; "
            "native active sets/terminal nets checked before and after. Numeric "
            "magnitudes remain the prepared case and require GUI review before solve."
        ),
        "temperature_request_c": 100,
        "actual_temperature_and_sigma_verified": False,
        "limitations": prior.get("limitations", [])
        + [
            "Material validation correction only; fixed-current/cold-component "
            "reference remains. GUI DC mesh/options and actual100C conductor "
            "correction/convergence must be verified. The2A XH input hold remains."
        ],
    }

    def checkpoint(stage):
        summary["stage"] = stage
        fs.write(report_file, json.dumps(summary, indent=2, sort_keys=True))
        print("Input material fix: " + stage)

    checkpoint("PREPARED_SOURCE_AND_MODELS_VERIFIED")
    try:
        ok(doc.ScrSaveProjectAs(native_path(folder + "/p")))
        require(
            str(doc.GetName()) in ("p", "p.siw")
            and normalized(doc.GetFileDir()) == normalized(folder),
            "Save As did not switch to material derivative",
        )
        summary["project"] = folder + "/p.siw"
        materials = dict((name, "ARC_PRELIM_REF_" + name + "_DF0") for name in DK)
        for name in sorted(DK):
            code = integer(doc.ScrAddMaterial("dielectric", materials[name], DK[name], 0.0))
            if code == 2:
                code = integer(doc.ScrEditMaterial("dielectric", materials[name], DK[name], 0.0))
            require(code == 0, "Cannot create/edit reference material " + name)
        for name, _, ref in STACK:
            if is_dielectric(name):
                ok(doc.ScrSetLayerMaterial(name, materials[ref]))
                require(
                    str(doc.ScrGetLayerMaterial(name)) == materials[ref],
                    "Dielectric material readback failed: " + name,
                )
            else:
                ok(doc.ScrSetMetalLayerFillerMaterial(name, materials[ref]))
                require(
                    str(doc.ScrGetMetalLayerFillerMaterial(name)) == materials[ref],
                    "Metal filler readback failed: " + name,
                )
        # Official2026R1 ScrSetUniformTemperature returns None, not BOOL.
        require(
            doc.ScrSetUniformTemperature("100cel") is None,
            "Unexpected uniform-temperature return contract",
        )
        after = snapshot(doc, make_text)
        for field in (
            "nets",
            "selected",
            "power_ground",
            "disjoint_flags",
            "active_models",
            "model_terminal_nets",
        ):
            require(after[field] == before[field], "Non-material state changed: " + field)
        for old, new in zip(before["layers"], after["layers"]):
            require(
                old["name"] == new["name"] and old["thickness_mm"] == new["thickness_mm"],
                "Layer geometry changed",
            )
            if is_dielectric(old["name"]):
                require(
                    new["material"] == materials[old["reference_key"]],
                    "Unexpected dielectric material after fix",
                )
            else:
                require(
                    new["material"] == old["material"]
                    and new["filler"] == materials[old["reference_key"]],
                    "Conductor material changed or filler differs",
                )
        summary["after"] = after
        doc.Save()
        summary["status"] = "MATERIALS_PREPARED_REQUIRES_GUI_DC_REVIEW"
        checkpoint("STOPPED_BEFORE_DCIR_SOLVE")
    except Exception as error:
        summary.update(status="FAILED", error=str(error))
        raise
    finally:
        summary["source_preserved"] = fs.digest(SOURCE_FILE) == source_hash
        if not summary["source_preserved"]:
            summary.update(status="FAILED", error="Prepared source file changed")
        fs.write(report_file, json.dumps(summary, indent=2, sort_keys=True))
        require(summary["source_preserved"], "Prepared source file changed")
    return summary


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

        def read_json(self, path):
            return json.loads(str(File.ReadAllText(path)))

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
