"""Fresh Dec8 physical-R RMII adapter for reviewed native AEDT run machinery.

load_runner(base_file, independently-hashed qualification_manifest, manifest_sha)
then prepare_refinement(config case_stem=d8f). Open NEW returned SP explicitly;
run_case(oDesktop, prepared) runs only that already-open isolated design.
No source/RLC/vendor changes. Nine physical Rs are in the coupled network;
NO extra AEDT damping resistor is allowed. Typical FS or HS is preserved exactly.
"""

import hashlib
import json
import os
import re

try:
    STRING_TYPES = (basestring,)
except NameError:
    STRING_TYPES = (str,)

BASE_SHA256 = "dd1acbe06b63e123712aabbc4c89dca275a8ff6cab5ef90c7458a75980f1d2fc"
NATIVE_SHA256 = "263d32840610dd203f5e58adf4721f54d8bb9844bc1dae8b66a1e48d2973ec0b"
RAW_SHA256 = "7acf31608e751cdf3d922a3beb9214bbb7ae3ddc49efc22ffd8304dbe6d0b95d"
COMPAT_SHA256 = "ece2a537fafbdc7b8cdd515ddf934a8f99aeee2f85dec61de7c278a2861c743c"
ENDPOINTS = {
    ("U1", "27"): ("ETH_MDC", True, 200),
    ("U1", "36"): ("ETH_MDIO", True, 200),
    ("U1", "73"): ("ETH_TXD0", True, 20),
    ("U1", "74"): ("ETH_TXD1", True, 20),
    ("U1", "126"): ("ETH_TX_EN", True, 20),
    ("U1", "44"): ("ETH_RXD0", False, None),
    ("U1", "45"): ("ETH_RXD1", False, None),
    ("U1", "43"): ("ETH_CRS_DV", False, None),
    ("U1", "35"): ("ETH_REF_CLK", False, None),
    ("U9", "13"): ("$9N3129", False, None),
    ("U9", "12"): ("$9N685", False, None),
    ("U9", "17"): ("$9N3127", False, None),
    ("U9", "18"): ("$9N3124", False, None),
    ("U9", "16"): ("$9N3132", False, None),
    ("U9", "8"): ("$9N3022", True, 20),
    ("U9", "7"): ("$9N2975", True, 20),
    ("U9", "11"): ("$9N3119", True, 20),
    ("U9", "14"): ("$9N2035", True, 10),
}
_BASE = None
_MANIFEST = None
_MANIFEST_SHA = None
_ORIGINAL_TRANSFORM = None
_ORIGINAL_VERIFY = None
_ORIGINAL_REPORT = None


def require(value, message):
    if not value:
        raise ValueError(message)


def execute_source(source, path, namespace):
    exec(compile(source, path, "exec"), namespace)


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.sha256(stream.read()).hexdigest()


def relative_path(value):
    require(
        isinstance(value, STRING_TYPES)
        and value
        and not value.startswith(("/", chr(92)))
        and ":" not in value
        and chr(92) not in value
        and all(p not in ("", "..", ".") for p in value.split("/")),
        "Unsafe asset relative path",
    )
    return value


def validate_manifest(value):
    require(
        value.get("status") == "FRESH_CHANNEL_ASSETS_QUALIFIED_NO_TRANSIENT"
        and value.get("source_native_sha256") == NATIVE_SHA256
        and value.get("source_raw_odb_sha256") == RAW_SHA256
        and value.get("source_compat_sha256") == COMPAT_SHA256,
        "Wrong Dec8 source manifest",
    )
    require(
        re.match(r"^r8[0-9a-f]{12}$", value.get("source_run", "")), "Wrong fresh source directory"
    )
    require(
        value.get("cleanup_derivative_run") == value["source_run"]
        and re.match(r"^[0-9a-f]{64}$", value.get("cleanup_saved_project_sha256", "")),
        "Cleanup/source extraction identity differs",
    )
    require(
        value.get("all193_original_nonconnector_rows_numeric_and_pad_values_preserved") is True
        and value.get("four_connector_artifacts_inactive") is True
        and value.get("active_rlc_count") == 193
        and value.get("defined_rlc_count") == 206
        and value.get("physical_resistors_already_in_network") is True
        and value.get("extra_aedt_resistors_permitted") is False
        and value.get("target_duration_s") == 8e-7
        and value.get("target_maxstep_s") == 5e-11
        and value.get("solver_started") is False
        and value.get("board_pass") is False
        and value.get("timing_pass") is False,
        "Wrong physical/model scope",
    )
    role_files = value.get("role_files", {})
    require(
        set(role_files)
        == set(("sp", "s18p", "cfg", "prep", "ce", "original_ce", "precleanup_ce", "cleanup")),
        "Exactly eight custody assets required",
    )
    require(
        len(set(role_files.values())) == 8
        and set(role_files.values()) == set(value.get("source_files", {})),
        "Asset roles/membership differ",
    )
    for name, sha in value["source_files"].items():
        relative_path(name)
        require(re.match(r"^[0-9a-f]{64}$", sha), "Invalid source hash")
    network = value.get("network", {})
    ports = network.get("ports", [])
    wanted = {}
    for (ref, pin), (net, output, ui) in ENDPOINTS.items():
        part = "STM32H723ZGT6" if ref == "U1" else "LAN8742AI-CZ-TR"
        node = net.replace("$", "_") + "_" + pin + "_" + part + "_" + ref
        wanted[node] = (ref, pin, output, ui)
    require(
        len(ports) == len(set(ports)) == 18 and set(ports) == set(wanted),
        "Wrong Dec8 physical external ports",
    )
    require(
        network.get("frequency_start_hz") == 0
        and network.get("frequency_stop_hz") == 5e9
        and network.get("normalization_ohm") == 50
        and network.get("normalization_is_measured_impedance") is False
        and type(network.get("frequency_points")) is int
        and 2 <= network["frequency_points"] <= 20000,
        "Wrong coupled extraction schema",
    )
    facts = value.get("netlist", {})
    require(
        facts.get("driver_model") in ("io8_ft_fs_3v3", "io8_ft_hs_3v3")
        and facts.get("corner") == "typ"
        and facts.get("original_ui_ns") == 5
        and facts.get("original_duration_s") == 2.5e-8
        and facts.get("original_print_step_s") == 1e-10
        and facts.get("coherent_protocol_or_internal_tco_model") is False
        and facts.get("control_to_buffer_wiring_verified") is True,
        "Wrong IBIS/stimulus scope",
    )
    bindings = facts.get("bindings", [])
    require(len(bindings) == 18, "Wrong binding count")
    seen, uis = set(), []
    for i, b in enumerate(bindings):
        require(isinstance(b, list) and len(b) == 4, "Malformed endpoint binding")
        ref, pin, output, node = b
        require(
            node in wanted
            and (ref, pin, output) == wanted[node][:3]
            and node not in seen
            and output is (i < 9),
            "Wrong pin/model direction binding",
        )
        seen.add(node)
        if output:
            uis.append(wanted[node][3])
    require(facts.get("new_ui_ns_by_source") == uis, "Clock/data/management UI mapping differs")
    replacements = value.get("nine_physical_resistors", [])
    expected = {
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
    require(
        len(replacements) == 9
        and {r["reference"]: r["resistance_ohm"] for r in replacements} == expected,
        "Missing/wrong physical resistors",
    )
    require(
        all(
            r.get("original_inactive") is True
            and r.get("replacement_active") is True
            and r.get("explicit_l_h") == r.get("explicit_c_f") == 0
            for r in replacements
        ),
        "Wrong physical-model value scope",
    )
    return value


def load_runner(base_file, manifest_file, expected_manifest_sha256):
    global _BASE, _MANIFEST, _MANIFEST_SHA, _ORIGINAL_TRANSFORM, _ORIGINAL_VERIFY, _ORIGINAL_REPORT
    require(digest(base_file) == BASE_SHA256, "Only frozen native full18port runner supported")
    require(
        re.match(r"^[0-9a-f]{64}$", expected_manifest_sha256)
        and digest(manifest_file) == expected_manifest_sha256,
        "Qualification manifest hash differs",
    )
    with open(manifest_file, "rb") as stream:
        manifest = validate_manifest(json.loads(stream.read().decode("utf-8-sig")))
    namespace = {"__name__": "arc_reviewed_dec8_run_core"}
    with open(base_file, "rb") as stream:
        execute_source(stream.read(), base_file, namespace)
    _ORIGINAL_TRANSFORM = namespace["transform"]
    _ORIGINAL_VERIFY = namespace["verify_netlist"]
    _ORIGINAL_REPORT = namespace["create_report"]
    namespace.update(
        SOURCE_RUN=manifest["source_run"],
        SOURCE_FILES=manifest["source_files"],
        SP_SHA256=manifest["source_files"][manifest["role_files"]["sp"]],
        NETWORK_SHA256=manifest["source_files"][manifest["role_files"]["s18p"]],
        PORTS=manifest["network"]["ports"],
        BINDINGS=manifest["netlist"]["bindings"],
        UI_NS=manifest["netlist"]["new_ui_ns_by_source"],
        ALLOWED_CASES={"d8f": 0},
        transform=transform,
        verify_netlist=verify_netlist,
        create_report=create_report,
        inspect_fresh_s2p=inspect_network,
        prepare_refinement=prepare_refinement,
    )
    _BASE, _MANIFEST, _MANIFEST_SHA = namespace, manifest, expected_manifest_sha256
    return namespace


def loaded():
    require(_BASE is not None, "Load independently hashed Dec8 qualification first")


def inspect_network(path, expected_sha, root):
    loaded()
    _BASE["require_fresh_path"](path, root)
    require(
        expected_sha == _BASE["NETWORK_SHA256"] and digest(path) == expected_sha,
        "Wrong coupled channel",
    )
    with open(path, "rb") as stream:
        text = stream.read().decode("ascii")
    comments = re.findall(r"^!\s*Port\[(\d+)\]\s*=\s*(\S+)\s*$", text, re.M)
    require(
        comments == [(str(i + 1), p) for i, p in enumerate(_BASE["PORTS"])],
        "Ordered native ports differ",
    )
    option, tokens = None, []
    for raw in text.splitlines():
        line = raw.split("!", 1)[0].strip()
        if not line:
            continue
        if line.startswith("#"):
            require(option is None and not tokens, "Ambiguous option")
            option = line[1:].lower().split()
        else:
            require(option is not None and not line.startswith("["), "Unsupported channel format")
            tokens.extend(line.split())
    require(option == ["hz", "s", "ri", "r", "50"], "Wrong network units/representation")
    width = 649
    require(
        len(tokens) == width * _MANIFEST["network"]["frequency_points"], "Matrix dimensions differ"
    )
    values = [float(v) for v in tokens]
    require(
        all(not _BASE["math"].isnan(v) and not _BASE["math"].isinf(v) for v in values),
        "NonfiniteSdata",
    )
    f = values[::width]
    require(
        f[0] == 0 and abs(f[-1] - 5e9) < 1 and all(b > a for a, b in zip(f, f[1:])),
        "Frequency extent differs",
    )
    return {
        "ports": 18,
        "frequency_points": len(f),
        "start_hz": 0,
        "stop_hz": 5e9,
        "normalization_ohm": 50,
        "normalization_is_measured_trace_impedance": False,
    }


def transform(original, resistance):
    loaded()
    require(resistance == 0, "PhysicalRs already included; extra damping is forbidden")
    transients = [r.upper() for r in _BASE["records"](original) if r.upper().startswith(".TRAN ")]
    require(transients == [".TRAN 1E-10 2.5E-08"], "Actual Dec8 original transient differs")
    normalized, changed = re.subn(
        r"(?im)^[ \t]*\.TRAN[ \t]+1E-10[ \t]+2\.5E-08[ \t]*\r?$",
        ".TRAN 5E-11 2.5E-08",
        original,
    )
    require(changed == 1, "Ambiguous actual Dec8 transient record")
    # Only a verification/derivation copy is normalized for the frozen legacy
    # transformer. The actual native source file and its digest stay unchanged.
    result = _ORIGINAL_TRANSFORM(normalized, 0)
    require(result.count(".TRAN 1E-11 4E-07") == 1, "Ambiguous derived transient")
    return result.replace(".TRAN 1E-11 4E-07", ".TRAN 1E-11 8E-07", 1)


def verify_netlist(text, config):
    loaded()
    require(
        config.get("case_stem") == "d8f" and config["driver_resistance_ohm"] == 0,
        "Only fresh physical-R forward diagnostic supported",
    )
    require(_BASE["records"](text).count(".TRAN 1E-11 8E-07") == 1, "Explicit800ns required")
    inverse = text.replace(".TRAN 1E-11 8E-07", ".TRAN 1E-11 4E-07", 1)
    model = _MANIFEST["netlist"]["driver_model"]
    if model == "io8_ft_hs_3v3":
        require(
            inverse.count("io8_ft_hs_3v3") == 9 and "io8_ft_fs_3v3" not in inverse,
            "Mixed MAC model",
        )
        inverse = inverse.replace("io8_ft_hs_3v3", "io8_ft_fs_3v3")
    else:
        require(
            inverse.count("io8_ft_fs_3v3") == 9 and "io8_ft_hs_3v3" not in inverse,
            "Mixed MAC model",
        )
    facts = _ORIGINAL_VERIFY(inverse, config)
    facts.update(
        driver_model=model,
        duration_s=8e-7,
        extra_aedt_resistance_ohm=0,
        physical_resistors_already_in_network=True,
        mdio_supply_bias_verified=False,
        management_direction="MAC_TO_PHY_ONLY",
        reverse_mdio_or_turnaround_modelled=False,
        qualification_manifest_sha256=_MANIFEST_SHA,
        source_asset_count=8,
        connector_artifact_models_inactive=True,
        active_rlc_count=193,
        defined_rlc_count=206,
    )
    return facts


class ReportContext:
    def __init__(self, module):
        self.module = module

    def CreateReport(self, *args):
        a = list(args)
        context = list(a[4])
        v = list(context[2])
        for key in ("WE", "WM"):
            require(v.count(key) == 1, "Ambiguous report context")
            i = v.index(key)
            require(v[i + 1 : i + 3] == [False, "4E-07"], "Original report duration differs")
            v[i + 2] = "8E-07"
        context[2] = v
        a[4] = context
        return self.module.CreateReport(*a)


def create_report(module, name, nodes):
    loaded()
    return _ORIGINAL_REPORT(ReportContext(module), name, nodes)


def prepare_refinement(config):
    loaded()
    require(config.get("case_stem") == "d8f", "Only new d8f forward case allowed")
    root = _BASE["canonical"](config["fresh_source_directory"])
    _BASE["preserve_sources"](root)
    relative = _MANIFEST["role_files"]
    original = os.path.join(root, *relative["sp"].split("/"))
    network = os.path.join(root, *relative["s18p"].split("/"))
    inspect_network(network, _BASE["NETWORK_SHA256"], root)
    with open(original, "rb") as stream:
        text = stream.read().decode("utf-8-sig")
    ibs = _BASE["model_files"](text)
    folder, output = os.path.join(root, "d8f-input"), os.path.join(root, "d8f-output")
    require(not os.path.exists(folder) and not os.path.exists(output), "Refuse reused case paths")
    derived = transform(text, 0)
    result = dict(config)
    result.update(
        original_netlist_path=original,
        original_netlist_sha256=_BASE["SP_SHA256"],
        network_path=network,
        network_sha256=_BASE["NETWORK_SHA256"],
        netlist_path=os.path.join(folder, "d8f.sp"),
        output_dir=output,
        driver_resistance_ohm=0,
        expected_maxstep_s=5e-11,
        vendor_model_file_hashes=ibs,
        qualification_manifest_sha256=_MANIFEST_SHA,
        source_asset_count=8,
        connector_artifact_models_inactive=True,
        active_rlc_count=193,
        defined_rlc_count=206,
        stimulus_derivation={
            "original_ui_ns": 5,
            "original_print_step_s": 1e-10,
            "original_duration_s": 2.5e-8,
            "new_ui_ns_by_source": list(_BASE["UI_NS"]),
            "repeat_count": 100,
            "functional_tco_implemented": False,
        },
        physical_resistor_values=_MANIFEST["nine_physical_resistors"],
    )
    verify_netlist(derived, result)
    os.mkdir(folder)
    fd = os.open(
        result["netlist_path"], os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
    )
    with os.fdopen(fd, "wb") as stream:
        stream.write(derived.encode("utf-8"))
    result["netlist_sha256"] = digest(result["netlist_path"])
    require(
        result["netlist_sha256"] == hashlib.sha256(derived.encode("utf-8")).hexdigest(),
        "Native serialization changed circuit bytes",
    )
    _BASE["preserve_sources"](root)
    _BASE["write_new_json"](result["netlist_path"] + ".preparation.json", result)
    return result


def run_case(desktop, config):
    loaded()
    return _BASE["run_case"](desktop, config)
