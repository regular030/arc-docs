"""Verify native typical-only FS/HS results; no solver or model-file mutation.

python tools/siwave/analyze_rmii_model_sensitivity.py ASSET_DIR
 --configs model-sensitivity-configs.json --summary model-sensitivity-run.json
 [--summary ...] [--hs-reference-summary preserved-p73b-run-summary.json]
 --output NEW.json --plot NEW.png

The original HS-only analyzers remain strict. This separate path requires the
reviewed preparation manifest, hash-pinned channel/original/refined HS inputs,
the exact one-token FS derivation, native log and all three hashed CSV exports.
Previously completed HS cases may be explicit references without solving twice.
"""

import argparse
import datetime
import json
import math
import re
from pathlib import Path

import aedt_prepare_rmii_model_sensitivity as preparation
import aedt_run_pb12_case as d0
import aedt_run_pb13_case as d1
import analyze_pb12_siwizard as old_d0
import analyze_pb13_siwizard as old_d1
import analyze_siwizard_refinements as common
import inspect_siwizard_outputs as metrics

ROUTES = {"TXD0": (d0, old_d0), "TXD1": (d1, old_d1)}


def load_json(path):
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            metrics.require(key not in result, "Duplicate JSON field: " + key)
            result[key] = value
        return result

    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_pairs)


def read_text(path):
    # Preserve CR/LF exactly for the surgical native derivation comparison.
    return path.read_bytes().decode("utf-8-sig")


def leaf(value):
    return value.replace(chr(92), "/").rsplit("/", 1)[-1]


def model_tag(model):
    metrics.require(model in preparation.DRIVER_MODELS, "Unreviewed FS/HS model")
    return "HS" if model == preparation.DRIVER_MODELS[0] else "FS"


def key_for(signal, model, resistance):
    return "%s:%s:%gohm" % (signal, model_tag(model), resistance)


def qualify_serialization(expected, actual):
    """Accept exact bytes or the reproduced IronPython os.fdopen CRLF expansion.

    On Windows Ansys IronPython2.7, os.open without O_BINARY followed by
    os.fdopen(fd,'wb') still maps each LF to CRLF. Existing CRLF therefore becomes
    CRCRLF. This was reproduced independently with the exact writer, not inferred
    merely from equivalent parsed records. Never normalize arbitrary whitespace.
    """
    canonical = expected.encode("utf-8")
    if actual == canonical:
        return {"kind": "EXACT_EXPECTED_UTF8_BYTES", "extra_carriage_returns": 0}
    metrics.require(
        "\r\n" in expected
        and re.search(r"(?<!\r)\n|\r(?!\n)", expected) is None
        and actual == expected.replace("\r\n", "\r\r\n").encode("utf-8"),
        "Derived netlist differs beyond the one declared driver model "
        "and reproduced native CRLF serialization",
    )
    return {
        "kind": "REPRODUCED_IRONPYTHON_OS_FDOPEN_CRLF_TO_CRCRLF_ONLY",
        "extra_carriage_returns": expected.count("\r\n"),
        "source_or_actual_netlist_rewritten": False,
        "comparison_scope": "Exact whole-file byte transform; no general whitespace normalization",
    }


def validate_config(config, signal):
    native, _ = ROUTES[signal]
    facts = preparation.FACTS[signal]
    case = config["case_stem"]
    metrics.require(case in native.ALLOWED_CASES, "Wrong route/case configuration")
    resistance, model = native.ALLOWED_CASES[case], config["driver_model"]
    tag = model_tag(model).lower()
    metrics.require(
        config["driver_resistance_ohm"] == resistance and config["expected_maxstep_s"] == 5e-11,
        "Wrong resistor/maxstep configuration",
    )
    metrics.require(
        config["model_sensitivity"]
        == {
            "signal": signal,
            "driver_model": model,
            "corner": "typ",
            "baseline_hs_netlist_sha256": facts["refined"][case],
            "only_active_driver_model_changed": tag == "fs",
            "firmware_slew_verified": False,
            "hardware_resistor_selected": False,
            "timing_pass": False,
        },
        "Model/signal/corner/derivation metadata differs",
    )
    metrics.require(
        config["original_netlist_sha256"] == facts["original_sha256"]
        and config["s2p_sha256"] == facts["s2p_sha256"],
        "Wrong original/channel hash",
    )
    metrics.require(
        leaf(config["netlist_path"]) == case + ".sp"
        and leaf(config["original_netlist_path"]) == facts["stem"] + "a.sp"
        and leaf(config["s2p_path"]) == facts["stem"] + "a.s2p",
        "Configuration input filename differs",
    )
    path = config["netlist_path"].replace(chr(92), "/")
    metrics.require(
        re.search(
            r"/runs/" + facts["folder"] + r"/ms[0-9a-f]{12}/" + tag + case + "/" + case + r"\.sp$",
            path,
        )
        is not None,
        "Configuration is not an isolated route/model derivative",
    )
    expected_preserved = {
        facts["stem"] + "a.sp": facts["original_sha256"],
        facts["stem"] + "a.s2p": facts["s2p_sha256"],
        **{name + ".sp": value for name, value in facts["refined"].items()},
    }
    entries = config["preserved_inputs"]
    actual = [(leaf(row["path"]), row["sha256"]) for row in entries]
    metrics.require(
        len(actual) == 6
        and len(set(name for name, _ in actual)) == 6
        and dict(actual) == expected_preserved,
        "Preserved original/refined/channel identities differ",
    )
    return case, model, resistance


def validate_manifest(manifest):
    signal = manifest.get("signal")
    metrics.require(signal in ROUTES, "Only current TXD0/TXD1 manifests are supported")
    metrics.require(
        manifest.get("status") == "PREPARED_NOT_RUN"
        and manifest.get("solver_ran") is False
        and manifest.get("source_preserved") is True
        and manifest.get("typical_only") is True
        and manifest.get("firmware_slew_verified") is False
        and manifest.get("hardware_resistor_selected") is False,
        "Unreviewed preparation manifest",
    )
    rows, configs = manifest["configurations"], {}
    metrics.require(len(rows) == 8, "Expected exactly eight prepared FS/HS configurations")
    for config in rows:
        case, model, _ = validate_config(config, signal)
        key = (case, model)
        metrics.require(key not in configs, "Duplicate prepared case/model")
        configs[key] = config
    native, _ = ROUTES[signal]
    metrics.require(
        set(configs)
        == {(case, model) for case in native.ALLOWED_CASES for model in preparation.DRIVER_MODELS},
        "Incomplete prepared model matrix",
    )
    return signal, configs


def inspect_case(root, summary_path, config, signal):
    native, older = ROUTES[signal]
    case, model, resistance = validate_config(config, signal)
    summary = load_json(summary_path)
    older.validate_summary(summary, case)
    metrics.require(
        summary.get("driver_model") == model
        and summary.get("model_sensitivity") == config["model_sensitivity"]
        and summary.get("all_original_hs_cases_and_channel_preserved") is True
        and summary.get("firmware_slew_verified") is False
        and summary.get("hardware_resistor_selected") is False
        and summary.get("timing_pass") is False
        and summary.get("board_pass") is False,
        "Native summary is missing explicit model/corner/preservation provenance",
    )
    metrics.require(
        summary["netlist_sha256"] == config["netlist_sha256"]
        and summary["s2p_sha256"] == config["s2p_sha256"]
        and summary["fresh_original_netlist_sha256"] == config["original_netlist_sha256"],
        "Native summary/config input hashes differ",
    )
    sources = [older.identify(summary_path)]
    for row in config["preserved_inputs"]:
        path = older.matching_asset(root, leaf(row["path"]), row["sha256"])
        sources.append(older.identify(path))
    sp = older.matching_asset(root, case + ".sp", config["netlist_sha256"])
    base = older.matching_asset(root, case + ".sp", preparation.FACTS[signal]["refined"][case])
    s2p = older.matching_asset(root, "*.s2p", config["s2p_sha256"])
    network = older.validate_s2p(s2p)
    expected = preparation.replace_driver_model(read_text(base), model, vars(native))
    serialization = qualify_serialization(expected, sp.read_bytes())
    verified = native.verify_netlist(read_text(sp), config)
    metrics.require(summary["requested"] == verified, "Native requested bindings differ")
    log_path = older.matching_asset(root, "*.cir.log", summary["native_log_sha256"])
    log_text = read_text(log_path)
    parsed = native.parse_log(log_text, 5e-11)
    metrics.require(
        all(math.isfinite(value) for value in parsed["fit_error_records"])
        and (parsed["native_steps"] is None or parsed["native_steps"] > 0),
        "Nonfinite fit error or nonpositive native transient sample count",
    )
    metrics.require(parsed == summary["native_log"], "Native log disagrees with run summary")
    parsed.pop("warnings")
    parsed["large_voltage_ratio_warning"] = "Large voltage ratio" in log_text
    parsed["ibis_tab_warning"] = "IBIS files should not contain tab characters" in log_text
    sources.extend([older.identify(sp), older.identify(log_path)])
    waves, wave_records = {}, {}
    for export in summary["exports"]:
        path = summary_path.parent / export["file"]
        metrics.require(
            metrics.file_identity(path) == {"bytes": export["bytes"], "sha256": export["sha256"]},
            "Waveform differs from actual native export",
        )
        role = export["role"]
        time, voltage, facts = common.read_wave(path, "V(" + older.ROLES[role] + ") [V]")
        metrics.require(
            abs(time[0]) <= 1e-15 and abs(time[-1] - 4e-7) <= 1e-15,
            "Expected complete 0..400 ns waveform",
        )
        waves[role], wave_records[role] = (time, voltage), facts
        sources.append(older.identify(path))
    bindings = [
        {
            key: native.fields(record)[key]
            for key in ("model", "comp_name", "pin_name", "buffer_mode", "pkg_selector", "typ")
        }
        for record in native.records(read_text(sp))
        if record.lower().startswith("b_io8_")
    ]
    return {
        "signal": signal,
        "case": case,
        "driver_model": model,
        "driver_model_tag": model_tag(model),
        "corner": "typ",
        "ideal_driver_series_resistance_ohm": resistance,
        "verified_ibis_bindings": bindings,
        "model_derivation": config["model_sensitivity"],
        "native_serialization": serialization,
        "source_kind": "NEW_MODEL_SENSITIVITY_NATIVE_RUN",
        "sources": sources,
        "network": network,
        "native_solver": parsed,
        "waveforms": wave_records,
        "first_rising_edge": older.first_edge(*waves["receiver"], True),
        "first_falling_edge": older.first_edge(*waves["receiver"], False),
        "board_pass": False,
    }, waves["receiver"]


def inspect_hs_reference(root, path, signal):
    """Use the unchanged HS-only inspector for a previously completed baseline."""
    native, older = ROUTES[signal]
    summary = load_json(path)
    case = summary["case"]
    facts = preparation.FACTS[signal]
    metrics.require(case in facts["refined"], "Wrong preserved HS reference case")
    metrics.require(
        summary["netlist_sha256"] == facts["refined"][case]
        and summary["s2p_sha256"] == facts["s2p_sha256"]
        and summary["fresh_original_netlist_sha256"] == facts["original_sha256"],
        "HS reference is not the preserved native route/case",
    )
    result, waves, _ = older.inspect_case(root, path, case)
    result.update(
        signal=signal,
        driver_model=preparation.DRIVER_MODELS[0],
        driver_model_tag="HS",
        corner="typ",
        source_kind="PRESERVED_COMPLETED_HS_REFERENCE",
    )
    return result, waves["receiver"]


def sampled_settling(time, voltage, rising):
    """Diagnostic settling to nominal +/-5% band, only within a half-UI window.

    Report the first native sample after the last band violation, relative to the
    first receiver 50% crossing. This is not a datasheet voltage/timing limit.
    """
    edge = old_d0.first_edge(time, voltage, rising)
    facts = {
        "available": False,
        "receiver_acceptance": False,
        "band_definition": "Nominal target +/- 5 percent of 3.3 V; diagnostic only",
        "target_v": 3.3 if rising else 0.0,
        "half_band_v": 0.165,
        "observation_after_midpoint_s": 10e-9,
        "method": "First native sample after last band violation before midpoint + 10 ns",
    }
    if not edge["available"]:
        return facts
    center, target = edge["midpoint_s"], facts["target_v"]
    end = center + 10e-9
    if time[-1] < end:
        return facts
    indices = [i for i, t in enumerate(time) if center <= t <= end]
    if not indices:
        return facts
    last_bad = max((i for i in indices if abs(voltage[i] - target) > 0.165), default=-1)
    settled = next((i for i in indices if i > last_bad), None)
    facts.update(
        available=True,
        midpoint_s=center,
        window_end_s=end,
        settled_by_end_of_window=settled is not None,
    )
    if settled is not None:
        facts["sampled_settling_after_midpoint_s"] = time[settled] - center
        facts["sampled_settling_time_s"] = time[settled]
    return facts


def analyze(root, manifest_path, summaries, hs_references=()):
    manifest = load_json(manifest_path)
    signal, configs = validate_manifest(manifest)
    metrics.require(bool(summaries), "At least one actual new native run is required")
    cases, waves = {}, {}
    for path in summaries:
        summary = load_json(path)
        identity = (summary["case"], summary.get("driver_model"))
        metrics.require(identity in configs, "Run is mislabeled or absent from prepared matrix")
        result, wave = inspect_case(root, path, configs[identity], signal)
        key = key_for(signal, result["driver_model"], result["ideal_driver_series_resistance_ohm"])
        metrics.require(key not in cases, "Duplicate native case/model")
        cases[key], waves[key] = result, wave
    for path in hs_references:
        result, wave = inspect_hs_reference(root, path, signal)
        key = key_for(signal, result["driver_model"], result["ideal_driver_series_resistance_ohm"])
        metrics.require(key not in cases, "Duplicate HS reference/new run")
        cases[key], waves[key] = result, wave
    for key, wave in waves.items():
        cases[key]["sampled_settling_rising"] = sampled_settling(*wave, True)
        cases[key]["sampled_settling_falling"] = sampled_settling(*wave, False)
    comparisons = {}
    for resistance in (0, 33, 47, 68):
        hs, fs = (key_for(signal, model, resistance) for model in preparation.DRIVER_MODELS)
        if hs in waves and fs in waves:
            comparisons["%gohm" % resistance] = {
                "reference": hs,
                "candidate": fs,
                **common.compare_waveforms(*waves[hs], *waves[fs]),
                "only_declared_circuit_change": "Active driver HS3V3 to FS3V3 model",
            }
            for direction in ("rising", "falling"):
                a, b = (cases[key]["first_" + direction + "_edge"] for key in (hs, fs))
                if a["available"] and b["available"]:
                    comparisons["%gohm" % resistance][
                        direction + "_midpoint_shift_fs_minus_hs_s"
                    ] = b["midpoint_s"] - a["midpoint_s"]
    return {
        "schema_version": 1,
        "recorded_on": datetime.date.today().isoformat(),
        "status": "ACTUAL_NATIVE_TYPICAL_FS_HS_CHARACTERIZATION_NO_ACCEPTANCE",
        "signal": signal,
        "preparation_manifest": ROUTES[signal][1].identify(manifest_path),
        "cases": cases,
        "matched_resistance_comparisons": comparisons,
        "firmware_slew_verified": False,
        "hardware_resistor_selected": False,
        "timing_pass": False,
        "board_pass": False,
        "limitations": [
            "Typical columns only; not a consistent real voltage/temperature PVT qualification.",
            "FS/HS vendor model names are sensitivity choices, not released firmware settings.",
            "One 50 ps maximum timestep and sampled extrema do not establish convergence.",
            "Nominal 0/3.3 V and 10/50/90 percent crossings are diagnostic references, "
            "not a receiver mask.",
            "No clock-relative setup/hold, Ethernet link/frame/BER or hardware acceptance.",
            "Settling uses a chosen nominal +/-5 percent band over 10 ns after an edge; "
            "it is sampled diagnostics, not a receiver specification or clock margin.",
            "Ideal candidate series resistors and preliminary Dk/Df=0; "
            "routing/package/channel unchanged.",
        ],
    }, waves


def plot(result, waves, path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = {0: "#1565c0", 33: "#00897b", 47: "#8e24aa", 68: "#e65100"}
    fig, axes = plt.subplots(2, 1, figsize=(12, 7.5), layout="constrained")
    for key, (time, voltage) in waves.items():
        case = result["cases"][key]
        resistance = case["ideal_driver_series_resistance_ohm"]
        label = "%s / %g ohm" % (case["driver_model_tag"], resistance)
        style = "-" if case["driver_model_tag"] == "FS" else "--"
        for axis in axes:
            axis.plot(
                [t * 1e9 for t in time],
                voltage,
                label=label,
                color=colors[resistance],
                ls=style,
                lw=1.2,
            )
    for axis, limits in zip(axes, ((0, 120), (20, 50))):
        axis.axhline(0, color="#64748b", ls=":", lw=0.8)
        axis.axhline(3.3, color="#64748b", ls=":", lw=0.8)
        axis.set(xlim=limits, xlabel="Time (ns)", ylabel="PHY input pad (V)")
        axis.grid(alpha=0.2)
    axes[0].legend(ncol=4, fontsize=9)
    axes[0].set_title(result["signal"] + ": actual typical FS/HS buffer sensitivity", loc="left")
    axes[1].set_title("Transition detail; same routed channel and per-pin packages", loc="left")
    fig.supxlabel(
        "Passive fit, 50 ps maximum timestep, 400 ns window. Nominal voltage references only.\n"
        "No selected GPIO setting/resistor, PVT, receiver timing or Ethernet acceptance.",
        fontsize=9,
    )
    fig.savefig(path, dpi=170)
    fig.savefig(path.with_suffix(".svg"))
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asset_directory", type=Path)
    parser.add_argument("--configs", type=Path, required=True)
    parser.add_argument("--summary", type=Path, action="append", required=True)
    parser.add_argument("--hs-reference-summary", type=Path, action="append", default=[])
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--plot", type=Path, required=True)
    args = parser.parse_args()
    metrics.require(
        not any(p.exists() for p in (args.output, args.plot, args.plot.with_suffix(".svg"))),
        "Choose new output files",
    )
    result, waves = analyze(
        args.asset_directory, args.configs, args.summary, args.hs_reference_summary
    )
    if args.archive:
        result["raw_download_archive"] = ROUTES[result["signal"]][1].identify(args.archive)
    plot(result, waves, args.plot)
    result["plot"] = "plots/" + args.plot.name
    result["metric_helper"] = "../../../tools/siwave/analyze_rmii_model_sensitivity.py"
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(result["status"])


if __name__ == "__main__":
    main()
