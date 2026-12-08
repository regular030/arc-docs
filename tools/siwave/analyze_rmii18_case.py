"""Read actual all-nine-path/18-port RMII diagnostic exports; never solve.

python tools/siwave/analyze_rmii18_case.py ASSETS --config CASE.sp.preparation.json
 --summary CASE-run-summary.json --output NEW.json --plot NEW.png [--archive ZIP]

The nine independent controls are shape stimuli, not a MAC/PHY timing model or
coherent Ethernet/SMI traffic. No internal TCO or clock-relative pass is invented.
"""

import argparse
import bisect
import csv
import datetime
import io
import json
import math
import re
from pathlib import Path

import aedt_run_rmii18_case as native
import analyze_pb12_siwizard as assets
import analyze_rmii_model_sensitivity as shared
import inspect_siwizard_outputs as metrics

# Indexes are independently checked against the downloaded generated r9 SP.
# For TX optional R, n3/n4/n5 are package board-side BEFORE the ideal candidate;
# named network ports are AFTER it. PHY output resistors remain in the channel.
PATHS = (
    ("MDC", 0, native.PORTS[2], native.PORTS[1], 200),
    ("MDIO_MAC_TO_PHY_ONLY", 1, native.PORTS[4], native.PORTS[3], 200),
    ("TXD0", 2, "n3", native.PORTS[8], 20),
    ("TXD1", 3, "n4", native.PORTS[10], 20),
    ("TX_EN", 4, "n5", native.PORTS[12], 20),
    ("RXD1", 5, native.PORTS[15], native.PORTS[7], 20),
    ("CRS_DV", 6, native.PORTS[17], native.PORTS[0], 20),
    ("RXD0", 7, native.PORTS[16], native.PORTS[6], 20),
    ("REF_CLK", 8, native.PORTS[14], native.PORTS[5], 10),
)
PAD_NODES = native.PORTS + ["n3", "n4", "n5"]
CONTROL_NODES = ["eyesrc_driver" + str(i) for i in range(9)]
LEVELS = {"10": 0.33, "50": 1.65, "90": 2.97}


def read_table(path, expected_nodes, duration_s=4e-7):
    raw = path.read_bytes()
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    header = reader.fieldnames or []
    metrics.require(len(header) == len(set(header)), "Duplicate waveform columns")
    clocks = [(c, re.fullmatch(r"Time\s*\[(s|ns|ps)\]", c)) for c in header]
    clocks = [(c, m[1]) for c, m in clocks if m]
    metrics.require(len(clocks) == 1, "Expected one explicitly labeled time column")
    time_column, unit = clocks[0]
    scale = {"s": 1, "ns": 1e-9, "ps": 1e-12}[unit]
    columns, voltage_units = {}, {}
    for node in expected_nodes:
        matches = [
            (c, re.fullmatch(r"V\(" + re.escape(node) + r"\) \[(V|mV)\]", c)) for c in header
        ]
        matches = [(c, m[1]) for c, m in matches if m]
        metrics.require(len(matches) == 1, "Expected one explicitly unit-labeled waveform node")
        columns[node], voltage_units[node] = matches[0]
    metrics.require(
        set(header) == {time_column} | set(columns.values()),
        "Unexpected/missing native waveform node or units",
    )
    time, samples = [], {node: [] for node in expected_nodes}
    for row in reader:
        metrics.require(
            None not in row and all(v is not None for v in row.values()),
            "Unexpected or incomplete waveform row",
        )
        t = float(row[time_column]) * scale
        values = {
            n: float(row[c]) * (1 if voltage_units[n] == "V" else 0.001)
            for n, c in columns.items()
        }
        metrics.require(
            math.isfinite(t) and all(math.isfinite(v) for v in values.values()),
            "Nonfinite waveform data",
        )
        metrics.require(not time or t > time[-1], "Time must strictly increase")
        time.append(t)
        for node, value in values.items():
            samples[node].append(value)
    metrics.require(
        len(time) >= 3 and abs(time[0]) <= 1e-15 and abs(time[-1] - duration_s) <= 1e-15,
        "Expected full 0..%g ns waveform" % (duration_s * 1e9),
    )
    return (
        time,
        samples,
        {
            "source": assets.identify(path),
            "time_column": time_column,
            "time_unit": unit,
            "voltage_unit": "V",
            "native_voltage_units_by_node": voltage_units,
            "samples": len(time),
        },
    )


def pad_statistics(time, voltage):
    return {
        "sample_min_v": min(voltage),
        "sample_max_v": max(voltage),
        "nominal_threshold_crossings_s": {
            key: {
                "rising": metrics.crossings(time, voltage, value)[0],
                "falling": metrics.crossings(time, voltage, value)[1],
            }
            for key, value in LEVELS.items()
        },
        "thresholds_v": LEVELS,
        "receiver_acceptance": False,
    }


def edge_in_window(time, voltage, reference, rising, half_ui):
    end, direction = reference + half_ui, 0 if rising else 1
    crossings = {
        key: [
            t for t in metrics.crossings(time, voltage, value)[direction] if reference <= t < end
        ]
        for key, value in LEVELS.items()
    }
    counts = {key: len(times) for key, times in crossings.items()}
    values = {key: times[0] if len(times) == 1 else None for key, times in crossings.items()}
    order = ("10", "50", "90") if rising else ("90", "50", "10")
    unique = all(values[key] is not None for key in order)
    ordered = unique and all(values[a] <= values[b] for a, b in zip(order, order[1:]))
    return {
        "window_s": [reference, end],
        "crossing_counts": counts,
        "unique_midpoint": values["50"] is not None,
        "midpoint_s": values["50"],
        "crossings_10_50_90_s": values,
        "unique_ordered_thresholds": ordered,
        "duration_10_90_s": abs(values["90"] - values["10"]) if ordered else None,
        "receiver_acceptance": False,
    }


def settling(time, voltage, midpoint, rising, half_ui):
    facts = {
        "available": False,
        "half_band_v": 0.165,
        "target_v": 3.3 if rising else 0.0,
        "observation_after_midpoint_s": half_ui,
        "receiver_acceptance": False,
        "method": "First native sample after last nominal +/-0.165 V band violation",
    }
    if midpoint is None or midpoint + half_ui > time[-1]:
        return facts
    lo, hi = bisect.bisect_left(time, midpoint), bisect.bisect_right(time, midpoint + half_ui)
    if hi <= lo:
        return facts
    bad = [i for i in range(lo, hi) if abs(voltage[i] - facts["target_v"]) > 0.165]
    candidate = bad[-1] + 1 if bad else lo
    facts.update(available=True, settled_by_window_end=candidate < hi)
    if candidate < hi:
        facts["sampled_settling_after_midpoint_s"] = time[candidate] - midpoint
        facts["sampled_settling_time_s"] = time[candidate]
    return facts


def path_diagnostics(time, control, driver, receiver, ui_ns):
    half_ui = ui_ns * 0.5e-9
    events = []
    for direction, references in zip((True, False), metrics.crossings(time, control, 0.5)):
        for reference in references:
            source = edge_in_window(time, driver, reference, direction, half_ui)
            target = edge_in_window(time, receiver, reference, direction, half_ui)
            event = {
                "direction": "rising" if direction else "falling",
                "control_midpoint_s": reference,
                "driver": source,
                "receiver": target,
                "propagation_available": source["unique_midpoint"] and target["unique_midpoint"],
                "receiver_settling": settling(
                    time, receiver, target["midpoint_s"], direction, half_ui
                ),
            }
            if event["propagation_available"]:
                delay = target["midpoint_s"] - source["midpoint_s"]
                event.update(
                    external_pad_to_pad_50_delay_s=delay, negative_delay_diagnostic=delay < 0
                )
            events.append(event)
    events.sort(key=lambda row: row["control_midpoint_s"])
    summary = {}
    for direction in ("rising", "falling"):
        available = [
            row["external_pad_to_pad_50_delay_s"]
            for row in events
            if row["direction"] == direction and row["propagation_available"]
        ]
        summary[direction] = {
            "events": sum(row["direction"] == direction for row in events),
            "unambiguous_propagation_events": len(available),
            "delay_min_s": min(available) if available else None,
            "delay_max_s": max(available) if available else None,
        }
    return {
        "stimulus_ui_ns": ui_ns,
        "event_association": "Own logic control, following half UI",
        "events": events,
        "propagation_summary": summary,
        "internal_mac_or_phy_tco_modelled": False,
        "midpoint_difference_is_physical_flight_time": False,
        "clock_relative_setup_hold_computed": False,
        "timing_pass": False,
    }


def clock_statistics(time, voltage, threshold=1.65):
    rising, falling = metrics.crossings(time, voltage, threshold)
    cycles, ambiguous = [], 0
    for start, stop in zip(rising, rising[1:]):
        edges = [t for t in falling if start < t < stop]
        if len(edges) != 1:
            ambiguous += 1
            continue
        period, high = stop - start, edges[0] - start
        cycles.append(
            {
                "rising_start_s": start,
                "period_s": period,
                "high_s": high,
                "low_s": period - high,
                "duty_high_fraction": high / period,
            }
        )
    return {
        "available": bool(cycles),
        "threshold_v": threshold,
        "complete_cycles": cycles,
        "ambiguous_cycle_intervals": ambiguous,
        "raw_rising_count": len(rising),
        "raw_falling_count": len(falling),
        "period_min_s": min((r["period_s"] for r in cycles), default=None),
        "period_max_s": max((r["period_s"] for r in cycles), default=None),
        "duty_min_fraction": min((r["duty_high_fraction"] for r in cycles), default=None),
        "duty_max_fraction": max((r["duty_high_fraction"] for r in cycles), default=None),
        "frequency_min_hz": min((1 / r["period_s"] for r in cycles), default=None),
        "frequency_max_hz": max((1 / r["period_s"] for r in cycles), default=None),
        "clock_acceptance": False,
        "frequency_variation_is_oscillator_jitter_qualification": False,
    }


def _inspect_case(root, config_path, summary_path, native_api, pad_nodes, path_map, duration_s):
    """Internal fixed-profile reader; public inspect_case stays 400ns/21 pads."""
    native = native_api
    config, summary = shared.load_json(config_path), shared.load_json(summary_path)
    case = config["case_stem"]
    metrics.require(
        case in native.ALLOWED_CASES
        and config["driver_resistance_ohm"] == native.ALLOWED_CASES[case]
        and config["expected_maxstep_s"] == 5e-11,
        "Wrong full-RMII case",
    )
    metrics.require(
        summary.get("status") == "NATIVE_TRANSIENT_AND_EXPORTS_COMPLETED_NO_ACCEPTANCE"
        and summary.get("case") == case
        and summary.get("logical_signals") == 9
        and summary.get("network_ports") == 18
        and summary.get("old_pin128_route_reused") is False
        and summary.get("old_two_port_channel_reused") is False
        and summary.get("all_coupled_ports_preserved") is True
        and summary.get("existing_series_resistors_already_embedded_in_channel") is True
        and summary.get("internal_mac_tco_implemented") is False
        and summary.get("firmware_slew_verified") is False
        and summary.get("board_pass") is False
        and all(
            summary.get(k) is True
            for k in (
                "source_netlist_preserved",
                "source_network_preserved",
                "fresh_original_preserved",
                "all_six_extraction_sources_preserved",
                "vendor_model_files_preserved",
            )
        ),
        "Incomplete or wrong native summary",
    )
    metrics.require(
        summary["netlist_sha256"] == config["netlist_sha256"]
        and summary["network_sha256"] == config["network_sha256"] == native.NETWORK_SHA256
        and summary["fresh_original_netlist_sha256"]
        == config["original_netlist_sha256"]
        == native.SP_SHA256,
        "Original/derived/coupled network hashes differ",
    )
    sources = [assets.identify(config_path), assets.identify(summary_path)]
    for name, digest in native.SOURCE_FILES.items():
        sources.append(
            assets.identify(assets.matching_asset(root, name.rsplit("/", 1)[-1], digest))
        )
    sp = assets.matching_asset(root, case + ".sp", config["netlist_sha256"])
    text = shared.read_text(sp)
    original = assets.matching_asset(root, "r9.sp", native.SP_SHA256)
    expected = native.transform(shared.read_text(original), native.ALLOWED_CASES[case])
    metrics.require(
        sp.read_bytes() == expected.encode("utf-8"),
        "Derived full circuit differs beyond the reviewed transform",
    )
    requested = native.verify_netlist(text, config)
    metrics.require(
        summary["requested"] == requested and summary["driver_model"] == requested["driver_model"],
        "Native binding/stimulus request differs",
    )
    metrics.require(
        summary.get("stimulus_derivation") == config.get("stimulus_derivation"),
        "Native stimulus derivation record differs",
    )
    models = config["vendor_model_file_hashes"]
    model_ids = {shared.leaf(p): h for p, h in models.items()}
    metrics.require(
        len(models) == len(model_ids) == 2
        and set(model_ids) == {"stm32h723_730_733_lqfp144.ibs", "lan8742i.ibs"}
        and model_ids["lan8742i.ibs"] == native.LAN_SHA256
        and re.fullmatch(r"[0-9a-f]{64}", model_ids["stm32h723_730_733_lqfp144.ibs"]),
        "Private vendor model identity metadata differs",
    )
    sources.append(assets.identify(sp))
    bindings = [
        {
            key: native.fields(record)[key]
            for key in ("model", "comp_name", "pin_name", "buffer_mode", "pkg_selector", "typ")
        }
        for record in native.records(text)
        if record.lower().startswith("b_io8_")
    ]
    metrics.require(len(bindings) == 18, "Expected eighteen verified per-pin buffer bindings")
    log = assets.matching_asset(root, "*.cir.log", summary["native_log_sha256"])
    log_text = shared.read_text(log)
    parsed = native.parse_log(log_text, 5e-11)
    metrics.require(
        parsed == summary["native_log"]
        and all(math.isfinite(v) for v in parsed["fit_error_records"])
        and (parsed["native_steps"] is None or parsed["native_steps"] > 0),
        "Actual native log differs or has invalid numeric evidence",
    )
    parsed.pop("warnings")
    parsed["large_voltage_ratio_warning"] = "Large voltage ratio" in log_text
    sources.append(assets.identify(log))
    exports = summary["exports"]
    metrics.require(
        len(exports) == 2 and {r["role"] for r in exports} == {"all_pads", "logic_controls"},
        "Expected two known combined CSV exports",
    )
    tables = {}
    for item in exports:
        role = item["role"]
        metrics.require(item["file"] == case + "-" + role + ".csv", "Unexpected export filename")
        path = summary_path.parent / item["file"]
        metrics.require(
            metrics.file_identity(path) == {"bytes": item["bytes"], "sha256": item["sha256"]},
            "Actual combined CSV hash/size mismatch",
        )
        tables[role] = read_table(
            path, pad_nodes if role == "all_pads" else CONTROL_NODES, duration_s
        )
    time, pads, pad_facts = tables["all_pads"]
    ctime, controls, control_facts = tables["logic_controls"]
    metrics.require(time == ctime, "Pad/control CSV time grids differ")
    paths = {}
    for signal, index, driver, receiver, ui_ns in path_map:
        paths[signal] = {
            "driver_board_side_node": driver,
            "receiver_pcb_pad_node": receiver,
            "control_node": CONTROL_NODES[index],
            "driver_waveform": pad_statistics(time, pads[driver]),
            "receiver_waveform": pad_statistics(time, pads[receiver]),
            **path_diagnostics(
                time, controls[CONTROL_NODES[index]], pads[driver], pads[receiver], ui_ns
            ),
        }
    result = {
        "schema_version": 1,
        "recorded_on": datetime.date.today().isoformat(),
        "status": "ACTUAL_NATIVE_COUPLED_NINE_PATH_CHARACTERIZATION_NO_ACCEPTANCE",
        "case": case,
        "observed_duration_s": duration_s,
        "exported_pad_nodes": pad_nodes,
        "ideal_tx_source_resistance_ohm": native.ALLOWED_CASES[case],
        "sources": sources,
        "native_solver": parsed,
        "verified_ibis_bindings_in_generated_order": bindings,
        "native_verified_vendor_model_identities": model_ids,
        "st_lf_normalized_vendor_reference_sha256": native.ST_LF_SHA256,
        "network": {
            "ports": native.PORTS,
            "reference_normalization_ohm": 50,
            "normalization_is_measured_trace_impedance": False,
        },
        "exports": {"all_pads": pad_facts, "logic_controls": control_facts},
        "paths": paths,
        "clock": {
            "phy_output_pad": clock_statistics(time, pads[native.PORTS[14]]),
            "mcu_input_pad": clock_statistics(time, pads[native.PORTS[5]]),
            "logic_control": clock_statistics(time, controls[CONTROL_NODES[8]], 0.5),
        },
        "conditional_datasheet_budget": {
            "source_file": "ethernet-timing-next-cases-2026-12-07.json",
            "phy_clock_mode": "REF_CLK OUT",
            "txd_before_board_uncertainty_ns": 3,
            "txen_before_board_uncertainty_ns": 2,
            "measured_setup_hold_slack_ns": None,
            "reason": "Independent ideal logic stimuli contain no MAC/PHY internal launch timing",
        },
        "limitations": [
            "Shape/coupling diagnostic only; independent data/clock/SMI patterns "
            "are not coherent traffic.",
            "MDIO is MAC-driven only; PHY turnaround and bidirectional contention "
            "are not modelled.",
            "External pad propagation includes candidate or embedded source resistors; "
            "no internal TCO added.",
            "Nominal thresholds/settling bands are diagnostics, "
            "not receiver masks or setup/hold acceptance.",
            "Distorted/coupled waveform midpoint differences may be near zero or negative, "
            "including below the 50 ps step setting; do not treat them as physical flight time.",
            "Typical IBIS, preliminary Dk/Df=0, ideal supplies and one maximum timestep; "
            "no PVT/convergence pass.",
            "Private model bytes are not redistributed; their source hashes and preservation "
            "are from the reviewed native runner's pre/post checks.",
        ],
        "timing_pass": False,
        "board_pass": False,
        "hardware_resistor_selected": False,
        "firmware_slew_verified": False,
    }
    return result, (time, pads)


def inspect_case(root, config_path, summary_path):
    return _inspect_case(root, config_path, summary_path, native, PAD_NODES, PATHS, 4e-7)


def plot(result, waves, path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    time, pads = waves
    fig, axes = plt.subplots(3, 3, figsize=(16, 10), layout="constrained")
    metrics.require(len(result["paths"]) == 9, "Plot requires exactly nine checked paths")
    for axis, (signal, record) in zip(axes.flat, result["paths"].items()):
        driver = record["driver_board_side_node"]
        receiver = record["receiver_pcb_pad_node"]
        axis.plot(
            [t * 1e9 for t in time], pads[driver], label="Driver board-side", color="#64748b", lw=1
        )
        axis.plot(
            [t * 1e9 for t in time], pads[receiver], label="Receiver pad", color="#1565c0", lw=1
        )
        axis.axhline(0, color="#64748b", ls=":", lw=0.5)
        axis.axhline(3.3, color="#64748b", ls=":", lw=0.5)
        axis.set_title(signal, loc="left")
        axis.set(
            xlabel="Time (ns)",
            ylabel="Pad voltage (V)",
            xlim=(0, result.get("observed_duration_s", 4e-7) * 1e9),
        )
        axis.grid(alpha=0.15)
    axes.flat[0].legend(fontsize=8)
    fig.suptitle("All nine paths: actual coupled RMII/SMI waveform diagnostic — " + result["case"])
    fig.supxlabel(
        "Typical buffer shapes, not coherent RMII traffic. "
        "No internal MAC TCO, setup/hold or link pass.",
        fontsize=10,
    )
    fig.savefig(path, dpi=160)
    fig.savefig(path.with_suffix(".svg"))
    plt.close(fig)


def compare_cases(cases):
    metrics.require(set(cases) == {"r9b", "r9s", "r9t"}, "Expected baseline/47/68 cases")
    baseline = cases["r9b"]
    source_names = {
        name.rsplit("/", 1)[-1]: digest for name, digest in native.SOURCE_FILES.items()
    }
    for case, record in cases.items():
        metrics.require(
            record["case"] == case
            and record["ideal_tx_source_resistance_ohm"] == native.ALLOWED_CASES[case]
            and record["status"] == baseline["status"]
            and record["network"] == baseline["network"]
            and record["verified_ibis_bindings_in_generated_order"]
            == baseline["verified_ibis_bindings_in_generated_order"]
            and record["native_verified_vendor_model_identities"]
            == baseline["native_verified_vendor_model_identities"],
            "Candidate channel/buffer/package identity differs",
        )
        for name, digest in source_names.items():
            matches = [s["sha256"] for s in record["sources"] if s["file"] == name]
            metrics.require(matches == [digest], "Candidate extraction source differs: " + name)
    paths = {}
    for signal, *_ in PATHS:
        records = {}
        for case, record in cases.items():
            source = record["paths"][signal]
            records[case] = {
                "receiver_sample_min_v": source["receiver_waveform"]["sample_min_v"],
                "receiver_sample_max_v": source["receiver_waveform"]["sample_max_v"],
                "external_midpoint_differences": source["propagation_summary"],
            }
            for direction in ("rising", "falling"):
                events = [e for e in source["events"] if e["direction"] == direction]
                if events and events[0]["receiver"]["unique_midpoint"]:
                    e = events[0]
                    records[case]["first_" + direction] = {
                        "control_midpoint_s": e["control_midpoint_s"],
                        "receiver_midpoint_s": e["receiver"]["midpoint_s"],
                        "model_control_to_receiver_s": e["receiver"]["midpoint_s"]
                        - e["control_midpoint_s"],
                    }
        shifts = {}
        for direction in ("rising", "falling"):
            field = "first_" + direction
            if all(field in records[c] for c in ("r9s", "r9t")):
                shifts[direction + "_68_minus_47_control_relative_midpoint_s"] = (
                    records["r9t"][field]["model_control_to_receiver_s"]
                    - records["r9s"][field]["model_control_to_receiver_s"]
                )
        paths[signal] = {"cases": records, "receiver_crossing_shape_shifts": shifts}
    return {
        "schema_version": 1,
        "recorded_on": datetime.date.today().isoformat(),
        "status": "ACTUAL_COUPLED_THREE_TX_RESISTOR_COMPARISON_NO_ACCEPTANCE",
        "changed_together": ["TXD0", "TXD1", "TX_EN"],
        "candidate_resistances_ohm": {c: native.ALLOWED_CASES[c] for c in cases},
        "paths": paths,
        "clock_by_case": {
            case: record["clock"]["mcu_input_pad"] for case, record in cases.items()
        },
        "existing_phy_rx_10ohm_and_clock_33ohm_unchanged": True,
        "internal_tco_or_clock_relative_setup_hold_inferred": False,
        "receiver_crossing_shifts_are_model_shape_diagnostics": True,
        "hardware_resistor_selected": False,
        "timing_pass": False,
        "board_pass": False,
    }


def plot_tx_comparison(cases, waves, path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 3, figsize=(16, 8), layout="constrained")
    colors = {"r9b": "#1565c0", "r9s": "#00897b", "r9t": "#e65100"}
    mapping = {row[0]: row[3] for row in PATHS}
    for column, signal in enumerate(("TXD0", "TXD1", "TX_EN")):
        for row, direction in enumerate(("falling", "rising")):
            axis = axes[row, column]
            event = next(
                e for e in cases["r9b"]["paths"][signal]["events"] if e["direction"] == direction
            )
            center = event["control_midpoint_s"] * 1e9
            for case in ("r9b", "r9s", "r9t"):
                time, pads = waves[case]
                axis.plot(
                    [t * 1e9 for t in time],
                    pads[mapping[signal]],
                    color=colors[case],
                    label="%g ohm on all 3 TX outputs" % native.ALLOWED_CASES[case],
                    lw=1.4,
                )
            axis.axhline(0, color="#64748b", ls=":", lw=0.7)
            axis.axhline(3.3, color="#64748b", ls=":", lw=0.7)
            axis.set(xlim=(center - 2, center + 8), xlabel="Time (ns)", ylabel="PHY input pad (V)")
            axis.set_title(signal + " — " + direction, loc="left")
            axis.grid(alpha=0.18)
    axes[0, 0].legend(fontsize=8)
    fig.suptitle("Same coupled 18-port channel: TX damping comparison", fontsize=17)
    fig.supxlabel(
        "47/68 ohms change TXD0, TXD1 and TX_EN together. "
        "Existing PHY RX 10 ohms / clock 33 ohms stay embedded.\n"
        "Typical shape diagnostics; no selected component, MAC TCO, PVT or setup/hold pass.",
        fontsize=10,
    )
    fig.savefig(path, dpi=160)
    fig.savefig(path.with_suffix(".svg"))
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets", type=Path)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--summary", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--plot", required=True, type=Path)
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    metrics.require(
        not any(p.exists() for p in (args.output, args.plot, args.plot.with_suffix(".svg"))),
        "Choose new output files",
    )
    result, waves = inspect_case(args.assets, args.config, args.summary)
    if args.archive:
        result["raw_download_archive"] = assets.identify(args.archive)
    plot(result, waves, args.plot)
    result["plot"] = "plots/" + args.plot.name
    result["metric_helper"] = "../../../tools/siwave/analyze_rmii18_case.py"
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(result["status"])


if __name__ == "__main__":
    main()
