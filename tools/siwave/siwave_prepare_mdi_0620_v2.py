"""Prepare a NEW06:20 localZdiff model, never a solver or copper repair.

native_main(oApp, config) requires the actual fresh import JSON+project hashes.
The exact reviewed MDI preparation is reused; all original214nets/13layers,
8MDI pinmaps and disjoint-false gates remain. Current82/81NC pads are checked.
CN4's two observed imported models are preserved and explicitly counted, not hidden
from the solver or accepted as a real capacitor. Only the legacy197 inventory
validation uses a read-only view omitting only CN4_0/CN4_1, checked against the fresh record.
"""

import base64
import hashlib
import json
import zlib

RAW_SHA256 = "851a95eac50d6ab306f46425decf77a25b8af09b8cec050b2f2b4ba4423fcc36"
CAD_SHA256 = "f84e8a52c14a9add6e0285a0df9fe0bc752b6df9d4b67700e283fe409293096b"
COMPAT_SHA256 = "6920e9b7be7e41270a6d9533a9099d8d34348af8b5977a625f8311496567860d"
BASE_SHA256 = "72d19bffdd7836c04fa5aebf885d6477e5da2ced180992f8cf1d9a238e8059a7"
DUMMY_SHA256 = "5bc9be9900b8ab4d85577f124248ede63538da826d9dcbd4282dab3ee2669fb2"
BASE_COMPRESSED = (
    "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"
    "v1cURzkd+xtitohoIcqJrTv5XwNVdxQ="
)


def require(value, message):
    if not value:
        raise RuntimeError(message)


def execute(source, namespace):
    exec(compile(source, "frozen_mdi_72d19bff.py", "exec"), namespace)


def load_base():
    data = zlib.decompress(base64.b64decode(BASE_COMPRESSED))
    require(hashlib.sha256(data).hexdigest() == BASE_SHA256, "Reviewed MDI source differs")
    namespace = {"__name__": "arc_fresh0620_mdi"}
    execute(data, namespace)
    namespace.update(RAW_ODB_SHA256=RAW_SHA256, COMPAT_ODB_SHA256=COMPAT_SHA256)
    return namespace


CN4_IDENTITIES = (
    "SM02B-SRSS-TB(LF)(SN) CN4_0",
    "SM02B-SRSS-TB(LF)(SN) CN4_1",
)
CN4_MODEL_REFS = set(["CN4_0", "CN4_1"])

MDI = load_base()
ORIGINAL_SNAPSHOT = MDI["source_snapshot"]


class OriginalModelsView(object):
    def __init__(self, doc):
        self.doc = doc

    def __getattr__(self, name):
        return getattr(self.doc, name)

    def ScrGetActiveComponentList(self, category):
        actual = self.doc.ScrGetActiveComponentList(category)
        return (
            [v for v in actual if str(v).rsplit(None, 1)[-1] not in CN4_MODEL_REFS]
            if category == "RLC"
            else actual
        )


def verify_dummy(doc, make_ref, fs, names):
    require("DUMMY" in names and "$NONE$" not in names, "Wrong native unassigned sentinel")
    pins, parts, refs = make_ref(), make_ref(), make_ref()
    MDI["ok_bool"](doc.ScrGetPinsOnNet("DUMMY", "ANY", "ANY", pins, parts, refs))
    p, c, r = MDI["output_values"](pins), MDI["output_values"](parts), MDI["output_values"](refs)
    require(len(p) == len(c) == len(r) == 82, "Fresh native DUMMY must contain82physical pads")
    labels = sorted(
        set(ref + "." + ("0" if ref == "DC1" and pin == "0_1" else pin) for pin, ref in zip(p, r))
    )
    require(
        len(labels) == 81 and fs.digest_text("\n".join(labels)) == DUMMY_SHA256,
        "Fresh native NC pad identities differ from source-qualified82/81set",
    )
    return {
        "native_name": "DUMMY",
        "odb_name": "$NONE$",
        "raw_pin_count": 82,
        "normalized_unique_pin_count": 81,
        "normalized_sha256": DUMMY_SHA256,
        "normalization": "Only DC1.0_1 maps to DC1.0",
        "electrical_tie": False,
        "new_source_NC_pad_labels": ["CN4.3", "CN4.4"],
    }


MDI["verify_dummy"] = verify_dummy


def prepare(app, fs, config):
    source, output = MDI["validate_config"](config)
    import_path = source.rsplit("/", 1)[0] + "/dec8-import-readiness.json"
    expected = str(config["import_record_sha256"])
    require(
        MDI["re"].match(r"^[0-9a-f]{64}$", expected) is not None,
        "Independent actual fresh import-record SHA required",
    )
    require(fs.digest(import_path) == expected, "Fresh import record bytes changed")
    imported = json.loads(fs.read(import_path))
    require(
        imported["status"] == "PRISTINE_0620_IMPORT_VERIFIED_NO_SOLVE"
        and imported["input_odb_sha256"] == RAW_SHA256
        and imported["cad_sha256"] == CAD_SHA256
        and imported["actual_import_archive_sha256"] == COMPAT_SHA256
        and imported["source_sha256"] == config["source_sha256"]
        and MDI["normalized_path"](imported["project"]) == MDI["normalized_path"](source),
        "Source is not the actual qualified fresh06:20import",
    )
    active = imported["source_snapshot"]["active_circuit_elements"]["RLC"]
    require(
        len(active) == imported["source_snapshot"]["fresh_original_RLC_count"]
        and len(active) == 199
        and len(active) == len(set(active)),
        "Invalid fresh original model census",
    )
    require(
        len([v for v in active if str(v).rsplit(None, 1)[-1] not in CN4_MODEL_REFS]) == 197,
        "Only observed CN4_0/CN4_1 may extend original197models",
    )

    require(
        sorted(v for v in active if str(v).rsplit(None, 1)[-1] in CN4_MODEL_REFS)
        == list(CN4_IDENTITIES),
        "Actual two virtual CN4 models differ",
    )

    def snapshot(doc, files):
        actual = sorted(str(x) for x in doc.ScrGetActiveComponentList("RLC"))
        require(actual == active, "Actual imported passives differ from fresh pristine record")
        facts = ORIGINAL_SNAPSHOT(OriginalModelsView(doc), files)
        facts["active_imported_passives"] = actual
        facts["full_actual_original_RLC_count"] = len(actual)
        facts["CN4_model_preserved_numeric_qualification_false"] = True
        return facts

    MDI["source_snapshot"] = snapshot
    try:
        result = MDI["prepare"](app, fs, config)
    finally:
        MDI["source_snapshot"] = ORIGINAL_SNAPSHOT
    result.update(
        source_revision="2026-12-08 06:20 export",
        fresh_import_readiness_sha256=expected,
        old_native_source_hash_reused=False,
        full_original_RLC_count=len(active),
        CN4_model_ignored_or_disabled=False,
    )
    result["limitations"] = [
        v.replace(
            "197 imported passive identities", str(len(active)) + " imported passive identities"
        )
        for v in result["limitations"]
    ]
    require(fs.digest(import_path) == expected, "Fresh pristine import record changed")
    fs.write(output + "/mdi-dec8-preparation.json", json.dumps(result, indent=2, sort_keys=True))
    return result


def native_main(app, config):
    from System import BitConverter
    from System.IO import Directory, File
    from System.Security.Cryptography import SHA256
    from System.Text import Encoding

    class Files(object):
        def exists(self, path):
            return File.Exists(path) or Directory.Exists(path)

        def mkdir(self, path):
            Directory.CreateDirectory(path)

        def write(self, path, value):
            File.WriteAllText(path, value)

        def read(self, path):
            return str(File.ReadAllText(path))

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

    return prepare(app, Files(), config)
