"""Prepare a NEW Dec8 physical RMII source with nine numeric resistor models.

Native IronPython2.7: native_main(oApp, config). Required source_file,
source_sha256, output_dir, import_helper_file. The pinned importer is loaded as
read-only definitions; ImportOdb is NEVER called here. No solver/geometry edits.
Physical resistor footprints stay in the channel exactly once: each imported
circuit model is disabled and one explicit numeric ideal R uses its SAME pads.
Do not add another series R in AEDT after this physical channel is extracted.
A native CE numeric readback and SIwizard/IBIS GUI review are still mandatory.
"""

import hashlib
import json
import os
import re

IMPORT_HELPER_SHA256 = "bda6e749d67078f9015b5a6193025bc1651ffa62e4eeb73d6d1a0fcb799f832d"
FIXES = (
    ("R21", "0603WAF330JT5E_1", 33.0, "ETH_REF_CLK", "$9N2035"),
    ("R30", "0603WAF100JT5E_1", 10.0, "$9N2975", "ETH_RXD1"),
    ("R31", "0603WAF100JT5E_1", 10.0, "$9N3022", "ETH_RXD0"),
    ("R32", "0603WAF100JT5E_1", 10.0, "$9N3119", "ETH_CRS_DV"),
    ("R82", "0603WAF680JT5E", 68.0, "ETH_TXD1", "$9N3124"),
    ("R91", "0603WAF680JT5E", 68.0, "ETH_TXD0", "$9N3127"),
    ("R92", "0603WAF680JT5E", 68.0, "ETH_MDC", "$9N3129"),
    ("R93", "0603WAF680JT5E", 68.0, "$9N685", "ETH_MDIO"),
    ("R94", "0603WAF470JT5E", 47.0, "ETH_TX_EN", "$9N3132"),
)
POWER_GROUND = (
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
DK = {"AIR": 1.0, "3313": 4.1, "2116": 4.16, "CORE": 4.41}


def require(value, message):
    if not value:
        raise RuntimeError(message)


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.sha256(stream.read()).hexdigest()


def canonical(path):
    return os.path.normcase(os.path.realpath(os.path.abspath(path)))


def execute_source(source, path, namespace):
    exec(compile(source, path, "exec"), namespace)


def load_helper(path):
    require(digest(path) == IMPORT_HELPER_SHA256, "Reviewed Dec8 importer helper differs")
    namespace = {"__name__": "arc_dec8_import_definitions_only"}
    with open(path, "rb") as stream:
        execute_source(stream.read(), path, namespace)
    return namespace


def zero(code):
    require(
        type(code).__name__ in ("int", "long", "Int16", "Int32", "Int64") and int(code) == 0,
        "Unexpected native circuit API result",
    )


def active(doc, category):
    rows = sorted(str(x) for x in doc.ScrGetActiveComponentList(category))
    require(len(rows) == len(set(rows)), "Duplicate circuit identity")
    return rows


def terminals(doc, ref, text):
    p, n = text(), text()
    zero(doc.ScrGetCktElemTerminalNetNames(ref, "res", p, n))
    return str(p), str(n)


def facts_from_snapshot(doc, snapshot, text):
    facts = []
    for ref, part, resistance, pnet, nnet in FIXES:
        require(
            part + " " + ref in snapshot["active_circuit_elements"]["RLC"],
            "Original part/ref differs: " + ref,
        )
        require(
            terminals(doc, ref, text) == (pnet, nnet),
            "Original terminal-net order differs: " + ref,
        )
        ends = []
        for net, pin in ((pnet, "2"), (nnet, "1")):
            rows = [
                r
                for r in snapshot["rmii_endpoints"][net]
                if r["reference"] == ref and r["pin"] == pin
            ]
            require(
                len(rows) == 1 and rows[0]["part"] == part, "Original pad/part differs: " + ref
            )
            ends.append(dict(rows[0], net=net))
        facts.append(
            {
                "original_ref": ref,
                "original_part": part,
                "requested_resistance_ohm": resistance,
                "positive": ends[0],
                "negative": ends[1],
                "new_ref": "ARC_DEC8_" + ref,
                "new_part": "ARC_DEC8_VALUE_" + ref,
            }
        )
    return facts


def immutable(doc, helper):
    result = {}
    result["nets"] = sorted(str(x) for x in doc.ScrGetNetNameList())
    result["layers"] = [
        (
            n,
            float(doc.ScrGetLayerThickness(n)),
            str(doc.ScrGetLayerMaterial(n)),
            str(doc.ScrGetMetalLayerFillerMaterial(n))
            if not n.startswith("dielectric_") and not n.endswith("_solder_mask_layer")
            else None,
        )
        for n, _, _ in helper["STACKUP"]
    ]
    result["pg"] = sorted(str(x) for x in doc.ScrGetPwrGndNetNameList())
    result["selected"] = sorted(
        n for n in result["nets"] if helper["boolean"](doc.ScrNetIsSelected(n))
    )
    endpoints = {}
    for net in sorted(helper["EXPECTED_PINS"]):
        pins, parts, refs = [], [], []
        require(
            helper["boolean"](doc.ScrGetPinsOnNet(net, "ANY", "", pins, parts, refs)),
            "Pin readback failed",
        )
        require(len(pins) == len(parts) == len(refs), "Misaligned pin arrays")
        rows = sorted((str(r), str(p), str(v)) for p, v, r in zip(pins, parts, refs))
        require(
            [(r, p) for r, p, _ in rows] == helper["EXPECTED_PINS"][net],
            "Physical endpoint map changed",
        )
        endpoints[net] = rows
    result["endpoints"] = endpoints
    result["flags"] = dict(
        (n, helper["boolean"](doc.ScrNetIsDisjoint(n))) for n in sorted(helper["EXPECTED_PINS"])
    )
    return result


def prepare(app, config, text):
    helper = load_helper(config["import_helper_file"])
    source, output = canonical(config["source_file"]), canonical(config["output_dir"])
    require(
        re.search(r"[/\\]runs[/\\]n8[0-9a-f]{12}[/\\]p\.siw$", source),
        "Source must be a fresh Dec8 n8 project",
    )
    require(
        re.match(r"^[0-9a-f]{64}$", config["source_sha256"])
        and digest(source) == config["source_sha256"],
        "Pristine source hash differs",
    )
    require(
        os.path.dirname(output) == os.path.dirname(os.path.dirname(source))
        and re.match(r"^r8[0-9a-f]{12}$", os.path.basename(output)),
        "Use a new sibling runs/r8<12hex>",
    )
    require(not os.path.exists(output), "Refuse an existing derivative")
    doc = app.GetActiveProject()
    require(
        doc is not None
        and canonical(str(doc.GetFileDir())) == os.path.dirname(source)
        and str(doc.GetName()) in ("p", "p.siw"),
        "Wrong active pristine source",
    )
    before = helper["inspect"](doc)
    flags = before["rmii_disjoint_flags"]
    require(
        not any(v for n, v in flags.items() if n != "ETH_REF_CLK"),
        "Unexpected disjoint physical RMII net; investigate rather than heal",
    )
    facts = facts_from_snapshot(doc, before, text)
    selected_before = dict(
        (n, helper["boolean"](doc.ScrNetIsSelected(n))) for n in before["net_names"]
    )
    os.mkdir(output)
    record = {
        "status": "NOT_RUN",
        "source_sha256": config["source_sha256"],
        "source_raw_odb_sha256": helper["RAW_SHA256"],
        "source_compat_sha256": helper["ARCHIVE_SHA256"],
        "source_snapshot": before,
        "corrections": facts,
        "solver_started": False,
        "board_pass": False,
        "numeric_resistance_readback_verified": False,
        "geometry_healed": False,
        "physical_series_resistors_in_extraction": True,
        "add_extra_series_resistance_after_extraction": False,
    }

    def checkpoint(stage):
        record["stage"] = stage
        with open(os.path.join(output, "rmii-dec8-preparation.json"), "w") as stream:
            json.dump(record, stream, indent=2, sort_keys=True)
            stream.write("\n")
        print("Dec8 RMII preparation: " + stage)

    checkpoint("SOURCE_AND_NINE_PHYSICAL_SERIES_RESISTORS_VERIFIED")
    try:
        require(
            helper["boolean"](doc.ScrSaveProjectAs(os.path.join(output, "p"))), "Save As failed"
        )
        require(
            canonical(str(doc.GetFileDir())) == output and str(doc.GetName()) in ("p", "p.siw"),
            "Save As destination differs",
        )
        require(helper["inspect"](doc) == before, "Copied pristine readbacks changed")
        checkpoint("ISOLATED_DERIVATIVE_SAVED")
        prefix = "ARC_DEC8_RMII_" + hashlib.sha256(output.encode("utf-8")).hexdigest()[:10]
        materials = dict((key, prefix + "_" + key) for key in DK)
        for key in sorted(DK):
            zero(doc.ScrAddMaterial("dielectric", materials[key], DK[key], 0.0))
        for name, _, key in helper["STACKUP"]:
            if name.startswith("dielectric_") or name.endswith("_solder_mask_layer"):
                require(
                    helper["boolean"](doc.ScrSetLayerMaterial(name, materials[key])),
                    "Material assignment failed",
                )
                require(
                    str(doc.ScrGetLayerMaterial(name)) == materials[key],
                    "Material readback differs",
                )
            else:
                require(
                    helper["boolean"](doc.ScrSetMetalLayerFillerMaterial(name, materials[key])),
                    "Filler assignment failed",
                )
                require(
                    str(doc.ScrGetMetalLayerFillerMaterial(name)) == materials[key],
                    "Filler readback differs",
                )
                old = next(r for r in before["layers"] if r["name"] == name)
                require(
                    str(doc.ScrGetLayerMaterial(name)) == old["material"],
                    "Conductor material changed",
                )
        require(
            helper["boolean"](doc.ScrSetPowerGroundNets(list(POWER_GROUND), False)),
            "Power-ground assignment failed",
        )
        require(
            set(str(n) for n in doc.ScrGetPwrGndNetNameList()) == set(POWER_GROUND),
            "Power-ground readback differs",
        )
        for net in before["net_names"]:
            wanted = net in helper["EXPECTED_PINS"]
            if selected_before[net] != wanted:
                require(doc.ScrNetSetSelected(net, wanted) is None, "Selection setter differs")
        require(doc.ScrSetUniformTemperature("20cel") is None, "Temperature setter differs")
        require(doc.ScrSetNumCpusToUse(4) is None, "CPU setter differs")
        require(
            helper["boolean"](doc.ScrSetHpcLicenseType("workgroup")), "Workgroup setting failed"
        )
        require(
            helper["boolean"](doc.ScrSetSIwaveSolverMemLimit(75, "%")), "Memory setting failed"
        )
        configured = immutable(doc, helper)
        require(
            set(configured["selected"]) == set(helper["EXPECTED_PINS"]), "RMII selection differs"
        )
        require(configured["flags"] == flags, "Topology flags changed")
        require(
            [(n, t) for n, t, _, _ in configured["layers"]]
            == [(r["name"], r["thickness_mm"]) for r in before["layers"]],
            "Thickness changed",
        )
        checkpoint("MATERIALS_AND_18_PHYSICAL_NET_SELECTION_PREPARED")
        for item in facts:
            zero(doc.ScrActivateCktElem(item["original_ref"], "res", False))
            p, n = item["positive"], item["negative"]
            require(
                helper["boolean"](
                    doc.ScrPlaceCircuitElement(
                        item["new_ref"],
                        item["new_part"],
                        2,
                        0,
                        p["part"],
                        p["reference"],
                        p["pin"],
                        0,
                        n["part"],
                        n["reference"],
                        n["pin"],
                        0.0,
                        0.0,
                        item["requested_resistance_ohm"],
                        0.0,
                        0.0,
                        0.0,
                    )
                ),
                "Explicit resistor placement failed",
            )
            require(
                terminals(doc, item["new_ref"], text) == (p["net"], n["net"]),
                "Replacement terminal readback differs",
            )
        expected = set(before["active_circuit_elements"]["RLC"])
        for item in facts:
            expected.remove(item["original_part"] + " " + item["original_ref"])
            expected.add(item["new_part"] + " " + item["new_ref"])
        require(
            active(doc, "RLC") == sorted(expected) and len(expected) == 197,
            "RLC census changed beyond nine exact replacements",
        )
        require(
            immutable(doc, helper) == configured,
            "Immutable physical/material/selection readbacks changed",
        )
        for category in ("Ports", "Voltage Sources", "Current Sources"):
            require(not active(doc, category), "Unexpected excitation appeared")
        doc.Save()
        require(digest(source) == config["source_sha256"], "Pristine source modified")
        record.update(
            status="REQUIRES_CE_NUMERIC_READBACK_AND_SIWIZARD_GUI_REVIEW",
            source_preserved=True,
            derivative_project=os.path.join(output, "p.siw"),
            final_active_rlcs=active(doc, "RLC"),
            immutable_snapshot=configured,
            requested_temperature_c=20,
            physical_mask_included=False,
            preliminary_materials=dict(
                (materials[k], {"dk": DK[k], "df": 0.0}) for k in materials
            ),
            known_clock_orphan_via_is_not_terminal_open=True,
            required_next_steps=[
                "Native CE numeric verification: originals OFF, nine replacements ON "
                "at33/10/10/10/68/68/68/68/47ohm; other188 unchanged",
                "SIwizard18 external IBIS pads, exact MAC/PHY models and directions, "
                "four Workgroup cores,50ps transient, physical resistors only",
                "Fresh extracted channel must contain one copy of each resistor; "
                "no additional AEDT damping sweep resistor",
            ],
        )
        checkpoint("STOP_BEFORE_NATIVE_CE_VERIFICATION_AND_EXTRACTION")
    except Exception as error:
        record.update(status="STOPPED", error_type=type(error).__name__, error=str(error))
        checkpoint("STOPPED_GUARD")
        raise
    return record


def native_main(app, config):
    from System.Text import StringBuilder

    return prepare(app, config, StringBuilder)
