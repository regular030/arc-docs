"""Disable four proven phantom connector RLCs in a NEW native Dec8 copy only.

Call native_main(oApp, config). No copper/CAD/material/selection/model-value edit,
no solver. Pins/part identities are kept; only four active-state bits are changed.
Source r8 and pristine n8 files are hash-preserved. New CE proof is mandatory.
"""

import hashlib
import json
import os
import re

PREP_SHA256 = "1f8cce7316eb081c921bb3d32ecc4d869655785814e641eed1146e1359922891"
CE_SHA256 = "4c146d535b51e56c77f3a8d045185f1d07ebf1b3a7c1dd1c3d2c7c267a0502a3"
PRISTINE_SHA256 = "263d32840610dd203f5e58adf4721f54d8bb9844bc1dae8b66a1e48d2973ec0b"
ARTIFACTS = (
    ("CN1", "B8B-XH-A(LF)(SN)", "cap", 1e-9, "GND", "LOGIC_3V3", "1", "2"),
    ("CN2", "B8B-XH-A(LF)(SN)", "cap", 1e-9, "GND", "LOGIC_3V3", "1", "2"),
    ("CN3", "ZX-XH2.54-4PZZ", "cap", 1e-9, "GND", "DUMMY", "1", "2"),
    ("RJ1", "RC00234", "res", 50.0, "KETH_TX_P", "ETH_SHIELD", "1", "11"),
)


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
        type(value).__name__ in ("bool", "Boolean", "int", "long", "Int16", "Int32")
        and int(value) in (0, 1),
        "Unexpected native Boolean",
    )
    return bool(value)


def zero(value):
    require(
        type(value).__name__ in ("int", "long", "Int16", "Int32", "Int64") and int(value) == 0,
        "Native circuit operation failed",
    )


def terminals(doc, reference, kind, text):
    p, n = text(), text()
    zero(doc.ScrGetCktElemTerminalNetNames(reference, kind, p, n))
    return str(p), str(n)


def active(doc):
    result = sorted(str(x) for x in doc.ScrGetActiveComponentList("RLC"))
    require(len(result) == len(set(result)), "Duplicate active identity")
    return result


def snapshot(doc, prep):
    names = sorted(str(n) for n in doc.ScrGetNetNameList())
    require(
        names == sorted(prep["source_snapshot"]["net_names"]) and len(names) == 214,
        "Wrong214-net geometry",
    )
    require(str(doc.ScrGetLayoutLengthUnit()).lower() == "mm", "Wrong length unit")
    layer_names = [str(n) for n in doc.ScrGetLayerNameList()]
    require(
        len(layer_names) == 13
        and set(layer_names) == set(r[0] for r in prep["immutable_snapshot"]["layers"]),
        "Physical layers differ",
    )
    layers = []
    for name, old_t, old_mat, old_fill in prep["immutable_snapshot"]["layers"]:
        t = float(doc.ScrGetLayerThickness(name))
        material = str(doc.ScrGetLayerMaterial(name))
        filler = str(doc.ScrGetMetalLayerFillerMaterial(name)) if old_fill is not None else None
        require(
            abs(t - old_t) < 1e-12 and material == old_mat and filler == old_fill,
            "Physical/material layer differs",
        )
        layers.append([name, t, material, filler])
    pg = sorted(str(n) for n in doc.ScrGetPwrGndNetNameList())
    require(pg == prep["immutable_snapshot"]["pg"], "Power/ground changed")
    selected = sorted(n for n in names if boolean(doc.ScrNetIsSelected(n)))
    require(
        selected == prep["immutable_snapshot"]["selected"],
        "Selection differs from verified r8 source",
    )
    endpoints = {}
    for net, expected in prep["immutable_snapshot"]["endpoints"].items():
        pins, parts, refs = [], [], []
        require(
            boolean(doc.ScrGetPinsOnNet(net, "ANY", "", pins, parts, refs)),
            "Signal endpoint query failed",
        )
        require(len(pins) == len(parts) == len(refs), "Misaligned arrays")
        rows = sorted([str(r), str(p), str(v)] for p, v, r in zip(pins, parts, refs))
        require(rows == expected, "Signal physical endpoints changed")
        require(not boolean(doc.ScrNetIsDisjoint(net)), "Reopen/investigate native disjoint state")
        endpoints[net] = rows
    return {
        "nets": names,
        "layers": layers,
        "pg": pg,
        "selected": selected,
        "endpoints": endpoints,
    }


def prepare(app, config, text):
    source = canonical(config["source_file"])
    output = canonical(config["output_dir"])
    require(
        re.search(r"[/\\]runs[/\\]r8d907be318aa5[/\\]p\.siw$", source),
        "Only actual prepared r8 source allowed",
    )
    require(
        re.match(r"^[0-9a-f]{64}$", config["source_sha256"])
        and digest(source) == config["source_sha256"],
        "Source native file hash differs",
    )
    require(
        os.path.dirname(output) == os.path.dirname(os.path.dirname(source))
        and re.match(r"^r8[0-9a-f]{12}$", os.path.basename(output))
        and not os.path.exists(output),
        "Use new sibling r8 directory",
    )
    require(
        digest(config["preparation_file"]) == PREP_SHA256
        and digest(config["corrected_ce_file"]) == CE_SHA256,
        "Qualified prior preparation/CE changed",
    )
    with open(config["preparation_file"], "rb") as stream:
        prep = json.loads(stream.read().decode("utf-8-sig"))
    require(
        prep["status"] == "REQUIRES_CE_NUMERIC_READBACK_AND_SIWIZARD_GUI_REVIEW"
        and prep["source_sha256"] == PRISTINE_SHA256
        and prep["source_preserved"] is True
        and prep["solver_started"] is False,
        "Wrong precursor model",
    )
    pristine = os.path.join(os.path.dirname(os.path.dirname(source)), "n8fabec480bf3c", "p.siw")
    require(digest(pristine) == PRISTINE_SHA256, "Original n8 source changed")
    doc = app.GetActiveProject()
    require(
        doc is not None
        and canonical(str(doc.GetFileDir())) == os.path.dirname(source)
        and str(doc.GetName()) in ("p", "p.siw"),
        "Wrong active prepared source",
    )
    before_active = active(doc)
    require(
        before_active == prep["final_active_rlcs"] and len(before_active) == 197,
        "Expected exact197 active precursors",
    )
    for category in ("Ports", "Voltage Sources", "Current Sources"):
        require(not list(doc.ScrGetActiveComponentList(category)), "Unexpected excitation")
    for ref, part, kind, value, pnet, nnet, ppin, npin in ARTIFACTS:
        require(
            part + " " + ref in before_active, "Artifact part/ref does not match exact native CE"
        )
        require(terminals(doc, ref, kind, text) == (pnet, nnet), "Artifact terminal nets differ")
        for net, pin in ((pnet, ppin), (nnet, npin)):
            pins, parts, refs = [], [], []
            require(
                boolean(doc.ScrGetPinsOnNet(net, part, ref, pins, parts, refs)),
                "Artifact physical pad query failed",
            )
            require(len(pins) == len(parts) == len(refs), "Misaligned artifact arrays")
            require(
                sum(
                    str(p) == pin and str(v) == part and str(r) == ref
                    for p, v, r in zip(pins, parts, refs)
                )
                == 1,
                "Artifact physical pad missing",
            )
    before = snapshot(doc, prep)
    print("DEC8_CONNECTOR_ARTIFACTS_AND_PRECURSOR_VERIFIED")
    os.mkdir(output)
    require(boolean(doc.ScrSaveProjectAs(os.path.join(output, "p"))), "Isolated Save As failed")
    require(
        canonical(str(doc.GetFileDir())) == output and str(doc.GetName()) in ("p", "p.siw"),
        "Wrong Save As target",
    )
    require(
        snapshot(doc, prep) == before and active(doc) == before_active, "Copied precursor changed"
    )
    for ref, part, kind, value, pnet, nnet, ppin, npin in ARTIFACTS:
        zero(doc.ScrActivateCktElem(ref, kind, False))
    expected = sorted(
        set(before_active) - set(part + " " + ref for ref, part, _, _, _, _, _, _ in ARTIFACTS)
    )
    require(
        len(expected) == 193 and active(doc) == expected,
        "Active set changed beyond four exact artifacts",
    )
    require(snapshot(doc, prep) == before, "Copper/material/selection/endpoint readbacks changed")
    for category in ("Ports", "Voltage Sources", "Current Sources"):
        require(
            not list(doc.ScrGetActiveComponentList(category)), "Unexpected excitation appeared"
        )
    doc.Save()
    require(
        digest(source) == config["source_sha256"] and digest(pristine) == PRISTINE_SHA256,
        "Original sources changed",
    )
    record = {
        "status": "CONNECTOR_ARTIFACT_MODELS_DISABLED_REQUIRES_193_ACTIVE_CE_READBACK",
        "source_native_sha256": config["source_sha256"],
        "pristine_native_sha256": PRISTINE_SHA256,
        "source_preparation_sha256": PREP_SHA256,
        "source_ce_sha256": CE_SHA256,
        "derivative_project": os.path.join(output, "p.siw"),
        "derivative_sha256": digest(os.path.join(output, "p.siw")),
        "source_files_preserved": True,
        "geometry_changed": False,
        "material_changed": False,
        "selection_changed": False,
        "solver_started": False,
        "board_pass": False,
        "numeric_readback_verified_after_cleanup": False,
        "active_rlc_count": 193,
        "disabled_artifacts": [
            {
                "reference": r,
                "part": p,
                "kind": k,
                "declared_value": v,
                "positive_net": pn,
                "negative_net": nn,
                "positive_pin": pi,
                "negative_pin": ni,
            }
            for r, p, k, v, pn, nn, pi, ni in ARTIFACTS
        ],
        "before_active_rlcs": before_active,
        "after_active_rlcs": expected,
        "immutable_snapshot": before,
        "value_verification_scope": "Prior independent CE hash only; new numeric export still required",
    }
    with open(os.path.join(output, "rmii-dec8-connector-cleanup.json"), "w") as stream:
        json.dump(record, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print("DEC8_CONNECTOR_CLEANUP_PREPARED_193_ACTIVE_REQUIRES_CE " + record["derivative_project"])
    return record


def native_main(app, config):
    from System.Text import StringBuilder

    return prepare(app, config, StringBuilder)
