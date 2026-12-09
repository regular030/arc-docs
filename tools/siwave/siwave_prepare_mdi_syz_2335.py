"""Prepare eight BALANCED MDI copper ports on a NEW23:35 derivative; no solve.

native_main(oApp, config): same fresh source/import-record keys as Z0 helper,
with output_dir a new sibling runs/eth<12hex>. The reviewed8port preparation
is reused with an explicit199-model/new-source snapshot adapter. All imported
RLCs are disabled ONLY in the new copper-only derivative, never in pristine.
100ohm balanced-port reference is normalization, not actual trace impedance.
No PHY/magnetics/ESD/cable/IBIS/real-data model or full-link acceptance.
The source-specific reference is100ohm normalization, never a100ohm impedance pass.
This sweep supports actual copper-channel reflection/transmission; transient/TDR
needs reviewed DC/high-frequency/causal extrapolation and is not inferred here.
"""

import base64
import hashlib
import json
import zlib

FRESH_SHA = "101ec0408291c0968659fd30e0585f3dd12c4bef97cb3bd68f5cfb41943636bd"
MDI_SHA = '92a61a78139445710255e3f9069b8598897848f3761b6b905f9d506dcdc0d911'
FRESH_COMPRESSED = (
    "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"
)
MDI_COMPRESSED = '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'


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
        ('simulation = "eth73"', 'simulation = "ethn2335"'),
        ('prefix = "ARC_MDI73_"', 'prefix = "ARC_MDI2335_"'),
    ]
    for before, after in edits:
        require(source.count(before) == 1, "Reviewed preparation transform is ambiguous")
        source = source.replace(before, after)
    f = {"__name__": "arc_0620_reviewed8port"}
    execute(source, "reviewed_fresh_mdi_101ec040_current199", f)
    m = {"__name__": "arc_0620_strict_source_guard"}
    execute(unpack(MDI_COMPRESSED, MDI_SHA), "reviewed_mdi2335_current_source", m)
    return f, m["REVIEWED"]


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
        imported["status"] == "PRISTINE_2335_IMPORT_VERIFIED_NO_SOLVE"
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
        derivative_project=output+"/p.siw",
        full_original_RLC_count=199,
        source_revision="2026-12-08 23:35 export",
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
