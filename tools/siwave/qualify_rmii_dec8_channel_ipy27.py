"""IronPython2.7 filesystem-only qualification for actual Dec8 eight-asset channel.

No Ansys/COM/process/solver calls. Uses the independently verified local9-R proof
and hash-pinned portable206-row comparator; actual remote raw files stay intact.
Local download/byte verification remains pending until the user can transfer.
"""

import hashlib
import json
import math
import os
import re

SOURCE_RUN = "r89bede8489ceb"
NATIVE_SHA256 = "263d32840610dd203f5e58adf4721f54d8bb9844bc1dae8b66a1e48d2973ec0b"
RAW_SHA256 = "7acf31608e751cdf3d922a3beb9214bbb7ae3ddc49efc22ffd8304dbe6d0b95d"
COMPAT_SHA256 = "ece2a537fafbdc7b8cdd515ddf934a8f99aeee2f85dec61de7c278a2861c743c"
NINE_PROOF_SHA256 = "8bf9fcaa2776ba64039ed8e4a1064bff34e3feeb071429f414055eb7f7537d61"
VERIFIER_SHA256 = "0552d3370e58ecad05e410efc9a0aa2415b1bd0e52c385da843f6f400490a762"
PINNED = {
    "original_ce": "b7997cb8762247e39af17bc4906fad94c648c85c136c5829abcbed058a749512",
    "precleanup_ce": "4c146d535b51e56c77f3a8d045185f1d07ebf1b3a7c1dd1c3d2c7c267a0502a3",
    "prep": "1f8cce7316eb081c921bb3d32ecc4d869655785814e641eed1146e1359922891",
    "ce": "81091364292d5cff100681b7cd44e0fece8b75bfde775c2e9ddad93e83bca512",
    "cleanup": "617c4f5718299f9d325c39b92ddfcb4f35a69ebfd5b24842545df3935927b3f3",
}
COMPONENTS = {"U1": "STM32H723ZGT6", "U9": "LAN8742AI-CZ-TR"}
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


def require(value, message):
    if not value:
        raise ValueError(message)


def read(path):
    with open(path, "rb") as stream:
        return stream.read()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def finite(value):
    return not math.isnan(value) and not math.isinf(value)


def execute_source(text, path, namespace):
    exec(compile(text, path, "exec"), namespace)


class Path(object):
    def __init__(self, value):
        self.name = os.path.basename(str(value).replace(chr(92), "/"))


class Shared(object):
    def records(self, text):
        result = []
        for raw in text.splitlines():
            line = raw.strip()
            if not line or line.startswith("*"):
                continue
            if line.startswith("+"):
                require(bool(result), "Continuation without record")
                result[-1] += " " + line[1:].strip()
            else:
                result.append(line)
        return result

    def fields(self, record):
        return dict(
            (key.lower(), value.strip("\"'"))
            for key, value in re.findall(
                r"([A-Za-z_][A-Za-z_0-9]*)\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s]+)", record
            )
        )


shared = Shared()


def network_facts(text):
    ports = re.findall(r"^!\s*Port\[(\d+)\]\s*=\s*(\S+)\s*$", text, re.M)
    require(
        [i for i, _ in ports] == [str(i) for i in range(1, 19)],
        "Exactly18 ordered native ports required",
    )
    ordered = [p for _, p in ports]
    expected = {}
    for (ref, pin), (net, output, ui) in ENDPOINTS.items():
        node = net.replace("$", "_") + "_" + pin + "_" + COMPONENTS[ref] + "_" + ref
        expected[node] = {"reference": ref, "pin": pin, "net": net, "output": output, "ui_ns": ui}
    require(
        len(set(ordered)) == 18 and set(ordered) == set(expected),
        "Fresh Dec8 external endpoints differ",
    )
    option, tokens = None, []
    for raw in text.splitlines():
        value = raw.split("!", 1)[0].strip()
        if not value:
            continue
        if value.startswith("#"):
            require(option is None and not tokens, "Unexpected Touchstone option")
            option = value[1:].lower().split()
        else:
            require(
                option is not None and not value.startswith("["), "Unsupported Touchstone schema"
            )
            tokens.extend(value.split())
    require(
        option == ["hz", "s", "ri", "r", "50"],
        "Expected nativeRI/50ohm single-ended18-port network",
    )
    width = 1 + 2 * 18 * 18
    require(len(tokens) >= width * 2 and len(tokens) % width == 0, "Incomplete18port matrix")
    data = [float(x) for x in tokens]
    require(all(finite(x) for x in data), "Nonfinite network data")
    freq = data[::width]
    require(
        freq[0] == 0 and abs(freq[-1] - 5e9) < 1 and all(b > a for a, b in zip(freq, freq[1:])),
        "Expected monotonicDCto5GHz extraction",
    )
    return {
        "ports": ordered,
        "endpoints": expected,
        "frequency_points": len(freq),
        "frequency_start_hz": freq[0],
        "frequency_stop_hz": freq[-1],
        "normalization_ohm": 50,
        "normalization_is_measured_impedance": False,
    }


def netlist_facts(text, network):
    rows = shared.records(text)
    models = [r for r in rows if r.lower().startswith(".model modelts ")]
    require(
        len(models) == 1 and shared.fields(models[0]).get("enforce_passivity") == "0",
        "Expected untouched native network-model record",
    )
    s = [r for r in rows if r.startswith("S1 ")]
    require(
        len(s) == 1 and s[0].split()[1:19] == network["ports"], "SP/S18P coupling order differs"
    )
    require(not any(r.startswith("R_SER_") for r in rows), "Extra damping duplicates physicalRs")
    buffers = [r for r in rows if r.lower().startswith("b_io8_")]
    require(len(buffers) == 18, "Expected18IBIS buffer instances")
    bindings, ui, seen, mac_models = [], [], set(), set()
    for i, record in enumerate(buffers, 1):
        require(
            record.split()[0] == "b_io8_" + str(i), "Unexpected generated buffer identity/order"
        )
        branch = [r for r in rows if r.startswith("Vcnct%d " % i)]
        require(len(branch) == 1, "Ambiguous buffer-to-channel connection")
        words = branch[0].split()
        require(
            len(words) == 5
            and words[:2] == ["Vcnct%d" % i, "n%d" % i]
            and words[3:] == ["DC", "0"],
            "External-pad branch differs",
        )
        node = words[2]
        require(
            node in network["endpoints"] and node not in seen, "Duplicate/unknown external pad"
        )
        seen.add(node)
        target = network["endpoints"][node]
        ref, pin, output = target["reference"], target["pin"], target["output"]
        nodes = record.split()[:9]
        expected_nodes = [
            "b_io8_" + str(i),
            "unc%d_1" % i,
            "unc%d_2" % i,
            "n%d" % i,
            "eyesrc_driver" + str(i - 1) if output else "unc%d_3" % i,
            "unc%d_4" % i,
            "unc%d_5" % i,
            "unc%d_6" % i,
            "unc%d_7" % i,
        ]
        require(nodes == expected_nodes, "Control-to-buffer or external terminal wiring differs")
        value = shared.fields(record)
        require(
            value.get("pin_name") == pin
            and value.get("typ") == "typ"
            and value.get("pkg_selector") == "2"
            and value.get("buffer") == "input_output"
            and value.get("buffer_mode") == ("__output__" if output else "__input__")
            and value.get("use_buffer_mode") == "true",
            "IBIS pad/mode/corner/package differs",
        )
        require(
            value.get("comp_name") == ("stm32h723_730_733_lqfp144" if ref == "U1" else "lan8742i"),
            "Wrong IBIS component",
        )
        if ref == "U1":
            require(
                value.get("model") in ("io8_ft_fs_3v3", "io8_ft_hs_3v3"), "UnknownSTM32slewmodel"
            )
            mac_models.add(value["model"])
        else:
            require(value.get("model") == "diosh8_pupd_3vo_3p3i", "WrongPHYmodel")
        require(
            Path(value.get("file", "").replace("\\", "/")).name
            == ("stm32h723_730_733_lqfp144.ibs" if ref == "U1" else "lan8742i.ibs"),
            "WrongvendorIBISfile",
        )
        require(output == (i <= 9), "Require reviewed generated first9outputs/next9inputs layout")
        bindings.append([ref, pin, output, node])
        if output:
            ui.append(target["ui_ns"])
    require(len(mac_models) == 1, "Mixed/unqualifiedMACslewmodels")
    controls = [r for r in rows if r.upper().startswith("AEYESOURCEEYESRC")]
    require(len(controls) == 9, "Nine independent logic controls required")
    for i, r in enumerate(controls):
        f = shared.fields(r)
        require(
            r.split()[:2] == ["AEYESOURCEEYESRC" + str(i), "eyesrc_driver" + str(i)]
            and f.get("ui") == "5ns"
            and f.get("repeat_count") == "5"
            and f.get("datalist") == "#10101010"
            and float(f.get("vlow", "nan")) == 0
            and float(f.get("vhigh", "nan")) == 1
            and float(f.get("resistance", "nan")) == 50,
            "Unexpected original control",
        )
    require(
        [r.upper() for r in rows if r.upper().startswith(".TRAN ")] == [".TRAN 1E-10 2.5E-08"],
        "Unexpected original transient",
    )
    return {
        "bindings": bindings,
        "driver_model": next(iter(mac_models)),
        "corner": "typ",
        "new_ui_ns_by_source": ui,
        "original_ui_ns": 5,
        "original_duration_s": 2.5e-8,
        "original_print_step_s": 1e-10,
        "coherent_protocol_or_internal_tco_model": False,
        "native_network_path": shared.fields(models[0]).get("tstonefile"),
        "control_to_buffer_wiring_verified": True,
    }


def normalized(value):
    return str(value).replace(chr(92), "/").rstrip("/").lower()


def safe_relative(value):
    require(
        value
        and not value.startswith(("/", chr(92)))
        and ":" not in value
        and chr(92) not in value
        and all(p not in ("", ".", "..") for p in value.split("/")),
        "Unsafe relative source path",
    )
    return value


def discover_roles(root):
    designer = os.path.join(root, "p.siwaveresults", "Designer")
    require(os.path.isdir(designer), "Fresh native Designer output directory is missing")
    sp = [n for n in os.listdir(designer) if n.lower().endswith(".sp")]
    sn = [n for n in os.listdir(designer) if n.lower().endswith(".s18p")]
    require(
        len(sp) == len(sn) == 1 and sp[0].rsplit(".", 1)[0] == sn[0].rsplit(".", 1)[0],
        "Specify explicit roles when more than one extraction exists",
    )
    cfg = []
    for directory, _, names in os.walk(os.path.join(root, "p.siwaveresults")):
        for name in names:
            if name.lower().endswith(".cfg"):
                cfg.append(os.path.join(directory, name))
    require(len(cfg) == 1, "Specify the exact extraction config; multiple/no cfg files found")
    roles = {
        "sp": "p.siwaveresults/Designer/" + sp[0],
        "s18p": "p.siwaveresults/Designer/" + sn[0],
        "cfg": os.path.relpath(cfg[0], root).replace(chr(92), "/"),
        "original_ce": "original-dec8.ce",
        "precleanup_ce": "precleanup-dec8.ce",
        "prep": "rmii-dec8-preparation.json",
        "ce": "cleaned-dec8.ce",
        "cleanup": "rmii-dec8-connector-cleanup.json",
    }
    return roles


def qualify(source_directory, nine_r_proof_file, portable_verifier_file, new_manifest, roles=None):
    root = os.path.abspath(source_directory)
    require(
        os.path.basename(root) == SOURCE_RUN
        and os.path.basename(os.path.dirname(root)).lower() == "runs",
        "Only actual193-active Dec8 r89bede8489ceb source is allowed",
    )
    require(not os.path.exists(new_manifest), "Refuse an existing qualification manifest")
    require(
        digest(read(nine_r_proof_file)) == NINE_PROOF_SHA256, "Independent9-R proof hash differs"
    )
    proof = json.loads(read(nine_r_proof_file).decode("utf-8-sig"))
    require(
        proof["numeric_resistance_readback_verified"] is True
        and proof["original193_physical_rlc_numeric_and_pad_values_preserved"] is True
        and proof["other184_physical_rlc_active_numeric_and_pad_values_preserved"] is True
        and proof["evidence"]["original_ce_sha256"] == PINNED["original_ce"]
        and proof["evidence"]["corrected_ce_sha256"] == PINNED["precleanup_ce"]
        and proof["evidence"]["preparation_sha256"] == PINNED["prep"],
        "Wrong independent precursor proof",
    )
    code = read(portable_verifier_file)
    require(digest(code) == VERIFIER_SHA256, "Portable193comparator source differs")
    verifier = {"__name__": "arc_qualified_portable_ce"}
    execute_source(code, portable_verifier_file, verifier)
    roles = discover_roles(root) if roles is None else roles
    require(
        set(roles)
        == set(("sp", "s18p", "cfg", "prep", "ce", "original_ce", "precleanup_ce", "cleanup")),
        "Exactly eight source-custody roles are required",
    )
    require(len(set(roles.values())) == 8, "Source roles must be distinct files")
    data, assets = {}, {}
    for role, relative in roles.items():
        safe_relative(relative)
        path = os.path.join(root, *relative.split("/"))
        content = read(path)
        data[role] = content
        assets[relative] = digest(content)
        if role in PINNED:
            require(digest(content) == PINNED[role], "Pinned native model asset differs:" + role)
    record = json.loads(data["cleanup"].decode("utf-8-sig"))
    require(
        normalized(record["derivative_project"]) == normalized(os.path.join(root, "p.siw"))
        and re.match(r"^[0-9a-f]{64}$", record["derivative_sha256"]),
        "Cleanup identity is not this extracted source",
    )
    numeric = verifier["verify_rows"](
        verifier["parse"](data["precleanup_ce"]), verifier["parse"](data["ce"]), record
    )
    network = network_facts(data["s18p"].decode("ascii"))
    netlist = netlist_facts(data["sp"].decode("utf-8-sig"), network)
    require(
        normalized(netlist["native_network_path"])
        == normalized(os.path.join(root, *roles["s18p"].split("/"))),
        "Native SP references a different extraction",
    )
    require(
        all(read(os.path.join(root, *roles[r].split("/"))) == b for r, b in data.items()),
        "Source assets changed during qualification",
    )
    result = {
        "schema_version": 1,
        "date": "2026-12-08",
        "status": "FRESH_CHANNEL_ASSETS_QUALIFIED_NO_TRANSIENT",
        "source_run": SOURCE_RUN,
        "source_native_sha256": NATIVE_SHA256,
        "source_raw_odb_sha256": RAW_SHA256,
        "source_compat_sha256": COMPAT_SHA256,
        "cleanup_derivative_run": SOURCE_RUN,
        "cleanup_saved_project_sha256": record["derivative_sha256"],
        "source_files": assets,
        "role_files": roles,
        "network": network,
        "netlist": netlist,
        "nine_physical_resistors": proof["verified_replacements"],
        "all193_original_nonconnector_rows_numeric_and_pad_values_preserved": True,
        "four_connector_artifacts_inactive": True,
        "active_rlc_count": 193,
        "defined_rlc_count": 206,
        "connector_cleanup_proof": numeric,
        "physical_resistors_already_in_network": True,
        "extra_aedt_resistors_permitted": False,
        "target_duration_s": 8e-7,
        "target_maxstep_s": 5e-11,
        "board_pass": False,
        "timing_pass": False,
        "solver_started": False,
        "qualification_environment": "Native IronPython2.7 filesystem-only",
        "independent_local_download_verification_pending": True,
        "independent_precursor9R_proof_sha256": NINE_PROOF_SHA256,
        "portable_comparator_sha256": VERIFIER_SHA256,
        "remaining_imported_component_models_qualified": False,
    }
    fd = os.open(new_manifest, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0))
    with os.fdopen(fd, "wb") as stream:
        stream.write((json.dumps(result, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    print("FRESH193_CHANNEL_QUALIFIED_NO_TRANSIENT " + new_manifest)
    print("MANIFEST_SHA256 " + digest(read(new_manifest)))
    print("SP_SHA256 " + assets[roles["sp"]])
    print("S18P_SHA256 " + assets[roles["s18p"]])
    print("ACTUAL_STM32_MODEL " + netlist["driver_model"] + " TYP;18ports;193active;NOextraR")
    return result
