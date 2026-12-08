"""Independently reparse the downloaded Dec8 CSVs with reviewed Python3 math.

Reads existing evidence only. Does not run Ansys, alter sources or select parts.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import zipfile
from pathlib import Path

import aedt_run_rmii18_case as frozen_core
import aedt_run_rmii_dec8 as adapter
import analyze_rmii18_case as reviewed
import qualify_rmii_dec8_channel as qualifier

ARCHIVE_SHA = "240a29ef7e6238f0507547e6bc7f95cd1031ef86e33043b66fe0388bda997a63"
TRUSTED = {
    "d8f-all_pads.csv": "be1ac36d3ebae3282810360a32ae3da235d7daef8a21b2356cdbc4594de65355",
    "d8f-logic_controls.csv": "b92c6fb6d0ecc93d3bc6a1e4592deac41e249517c1c5dc23c3c06938bd2db52a",
    "d8f-native-waveform-analysis.json": (
        "0661969f1faaf501eb18cbca094e03cb5e6b5eb6893c55bdcc580f290b4c1f5c"
    ),
    "dec8-channel-qualification.json": (
        "11c8c958be9511078a1b992938d695a98041ca397c8a3365c9cf69556fec425f"
    ),
    "SIwizard1.s18p": "e4550e10d0a5652433a1cb046a20dcf726e8950e641956f9d2c057f824c26606",
    "SIwizard1.sp": "0b87a0d3996dff37356dd1e2c0661b213b5b21d7065dca8e653736b7ba7e349c",
}
PATH_PINS = (
    ("MDC", "U1", "27", "U9", "13", 200),
    ("MDIO_MAC_TO_PHY_ONLY", "U1", "36", "U9", "12", 200),
    ("TXD0", "U1", "73", "U9", "17", 20),
    ("TXD1", "U1", "74", "U9", "18", 20),
    ("TX_EN", "U1", "126", "U9", "16", 20),
    ("RXD1", "U9", "7", "U1", "45", 20),
    ("CRS_DV", "U9", "11", "U1", "43", 20),
    ("RXD0", "U9", "8", "U1", "44", 20),
    ("REF_CLK", "U9", "14", "U1", "35", 10),
)


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def compare(actual, expected, location, stats):
    """Compare full records; tolerances are arithmetic comparisons, not masks."""
    if isinstance(expected, dict):
        require(
            isinstance(actual, dict) and set(actual) == set(expected), location + ": keys differ"
        )
        for key in expected:
            compare(actual[key], expected[key], location + "." + str(key), stats)
    elif isinstance(expected, list):
        require(
            isinstance(actual, list) and len(actual) == len(expected),
            location + ": length differs",
        )
        for index, value in enumerate(expected):
            compare(actual[index], value, location + "[%d]" % index, stats)
    elif isinstance(expected, float):
        require(
            type(actual) in (int, float) and math.isfinite(actual), location + ": nonfinite/type"
        )
        delta = abs(actual - expected)
        require(
            math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-18),
            location + ": numeric mismatch",
        )
        stats["numeric_comparisons"] += 1
        stats["maximum_absolute_numeric_difference"] = max(
            stats["maximum_absolute_numeric_difference"], delta
        )
    else:
        require(
            type(actual) is type(expected) and actual == expected,
            location + ": value/type differs",
        )
        stats["exact_scalar_comparisons"] += 1


def checked_packet(archive, extracted):
    archive_bytes = archive.read_bytes()
    require(sha(archive_bytes) == ARCHIVE_SHA, "Wrong downloaded archive")
    with zipfile.ZipFile(archive) as packet:
        names = packet.namelist()
        require(len(names) == len(set(names)) == 24, "Unexpected/duplicate ZIP members")
        require(
            all(Path(n).name == n and ":" not in n and "\\" not in n for n in names),
            "Unsafe member name",
        )
        manifest = json.loads(packet.read("manifest.json"))
        require(isinstance(manifest, list) and len(manifest) == 23, "Wrong transfer manifest")
        require(
            {r["name"] for r in manifest} == set(names) - {"manifest.json"},
            "Manifest membership differs",
        )
        for row in manifest:
            data = packet.read(row["name"])
            require(
                len(data) == row["bytes"] and sha(data) == row["sha256"],
                "ZIP asset differs:" + row["name"],
            )
            require(
                (extracted / row["name"]).read_bytes() == data,
                "Extracted asset differs:" + row["name"],
            )
        for name, expected in TRUSTED.items():
            require(sha(packet.read(name)) == expected, "Trusted source differs:" + name)
        require(
            (extracted / "manifest.json").read_bytes() == packet.read("manifest.json"),
            "Extracted manifest differs",
        )
    return manifest


def settling_summary(events):
    settled = [
        e["receiver_settling"]["sampled_settling_after_midpoint_s"]
        for e in events
        if e["receiver_settling"].get("available")
        and e["receiver_settling"].get("settled_by_window_end")
    ]
    return {
        "half_band_v": 0.165,
        "available_event_count": sum(
            e["receiver_settling"].get("available", False) for e in events
        ),
        "settled_event_count": len(settled),
        "time_after_midpoint_min_s": min(settled) if settled else None,
        "time_after_midpoint_max_s": max(settled) if settled else None,
        "receiver_acceptance": False,
    }


def verify(archive, extracted, output, findings):
    require(not output.exists() and not findings.exists(), "Refuse existing output")
    require(
        sha(Path(reviewed.__file__).read_bytes())
        == "6df41a5328c13df2723508ab5a18c311c47495bb336629bfca2662e9620e3b1e",
        "Reviewed Python3 waveform math changed",
    )
    require(
        sha(Path(reviewed.metrics.__file__).read_bytes())
        == "017041cfc4de3ba0cba1cc5543ef8f1a16c7c4a6afd64d700d9b73a3ad342d63",
        "Reviewed crossing math changed",
    )
    require(
        sha(Path(adapter.__file__).read_bytes())
        == "d019c1d0fa63185748cd763e8ffb8e5083e51f2f43fb69142b524e9c1c28d6a6",
        "Reviewed circuit derivation changed",
    )
    checked_packet(archive, extracted)
    native = json.loads((extracted / "d8f-native-waveform-analysis.json").read_text())
    summary = json.loads((extracted / "d8f-run-summary.json").read_text())
    qualification_path = extracted / "dec8-channel-qualification.json"
    qualification = json.loads(qualification_path.read_text())
    require(
        native["status"] == "ACTUAL_NATIVE_DEC8_NINE_PATH_800NS_CHARACTERIZATION_NO_ACCEPTANCE"
        and native["case"] == summary["case"] == "d8f",
        "Wrong completed case",
    )
    require(
        summary["status"] == "NATIVE_TRANSIENT_AND_EXPORTS_COMPLETED_NO_ACCEPTANCE",
        "Native completion missing",
    )
    original_bytes = (extracted / "SIwizard1.sp").read_bytes()
    original = original_bytes.decode("utf-8-sig")
    netlist_facts = qualifier.netlist_facts(original, qualification["network"])
    require(
        netlist_facts == qualification["netlist"], "Strict original pin/model/package facts differ"
    )
    bindings = netlist_facts["bindings"]
    adapter.load_runner(
        frozen_core.__file__, str(qualification_path), TRUSTED[qualification_path.name]
    )
    expected_derived = adapter.transform(original, 0).encode()
    require(
        sha(expected_derived) == native["derived_netlist_sha256"] == summary["netlist_sha256"],
        "Expected derived-circuit hash differs",
    )
    require(
        native["network_sha256"] == summary["network_sha256"] == TRUSTED["SIwizard1.s18p"]
        and native["original_netlist_sha256"]
        == summary["fresh_original_netlist_sha256"]
        == TRUSTED["SIwizard1.sp"],
        "Channel source hashes differ",
    )
    require(
        native["run_summary_sha256"] == sha((extracted / "d8f-run-summary.json").read_bytes()),
        "Summary hash differs",
    )
    require(
        native["native_log_sha256"] == summary["native_log_sha256"], "Reported log hashes differ"
    )
    ports = qualification["network"]["ports"]
    controls = ["eyesrc_driver" + str(i) for i in range(9)]
    time, pads, pad_meta = reviewed.read_table(
        extracted / "d8f-all_pads.csv", ports + ["n3", "n4", "n5"], 8e-7
    )
    control_time, control, control_meta = reviewed.read_table(
        extracted / "d8f-logic_controls.csv", controls, 8e-7
    )
    require(
        time == control_time
        and len(time)
        == native["exports"]["all_pads"]["samples"]
        == native["exports"]["logic_controls"]["samples"],
        "Actual CSV time grids/sample counts differ",
    )
    compare_stats = {
        "numeric_comparisons": 0,
        "exact_scalar_comparisons": 0,
        "maximum_absolute_numeric_difference": 0.0,
    }
    mapping = {
        (ref, pin): (index, mode, node) for index, (ref, pin, mode, node) in enumerate(bindings)
    }
    rows = []
    require(set(native["paths"]) == {row[0] for row in PATH_PINS}, "Wrong nine path identities")
    for signal, dr, dp, rr, rp, ui in PATH_PINS:
        index, driver_mode, driver = mapping[dr, dp]
        _, receiver_mode, receiver = mapping[rr, rp]
        require(
            driver_mode is True
            and receiver_mode is False
            and index < 9
            and netlist_facts["new_ui_ns_by_source"][index] == ui,
            "Wrong physical control binding",
        )
        recalculated = reviewed.path_diagnostics(
            time, control[controls[index]], pads[driver], pads[receiver], ui
        )
        recalculated.update(
            driver_board_side_node=driver,
            receiver_pcb_pad_node=receiver,
            control_node=controls[index],
            driver_waveform=reviewed.pad_statistics(time, pads[driver]),
            receiver_waveform=reviewed.pad_statistics(time, pads[receiver]),
        )
        recalculated["receiver_events_with_repeated_nominal_threshold_crossings"] = sum(
            any(n > 1 for n in e["receiver"]["crossing_counts"].values())
            for e in recalculated["events"]
        )
        recalculated["receiver_events_with_ambiguous_midpoint"] = sum(
            not e["receiver"]["unique_midpoint"] for e in recalculated["events"]
        )
        recalculated["receiver_sampled_settling_summary"] = settling_summary(
            recalculated["events"]
        )
        compare(native["paths"][signal], recalculated, "paths." + signal, compare_stats)
        rows.append(
            {
                "signal": signal,
                "driver_node": driver,
                "receiver_node": receiver,
                "control_node": controls[index],
                "receiver_min_v": min(pads[receiver]),
                "receiver_max_v": max(pads[receiver]),
                "receiver_events_with_repeated_nominal_threshold_crossings": recalculated[
                    "receiver_events_with_repeated_nominal_threshold_crossings"
                ],
                "receiver_events_with_ambiguous_midpoint": recalculated[
                    "receiver_events_with_ambiguous_midpoint"
                ],
                "sampled_settling": recalculated["receiver_sampled_settling_summary"],
                "external_pad_delay": recalculated["propagation_summary"],
            }
        )
    ci, _, clock_driver = mapping["U9", "14"]
    clock_receiver = mapping["U1", "35"][2]
    clock = {
        "phy_output_pad": reviewed.clock_statistics(time, pads[clock_driver]),
        "mcu_input_pad": reviewed.clock_statistics(time, pads[clock_receiver]),
        "logic_control": reviewed.clock_statistics(time, control[controls[ci]], 0.5),
    }
    compare(native["clock"], clock, "clock", compare_stats)
    safe_clock = {
        k: {name: value for name, value in v.items() if name != "complete_cycles"}
        for k, v in clock.items()
    }
    for key in safe_clock:
        safe_clock[key]["complete_cycle_count"] = len(clock[key]["complete_cycles"])
    result = {
        "schema_version": 1,
        "date": "2026-12-08",
        "status": "LOCAL_RAW_CSV_RECOMPUTATION_MATCHES_NATIVE_ANALYSIS_NO_HARDWARE_ACCEPTANCE",
        "archive": {
            "file": archive.name,
            "bytes": archive.stat().st_size,
            "sha256": ARCHIVE_SHA,
            "zip_members_verified": 24,
            "manifest_asset_hashes_verified": 23,
        },
        "trusted_assets": TRUSTED,
        "independent_local_raw_download_verification_completed": True,
        "strict_source_netlist_pin_model_package_facts_verified": True,
        "physical_pin_bindings_verified": 18,
        "expected_derived_circuit_reconstruction_matches_native_reported_hash": True,
        "actual_derived_file_independently_downloaded": False,
        "full_eight_asset_native_source_custody_independently_rechecked": False,
        "native_log_independently_downloaded_and_reparsed": False,
        "csv": {
            "samples": len(time),
            "start_s": time[0],
            "end_s": time[-1],
            "pad_nodes": len(pads),
            "control_nodes": len(control),
            "pad_control_grids_identical": True,
            "pad_time_unit": pad_meta["time_unit"],
            "control_time_unit": control_meta["time_unit"],
            "pad_native_voltage_units": pad_meta["native_voltage_units_by_node"],
            "control_native_voltage_units": control_meta["native_voltage_units_by_node"],
            "comparison_voltage_unit": "V",
            "sample_step_min_s": min(b - a for a, b in zip(time, time[1:])),
            "sample_step_max_s": max(b - a for a, b in zip(time, time[1:])),
        },
        "comparison": {
            "full_path_records_matched": 9,
            "full_clock_records_matched": 3,
            "relative_arithmetic_tolerance": 1e-12,
            "absolute_arithmetic_tolerance": 1e-18,
            "tolerances_are_electrical_acceptance_masks": False,
            **compare_stats,
        },
        "paths": rows,
        "clock": safe_clock,
        "native_solver_reported": native["native_solver"],
        "local_math_source": "tools/siwave/analyze_rmii18_case.py",
        "local_math_sha256": sha(Path(reviewed.__file__).read_bytes()),
        "original_global_dc_guard_failure_waived": False,
        "waveform_math_match_is_timing_or_board_pass": False,
        "board_pass": False,
        "timing_pass": False,
        "limitations": [
            "This verifies downloaded waveform math and transferred bytes, "
            "not hardware or PVT operation",
            "Original SP/S18P/analysis/CSVs are locally hash-verified; the complete eight-asset "
            "source bundle, raw circuit log and actual derived netlist "
            "were not all in this packet",
            "Independent stimuli have no internal clock-to-output, coherent protocol, "
            "MDIO turnaround or setup/hold acceptance",
            "Nominal thresholds and +/-0.165 V settling are diagnostics; "
            "a band miss is not by itself a receiver logic failure",
            "The separate global effective-resistance guard remains failed; "
            "branch-admittance evidence is distinct",
        ],
    }
    lines = [
        "Fresh d8f: independent local waveform verification",
        "",
        "Actual ZIP and all 23 manifest assets verified. Reparsed both native CSVs:",
        "%d samples, 21 pad nodes and 9 controls, full 0..800 ns with identical grids."
        % len(time),
        "Controls were exported in mV and converted to V.",
        "",
        "All nine full path records and all three clock records match the reviewed",
        "Python3 recalculation of extrema, crossings, settling and pad delays.",
        "",
        "Signal                   Receiver min V    Receiver max V",
    ]
    for row in rows:
        lines.append(
            "%-24s %14.9f %17.9f" % (row["signal"], row["receiver_min_v"], row["receiver_max_v"])
        )
    lines.extend(
        [
            "",
            "This is a waveform-analysis verification, not a board-order or timing approval.",
            "The raw native log and complete eight-asset source set were not all transferred;",
            "their previously observed native guards are not relabeled as local reparses.",
            "Nominal +/-0.165 V settling-band misses are not automatically logic failures.",
        ]
    )
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    findings.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("LOCAL_D8F_FULL_RECORD_MATCH", compare_stats)
    for row in rows:
        print(row["signal"], row["receiver_min_v"], row["receiver_max_v"])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("extracted", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--findings", required=True, type=Path)
    args = parser.parse_args()
    verify(args.archive, args.extracted, args.output, args.findings)


if __name__ == "__main__":
    main()
