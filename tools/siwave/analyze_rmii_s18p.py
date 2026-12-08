"""Audit the pinned nine-logical-net/18-port RMII extraction offline.

The 18-port Touchstone matrix uses row-major ordering, not the special s2p
ordering. NumPy is required only for the scientific analysis, not the parsers.
No native solver, model mutation, hardware selection or timing signoff occurs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

import verify_rmii_resistor_readback as readback

FILES = {
    "p.siwaveresults/Designer/r9.sp": (
        10985,
        "0910e7fc9913cd896ac66f08e78b1efbb08a09dbfdc3f5de0caf076b0c88694d",
    ),
    "p.siwaveresults/Designer/r9.s18p": (
        14276976,
        "09baba50c815f4e191f32edf887fd1a6538c012ea296be7ed879bedee9033f4d",
    ),
    "p.siwaveresults/0000_Siwizard_Sim/0000_Siwizard_Sim.cfg": (
        19588,
        "0767ee95abc6c4f487eba45a942de29a27fefb79188c360bf9cce5ffb6498866",
    ),
    "corrected-rmii.ce": (
        14611,
        "ef5ca028efabe003cc02a27bcfa012d2e26cb3073f4f497e7f6f9511f87d45cd",
    ),
    "rmii-resistor-correction-preparation.json": (
        24311,
        "6a964324d62a73171a680fb4a17fdb7671d2b38739ae75e2e0a8900f17ea6fa1",
    ),
    "rmii-batch-preparation.json": (
        28013,
        "0746edf0d90eb02697185cabaab16e4a636e5c858f65cedf315350f360542756",
    ),
}
PORTS = [
    "ETH_CRS_DV_43_STM32H723ZGT6_U1",
    "ETH_MDC_13_LAN8742AI-CZ-TR_U9",
    "ETH_MDC_27_STM32H723ZGT6_U1",
    "ETH_MDIO_12_LAN8742AI-CZ-TR_U9",
    "ETH_MDIO_36_STM32H723ZGT6_U1",
    "ETH_REF_CLK_35_STM32H723ZGT6_U1",
    "ETH_RXD0_44_STM32H723ZGT6_U1",
    "ETH_RXD1_45_STM32H723ZGT6_U1",
    "ETH_TXD0_17_LAN8742AI-CZ-TR_U9",
    "ETH_TXD0_73_STM32H723ZGT6_U1",
    "ETH_TXD1_18_LAN8742AI-CZ-TR_U9",
    "ETH_TXD1_74_STM32H723ZGT6_U1",
    "ETH_TX_EN_16_LAN8742AI-CZ-TR_U9",
    "ETH_TX_EN_126_STM32H723ZGT6_U1",
    "_9N2035_14_LAN8742AI-CZ-TR_U9",
    "_9N2975_7_LAN8742AI-CZ-TR_U9",
    "_9N3022_8_LAN8742AI-CZ-TR_U9",
    "_9N3119_11_LAN8742AI-CZ-TR_U9",
]
CHANNELS = [
    ("ETH_REF_CLK", 15, 6, "R21", 33),
    ("ETH_RXD1", 16, 8, "R30", 10),
    ("ETH_RXD0", 17, 7, "R31", 10),
    ("ETH_CRS_DV", 18, 1, "R32", 10),
    ("ETH_MDC", 3, 2, None, None),
    ("ETH_MDIO", 5, 4, None, None),
    ("ETH_TXD0", 10, 9, None, None),
    ("ETH_TXD1", 12, 11, None, None),
    ("ETH_TX_EN", 14, 13, None, None),
]


class AuditError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise AuditError(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def parse_touchstone(text, ports):
    """Read only the explicitly supported HZ/S/RI/50-ohm v1 dialect."""
    comments, option, tokens = {}, None, []
    for line in text.splitlines():
        match = re.fullmatch(r"\s*!\s*Port\[(\d+)\]\s*=\s*(\S+)\s*", line)
        if match:
            number = int(match[1])
            require(number not in comments, "Duplicate named port")
            comments[number] = match[2]
        value = line.split("!", 1)[0].strip()
        if not value:
            continue
        if value.startswith("#"):
            require(option is None, "Multiple option lines")
            option = value.upper().split()
            continue
        require(not value.startswith("["), "Touchstone v2 is outside this parser")
        try:
            tokens.extend(float(item) for item in value.split())
        except ValueError as error:
            raise AuditError("Non-numeric network data") from error
    require(option == ["#", "HZ", "S", "RI", "R", "50"], "Wrong option line")
    require(set(comments) == set(range(1, ports + 1)), "Incomplete named-port map")
    require(all(math.isfinite(item) for item in tokens), "Non-finite network data")
    width = 1 + 2 * ports * ports
    require(len(tokens) > 0 and len(tokens) % width == 0, "Incomplete matrix records")
    records = [tokens[start : start + width] for start in range(0, len(tokens), width)]
    frequencies = [row[0] for row in records]
    require(
        frequencies[0] >= 0
        and all(right > left for left, right in zip(frequencies, frequencies[1:])),
        "Frequency values must be nonnegative and strictly increasing",
    )
    return [comments[index] for index in range(1, ports + 1)], records


def spice_port_order(text):
    entries = [line.split() for line in text.splitlines() if line.startswith("S1 ")]
    require(len(entries) == 1, "Expected one extracted S1 network")
    row = entries[0]
    require(row[-1] == 'FQMODEL="ModelTS"', "Unexpected extracted-network model")
    return row[1:-1]


def cfg_frequencies(text):
    lines = text.splitlines()
    counts = [line.split()[1] for line in lines if line.startswith("Num_Frequency_Points ")]
    require(len(counts) == 1 and lines.count("Custom_Frequency") == 1, "Wrong sweep format")
    count = int(counts[0])
    start = lines.index("Custom_Frequency") + 1
    try:
        result = [float(item) for item in lines[start : start + count]]
    except ValueError as error:
        raise AuditError("Incomplete command-file sweep") from error
    require(len(result) == count, "Incomplete command-file sweep")
    return result


def analyze(directory):
    import numpy as np

    base = Path(directory)
    blobs = {name: (base / name).read_bytes() for name in FILES}
    evidence = []
    for name, (size, digest) in FILES.items():
        require(
            len(blobs[name]) == size and sha256(blobs[name]) == digest, "Evidence differs: " + name
        )
        evidence.append({"file": name, "bytes": size, "sha256": digest})
    manifest = json.loads((base / "native-export-manifest.json").read_text())
    require(
        len(manifest) == len(FILES) and {entry["file"] for entry in manifest} == set(FILES),
        "Native export manifest differs",
    )
    for entry in manifest:
        require(
            (entry["bytes"], entry["sha256"]) == FILES[entry["file"]],
            "Native manifest hash differs",
        )
    s_name = "p.siwaveresults/Designer/r9.s18p"
    names, records = parse_touchstone(blobs[s_name].decode(), 18)
    sp = blobs["p.siwaveresults/Designer/r9.sp"].decode()
    require(names == PORTS == spice_port_order(sp), "Native port order differs")
    require(
        not any(re.match(r"^[RCL]\w*\s+", line, re.I) for line in sp.splitlines()),
        "Unexpected external R/L/C lines; embedded-component assumption needs review",
    )
    array = np.asarray(records)
    frequency = array[:, 0]
    cfg = blobs["p.siwaveresults/0000_Siwizard_Sim/0000_Siwizard_Sim.cfg"].decode()
    require(
        len(records) == 827 and frequency[0] == 0 and frequency[-1] == 5e9,
        "Sweep differs from reviewed native extraction",
    )
    require(np.array_equal(frequency, cfg_frequencies(cfg)), "Command-file sweep differs")
    require("GlobalTemperature 20" in cfg.splitlines(), "Expected native 20 C setting")
    pairs = array[:, 1:].reshape((-1, 18, 18, 2))
    network = pairs[:, :, :, 0] + 1j * pairs[:, :, :, 1]
    identity = np.eye(18)
    condition = float(np.linalg.cond(identity + network[0]))
    require(condition < 1e8, "DC admittance conversion too ill-conditioned")
    dc_y = np.linalg.solve((identity + network[0]).T, (identity - network[0]).T).T / 50
    band = (frequency >= 10e6) & (frequency <= 100e6)
    channels = []
    for signal, source, sink, reference, nominal in CHANNELS:
        mutual = dc_y[sink - 1, source - 1]
        require(abs(mutual) > 0, "Missing DC bridge: " + signal)
        reciprocal = -1 / mutual
        transfer = network[:, sink - 1, source - 1]
        require(np.min(np.abs(transfer[band])) > 1e-3, "Phase delay near a transmission null")
        delay = -np.gradient(np.unwrap(np.angle(transfer)), 2 * np.pi * frequency)
        channels.append(
            {
                "signal": signal,
                "source_port": source,
                "sink_port": sink,
                "existing_series_component": reference,
                "verified_component_nominal_ohm": nominal,
                "dc_mutual_admittance_real_s": float(mutual.real),
                "dc_mutual_admittance_imag_s": float(mutual.imag),
                "negative_reciprocal_dc_mutual_admittance_real_ohm": float(reciprocal.real),
                "negative_reciprocal_dc_mutual_admittance_imag_ohm": float(reciprocal.imag),
                "matched_50ohm_group_delay_10_to_100mhz_s": {
                    "sampled_frequencies": int(np.sum(band)),
                    "minimum": float(np.min(delay[band])),
                    "maximum": float(np.max(delay[band])),
                },
            }
        )
    singular_max = np.linalg.svd(network, compute_uv=False)[:, 0]
    peak = int(np.argmax(singular_max))
    ce = readback.parse_ce(blobs["corrected-rmii.ce"].decode())
    correction = json.loads(blobs["rmii-resistor-correction-preparation.json"].decode())
    verified = readback.verify_records(correction, ce)
    prep = json.loads(blobs["rmii-batch-preparation.json"].decode())
    require(
        prep["source_preserved"] is True and prep["requested_uniform_temperature_c"] == 20,
        "Source/temperature scope differs",
    )
    require(
        prep["preliminary_materials"]
        and all(item["df"] == 0 for item in prep["preliminary_materials"].values()),
        "Preliminary zero-loss material assumption differs",
    )
    require(
        all((base / name).read_bytes() == data for name, data in blobs.items()),
        "Evidence changed during analysis",
    )
    return {
        "schema_version": 1,
        "recorded_on": "2026-12-07",
        "status": "NATIVE_EXTRACTION_NUMERIC_AUDIT_NOT_TIMING_ACCEPTANCE",
        "solver_run_by_this_analysis": False,
        "hardware_resistor_selected": False,
        "timing_pass": False,
        "board_pass": False,
        "format_reference": {
            "title": "IBIS Touchstone File Format Specification 2.0",
            "url": "https://ibis.org/touchstone_ver2.0/touchstone_ver2_0.pdf",
            "pages": "5, 17-18",
            "scope": "Original v1 syntax and row-wise ordering for three-plus-port matrices",
        },
        "evidence": evidence,
        "source": {
            "native_project_sha256": prep["source_sha256"],
            "raw_odb_sha256": prep["input_odb_sha256"],
            "import_compat_sha256": prep["actual_import_archive_sha256"],
            "source_preserved_readback": True,
        },
        "matrix": {
            "ports": 18,
            "ordering": "ROW_MAJOR_TOUCHSTONE_V1_3PLUS_PORTS",
            "format": "HZ S RI R 50",
            "named_port_comments_match_spice_order": True,
            "finite_values": True,
            "strictly_increasing_frequencies": True,
            "frequency_points": len(records),
            "frequency_start_hz": float(frequency[0]),
            "frequency_end_hz": float(frequency[-1]),
            "frequencies_match_native_command_file": True,
            "port_names": names,
        },
        "native_settings": {
            "global_temperature_c": 20,
            "first_order": "First_Order" in cfg.splitlines(),
            "automatic_mesh": "Mesh_Auto" in cfg.splitlines(),
            "skip_dc_short_error_checks": "SkipDcShortErrorChecks" in cfg.splitlines(),
            "skip_disjoint_net_error_checks": "SkipDisjointNetErrorChecks" in cfg.splitlines(),
            "preliminary_materials": True,
            "dielectric_loss_factor": 0,
            "actual_adaptive_convergence_verified": False,
        },
        "corrected_resistor_readback": {
            "defined_rlc_count": verified["defined_rlc_count"],
            "active_rlc_count": verified["active_rlc_count"],
            "verified_replacements": verified["verified_replacements"],
            "explicit_external_resistor_lines_in_native_spice": 0,
            "interpretation": (
                "DC Y is consistent with corrected 33/10/10/10 ohm components plus copper "
                "already embedded in S18P; do not add these four components again."
            ),
        },
        "dc_admittance_method": {
            "formula": "Y=(I-S) inverse(I+S) / 50 ohm, evaluated at native f=0",
            "condition_number_i_plus_s": condition,
            "mutual_reciprocal_is_exact_component_value": False,
            "scope": (
                "-1/Yij is a coupled-network mutual-admittance diagnostic, not an independently "
                "measured component resistance or exact endpoint two-terminal resistance."
            ),
        },
        "channels": channels,
        "sampled_network_observations": {
            "maximum_absolute_reciprocity_residual": float(
                np.max(np.abs(network - network.transpose(0, 2, 1)))
            ),
            "maximum_sampled_singular_value": float(singular_max[peak]),
            "frequency_of_maximum_singular_value_hz": float(frequency[peak]),
            "interpretation": (
                "The approximately 1e-10 singular-value excursion is at numerical scale; "
                "no continuous-band passivity or fit/stability signoff is inferred."
            ),
        },
        "limitations": [
            (
                "Group delay is a sampled phase-slope diagnostic with all other ports terminated "
                "in 50 ohm, not CMOS input loading, receiver threshold crossing or clock-relative "
                "setup/hold slack."
            ),
            (
                "Only nine native frequency samples lie between 10 and 100 MHz; "
                "delay derivatives use neighboring nonuniform samples."
            ),
            "50 ohm port normalization is not measured trace impedance.",
            (
                "The native default stimulus, IBIS binding, simultaneous switching, receiver "
                "thresholds and clock timing require separately guarded transient analysis."
            ),
            (
                "Native command-file error-check bypass flags are recorded, not a connectivity "
                "or mesh-convergence acceptance."
            ),
            (
                "The preliminary Dk/zero-Df model does not qualify actual laminate loss, all PVT "
                "corners, PHY analog link or the current live CAD after further edits."
            ),
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = analyze(args.directory)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(result["status"])


if __name__ == "__main__":
    main()
