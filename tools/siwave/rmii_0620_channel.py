"""Filesystem-only fresh06:20 channel qualification and guarded AEDT preparation.

qualify(source_directory, verifier_file, NEW_manifest, expected_prep_sha,
        expected_model_proof_sha, roles=None).
Then load_runner(frozen_dd1_runner, manifest, independent_manifest_sha), and
prepare_refinement(config with case_stem='d8g'). Open that NEW SP in AEDT and
call run_case only after its normal active-project guards. No automatic solve.
Old channel files, model files and all frozen helpers remain unchanged.
"""

import base64
import hashlib
import json
import os
import re
import zlib

NATIVE_SHA256 = "2d81b31ca507537e71096bdd306a5f42567e21c7bd113d480eef152574a9abcd"
RAW_SHA256 = "851a95eac50d6ab306f46425decf77a25b8af09b8cec050b2f2b4ba4423fcc36"
CAD_SHA256 = "f84e8a52c14a9add6e0285a0df9fe0bc752b6df9d4b67700e283fe409293096b"
COMPAT_SHA256 = "6920e9b7be7e41270a6d9533a9099d8d34348af8b5977a625f8311496567860d"
ORIGINAL_CE_SHA256 = "19ae155d337ce3d9c63368da75f65f3caf9067d0012d7c01e9e5b7426130e5ee"
IMPORT_RECORD_SHA256 = "d8bc6e17b4ccfcb28f834fbf08968243909866baefebc2131548beafab481c10"
VERIFIER_SHA256 = "781d8df97d24b253ec5efb94abc59226e72de2cefd8fe8d0f21585d461797772"
ROLES = set(("sp", "s18p", "cfg", "prep", "ce", "original_ce", "model_proof", "import_record"))
RESISTORS = {
    "R21": 33,
    "R30": 10,
    "R31": 10,
    "R32": 10,
    "R82": 68,
    "R91": 68,
    "R92": 68,
    "R93": 68,
    "R94": 47,
}


def require(value, message):
    if not value:
        raise ValueError(message)


def read(path):
    with open(path, "rb") as stream:
        return stream.read()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def execute(data, label, namespace):
    exec(compile(data, label, "exec"), namespace)


def decoded(encoded, expected):
    data = zlib.decompress(base64.b64decode(encoded))
    require(digest(data) == expected, "Frozen helper bytes changed")
    return data.decode("utf-8").replace("\r\n", "\n")


def load_definitions():
    q = {"__name__": "arc_frozen779_channel_readers_only"}
    execute(decoded(QUALIFIER_COMPRESSED, QUALIFIER_SHA256), "frozen779_readers.py", q)
    text = decoded(ADAPTER_COMPRESSED, ADAPTER_SHA256)
    replacements = (
        ("263d32840610dd203f5e58adf4721f54d8bb9844bc1dae8b66a1e48d2973ec0b", NATIVE_SHA256, 1),
        ("7acf31608e751cdf3d922a3beb9214bbb7ae3ddc49efc22ffd8304dbe6d0b95d", RAW_SHA256, 1),
        ("ece2a537fafbdc7b8cdd515ddf934a8f99aeee2f85dec61de7c278a2861c743c", COMPAT_SHA256, 1),
        ("four_connector_artifacts_inactive", "six_connector_artifacts_inactive", 1),
        ('defined_rlc_count") == 206', 'defined_rlc_count") == 208', 1),
        ("defined_rlc_count=206", "defined_rlc_count=208", 2),
        ("cleanup_derivative_run", "prepared_derivative_run", 1),
        ("cleanup_saved_project_sha256", "prepared_saved_project_sha256", 1),
        ('"precleanup_ce"', '"model_proof"', 1),
        ('"cleanup"', '"import_record"', 1),
    )
    for before, after, count in replacements:
        require(text.count(before) == count, "Ambiguous adapter transformation: " + before)
        text = text.replace(before, after)
    require(text.count("d8f") == ADAPTER_CASE_TOKEN_COUNT, "Unexpected frozen case identifiers")
    text = text.replace("d8f", "d8g")
    a = {"__name__": "arc_frozen_d019_current0620_adapter"}
    execute(text, "frozen_d019_fresh0620.py", a)
    return q, a


def write_new(path, value):
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0))
    with os.fdopen(fd, "wb") as stream:
        stream.write((json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8"))


def discover_roles(root):
    roles = READERS["discover_roles"](root)
    return {
        "sp": roles["sp"],
        "s18p": roles["s18p"],
        "cfg": roles["cfg"],
        "original_ce": "original-0620.ce",
        "ce": "numeric-0620.ce",
        "prep": "rmii-0620-preparation.json",
        "model_proof": "rmii-0620-model-proof.json",
        "import_record": "original-import-readiness.json",
    }


def qualify(
    source_directory,
    verifier_file,
    manifest,
    expected_prep_sha,
    expected_model_proof_sha,
    roles=None,
):
    root = os.path.abspath(source_directory)
    run = os.path.basename(root)
    require(
        re.match(r"^r8[0-9a-f]{12}$", run)
        and os.path.basename(os.path.dirname(root)).lower() == "runs",
        "Only a new fresh numeric derivative in runs/r8 allowed",
    )
    require(not os.path.exists(manifest), "Refuse an existing manifest")
    for value in (expected_prep_sha, expected_model_proof_sha):
        require(re.match(r"^[0-9a-f]{64}$", value), "Independent input SHA required")
    require(digest(read(verifier_file)) == VERIFIER_SHA256, "Reviewed fresh CE verifier differs")
    verifier = {"__name__": "arc_fresh0620_numeric_proof_definitions"}
    execute(read(verifier_file), verifier_file, verifier)
    roles = discover_roles(root) if roles is None else roles
    require(
        set(roles) == ROLES and len(set(roles.values())) == 8,
        "Eight unique custody roles required",
    )
    files, data = {}, {}
    for role, relative in roles.items():
        READERS["safe_relative"](relative)
        path = os.path.join(root, *relative.split("/"))
        require(os.path.isfile(path), "Missing source asset: " + role)
        data[role] = read(path)
        files[relative] = digest(data[role])
    require(
        files[roles["original_ce"]] == ORIGINAL_CE_SHA256
        and files[roles["prep"]] == expected_prep_sha
        and files[roles["model_proof"]] == expected_model_proof_sha
        and files[roles["import_record"]] == IMPORT_RECORD_SHA256,
        "Fresh original/preparation/proof/import custody differs",
    )
    prep = json.loads(data["prep"].decode("utf-8-sig"))
    proof = json.loads(data["model_proof"].decode("utf-8-sig"))
    imported = json.loads(data["import_record"].decode("utf-8-sig"))
    reader = verifier["load_reader"]()
    measured = verifier["verify_rows"](
        reader["parse_ce"](data["original_ce"]), reader["parse_ce"](data["ce"]), prep
    )
    require(
        all(proof.get(key) == value for key, value in measured.items())
        and proof["original_ce_sha256"] == ORIGINAL_CE_SHA256
        and proof["final_ce_sha256"] == files[roles["ce"]]
        and proof["preparation_sha256"] == expected_prep_sha,
        "Stored component proof differs from fresh direct CE verification",
    )
    require(
        READERS["normalized"](prep["derivative_project"]).endswith("/runs/" + run + "/p.siw")
        and prep["source_raw_odb_sha256"] == RAW_SHA256
        and prep["source_compat_sha256"] == COMPAT_SHA256
        and prep["source_cad_sha256"] == CAD_SHA256
        and prep["source_import_record_sha256"] == IMPORT_RECORD_SHA256,
        "Prepared model does not belong to this exact source/extraction root",
    )
    require(
        imported["source_sha256"] == NATIVE_SHA256
        and imported["input_odb_sha256"] == RAW_SHA256
        and imported["cad_sha256"] == CAD_SHA256
        and imported["actual_import_archive_sha256"] == COMPAT_SHA256,
        "Wrong pristine source provenance",
    )
    network = READERS["network_facts"](data["s18p"].decode("ascii"))
    netlist = READERS["netlist_facts"](data["sp"].decode("utf-8-sig"), network)
    expected_network = (
        prep["derivative_project"].replace(chr(92), "/").rsplit("/", 1)[0] + "/" + roles["s18p"]
    )
    require(
        READERS["normalized"](netlist["native_network_path"])
        == READERS["normalized"](expected_network),
        "SP references another native channel",
    )
    value = {
        "status": "FRESH_CHANNEL_ASSETS_QUALIFIED_NO_TRANSIENT",
        "source_revision": "2026-12-08 06:20 export",
        "source_native_sha256": NATIVE_SHA256,
        "source_raw_odb_sha256": RAW_SHA256,
        "source_compat_sha256": COMPAT_SHA256,
        "source_cad_sha256": CAD_SHA256,
        "source_run": run,
        "prepared_derivative_run": run,
        "prepared_saved_project_sha256": prep["derivative_sha256"],
        "prepared_hash_precedes_SIwizard_configuration": True,
        "all193_original_nonconnector_rows_numeric_and_pad_values_preserved": True,
        "other184_original_rows_fully_identical": True,
        "six_connector_artifacts_inactive": True,
        "active_rlc_count": 193,
        "defined_rlc_count": 208,
        "physical_resistors_already_in_network": True,
        "extra_aedt_resistors_permitted": False,
        "target_duration_s": 8e-7,
        "target_maxstep_s": 5e-11,
        "solver_started": False,
        "board_pass": False,
        "timing_pass": False,
        "role_files": roles,
        "source_files": files,
        "network": network,
        "netlist": netlist,
        "nine_physical_resistors": [
            {
                "reference": ref,
                "resistance_ohm": resistance,
                "original_inactive": True,
                "replacement_active": True,
                "explicit_l_h": 0,
                "explicit_c_f": 0,
            }
            for ref, resistance in sorted(RESISTORS.items())
        ],
        "limitations": [
            "Component CE verification is independent of the operator's "
            "same-model extraction observation.",
            "Configuration file is hash-preserved, not interpreted as a "
            "complete solver-settings proof.",
            "Typical independent stimuli have no coherent protocol/internal TCO/"
            "setup-hold/PVT signoff.",
            "50ohm is port normalization, not measured trace impedance; preliminary Dk,DF0.",
        ],
    }
    ADAPTER["validate_manifest"](value)
    require(
        all(digest(read(os.path.join(root, *p.split("/")))) == sha for p, sha in files.items()),
        "Source assets changed during qualification",
    )
    write_new(manifest, value)
    print("FRESH0620_CHANNEL_QUALIFIED_NO_TRANSIENT SHA256 " + digest(read(manifest)))
    return value


def load_runner(base_file, manifest_file, independent_manifest_sha):
    return ADAPTER["load_runner"](base_file, manifest_file, independent_manifest_sha)


def prepare_refinement(config):
    return ADAPTER["prepare_refinement"](config)


def run_case(desktop, config):
    return ADAPTER["run_case"](desktop, config)


QUALIFIER_SHA256 = "779c507e90bf1dc3c2c364956f0b662aa8fb7fd65251c4670be91cf3246b7f80"
QUALIFIER_COMPRESSED = (
    "eNqlO21z27jR32/m/gPL9uakRJL5KpG+ujOuozSeJrYf27n2qqgckAQtNhKpkpQd3zX//dnFCwlSlJxOnYktEYvFLrDvWOq6flnk"
    "2c1ztcozazLTknRNy+eyoptxnq2ftX/vyDpN0ohUaZ5pSV5oJKrgmfaGRp5G04dVNSZlSSstWpEso+vJ9999/91Vrp1ngObk4vrD"
    "ybbII1qWJ2W+fqSFFpH1upxoH0taatWKamkW0y2FX1kF6wEELEdjbZ0DoD++1WB6nnz/HclibUXK1XibwjKxts2LioRrahnTcZE/"
    "aVG+2ZKCVHnxkySxoJu8olpBnjhbWlmRZ1ivgnEg8z2uoMX5U7bOSXwSPgMsX15wC/NJmpUaUpdmD9ouq9I1o3lXMkYyrSpIVia0"
    "AHS6riPr6QYpY6Su07D+/q8yz+ovG1Kt6i95WX8sKGK4u/54ezEPbj9eaWeaXnh+SGPqOZ4f0RCWuDq/v/x5Hty9O7fcKUJYUzu2"
    "Lc8xpqYRx5ZhJy51PRInzswyE9eJvTD0PccJIzMm1AunU2JSx4stf2bTyECct+d/UxDOSJTY5tTw6Mw1ozixY9+yiB3S0LdMJwzD"
    "GaF2HEeOT5PIspIk9mzDiUM6jY3Qd2NACOd+c36v4KQRtYhrzxKShHE0C70ojl3TjePEtx3iJb5PKKVW4rkxjaZmTGeRNfOI5U3N"
    "aObYETJ+eTUPbm6vr98qeL0w8ZOIEGs2m4Zk6hi2T2OPOsQ0pk6YJLZD7YTS0JiZjuUnjukYrkvDWTIDYuKpCXh/nt9evr2c3ypY"
    "AcaKbXtmwEbSiMSGSx3TAG59YsBajumGZhjDqBXZQDHxHDuZJo5hOL5BZlMLsN5cXl3N3wCy377/ToMfPS/ShzQj6yCi+qmmhzPf"
    "n0WhB9CWM6O2TxJzFsKeGtOExL4TTR0v8tzItKeR61k+CSOQAwMOdub4rmnpI4F3W9BoTUm22wrMTmQ609i13dA1qTuNZrPEJl5s"
    "OK7puYkZGzMaJmZokxkIRGxGdmxFsNvTGTFcA85ZxbxFhGbiRRGdgUjAPnpmBFIQhihzNIpAuqb+1HVnnuuZDp06JqWxCQRQ03Z9"
    "kBvPN2uEnD7PNHzgCo7Dit0oSUzDmHpmOItix6FGApLihTM3TEAGZm5kUT+OYUNs6tlhRFTOBduIc2rOIidxZybslJ/4QJsb2T7I"
    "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"
)

ADAPTER_CASE_TOKEN_COUNT = 8

ADAPTER_SHA256 = "d019c1d0fa63185748cd763e8ffb8e5083e51f2f43fb69142b524e9c1c28d6a6"
ADAPTER_COMPRESSED = (
    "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"
)

READERS, ADAPTER = load_definitions()
