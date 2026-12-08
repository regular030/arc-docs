"""Qualify fresh Dec8 18-port RMII extraction before native AEDT preparation.

Read-only local preflight. No solver, model modification or source file writes.
The output manifest is source custody/endpoint proof, not a waveform acceptance.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

import aedt_run_rmii18_case as shared
import audit_connector_cleanup_ce_20261208 as cleanup_audit
import audit_dec8_model_provenance as model_provenance
import siwave_import_dec8 as geometry
import verify_rmii_resistor_dec8 as ce_verifier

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
COMPONENTS = {"U1": "STM32H723ZGT6", "U9": "LAN8742AI-CZ-TR"}


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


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
    require(all(math.isfinite(x) for x in data), "Nonfinite network data")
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


def verify_model_custody(files, hashes):
    before = Path(files["precleanup_ce"]).read_bytes()
    original = Path(files["original_ce"]).read_bytes()
    preparation = Path(files["prep"]).read_bytes()
    ce_verifier.check_hash(before, model_provenance.cleanup.CE_SHA256, "reviewed precleanup CE")
    ce_verifier.check_hash(original, model_provenance.ORIGINAL_SHA256, "reviewed original CE")
    ce_verifier.check_hash(
        preparation, model_provenance.cleanup.PREP_SHA256, "reviewed nine-R prep"
    )
    proof = model_provenance.audit_records(
        json.loads(preparation),
        model_provenance.parse_ce(before.decode("utf-8-sig")),
        model_provenance.physical_original_rows(original.decode("utf-8-sig")),
    )
    cleanup_proof = cleanup_audit.verify(
        files["ce"],
        hashes["ce"],
        files["cleanup"],
        hashes["cleanup"],
        source_ce_path=files["precleanup_ce"],
    )
    require(
        cleanup_proof["active_rlcs"] == 193
        and cleanup_proof["other202_defined_rows_exactly_preserved"] is True
        and cleanup_proof["all_numeric_values_and_terminal_bindings_preserved"] is True,
        "Fresh connector cleanup proof incomplete",
    )
    return proof, cleanup_proof


def qualify(root, files, expected_hashes):
    root = Path(root).resolve()
    require(
        re.fullmatch(r"r8[0-9a-f]{12}", root.name) and root.parent.name == "runs",
        "Only fresh corrected Dec8 r8 source directory allowed",
    )
    require(
        set(files)
        == set(expected_hashes)
        == {"sp", "s18p", "cfg", "prep", "ce", "original_ce", "precleanup_ce", "cleanup"},
        "Exactly eight extraction/value-custody assets required",
    )
    data, assets = {}, {}
    for role, path in files.items():
        path = Path(path).resolve()
        relative = path.relative_to(root).as_posix()
        content = path.read_bytes()
        ce_verifier.check_hash(content, expected_hashes[role], role)
        data[role] = content
        assets[relative] = expected_hashes[role]
    require(len(assets) == 8, "Source assets must be distinct files")
    cleanup_record = json.loads(data["cleanup"].decode("utf-8-sig"))
    expected_project_tail = "/runs/" + root.name + "/p.siw"
    require(
        str(cleanup_record.get("derivative_project", ""))
        .replace(chr(92), "/")
        .lower()
        .endswith(expected_project_tail.lower())
        and re.fullmatch(r"[0-9a-f]{64}", cleanup_record.get("derivative_sha256", "")),
        "Cleanup derivative does not identify this exact extracted r8 source",
    )
    proof, cleanup_proof = verify_model_custody(files, expected_hashes)

    network = network_facts(data["s18p"].decode("ascii"))
    netlist = netlist_facts(data["sp"].decode("utf-8-sig"), network)
    expected_tail = (
        "/runs/" + root.name + "/" + Path(files["s18p"]).resolve().relative_to(root).as_posix()
    )
    require(
        str(netlist["native_network_path"])
        .replace(chr(92), "/")
        .lower()
        .endswith(expected_tail.lower()),
        "SP network reference does not identify this fresh r8 extraction",
    )
    require(all(Path(files[r]).read_bytes() == b for r, b in data.items()), "Source asset changed")
    return {
        "schema_version": 1,
        "date": "2026-12-08",
        "status": "FRESH_CHANNEL_ASSETS_QUALIFIED_NO_TRANSIENT",
        "source_run": root.name,
        "cleanup_derivative_run": root.name,
        "cleanup_saved_project_sha256": cleanup_record["derivative_sha256"],
        "source_native_sha256": ce_verifier.SOURCE_SHA256,
        "source_raw_odb_sha256": geometry.RAW_SHA256,
        "source_compat_sha256": geometry.ARCHIVE_SHA256,
        "source_files": assets,
        "role_files": {
            r: Path(p).resolve().relative_to(root).as_posix() for r, p in files.items()
        },
        "network": network,
        "netlist": netlist,
        "nine_physical_resistors": proof["verified_replacements"],
        "all193_original_nonconnector_rows_numeric_and_pad_values_preserved": True,
        "four_connector_artifacts_inactive": True,
        "active_rlc_count": 193,
        "defined_rlc_count": 206,
        "connector_cleanup_proof": cleanup_proof,
        "physical_resistors_already_in_network": True,
        "extra_aedt_resistors_permitted": False,
        "target_duration_s": 8e-7,
        "target_maxstep_s": 5e-11,
        "board_pass": False,
        "timing_pass": False,
        "solver_started": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-directory", required=True, type=Path)
    for role in ("sp", "s18p", "cfg", "prep", "ce", "original_ce", "precleanup_ce", "cleanup"):
        parser.add_argument("--" + role, required=True, type=Path)
        parser.add_argument("--" + role + "-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    a = vars(parser.parse_args())
    roles = ("sp", "s18p", "cfg", "prep", "ce", "original_ce", "precleanup_ce", "cleanup")
    result = qualify(
        a["source_directory"], {r: a[r] for r in roles}, {r: a[r + "_sha256"] for r in roles}
    )
    with a["output"].open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(result["status"])


if __name__ == "__main__":
    main()
