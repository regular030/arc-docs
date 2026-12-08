"""Prepare eight BALANCED MDI copper ports on a NEW06:20 derivative; no solve.

native_main(oApp, config): same fresh source/import-record keys as Z0 helper,
with output_dir a new sibling runs/eth<12hex>. The reviewed8port preparation
is reused with an explicit199-model/new-source snapshot adapter. All imported
RLCs are disabled ONLY in the new copper-only derivative, never in pristine.
100ohm balanced-port reference is normalization, not actual trace impedance.
No PHY/magnetics/ESD/cable/IBIS/real-data model or full-link acceptance.
"""

import base64
import hashlib
import json
import zlib

FRESH_SHA = "101ec0408291c0968659fd30e0585f3dd12c4bef97cb3bd68f5cfb41943636bd"
MDI_SHA = "553ef63a616fd9298375944543d21005fb7a1f30fa66543e58bd5fcb7ac466e7"
FRESH_COMPRESSED = (
    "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"
)
MDI_COMPRESSED = (
    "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"
)


def require(value, message):
    if not value:
        raise RuntimeError(message)


def execute(data, label, namespace):
    exec(compile(data, label, "exec"), namespace)


def unpack(encoded, expected):
    data = zlib.decompress(base64.b64decode(encoded))
    require(hashlib.sha256(data).hexdigest() == expected, "Reviewed source bytes differ")
    return data


def load_sources():
    original = unpack(FRESH_COMPRESSED, FRESH_SHA)
    # Exact reviewed preparation changes: current census and descriptive names.
    source = original.decode("utf-8")
    edits = [
        (
            'require(len(record["disabled_passives"]) == 192, "Unexpected deactivation count")',
            'require(len(record["disabled_passives"]) == 199, "Unexpected deactivation count")',
        ),
        ("ONLY_DERIVATIVE_192_PASSIVES_DISABLED", "ONLY_DERIVATIVE_199_PASSIVES_DISABLED"),
        ('simulation = "eth73"', 'simulation = "ethg"'),
        ('prefix = "ARC_MDI73_"', 'prefix = "ARC_MDI0620_"'),
    ]
    for before, after in edits:
        require(source.count(before) == 1, "Reviewed preparation transform is ambiguous")
        source = source.replace(before, after)
    f = {"__name__": "arc_0620_reviewed8port"}
    execute(source, "reviewed_fresh_mdi_101ec040_current199", f)
    m = {"__name__": "arc_0620_strict_source_guard"}
    execute(unpack(MDI_COMPRESSED, MDI_SHA), "reviewed_mdi0620_553ef63a", m)
    return f, m


FRESH, MDI = load_sources()


def prepare(app, fs, make_text, config):
    base = MDI["MDI"]
    source = str(config["source_file"]).replace(chr(92), "/")
    output = str(config["output_dir"]).replace(chr(92), "/").rstrip("/")
    require(
        base["re"].search(r"/runs/n8[0-9a-f]{12}/p\.siw$", source, base["re"].I),
        "Fresh pristine source path required",
    )
    require(
        base["normalized_path"](output.rsplit("/", 1)[0])
        == base["normalized_path"](source.rsplit("/", 2)[0]),
        "New8port derivative must be source sibling",
    )
    require(
        base["re"].match(r"^eth[0-9a-f]{12}$", output.rsplit("/", 1)[1]),
        "Use new short eth<12hex> sibling directory",
    )
    require(
        fs.digest(source) == config["source_sha256"]
        and fs.digest(config["compat_file"]) == MDI["COMPAT_SHA256"]
        and config["compat_sha256"] == MDI["COMPAT_SHA256"],
        "Freshsource or inputhash differs",
    )
    import_path = source.rsplit("/", 1)[0] + "/dec8-import-readiness.json"
    require(fs.digest(import_path) == config["import_record_sha256"], "ImportrecordSHA differs")
    imported = json.loads(fs.read(import_path))
    require(
        imported["status"] == "PRISTINE_0620_IMPORT_VERIFIED_NO_SOLVE"
        and imported["source_sha256"] == config["source_sha256"]
        and base["normalized_path"](imported["project"]) == base["normalized_path"](source)
        and imported["input_odb_sha256"] == MDI["RAW_SHA256"]
        and imported["cad_sha256"] == MDI["CAD_SHA256"]
        and imported["actual_import_archive_sha256"] == MDI["COMPAT_SHA256"],
        "Wrong actual fresh source/importrecord provenance",
    )
    expected = imported["source_snapshot"]["active_circuit_elements"]["RLC"]
    require(
        len(expected) == len(set(expected)) == 199
        and imported["source_snapshot"]["fresh_original_RLC_count"] == 199,
        "Actual199 source models required",
    )
    require(
        sorted(v for v in expected if str(v).rsplit(None, 1)[-1] in MDI["CN4_MODEL_REFS"])
        == list(MDI["CN4_IDENTITIES"]),
        "Actual2 virtualCN4 models differ",
    )

    def snapshot(doc, h):
        actual = sorted(str(x) for x in doc.ScrGetActiveComponentList("RLC"))
        require(actual == expected, "Actualpassive census differs from freshimportrecord")
        facts = MDI["ORIGINAL_SNAPSHOT"](MDI["OriginalModelsView"](doc), fs)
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
        facts["active_imported_passives"] = actual
        facts["ports"] = ports
        return facts

    FRESH.update(
        SOURCE_FILE=source,
        SOURCE_DIRECTORY=source.rsplit("/", 1)[0],
        SOURCE_SHA256=config["source_sha256"],
        INPUT_RAW_SHA256=MDI["RAW_SHA256"],
        INPUT_COMPAT_SHA256=MDI["COMPAT_SHA256"],
        source_snapshot=snapshot,
    )
    result = FRESH["prepare"](app, fs, make_text, output)
    require(
        fs.digest(import_path) == config["import_record_sha256"], "Pristine importrecord changed"
    )
    result.update(
        source_revision="2026-12-08 06:20 export",
        fresh_import_record_sha256=config["import_record_sha256"],
        native_original_RLC_count=199,
        all_original_models_deactivated_ONLY_in_new_copper_derivative=True,
        old_results_reused=False,
        physical_solder_mask_included=False,
        balanced_port_reference_is_measured_trace_impedance=False,
    )
    fs.write(output + "/fresh-mdi-preparation.json", json.dumps(result, indent=2, sort_keys=True))
    return result


def native_main(app, config):
    from System import BitConverter
    from System.IO import Directory, File
    from System.Security.Cryptography import SHA256
    from System.Text import Encoding, StringBuilder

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

    return prepare(app, Files(), StringBuilder, config)
