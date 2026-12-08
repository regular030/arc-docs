"""Fresh06:20 native import/recovery; exact observed two-model CN4 delta.

prepare(oApp, uploaded_compatible_archive, NEW_runs_n8_directory).
No solver/material/copper/model changes. The physical CN4 connector is natively split
into exactly two observed virtual RLCs; both are recorded and PRESERVED,
never accepted as real capacitors or silently disabled. Original197 model
references must remain, with no other new/missing/artificial reference.
"""

import base64
import hashlib
import json
import os
import zlib

ARCHIVE_SHA256 = "6920e9b7be7e41270a6d9533a9099d8d34348af8b5977a625f8311496567860d"
ARCHIVE_BYTES = 523346
RAW_SHA256 = "851a95eac50d6ab306f46425decf77a25b8af09b8cec050b2f2b4ba4423fcc36"
CAD_SHA256 = "f84e8a52c14a9add6e0285a0df9fe0bc752b6df9d4b67700e283fe409293096b"
BASE_SHA256 = "bda6e749d67078f9015b5a6193025bc1651ffa62e4eeb73d6d1a0fcb799f832d"
BASELINE_IMPORTED_REFS = (
    "C1",
    "C10",
    "C11",
    "C12",
    "C13",
    "C14",
    "C15",
    "C16",
    "C17",
    "C18",
    "C19",
    "C2",
    "C20",
    "C21",
    "C22",
    "C23",
    "C24",
    "C25",
    "C26",
    "C27",
    "C28",
    "C29",
    "C3",
    "C30",
    "C31",
    "C32",
    "C33",
    "C34",
    "C35",
    "C36",
    "C37",
    "C38",
    "C39",
    "C4",
    "C40",
    "C41",
    "C42",
    "C43",
    "C44",
    "C45",
    "C46",
    "C47",
    "C48",
    "C49",
    "C5",
    "C50",
    "C51",
    "C52",
    "C53",
    "C54",
    "C55",
    "C56",
    "C57",
    "C58",
    "C59",
    "C6",
    "C60",
    "C61",
    "C62",
    "C63",
    "C64",
    "C65",
    "C66",
    "C67",
    "C68",
    "C69",
    "C7",
    "C70",
    "C71",
    "C72",
    "C73",
    "C74",
    "C75",
    "C76",
    "C77",
    "C78",
    "C79",
    "C8",
    "C80",
    "C81",
    "C82",
    "C83",
    "C84",
    "C85",
    "C86",
    "C87",
    "C88",
    "C9",
    "CN1",
    "CN2",
    "CN3",
    "L1",
    "L2",
    "L3",
    "R1",
    "R10",
    "R11",
    "R12",
    "R13",
    "R14",
    "R15",
    "R16",
    "R17",
    "R18",
    "R19",
    "R2",
    "R20",
    "R21",
    "R22",
    "R23",
    "R24",
    "R25",
    "R26",
    "R27",
    "R28",
    "R29",
    "R3",
    "R30",
    "R31",
    "R32",
    "R33",
    "R34",
    "R35",
    "R36",
    "R37",
    "R38",
    "R39",
    "R4",
    "R40",
    "R41",
    "R42",
    "R43",
    "R44",
    "R45",
    "R46",
    "R47",
    "R48",
    "R49",
    "R5",
    "R50",
    "R51",
    "R52",
    "R53",
    "R54",
    "R55",
    "R56",
    "R57",
    "R58",
    "R59",
    "R6",
    "R60",
    "R61",
    "R62",
    "R63",
    "R64",
    "R65",
    "R66",
    "R67",
    "R68",
    "R69",
    "R7",
    "R70",
    "R71",
    "R72",
    "R73",
    "R74",
    "R75",
    "R76",
    "R77",
    "R78",
    "R79",
    "R8",
    "R80",
    "R81",
    "R82",
    "R83",
    "R84",
    "R85",
    "R86",
    "R87",
    "R88",
    "R89",
    "R9",
    "R90",
    "R91",
    "R92",
    "R93",
    "R94",
    "RJ1",
    "U10_0",
    "U10_1",
    "U10_2",
    "U10_3",
    "U10_4",
    "U10_5",
    "U10_6",
    "U10_7",
)
BASE_COMPRESSED = (
    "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"
    "D/NEpLY="
)


def require(value, message):
    if not value:
        raise RuntimeError(message)


def execute(source, namespace):
    exec(compile(source, "frozen_siwave_import_dec8_bda6e749.py", "exec"), namespace)


def _load():
    data = zlib.decompress(base64.b64decode(BASE_COMPRESSED))
    require(hashlib.sha256(data).hexdigest() == BASE_SHA256, "Reviewed importer bytes differ")
    namespace = {"__name__": "arc_0620_hash_pinned_importer"}
    execute(data, namespace)
    namespace.update(
        ARCHIVE_SHA256=ARCHIVE_SHA256,
        ARCHIVE_BYTES=ARCHIVE_BYTES,
        RAW_SHA256=RAW_SHA256,
        CAD_SHA256=CAD_SHA256,
    )
    return namespace


NATIVE_CN4_RLC_IDENTITIES = (
    "SM02B-SRSS-TB(LF)(SN) CN4_0",
    "SM02B-SRSS-TB(LF)(SN) CN4_1",
)
NATIVE_CN4_RLC_REFS = set(["CN4_0", "CN4_1"])

BASE = _load()
ORIGINAL_INSPECT = BASE["inspect"]
EXPECTED_NETS = BASE["EXPECTED_NETS"]
EXPECTED_PINS = BASE["EXPECTED_PINS"]
STACKUP = BASE["STACKUP"]


class OriginalModelsView(object):
    """Read-only compatibility view; only two checked virtual CN4 models omitted."""

    def __init__(self, doc):
        self.doc = doc

    def __getattr__(self, name):
        return getattr(self.doc, name)

    def ScrGetActiveComponentList(self, category):
        actual = self.doc.ScrGetActiveComponentList(category)
        if category != "RLC":
            return actual
        return [x for x in actual if str(x).rsplit(None, 1)[-1] not in NATIVE_CN4_RLC_REFS]


def inspect(doc):
    entries = sorted(str(x) for x in doc.ScrGetActiveComponentList("RLC"))
    refs = [x.rsplit(None, 1)[-1] for x in entries]
    require(
        len(refs) == len(set(refs)) and all(" " in x for x in entries),
        "Ambiguous imported model identity",
    )
    require(
        set(refs) == set(BASELINE_IMPORTED_REFS) | NATIVE_CN4_RLC_REFS,
        "Fresh model census is not exact prior197 plus observed CN4_0/CN4_1",
    )
    require(len(entries) == 199, "Fresh model count must be actual199")
    extras = sorted(x for x in entries if x.rsplit(None, 1)[-1] in NATIVE_CN4_RLC_REFS)
    require(
        extras == list(NATIVE_CN4_RLC_IDENTITIES), "CN4 native virtual model identities differ"
    )
    cn4 = []
    for net, pin in (("GND", "1"), ("LOGIC_5V", "2")):
        pins, parts, references = [], [], []
        require(
            BASE["boolean"](doc.ScrGetPinsOnNet(net, "ANY", "CN4", pins, parts, references)),
            "Cannot inspect physical new CN4",
        )
        require(len(pins) == len(parts) == len(references), "CN4 pin arrays differ")
        found = [
            (str(p), str(v), str(r))
            for p, v, r in zip(pins, parts, references)
            if str(r) == "CN4" and str(p) == pin
        ]
        require(len(found) == 1 and found[0][1], "Wrong physical new CN4 pad")
        cn4.append({"component": "CN4", "pin": pin, "net": net, "part": found[0][1]})
    result = ORIGINAL_INSPECT(OriginalModelsView(doc))
    result["active_circuit_elements"]["RLC"] = entries
    result["fresh_original_RLC_count"] = len(entries)
    result["new_physical_connector_CN4"] = {
        "pins": cn4,
        "imported_RLC_present": True,
        "imported_RLC_identities": extras,
        "native_model_refs_are_not_CAD_component_renames": True,
        "numeric_or_component_model_qualification": False,
        "model_was_disabled_or_changed": False,
    }
    return result


BASE["inspect"] = inspect


def prepare(app, archive_file, output_dir):
    result = BASE["prepare"](app, archive_file, output_dir)
    # Historical orphan-via coordinates are not a statement about new copper.
    result.pop("known_orphan_clock_via_mm", None)
    result.pop("clock_terminal_contact_audit", None)
    result.update(
        status="PRISTINE_0620_IMPORT_VERIFIED_NO_SOLVE",
        source_revision="2026-12-08 06:20 export",
        previous_native_source_hash_reused=False,
        additional_CN4_model_numeric_qualification=False,
        required_next_checks=[
            "Properly close/reopen this saved pristine copy before final connectivity readback",
            "Preserve source; prepare separate preliminary-dielectric MDI diagnostic",
            "Numeric RMII RLCs and any connector artifacts require fresh CE readback "
            "before circuit extraction",
        ],
    )
    path = os.path.join(str(output_dir), "dec8-import-readiness.json")
    with open(path, "w") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(
        "FRESH0620_PRISTINE_SOURCE_READY "
        + result["project"]
        + " SHA256 "
        + result["source_sha256"]
    )
    return result


def recover_loaded(app, archive_file, new_output_dir):
    """Recover ONLY actual already-loaded pcb; never call ImportOdb again.

    The failed n846a7ee7b3113 attempt remains untouched. Fresh native source hash
    is measured only after this NEW SaveAs and complete unchanged readback.
    """
    archive = os.path.abspath(os.path.normpath(archive_file))
    output = BASE["canonical"](new_output_dir)
    require(
        os.path.isfile(archive)
        and os.path.getsize(archive) == ARCHIVE_BYTES
        and BASE["digest"](archive) == ARCHIVE_SHA256,
        "Wrong fresh compatibility archive",
    )
    require(
        not os.path.exists(output) and os.path.isdir(os.path.dirname(output)),
        "Recovery requires a NEW existing-runs child",
    )
    require(
        os.path.basename(os.path.dirname(output)).lower() == "runs"
        and BASE["re"].match(r"^n8[0-9a-f]{12}$", os.path.basename(output))
        and os.path.basename(output) != "n846a7ee7b3113",
        "Wrong fresh recovery directory",
    )
    doc = app.GetActiveProject()
    require(
        doc is not None and str(doc.GetName()) == "pcb", "Only current unsaved pcb import allowed"
    )
    directory = str(doc.GetFileDir()).replace(chr(92), "/").rstrip("/")
    require(
        directory.lower() == "//tsclient/remote desktop virtual drive/uploads",
        "Only actual observed uploaded-archive import location allowed",
    )
    before = inspect(doc)
    os.mkdir(output)
    require(
        BASE["boolean"](doc.ScrSaveProjectAs(os.path.join(output, "p"))),
        "Fresh recovery SaveAs failed",
    )
    require(
        BASE["canonical"](str(doc.GetFileDir())) == output
        and str(doc.GetName()) in ("p", "p.siw"),
        "Fresh recovery saved-project identity differs",
    )
    require(inspect(doc) == before, "Fresh recovery changed source readbacks")
    project = os.path.join(output, "p.siw")
    require(
        os.path.isfile(project) and BASE["digest"](archive) == ARCHIVE_SHA256,
        "Fresh project missing or source archive changed",
    )
    record = {
        "status": "PRISTINE_0620_IMPORT_VERIFIED_NO_SOLVE",
        "source_revision": "2026-12-08 06:20 export",
        "input_odb_sha256": RAW_SHA256,
        "cad_sha256": CAD_SHA256,
        "actual_import_archive_sha256": ARCHIVE_SHA256,
        "project": project,
        "source_sha256": BASE["digest"](project),
        "source_snapshot": before,
        "reimport_called": False,
        "material_qualified": False,
        "geometry_changed": False,
        "solver_started": False,
        "series_resistor_numeric_readback_verified": False,
        "additional_CN4_model_numeric_qualification": False,
        "failed_prior_attempt_directory_not_reused": True,
        "prior_native_models_opened_or_saved_by_recovery": False,
        "previous_native_source_hash_reused": False,
        "board_pass": False,
        "required_next_checks": [
            "Proper close/reopen and current MDI connectivity readback",
            "Separate material-qualified scan derivative; preserve every original RLC",
            "Fresh numeric and connector-artifact CE qualification "
            "before digital circuit extraction",
        ],
    }
    with open(os.path.join(output, "dec8-import-readiness.json"), "w") as stream:
        json.dump(record, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print("FRESH0620_RECOVERED " + project + " SHA256 " + record["source_sha256"])
    return record
