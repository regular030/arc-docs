"""Prepare four value-qualified RMII resistors in a NEW native derivative only.

IronPython2.7. No solver, copper edit, archive rewrite, or CAD change. The reviewed
RMII preparer creates the copy/materials/13-net setup from pristine n688 first.
Exact references R21/R30/R31/R32 are then replaced by explicit ideal resistors.
STOP: manual native CE export/numeric verification and GUI review are mandatory.

Required config keys: source_file, source_sha256, input_odb_file, output_dir,
rmii_helper_file. Call native_main(oApp, config) in SIwave2026R1.
"""

import hashlib
import json
import os
import re

RUNS = "C:/Users/kunshpreetbaweja/arc/arc-docs/hardware/motherboard/simulation/runs"
SOURCE_FILE = RUNS + "/n688a79830e79/p.siw"
SOURCE_SHA256 = "202ab97cb197e67f6575567d67aea4c8a000f2cea9d08466aa55e2f8c7a13314"
HELPER_SHA256 = "03721a66adb39d30167297b189360f89af68ca6a81d0a0398a7c235138d6a455"
FIXES = (
    ("R21", "0603WAF330JT5E_1", 33.0, "ETH_REF_CLK", "$9N2035"),
    ("R30", "0603WAF100JT5E_1", 10.0, "$9N2975", "ETH_RXD1"),
    ("R31", "0603WAF100JT5E_1", 10.0, "$9N3022", "ETH_RXD0"),
    ("R32", "0603WAF100JT5E_1", 10.0, "$9N3119", "ETH_CRS_DV"),
)
INTEGER_TYPES = ("int", "long", "Int16", "Int32", "Int64", "UInt16", "UInt32")


def require(value, message):
    if not value:
        raise RuntimeError(message)


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.sha256(stream.read()).hexdigest()


def canonical(path):
    return os.path.normcase(os.path.realpath(os.path.abspath(path)))


def execute_source(source, filename, namespace):
    # Module-level executor avoids IronPython2.7 exec-in-a-closure restrictions.
    exec(compile(source, filename, "exec"), namespace)


def load_helper(path):
    with open(path, "rb") as stream:
        source = stream.read()
    require(hashlib.sha256(source).hexdigest() == HELPER_SHA256, "RMII preparer hash differs")
    helper = {"__name__": "arc_reviewed_rmii_preparer"}
    execute_source(source, path, helper)
    return helper


def zero(code):
    require(
        type(code).__name__ in INTEGER_TYPES and int(code) == 0,
        "Native circuit API failed or returned an unexpected type",
    )


def terminals(doc, reference, make_text):
    positive, negative = make_text(), make_text()
    zero(doc.ScrGetCktElemTerminalNetNames(reference, "res", positive, negative))
    return str(positive), str(negative)


def active(doc, category):
    entries = [str(x) for x in doc.ScrGetActiveComponentList(category)]
    require(len(entries) == len(set(entries)), "Duplicate active circuit identity")
    return sorted(entries)


def endpoint(doc, helper, ref, pin, net, expected_part):
    rows = helper["pins_on_net"](doc, net)
    matches = [row for row in rows if row[0] == ref and row[1] == pin]
    require(matches == [(ref, pin, expected_part)], "Unexpected original resistor pad identity")
    return {"reference": ref, "pin": pin, "part": expected_part, "net": net}


def immutable_snapshot(doc, helper):
    """Read identity/material/selection evidence; this is not a copper-area checksum."""
    names = [str(x) for x in doc.ScrGetNetNameList()]
    require(len(names) == len(set(names)) == 209, "Net inventory changed")
    selected = sorted(n for n in names if helper["boolean"](doc.ScrNetIsSelected(n)))
    require(set(selected) == set(helper["EXPECTED_NET_PINS"]), "RMII selection changed")
    endpoints = {}
    for net, expected in helper["EXPECTED_NET_PINS"].items():
        rows = helper["pins_on_net"](doc, net)
        require(set((ref, pin) for ref, pin, _ in rows) == expected, "RMII endpoint map changed")
        require(not helper["boolean"](doc.ScrNetIsDisjoint(net)), "Disjoint RMII physical net")
        endpoints[net] = rows
    return {
        "nets": sorted(names),
        "layers": helper["layers"](doc),
        "units": str(doc.ScrGetLayoutLengthUnit()),
        "selected": selected,
        "power_ground": sorted(str(x) for x in doc.ScrGetPwrGndNetNameList()),
        "endpoints": endpoints,
    }


def prepare(app, config, make_text):
    source = canonical(config["source_file"])
    require(source == canonical(SOURCE_FILE), "Only the pinned pristine n688 source is allowed")
    require(config["source_sha256"] == SOURCE_SHA256, "Unreviewed pristine source hash")
    require(digest(source) == SOURCE_SHA256, "Pristine source changed")
    output = canonical(config["output_dir"])
    require(
        canonical(os.path.dirname(output)) == canonical(RUNS)
        and re.match(r"^rmc[0-9a-f]{12}$", os.path.basename(output)) is not None,
        "Use a new short rmc<12hex> folder directly inside the designated runs directory",
    )
    helper = load_helper(config["rmii_helper_file"])
    doc = app.GetActiveProject()
    require(doc is not None, "No active native project")
    require(
        canonical(str(doc.GetFileDir())) == canonical(os.path.dirname(source)),
        "Wrong active source directory",
    )
    require(str(doc.GetName()) in ("p", "p.siw"), "Wrong active source name")
    before_active = active(doc, "RLC")
    require(len(before_active) == 192, "Expected exactly192 imported active RLCs")
    refs = [entry.rsplit(None, 1)[-1] for entry in before_active]
    require(
        len(set(refs)) == 192 and not any(ref.startswith("ARC_") for ref in refs),
        "Unexpected imported reference identity or artificial fixture",
    )
    for category in ("Ports", "Current Sources", "Voltage Sources"):
        require(not active(doc, category), "Original source has active excitations")
    facts = []
    for ref, part, resistance, positive_net, negative_net in FIXES:
        require(part + " " + ref in before_active, "Original resistor is not uniquely active")
        require(
            terminals(doc, ref, make_text) == (positive_net, negative_net),
            "Original resistor terminal-net order differs",
        )
        positive = endpoint(doc, helper, ref, "2", positive_net, part)
        negative = endpoint(doc, helper, ref, "1", negative_net, part)
        facts.append(
            {
                "original_ref": ref,
                "original_part": part,
                "positive": positive,
                "negative": negative,
                "requested_resistance_ohm": resistance,
                "new_ref": "ARC_RMII_" + ref,
                "new_part": "ARC_VALUE_QUALIFIED_" + ref,
            }
        )
    # This reviewed function verifies209nets/13layers/all13 physical net endpoints,
    # SaveAs first, then assigns preliminary Dk/DF0 and20C. It never changes passives.
    # It also checks the source hash after preparation. No modified source is reopened.
    baseline = helper["prepare"](app, config)
    record = {
        "status": "STOPPED",
        "source_sha256": SOURCE_SHA256,
        "reviewed_rmii_preparer_sha256": HELPER_SHA256,
        "baseline_preparation_status": baseline["status"],
        "corrections": facts,
        "solver_started": False,
        "ready_for_extraction": False,
        "numeric_resistance_readback_verified": False,
        "all_other_imported_rlcs_preserved": False,
        "copper_edit_method_called": False,
        "copper_evidence_scope": (
            "SaveAs plus unchanged endpoint/layer/net readbacks; no geometric checksum API used"
        ),
        "assumptions": (
            "Four explicit ideal R values from saved CAD; zero added L/C; preliminary Dk and DF0"
        ),
        "required_next_step": (
            "Export native Circuit Element Parameters Resistors .ce and verify numeric values, "
            "originals inactive, replacements active exactly once; GUI review before extraction"
        ),
        "board_pass": False,
    }
    try:
        require(digest(source) == SOURCE_SHA256, "Pristine source changed before replacement")
        require(canonical(str(doc.GetFileDir())) == output, "Not the new RMII derivative")
        require(active(doc, "RLC") == before_active, "Reviewed preparer changed imported RLCs")
        before = immutable_snapshot(doc, helper)
        for item in facts:
            zero(doc.ScrActivateCktElem(item["original_ref"], "res", False))
            p, n = item["positive"], item["negative"]
            code = doc.ScrPlaceCircuitElement(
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
            require(helper["boolean"](code), "Explicit resistor placement failed")
            require(
                terminals(doc, item["new_ref"], make_text) == (p["net"], n["net"]),
                "Explicit resistor terminal readback differs",
            )
        after_active = active(doc, "RLC")
        expected = set(before_active)
        for item in facts:
            expected.remove(item["original_part"] + " " + item["original_ref"])
            expected.add(item["new_part"] + " " + item["new_ref"])
        require(
            set(after_active) == expected and len(after_active) == 192,
            "Active RLC census changed beyond the four exact replacements",
        )
        for category in ("Ports", "Current Sources", "Voltage Sources"):
            require(not active(doc, category), "Unexpected excitation appeared")
        require(
            immutable_snapshot(doc, helper) == before,
            "Copper identity/endpoints/materials/selection changed during replacement",
        )
        doc.Save()
        require(digest(source) == SOURCE_SHA256, "Original pristine source changed")
        record.update(
            status="REQUIRES_CE_NUMERIC_READBACK_AND_GUI_REVIEW",
            all_other_imported_rlcs_preserved=True,
            source_preserved=True,
            original_active_rlcs=before_active,
            final_active_rlcs=after_active,
            immutable_snapshot=before,
        )
    except Exception as error:
        record.update(error_type=type(error).__name__, error=str(error))
        raise
    finally:
        record["source_preserved"] = digest(source) == SOURCE_SHA256
        if not record["source_preserved"]:
            record["status"] = "STOPPED_SOURCE_CHANGED"
        with open(
            os.path.join(output, "rmii-resistor-correction-preparation.json"), "wb"
        ) as stream:
            stream.write((json.dumps(record, indent=2) + "\n").encode("utf-8"))
        require(record["source_preserved"], "Pristine source changed")
    return record


def native_main(app, config):
    from System.Text import StringBuilder

    return prepare(app, config, StringBuilder)
