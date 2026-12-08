"""Read-only native Python2.7 analyzer for the qualified Dec8 d8f 800 ns case.

run(task_directory, source_directory, NEW_json). No COM, solve or source edits.
Reviewed crossing/edge/settling math is reused; no timing acceptance is inferred.
"""

import bisect
import csv
import hashlib
import json
import math
import os
import re

MANIFEST_SHA = "11c8c958be9511078a1b992938d695a98041ca397c8a3365c9cf69556fec425f"
ADAPTER_FILE = "aedt_run_rmii_dec8_d019c1d0.py"
ADAPTER_SHA = "d019c1d0fa63185748cd763e8ffb8e5083e51f2f43fb69142b524e9c1c28d6a6"
BASE_FILE = "aedt_run_rmii18_case_dd1acbe0.py"
BASE_SHA = "dd1acbe06b63e123712aabbc4c89dca275a8ff6cab5ef90c7458a75980f1d2fc"
NETWORK_SHA = "e4550e10d0a5652433a1cb046a20dcf726e8950e641956f9d2c057f824c26606"
ORIGINAL_SP_SHA = "0b87a0d3996dff37356dd1e2c0661b213b5b21d7065dca8e653736b7ba7e349c"
MATH_PARENT_SHA = "6df41a5328c13df2723508ab5a18c311c47495bb336629bfca2662e9620e3b1e"
CROSSINGS_PARENT_SHA = "017041cfc4de3ba0cba1cc5543ef8f1a16c7c4a6afd64d700d9b73a3ad342d63"
LEVELS = {"10": 0.33, "50": 1.65, "90": 2.97}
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
_CROSSING_CACHE = {}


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


def execute(source, path, namespace):
    exec(compile(source, path, "exec"), namespace)


def crossings(time, voltage, threshold):
    key = (id(time), id(voltage), threshold)
    if key not in _CROSSING_CACHE:
        # Retain these immutable per-run arrays, so object-id reuse cannot
        # return another waveform's cached crossings in later calls.
        _CROSSING_CACHE[key] = (time, voltage, _uncached_crossings(time, voltage, threshold))
    entry = _CROSSING_CACHE[key]
    require(entry[0] is time and entry[1] is voltage, "Crossing cache identity differs")
    return entry[2]


def read_table(path, expected_nodes, duration_s=8e-7):
    data = read(path)
    reader = csv.reader(data.decode("utf-8-sig").splitlines())
    header = next(reader)
    require(len(header) == len(set(header)), "Duplicate waveform columns")
    clocks = [(i, re.match(r"^Time\s*\[(s|ns|ps)\]$", name)) for i, name in enumerate(header)]
    clocks = [(i, m.group(1)) for i, m in clocks if m]
    require(len(clocks) == 1, "One explicitly unit-labeled time column required")
    time_index, time_unit = clocks[0]
    scale = {"s": 1.0, "ns": 1e-9, "ps": 1e-12}[time_unit]
    columns, units = {}, {}
    for node in expected_nodes:
        matches = [
            (i, re.match(r"^V\(" + re.escape(node) + r"\) \[(V|mV)\]$", name))
            for i, name in enumerate(header)
        ]
        matches = [(i, m.group(1)) for i, m in matches if m]
        require(len(matches) == 1, "Missing/ambiguous voltage node or unit:" + node)
        columns[node], units[node] = matches[0]
    require(
        len(header) == len(columns) + 1
        and set(columns.values()) | set([time_index]) == set(range(len(header))),
        "Unexpected waveform columns",
    )
    time, samples = [], dict((node, []) for node in expected_nodes)
    for row in reader:
        require(len(row) == len(header), "Incomplete waveform row")
        t = float(row[time_index]) * scale
        values = dict(
            (node, float(row[index]) * (1 if units[node] == "V" else 0.001))
            for node, index in columns.items()
        )
        require(finite(t) and all(finite(v) for v in values.values()), "Nonfinite waveform data")
        require(not time or t > time[-1], "Time must strictly increase")
        time.append(t)
        for node, value in values.items():
            samples[node].append(value)
    require(
        len(time) >= 3 and abs(time[0]) <= 1e-15 and abs(time[-1] - duration_s) <= 1e-15,
        "Full requested 0..800ns waveform required",
    )
    return (
        time,
        samples,
        {
            "bytes": len(data),
            "sha256": digest(data),
            "samples": len(time),
            "time_unit": time_unit,
            "native_voltage_units_by_node": units,
            "voltage_unit": "V",
            "sample_step_min_s": min(b - a for a, b in zip(time, time[1:])),
            "sample_step_max_s": max(b - a for a, b in zip(time, time[1:])),
        },
    )


def _safe_case_file(root, relative):
    require(
        relative and os.path.basename(relative) == relative and relative not in (".", ".."),
        "Unsafe case filename",
    )
    return os.path.join(root, relative)


def run(task_directory, source_directory, new_output):
    _CROSSING_CACHE.clear()
    source = os.path.abspath(source_directory)
    require(os.path.basename(source) == "r89bede8489ceb", "Wrong current source")
    manifest = os.path.join(source, "dec8-channel-qualification.json")
    require(digest(read(manifest)) == MANIFEST_SHA, "Wrong qualified manifest")
    adapter_path, base_path = (
        os.path.join(task_directory, ADAPTER_FILE),
        os.path.join(task_directory, BASE_FILE),
    )
    require(
        digest(read(adapter_path)) == ADAPTER_SHA and digest(read(base_path)) == BASE_SHA,
        "Wrong reviewed helpers",
    )
    adapter = {"__name__": "arc_actual_dec8_waveform_reader"}
    execute(read(adapter_path), adapter_path, adapter)
    base = adapter["load_runner"](base_path, manifest, MANIFEST_SHA)
    base["preserve_sources"](source)
    config_path = os.path.join(source, "d8f-input", "d8f.sp.preparation.json")
    config_bytes = read(config_path)
    config = json.loads(config_bytes.decode("utf-8-sig"))
    require(
        config["case_stem"] == "d8f"
        and config["driver_resistance_ohm"] == 0
        and config["expected_maxstep_s"] == 5e-11,
        "Wrong 800ns/no-extraR case",
    )
    require(
        base["canonical"](config["fresh_source_directory"]) == base["canonical"](source),
        "Config source differs",
    )
    output_dir = os.path.join(source, "d8f-output")
    require(
        base["canonical"](config["output_dir"]) == base["canonical"](output_dir),
        "Wrong output directory",
    )
    require(
        base["canonical"](config["netlist_path"])
        == base["canonical"](os.path.join(source, "d8f-input", "d8f.sp")),
        "Wrong derived circuit path",
    )
    original = read(config["original_netlist_path"])
    base["require_fresh_path"](config["original_netlist_path"], source)
    base["require_fresh_path"](config["network_path"], source)
    require(
        digest(original) == config["original_netlist_sha256"] == ORIGINAL_SP_SHA,
        "Original SP changed",
    )
    actual = read(config["netlist_path"])
    require(digest(actual) == config["netlist_sha256"], "Derived SP hash differs")
    require(
        actual == adapter["transform"](original.decode("utf-8-sig"), 0).encode("utf-8"),
        "Circuit differs from reviewed derivation",
    )
    require(
        digest(read(config["network_path"])) == config["network_sha256"] == NETWORK_SHA,
        "Current coupled network changed",
    )
    requested = adapter["verify_netlist"](actual.decode("utf-8-sig"), config)
    require(
        base["model_files"](actual.decode("utf-8-sig")) == config["vendor_model_file_hashes"],
        "Vendor models changed",
    )
    summary_path = os.path.join(output_dir, "d8f-run-summary.json")
    summary_bytes = read(summary_path)
    summary = json.loads(summary_bytes.decode("utf-8-sig"))
    require(
        summary["status"] == "NATIVE_TRANSIENT_AND_EXPORTS_COMPLETED_NO_ACCEPTANCE"
        and summary["case"] == "d8f"
        and summary["logical_signals"] == 9
        and summary["network_ports"] == 18,
        "Incomplete/wrong native run",
    )
    require(
        summary["requested"] == requested
        and summary["driver_model"] == requested["driver_model"]
        and summary["stimulus_derivation"] == config["stimulus_derivation"],
        "Native binding/stimulus facts differ",
    )
    require(
        summary["netlist_sha256"] == config["netlist_sha256"]
        and summary["network_sha256"] == NETWORK_SHA
        and summary["fresh_original_netlist_sha256"] == ORIGINAL_SP_SHA,
        "Run summary channel hashes differ",
    )
    require(
        all(
            summary.get(key) is True
            for key in (
                "all_coupled_ports_preserved",
                "existing_series_resistors_already_embedded_in_channel",
                "source_netlist_preserved",
                "source_network_preserved",
                "fresh_original_preserved",
                "all_six_extraction_sources_preserved",
                "vendor_model_files_preserved",
            )
        ),
        "Native source preservation incomplete",
    )
    require(
        summary.get("old_pin128_route_reused") is False
        and summary.get("old_two_port_channel_reused") is False
        and summary.get("internal_mac_tco_implemented") is False
        and summary.get("firmware_slew_verified") is False
        and summary.get("board_pass") is False,
        "Wrong diagnostic scope",
    )
    logs = []
    for directory, dirs, files in os.walk(output_dir):
        for name in files:
            if name.endswith(".cir.log"):
                path = os.path.join(directory, name)
                data = read(path)
                if digest(data) == summary["native_log_sha256"]:
                    logs.append(data)
    require(len(logs) == 1, "One hash-matched native circuit log required")
    log_text = logs[0].decode("utf-8", "replace")
    parsed = base["parse_log"](log_text, 5e-11)
    require(
        parsed == summary["native_log"]
        and all(finite(v) for v in parsed["fit_error_records"])
        and (parsed["native_steps"] is None or parsed["native_steps"] > 0),
        "Native solver log disagrees",
    )
    exports = summary["exports"]
    require(
        len(exports) == 2
        and set(item["role"] for item in exports) == set(["all_pads", "logic_controls"]),
        "Wrong combined CSV roles",
    )
    pad_nodes, control_nodes = (
        base["PORTS"] + ["n3", "n4", "n5"],
        ["eyesrc_driver" + str(i) for i in range(9)],
    )
    tables = {}
    for item in exports:
        role = item["role"]
        require(item["file"] == "d8f-" + role + ".csv", "Wrong CSV filename")
        path = _safe_case_file(output_dir, item["file"])
        data = read(path)
        require(
            len(data) == item["bytes"] and digest(data) == item["sha256"],
            "Actual native CSV hash/size differs",
        )
        tables[role] = read_table(path, pad_nodes if role == "all_pads" else control_nodes)
        require(
            tables[role][2]["sha256"] == item["sha256"]
            and tables[role][2]["bytes"] == item["bytes"],
            "Parsed CSV bytes differ from native export",
        )
    time, pads, pad_facts = tables["all_pads"]
    ctime, controls, control_facts = tables["logic_controls"]
    require(time == ctime, "Pad/control time grids differ")
    mapping = dict(
        ((ref, pin), (index, output, node))
        for index, (ref, pin, output, node) in enumerate(base["BINDINGS"])
    )
    paths = {}
    for signal, dr, dp, rr, rp, ui in PATH_PINS:
        index, mode, driver = mapping[dr, dp]
        _, receiver_mode, receiver = mapping[rr, rp]
        require(
            mode is True and receiver_mode is False and index < 9 and base["UI_NS"][index] == ui,
            "Wrong path/control direction",
        )
        facts = path_diagnostics(
            time, controls[control_nodes[index]], pads[driver], pads[receiver], ui
        )
        facts.update(
            driver_board_side_node=driver,
            receiver_pcb_pad_node=receiver,
            control_node=control_nodes[index],
            driver_waveform=pad_statistics(time, pads[driver]),
            receiver_waveform=pad_statistics(time, pads[receiver]),
        )
        facts["receiver_events_with_repeated_nominal_threshold_crossings"] = sum(
            any(n > 1 for n in e["receiver"]["crossing_counts"].values()) for e in facts["events"]
        )
        facts["receiver_events_with_ambiguous_midpoint"] = sum(
            not e["receiver"]["unique_midpoint"] for e in facts["events"]
        )
        settled = [
            e["receiver_settling"]["sampled_settling_after_midpoint_s"]
            for e in facts["events"]
            if e["receiver_settling"].get("available")
            and e["receiver_settling"].get("settled_by_window_end")
        ]
        facts["receiver_sampled_settling_summary"] = {
            "half_band_v": 0.165,
            "available_event_count": sum(
                e["receiver_settling"].get("available", False) for e in facts["events"]
            ),
            "settled_event_count": len(settled),
            "time_after_midpoint_min_s": min(settled) if settled else None,
            "time_after_midpoint_max_s": max(settled) if settled else None,
            "receiver_acceptance": False,
        }
        paths[signal] = facts
    clk = mapping["U9", "14"][2]
    mclk = mapping["U1", "35"][2]
    cindex = mapping["U9", "14"][0]
    clean_log = dict(parsed)
    clean_log["warning_count"] = len(clean_log.pop("warnings"))
    clean_log["large_voltage_ratio_warning"] = "Large voltage ratio" in log_text
    result = {
        "status": "ACTUAL_NATIVE_DEC8_NINE_PATH_800NS_CHARACTERIZATION_NO_ACCEPTANCE",
        "case": "d8f",
        "qualification_manifest_sha256": MANIFEST_SHA,
        "network_sha256": NETWORK_SHA,
        "original_netlist_sha256": ORIGINAL_SP_SHA,
        "derived_netlist_sha256": config["netlist_sha256"],
        "preparation_sha256": digest(config_bytes),
        "run_summary_sha256": digest(summary_bytes),
        "native_log_sha256": summary["native_log_sha256"],
        "exports": {"all_pads": pad_facts, "logic_controls": control_facts},
        "observed_duration_s": 8e-7,
        "actual_maximum_step_s": 5e-11,
        "native_solver": clean_log,
        "paths": paths,
        "clock": {
            "phy_output_pad": clock_statistics(time, pads[clk]),
            "mcu_input_pad": clock_statistics(time, pads[mclk]),
            "logic_control": clock_statistics(time, controls[control_nodes[cindex]], 0.5),
        },
        "math_parent_sha256": MATH_PARENT_SHA,
        "crossings_parent_sha256": CROSSINGS_PARENT_SHA,
        "extra_aedt_resistance_ohm": 0,
        "independent_local_raw_download_verification_pending": True,
        "timing_pass": False,
        "board_pass": False,
        "limitations": [
            "Nominal 10/50/90% crossings and +/-0.165 V settling band are shape diagnostics, "
            "not receiver masks",
            "Independent patterns have no internal MAC/PHY clock-to-output, coherent protocol, "
            "MDIO turnaround or PVT model",
            "External-pad 50% differences can be negative and are not physical flight time "
            "or setup/hold acceptance",
            "Raw files are read and checked natively; "
            "independent local download verification remains pending",
        ],
    }
    require(
        read(config_path) == config_bytes and read(summary_path) == summary_bytes,
        "Metadata changed during analysis",
    )
    base["preserve_sources"](source)
    require(read(config["netlist_path"]) == actual, "Derived source changed during analysis")
    fd = os.open(new_output, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0))
    with os.fdopen(fd, "wb") as stream:
        stream.write((json.dumps(result, sort_keys=True, indent=2) + "\n").encode("utf-8"))
    print("ACTUAL_D8F_NATIVE_RESULT " + new_output)
    for signal, _, _, _, _, _ in PATH_PINS:
        p = paths[signal]
        print(
            "RX "
            + signal
            + " min="
            + str(p["receiver_waveform"]["sample_min_v"])
            + " max="
            + str(p["receiver_waveform"]["sample_max_v"])
            + " recross_events="
            + str(p["receiver_events_with_repeated_nominal_threshold_crossings"])
            + " ambiguous50="
            + str(p["receiver_events_with_ambiguous_midpoint"])
        )
        print("PAD_DELAY " + signal + " " + str(p["propagation_summary"]))
        print("SETTLING " + signal + " " + str(p["receiver_sampled_settling_summary"]))
    c = result["clock"]["mcu_input_pad"]
    print(
        "MCU_CLOCK period="
        + str([c["period_min_s"], c["period_max_s"]])
        + " duty="
        + str([c["duty_min_fraction"], c["duty_max_fraction"]])
        + " cycles="
        + str(len(c["complete_cycles"]))
    )
    print("D8F_RESULT_SHA256 " + digest(read(new_output)))
    return result


# Reused reviewed numerical functions; only Python2 syntax/bindings adapted.
def _uncached_crossings(time, voltage, threshold):
    up, down = [], []
    for t0, t1, v0, v1 in zip(time, time[1:], voltage, voltage[1:]):
        if v0 < threshold <= v1:
            up.append(t0 + (threshold - v0) * (t1 - t0) / (v1 - v0))
        elif v0 > threshold >= v1:
            down.append(t0 + (threshold - v0) * (t1 - t0) / (v1 - v0))
    return up, down


def pad_statistics(time, voltage):
    return {
        "sample_min_v": min(voltage),
        "sample_max_v": max(voltage),
        "nominal_threshold_crossings_s": {
            key: {
                "rising": crossings(time, voltage, value)[0],
                "falling": crossings(time, voltage, value)[1],
            }
            for key, value in LEVELS.items()
        },
        "thresholds_v": LEVELS,
        "receiver_acceptance": False,
    }


def edge_in_window(time, voltage, reference, rising, half_ui):
    end, direction = reference + half_ui, 0 if rising else 1
    crossing_times = {
        key: [t for t in crossings(time, voltage, value)[direction] if reference <= t < end]
        for key, value in LEVELS.items()
    }
    counts = {key: len(times) for key, times in crossing_times.items()}
    values = {key: times[0] if len(times) == 1 else None for key, times in crossing_times.items()}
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
    for direction, references in zip((True, False), crossings(time, control, 0.5)):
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
    rising, falling = crossings(time, voltage, threshold)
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
        "period_min_s": min([r["period_s"] for r in cycles]) if cycles else None,
        "period_max_s": max([r["period_s"] for r in cycles]) if cycles else None,
        "duty_min_fraction": min([r["duty_high_fraction"] for r in cycles]) if cycles else None,
        "duty_max_fraction": max([r["duty_high_fraction"] for r in cycles]) if cycles else None,
        "frequency_min_hz": min([1 / r["period_s"] for r in cycles]) if cycles else None,
        "frequency_max_hz": max([1 / r["period_s"] for r in cycles]) if cycles else None,
        "clock_acceptance": False,
        "frequency_variation_is_oscillator_jitter_qualification": False,
    }
