"""Verify actual fresh pin74 exports and plot diagnostics; never solve.

Usage: python tools/siwave/analyze_pb13_siwizard.py ASSETS_DIRECTORY
 --baseline-summary PATH --output NEW_JSON --plot NEW_PNG
 [--candidate-summary PATH (repeat for each33/47/68ohm case)]
Assets must include original p74a.sp/.s2p and each requested refined SP file,
native run summaries, native .cir.log files and all three CSV exports per run.
No native absolute paths or full log/circuit contents enter the public output.
"""

import argparse
import datetime
import json
import re
from pathlib import Path

import aedt_run_pb13_case as native
import analyze_siwizard_refinements as common
import inspect_siwizard_outputs as metrics

ROLES = {
    "driver_pcb_pad": native.DRIVER_NODE,
    "driver_before_resistor": "n1",
    "receiver": native.RECEIVER_NODE,
}


def identify(path):
    return {"file": path.name, **metrics.file_identity(path)}


def matching_asset(root, pattern, digest):
    paths = sorted(root.rglob(pattern))
    metrics.require(len(paths) <= 200, "Unexpected asset candidate count")
    matches = [p for p in paths if metrics.file_identity(p)["sha256"] == digest]
    metrics.require(bool(matches), "Missing hash-matched asset: " + pattern)
    return matches[0]


def validate_summary(summary, case):
    metrics.require(
        case in native.ALLOWED_CASES and summary.get("case") == case,
        "Wrong fresh native case identifier",
    )
    metrics.require(
        summary.get("status") == "NATIVE_TRANSIENT_AND_EXPORTS_COMPLETED_NO_ACCEPTANCE",
        "Native case did not finish with actual exports",
    )
    metrics.require(
        summary.get("fresh_driver_pin") == "74"
        and summary.get("old_pin128_route_reused") is False
        and summary.get("old_txd0_route_reused") is False
        and summary.get("signal_net") == "ETH_TXD1",
        "Fresh pin74 provenance missing",
    )
    for flag in ["source_netlist_preserved", "source_s2p_preserved", "fresh_original_preserved"]:
        metrics.require(summary.get(flag) is True, "Native source preservation missing: " + flag)
    metrics.require(
        summary.get("s2p_sha256") not in (native.OLD_S2P_SHA256, native.OLD_D0_PIN73_S2P_SHA256),
        "Old TXD0 channel reused",
    )
    requested = summary["requested"]
    metrics.require(
        requested["driver_resistance_ohm"] == native.ALLOWED_CASES[case]
        and requested["requested_maxstep_s"] == 5e-11,
        "Wrong diagnostic resistance or maxstep request",
    )
    log = summary["native_log"]
    metrics.require(
        log.get("simulation_succeeded") is True
        and log.get("fit_passive") is True
        and log.get("actual_maxstep_s") == 5e-11,
        "Actual passive50ps simulation not recorded",
    )
    exports = summary["exports"]
    metrics.require(
        len(exports) == 3 and {r["role"] for r in exports} == set(ROLES),
        "Expected exactly the three known waveform roles",
    )
    for item in exports:
        metrics.require(
            item["file"] == case + "-" + item["role"] + ".csv",
            "Unexpected/path-bearing CSV export filename",
        )


def validate_s2p(path):
    text = path.read_text(encoding="utf-8-sig")
    ports = re.findall(r"^!\s*Port\[(\d+)\]\s*=\s*(\S+)\s*$", text, re.M)
    metrics.require(
        ports == [("1", native.RECEIVER_NODE), ("2", native.DRIVER_NODE)],
        "Fresh channel ports are not U9.18 and U1.74 in the expected order",
    )
    options, tokens = None, []
    for line in text.splitlines():
        line = line.split("!", 1)[0].strip()
        if not line:
            continue
        if line.startswith("#"):
            metrics.require(options is None and not tokens, "Repeated Touchstone options")
            options = line[1:].lower().split()
        else:
            tokens.extend(line.split())
    metrics.require(options == ["hz", "s", "ri", "r", "50"], "Unexpected channel format")
    metrics.require(len(tokens) >= 27 and len(tokens) % 9 == 0, "Incomplete channel records")
    import math

    values = [float(x.replace("D", "e").replace("d", "e")) for x in tokens]
    metrics.require(all(math.isfinite(x) for x in values), "Nonfinite channel data")
    frequencies = values[::9]
    metrics.require(
        frequencies[0] == 0
        and abs(frequencies[-1] - 5e9) <= 1
        and all(b > a for a, b in zip(frequencies, frequencies[1:])),
        "Unexpected channel frequency range/order",
    )
    return {
        "ports": [native.RECEIVER_NODE, native.DRIVER_NODE],
        "frequency_points": len(frequencies),
        "range_hz": [0, frequencies[-1]],
        "normalization_ohm": 50,
        "normalization_is_measured_trace_impedance": False,
        "uniform_temperature_record": (
            re.search(r"Uniform distribution:\s*([^\r\n]+)", text).group(1).strip()
            if re.search(r"Uniform distribution:\s*([^\r\n]+)", text)
            else None
        ),
    }


def first_edge(time, voltage, rising):
    index = 0 if rising else 1
    middle = metrics.crossings(time, voltage, 1.65)[index]
    if not middle:
        return {"available": False, "receiver_acceptance": False}
    center = middle[0]
    first_level, second_level = (0.33, 2.97) if rising else (2.97, 0.33)
    before = [
        t
        for t in metrics.crossings(time, voltage, first_level)[index]
        if center - 5e-9 <= t <= center
    ]
    after = [
        t
        for t in metrics.crossings(time, voltage, second_level)[index]
        if center <= t <= center + 5e-9
    ]
    if not before or not after:
        return {"available": False, "midpoint_s": center, "receiver_acceptance": False}
    return {
        "available": True,
        "midpoint_s": center,
        "duration_10_90_s": after[0] - before[-1],
        "thresholds_v": [0.33, 1.65, 2.97],
        "receiver_acceptance": False,
    }


def inspect_case(root, summary_path, case):
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    validate_summary(summary, case)
    sp = matching_asset(root, case + ".sp", summary["netlist_sha256"])
    original = matching_asset(root, "p74a.sp", summary["fresh_original_netlist_sha256"])
    s2p = matching_asset(root, "*.s2p", summary["s2p_sha256"])
    network = validate_s2p(s2p)
    text = sp.read_text(encoding="utf-8-sig")
    model = [line for line in native.records(text) if line.lower().startswith(".model modelts ")]
    metrics.require(len(model) == 1, "Expected exactly one generated board model")
    remote_tstone = native.fields(model[0])["tstonefile"]
    native.verify_netlist(
        text,
        {
            "netlist_path": str(sp),
            "s2p_path": remote_tstone,
            "expected_maxstep_s": 5e-11,
            "driver_resistance_ohm": native.ALLOWED_CASES[case],
        },
    )
    parsed_records = native.records(text)
    bindings = []
    for record in parsed_records:
        if record.lower().startswith("b_io8_"):
            properties = native.fields(record)
            bindings.append(
                {
                    key: properties[key]
                    for key in [
                        "model",
                        "comp_name",
                        "pin_name",
                        "buffer_mode",
                        "pkg_selector",
                        "typ",
                    ]
                }
            )
    source = next(record for record in parsed_records if record.startswith("AEYESOURCEEYESRC0 "))
    excitation_fields = native.fields(source)
    original_text = original.read_text(encoding="utf-8-sig")
    original_sources = [
        record
        for record in native.records(original_text)
        if record.startswith("AEYESOURCEEYESRC0 ")
    ]
    metrics.require(len(original_sources) == 1, "Expected one original D1 excitation")
    original_excitation = native.fields(original_sources[0])
    metrics.require(
        original_excitation.get("ui") in ("5ns", "20ns")
        and original_excitation.get("datalist") == "#10101010"
        and excitation_fields.get("ui") == "20ns",
        "Original/derived D1 stimulus provenance differs",
    )
    metrics.require(
        "ETH_TXD0_" not in original.read_text(encoding="utf-8-sig"),
        "Original source includes old pin128 route",
    )
    log_path = matching_asset(root, "*.cir.log", summary["native_log_sha256"])
    log_text = log_path.read_text(encoding="utf-8")
    log = native.parse_log(log_text, 5e-11)
    log.pop("warnings")
    log.update(
        large_voltage_ratio_warning="Large voltage ratio" in log_text,
        netlist_thread_option_ignored="num_threads set in netlist is ignored" in log_text,
        ibis_tab_warning="IBIS files should not contain tab characters" in log_text,
    )
    sources = [identify(p) for p in [summary_path, sp, original, s2p, log_path]]
    wave_records, waves = {}, {}
    for export in summary["exports"]:
        path = summary_path.parent / export["file"]
        identity = metrics.file_identity(path)
        metrics.require(
            identity == {"bytes": export["bytes"], "sha256": export["sha256"]},
            "Waveform differs from native recorded export",
        )
        role = export["role"]
        time, voltage, facts = common.read_wave(path, "V(" + ROLES[role] + ") [V]")
        metrics.require(
            abs(time[0]) <= 1e-15 and abs(time[-1] - 4e-7) <= 1e-15,
            "Expected complete0..400ns waveform",
        )
        wave_records[role] = facts
        waves[role] = (time, voltage)
        sources.append(identify(path))
    receiver = waves["receiver"]
    return (
        {
            "case": case,
            "sources": sources,
            "network": network,
            "native_solver": log,
            "fresh_netlist_sha256": summary["netlist_sha256"],
            "original_netlist_sha256": summary["fresh_original_netlist_sha256"],
            "s2p_sha256": summary["s2p_sha256"],
            "ideal_driver_series_resistance_ohm": native.ALLOWED_CASES[case],
            "verified_ibis_bindings": bindings,
            "actual_logic_excitation": {
                key: excitation_fields.get(key)
                for key in [
                    "component",
                    "ui",
                    "phase_delay",
                    "vlow",
                    "vhigh",
                    "trise",
                    "tfall",
                    "repeat_count",
                    "datalist",
                ]
            },
            "stimulus_derivation": {
                "original_ui": original_excitation["ui"],
                "derived_ui": excitation_fields["ui"],
                "ui_changed_in_new_netlist_only": original_excitation["ui"] != "20ns",
                "original_pattern": original_excitation["datalist"],
                "original_netlist_sha256": summary["fresh_original_netlist_sha256"],
                "s2p_reextraction_required_for_stimulus_change": False,
                "scope": "Original source and derived source independently hash-verified",
            },
            "waveforms": wave_records,
            "first_rising_edge": first_edge(*receiver, True),
            "first_falling_edge": first_edge(*receiver, False),
            "probe_scope": {
                "driver_pcb_pad": "U1.74 PCB pad, after any candidate resistor",
                "driver_before_resistor": "n1 IBIS board-side output, before resistor",
                "receiver": "U9.18 PCB input pad, not die-side voltage",
            },
            "board_pass": False,
        },
        waves,
        text,
    )


def analyze(root, baseline_summary, candidate_summary=None, old_receiver=None):
    baseline, waves, baseline_text = inspect_case(root, baseline_summary, "p74b")
    cases, plot_waves = {"p74b": baseline}, {"p74b": waves["receiver"]}
    comparisons = {}
    candidate_paths = (
        []
        if candidate_summary is None
        else list(candidate_summary)
        if isinstance(candidate_summary, (list, tuple))
        else [candidate_summary]
    )
    for path in candidate_paths:
        case = json.loads(path.read_text(encoding="utf-8")).get("case")
        metrics.require(
            case in ("p74r", "p74s", "p74t") and case not in cases,
            "Unsupported or duplicate resistor candidate",
        )
        candidate, candidate_waves, candidate_text = inspect_case(root, path, case)
        metrics.require(
            candidate["s2p_sha256"] == baseline["s2p_sha256"]
            and candidate["original_netlist_sha256"] == baseline["original_netlist_sha256"],
            "Candidate uses a different original channel",
        )
        restored = candidate_text.replace(
            "R_DAMP n1 " + native.DRIVER_NODE + " %g" % native.ALLOWED_CASES[case],
            "Vcnct1 n1 " + native.DRIVER_NODE + " DC 0",
        )
        metrics.require(
            native.records(restored) == native.records(baseline_text),
            "Candidate differs beyond the one declared ideal resistor",
        )
        cases[case], plot_waves[case] = candidate, candidate_waves["receiver"]
    metrics.require(old_receiver is None, "TXD0 comparisons are not accepted as TXD1 evidence")
    result = {
        "schema_version": 1,
        "recorded_on": datetime.date.today().isoformat(),
        "status": "ACTUAL_FRESH_PIN74_TRANSIENT_CHARACTERIZATION",
        "route": "U1.74/PB13 to U9.18; fresh extraction, not reused TXD0 data",
        "cases": cases,
        "new_route_33ohm_candidate_included": "p74r" in cases,
        "included_resistor_candidates": [
            case for case in cases if case in ("p74r", "p74s", "p74t")
        ],
        "comparisons": comparisons,
        "per_pin_package_facts": {
            "driver_u1_pin74": {"r_ohm": 0.1824, "l_h": 9.1e-9, "c_f": 243.8e-15},
            "receiver_u9_pin18": {"r_ohm": 0.14542, "l_h": 1.26e-9, "c_f": 0.23e-12},
            "source": "Previously audited official vendor IBIS per-pin metadata",
            "package_inclusion": "Exactly one per-pin package selected for each buffer",
        },
        "limitations": [
            "Sampled extrema and nominal 0/3.3 V crossings are diagnostics, "
            "not receiver voltage or timing acceptance.",
            "A single 50 ps timestep setting is not a convergence study of the new route.",
            "The typical high-speed buffer model is a diagnostic assumption; "
            "firmware slew and corners remain unmatched.",
            "Preliminary Dk/Df=0, omitted physical mask and ideal buffer supplies "
            "limit physical fidelity.",
            "The optional resistor candidates are ideal inserted circuit resistors, "
            "not an approved PCB value or footprint.",
            "No all-net, Ethernet MDI/link/frame/BER/eye-mask or whole-board pass.",
        ],
        "board_pass": False,
    }
    prep_path = root / "pb12-siwizard-preparation.json"
    if prep_path.exists():
        prep = json.loads(prep_path.read_text(encoding="utf-8"))
        snapshot = prep["derivative_snapshot"]
        metrics.require(
            len(snapshot["active_circuit_elements"]["RLC"]) == 192,
            "Unexpected fresh extraction imported passive count",
        )
        result["extraction_preparation"] = {
            "source": identify(prep_path),
            "imported_rlc_count_retained": 192,
            "requested_uniform_temperature_c": prep["requested_uniform_temperature_c"],
            "preliminary_material_properties": list(prep["preliminary_materials"].values()),
            "physical_solder_mask_omitted": prep["physical_mask_omitted"],
            "conductor_materials_preserved": prep["conductor_materials_preserved"],
        }
    return result, plot_waves


def plot(result, waves, path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    styles = {
        "p74b": ("PB13 / pin 74, no added resistor", "#1565c0", "-"),
        "p74r": ("Pin 74, ideal 33 ohm candidate", "#00897b", "-"),
        "p74s": ("Pin 74, ideal 47 ohm candidate", "#8e24aa", "-"),
        "p74t": ("Pin 74, ideal 68 ohm candidate", "#e65100", "-"),
    }
    fig, axes = plt.subplots(
        3,
        1,
        figsize=(12, 9),
        layout="constrained",
        gridspec_kw={"height_ratios": [1.2, 1, 0.7]},
        facecolor="#f8fafc",
    )
    for axis, limits, title in zip(
        axes[:2], [(0, 120), (20, 50)], ["Actual receiver voltage", "Transition detail"]
    ):
        for case, (time, voltage) in waves.items():
            label, color, linestyle = styles[case]
            axis.plot(
                [t * 1e9 for t in time], voltage, label=label, color=color, ls=linestyle, lw=1.4
            )
        axis.axhline(0, color="#64748b", ls=":", lw=0.8)
        axis.axhline(3.3, color="#64748b", ls=":", lw=0.8)
        axis.set_xlim(*limits)
        axis.set_ylabel("U9 pin18 (V)")
        axis.set_xlabel("Time (ns)")
        axis.set_title(title, loc="left")
        axis.grid(alpha=0.18)
    axes[0].legend(fontsize=9, loc="best")
    axes[2].axis("off")
    rows = []
    for case in waves:
        facts = result["cases"][case]["waveforms"]["receiver"]
        values = facts["columns"]["V(" + native.RECEIVER_NODE + ") [V]"]
        rows.append(
            [
                styles[case][0],
                str(facts["selected_samples"]),
                f"{values['sample_min_v']:.4f}",
                f"{values['sample_max_v']:.4f}",
            ]
        )
    table = axes[2].table(
        cellText=rows,
        colLabels=["Actual case", "Native CSV samples", "Min(V)", "Max(V)"],
        cellLoc="center",
        loc="center",
        colWidths=[0.48, 0.22, 0.15, 0.15],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    table.scale(1, 1.7)
    fig.suptitle(
        "Fresh TXD1 on PB13 / pin74: native SIwizard diagnostic", fontsize=16, fontweight="bold"
    )
    comparison_scope = (
        "Same fresh pin 74 channel and package; only ideal series resistance changes."
    )
    fig.supxlabel(
        "50 ps maximum native timestep, passive fit, typical IBIS; nominal 0/3.3 V references.\n"
        + comparison_scope
        + " Resistors are diagnostic candidates only.\n"
        "Native warnings are recorded separately. "
        "No receiver timing, Ethernet link or hardware signoff.",
        fontsize=9,
    )
    fig.savefig(path, dpi=170)
    fig.savefig(path.with_suffix(".svg"))
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets_directory", type=Path)
    parser.add_argument("--baseline-summary", type=Path, required=True)
    parser.add_argument("--candidate-summary", type=Path, action="append")
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--plot", type=Path, required=True)
    args = parser.parse_args()
    metrics.require(
        not args.output.exists()
        and not args.plot.exists()
        and not args.plot.with_suffix(".svg").exists(),
        "Choose new output paths",
    )
    result, waves = analyze(args.assets_directory, args.baseline_summary, args.candidate_summary)
    if args.archive:
        result["raw_download_archive"] = identify(args.archive)
    plot(result, waves, args.plot)
    result["plot"] = "plots/" + args.plot.name
    result["metric_helper"] = "../../../tools/siwave/analyze_pb13_siwizard.py"
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(result["status"])


if __name__ == "__main__":
    main()
