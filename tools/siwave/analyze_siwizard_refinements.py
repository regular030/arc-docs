"""Verify and compare downloaded native t04p/q/r diagnostics, without solving.

Usage: python tools/siwave/analyze_siwizard_refinements.py RAW_DIRECTORY
       --output NEW_PUBLIC_JSON --plot NEW_PUBLIC_PNG
Only hashes, extracted numerical evidence and a waveform plot are published;
the source circuit text and native machine/account paths remain private.
"""

import argparse
import bisect
import csv
import json
import re
from pathlib import Path

import aedt_run_refinement_case as native
import inspect_siwizard_outputs as metrics

RECEIVER = "V(" + native.RECEIVER_NODE + ") [V]"
DRIVER = "V(" + native.DRIVER_NODE + ") [V]"
PINNED_SP = {
    "t04p": "41733977f18cb9a76f3be75edee05571ecbc6ae2976bb7f61520108124ba184e",
    "t04q": "da3602fafe7c47c587f74b37aad70db13f28b0e4f79ea961db439fee0d84f017",
    "t04r": "d94626ae0ae34d7fc832bbfe75a93c7925cbdab48f4a2d5cc0c75d9136475584",
}
S2P_SHA = "0c3c6c143e5ca7d07e473e9bea82230bd9c3adb829d51318438205487deab458"


def read_wave(path, column):
    # Reuse the independently tested explicit-unit / monotonic-time guards.
    facts = metrics.waveform_metrics(path, "Time [ns]", "ns", [column], "V", 0, 3.3)
    with path.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    return [float(r["Time [ns]"]) * 1e-9 for r in rows], [float(r[column]) for r in rows], facts


def relative_identity(path, root):
    return {"file": path.relative_to(root).as_posix(), **metrics.file_identity(path)}


def diagnostic_edge(time, voltage, rising):
    start = 41e-9 if rising else 21e-9
    direction = 0 if rising else 1
    result = {}
    for name, threshold in [("10", 0.33), ("50", 1.65), ("90", 2.97)]:
        candidates = metrics.crossings(time, voltage, threshold)[direction]
        candidates = [t for t in candidates if start <= t <= start + 12e-9]
        metrics.require(bool(candidates), "Missing first transition diagnostic crossing")
        result["t" + name + "_s"] = candidates[0]
    result["duration_10_90_s"] = abs(result["t90_s"] - result["t10_s"])
    result["thresholds_v"] = [0.33, 1.65, 2.97]
    result["thresholds_are_receiver_specification"] = False
    return result


def compare_waveforms(time_a, voltage_a, time_b, voltage_b, grid_step_s=1e-11):
    start, stop = max(time_a[0], time_b[0]), min(time_a[-1], time_b[-1])
    metrics.require(stop > start, "No common waveform interval")
    intervals = int(round((stop - start) / grid_step_s))
    metrics.require(intervals >= 1, "At least one common-grid interval required")
    grid = [start + (stop - start) * i / intervals for i in range(intervals + 1)]

    def interpolate(time, voltage, point):
        right = bisect.bisect_right(time, point)
        if right == 0:
            return voltage[0]
        if right == len(time):
            return voltage[-1]
        left = right - 1
        weight = (point - time[left]) / (time[right] - time[left])
        return voltage[left] * (1 - weight) + voltage[right] * weight

    delta = [
        interpolate(time_b, voltage_b, point) - interpolate(time_a, voltage_a, point)
        for point in grid
    ]
    return {
        "method": "Piecewise-linear interpolation of native samples onto a common grid",
        "grid_step_s": grid_step_s,
        "samples": len(grid),
        "interval_s": [float(start), float(stop)],
        "max_abs_difference_v": max(abs(value) for value in delta),
        "time_uniform_grid_rms_difference_v": (sum(value * value for value in delta) / len(delta))
        ** 0.5,
        "tolerance_or_acceptance_applied": False,
    }


def verify_netlist_differences(texts):
    q = native.records(texts["t04q"])
    r = native.records(texts["t04r"])
    r = [
        line.replace(
            "R_DAMP n1 " + native.DRIVER_NODE + " 33", "Vcnct1 n1 " + native.DRIVER_NODE + " DC 0"
        )
        for line in r
    ]
    metrics.require(r == q, "q/r differ beyond the one reviewed series resistor")
    p = native.records(texts["t04p"])
    p = [
        line.replace(".option maxstep=1E-10 relref=alllocal", ".option maxstep=5E-11").replace(
            ".TRAN 2E-11 4E-07", ".TRAN 1E-11 4E-07"
        )
        for line in p
    ]
    metrics.require(p == q, "p/q differ beyond timestep and ignored unsupported relref")
    return {
        "q_to_r_only_change": "Replace Vcnct1 zero-volt link with ideal R_DAMP=33 ohms",
        "p_to_q_only_changes": [
            "maxstep 100 ps to 50 ps",
            "tstep 20 ps to 10 ps",
            "Remove relref=alllocal; p native log explicitly says ignored",
        ],
        "identical_remaining_netlist_records": True,
    }


def inspect_case(root, case):
    folder = root if case == "t04p" else root / (case[-1] + "-run")
    log = folder / (case + "-run.aedtresults") / case / "DV2_S0_V0.cir.log"
    receiver, driver = folder / (case + "-receiver.csv"), folder / (case + "-driver.csv")
    step = 1e-10 if case == "t04p" else 5e-11
    log_text = log.read_text(encoding="utf-8")
    ignored_relref = "simulation_options(warning): Unknown option relref ignored." in log_text
    metrics.require(ignored_relref == (case == "t04p"), "Unexpected relref warning status")
    filtered = log_text.replace("simulation_options(warning): Unknown option relref ignored.", "")
    facts = native.parse_log(filtered, step)
    # Remove native warning strings; they can include machine or account paths.
    facts.pop("warnings")
    facts["large_voltage_ratio_warning"] = "Large voltage ratio" in log_text
    facts["unsupported_relref_ignored"] = ignored_relref
    facts["netlist_thread_request_ignored"] = "num_threads set in netlist is ignored" in log_text
    facts["ibis_tab_parser_warning"] = "IBIS files should not contain tab characters" in log_text
    order = re.findall(r"Final model order:\s*(\d+)", log_text)
    metrics.require(len(order) == 1, "Expected one native model order")
    facts["model_order"] = int(order[0])
    time, voltage, receiver_facts = read_wave(receiver, RECEIVER)
    _, _, driver_facts = read_wave(driver, DRIVER)
    sources = [
        relative_identity(path, root) for path in [root / (case + ".sp"), log, receiver, driver]
    ]
    if case != "t04p":
        summary_path = folder / (case + "-run-summary.json")
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        metrics.require(
            summary["case"] == case and summary["s2p_sha256"] == S2P_SHA,
            "Native runner case/S2P mismatch",
        )
        metrics.require(summary["netlist_sha256"] == PINNED_SP[case], "Native SP hash mismatch")
        metrics.require(
            summary["native_log_sha256"] == metrics.file_identity(log)["sha256"],
            "Native log hash mismatch",
        )
        metrics.require(
            summary["source_netlist_preserved"] and summary["source_s2p_preserved"],
            "Native source preservation not verified",
        )
        for export in summary["exports"]:
            actual = metrics.file_identity(folder / export["file"])
            metrics.require(
                actual == {"bytes": export["bytes"], "sha256": export["sha256"]},
                "CSV differs from native recorded export",
            )
        sources.append(relative_identity(summary_path, root))
    result = {
        "sources": sources,
        "native_solver": facts,
        "receiver": receiver_facts,
        "driver_pcb_pad": driver_facts,
        "first_rising_transition": diagnostic_edge(time, voltage, True),
        "first_falling_transition": diagnostic_edge(time, voltage, False),
        "driver_probe_scope": (
            "PCB U1.128 pad AFTER the ideal 33-ohm resistor; not n1 before resistor"
            if case == "t04r"
            else "PCB U1.128 pad; zero-volt link to IBIS board-side n1"
        ),
        "receiver_probe_scope": (
            "PCB U9.17 input pad; zero-volt link to IBIS board-side n2; not die-side"
        ),
    }
    return result, (time, voltage)


def create_plot(waves, cases, target):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig = plt.figure(figsize=(12.5, 8), layout="constrained", facecolor="#f8fafc")
    grid = fig.add_gridspec(3, 2, height_ratios=[1, 1, 0.6])
    axes = [fig.add_subplot(grid[0, :]), fig.add_subplot(grid[1, 0]), fig.add_subplot(grid[1, 1])]
    labels = {
        "t04p": "0 ohm, 100 ps max",
        "t04q": "0 ohm, 50 ps max",
        "t04r": "33 ohm candidate, 50 ps max",
    }
    colors = {"t04p": "#94a3b8", "t04q": "#1565c0", "t04r": "#00897b"}
    for axis, bounds, title in zip(
        axes,
        [(15, 90), (21, 29), (41, 49)],
        ["Actual receiver waveform", "Falling transition", "Rising transition"],
    ):
        axis.set_facecolor("white")
        for case in ["t04p", "t04q", "t04r"]:
            t, v = waves[case]
            axis.plot(
                [x * 1e9 for x in t],
                v,
                color=colors[case],
                label=labels[case],
                lw=1.8 if case != "t04p" else 1,
                ls="--" if case == "t04p" else "-",
            )
        axis.axhline(0, color="#64748b", ls=":", lw=0.9)
        axis.axhline(3.3, color="#64748b", ls=":", lw=0.9)
        axis.set_xlim(*bounds)
        axis.set_ylim(-1.1, 4.4)
        axis.set_xlabel("Time (ns)")
        axis.set_ylabel("U9 pin 17 voltage (V)")
        axis.set_title(title, loc="left", fontsize=11)
        axis.grid(alpha=0.18)
    axes[0].legend(loc="lower right", ncol=3, fontsize=9)
    table_axis = fig.add_subplot(grid[2, :])
    table_axis.axis("off")
    rows = []
    for case in ["t04p", "t04q", "t04r"]:
        facts = cases[case]["receiver"]["columns"][RECEIVER]
        rows.append(
            [
                labels[case],
                f"{facts['sample_min_v']:.4f}",
                f"{facts['sample_max_v']:.4f}",
                f"{cases[case]['first_rising_transition']['duration_10_90_s'] * 1e9:.3f}",
                f"{cases[case]['first_falling_transition']['duration_10_90_s'] * 1e9:.3f}",
            ]
        )
    table = table_axis.table(
        cellText=rows,
        colLabels=[
            "Native case",
            "Min (V)",
            "Max (V)",
            "First rise 10-90% (ns)",
            "First fall 90-10% (ns)",
        ],
        cellLoc="center",
        loc="center",
        colWidths=[0.3, 0.12, 0.12, 0.23, 0.23],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1, 1.6)
    for (row, _), cell in table.get_celld().items():
        cell.set_edgecolor("#d7e1eb")
        cell.set_facecolor("#e2e8f0" if row == 0 else "white")
    fig.suptitle(
        "ETH_TXD0: passive-fit refinement and 33 ohm diagnostic\n"
        "The smaller timestep preserves the baseline ringing",
        fontsize=15,
        fontweight="bold",
        color="#0f172a",
    )
    fig.supxlabel(
        "Old U1 pin 128 to U9 pin 17 route; planned PB12 / U1 pin 73 "
        "route has not been simulated.\n"
        "Same extracted board model and typical IBIS models; 400 ns, alternating 20 ns symbols.\n"
        "Ideal inserted resistor only; firmware slew, physical resistor footprint, PDN noise, "
        "timing corners and hardware remain unqualified.\n"
        "Native large-voltage-ratio warning remains. Sampled/interpolated plots and "
        "10-90% diagnostics are not receiver acceptance limits.",
        fontsize=8.5,
        color="#475569",
    )
    fig.savefig(target, dpi=170)
    plt.close(fig)


def analyze(root):
    texts = {}
    for case in PINNED_SP:
        path = root / (case + ".sp")
        metrics.require(
            metrics.file_identity(path)["sha256"] == PINNED_SP[case],
            "Pinned source netlist mismatch",
        )
        texts[case] = path.read_text(encoding="utf-8-sig")
    changes = verify_netlist_differences(texts)
    cases, waves = {}, {}
    for case in PINNED_SP:
        cases[case], waves[case] = inspect_case(root, case)
    pq = compare_waveforms(*waves["t04p"], *waves["t04q"])
    qf = cases["t04q"]["receiver"]["columns"][RECEIVER]
    pf = cases["t04p"]["receiver"]["columns"][RECEIVER]
    rf = cases["t04r"]["receiver"]["columns"][RECEIVER]
    pq["sample_min_difference_q_minus_p_v"] = qf["sample_min_v"] - pf["sample_min_v"]
    pq["sample_max_difference_q_minus_p_v"] = qf["sample_max_v"] - pf["sample_max_v"]
    for edge in ["rising", "falling"]:
        key = "first_" + edge + "_transition"
        pq["first_" + edge + "_midpoint_difference_q_minus_p_s"] = (
            cases["t04q"][key]["t50_s"] - cases["t04p"][key]["t50_s"]
        )
    qr = {
        "ideal_candidate_resistor_ohm": 33,
        "sampled_positive_overshoot_reduction_percent": 100
        * (1 - rf["sample_overshoot_above_nominal_v"] / qf["sample_overshoot_above_nominal_v"]),
        "sampled_negative_undershoot_reduction_percent": 100
        * (1 - rf["sample_undershoot_below_nominal_v"] / qf["sample_undershoot_below_nominal_v"]),
    }
    for edge in ["rising", "falling"]:
        key = "first_" + edge + "_transition"
        qr["first_" + edge + "_midpoint_difference_r_minus_q_s"] = (
            cases["t04r"][key]["t50_s"] - cases["t04q"][key]["t50_s"]
        )
    return {
        "schema_version": 1,
        "recorded_on": "2026-12-07",
        "net": "ETH_TXD0",
        "route_scope": {
            "simulated": "Existing U1 pin 128 to U9 pin 17 copper route only",
            "planned_change": "User plans TXD0 on PB12 / U1 pin 73; TXD1 stays PB13 / U1 pin 74",
            "planned_route_exported_and_simulated": False,
            "next_comparison_requires": (
                "Fresh ODB++ and endpoint/model mapping for the changed route"
            ),
        },
        "status": "NATIVE_PASSIVE_FIT_REFINEMENT_AND_IDEAL_DAMPING_DIAGNOSTIC_COMPLETED",
        "raw_download_archive": {
            "bytes": 479257,
            "sha256": "f589c031d057680919cbff8574321af6b0743ce520e7f66d9171eb7f56e55962",
        },
        "shared_native_touchstone_sha256": S2P_SHA,
        "verified_circuit_differences": changes,
        "cases": cases,
        "timestep_refinement_100ps_to_50ps": pq,
        "candidate_comparison_0_to_33ohm": qr,
        "datasheet_context": {
            "source": "https://www.microchip.com/content/dam/mchp/documents/OTH/ProductDocuments/DataSheets/DS_LAN8742_00001989A.pdf#page=103",
            "document": (
                "LAN8742A/LAN8742Ai DS00001989A section 5.1; "
                "current revision must be confirmed before signoff"
            ),
            "input_negative_absolute_limit_v": -0.5,
            "input_positive_absolute_limit": "VDDIO + 2.0 V; exclusions include XTAL and RBIAS",
            "scope": (
                "Absolute maximum stress ratings are not recommended signal operating "
                "or timing limits"
            ),
            "observation": (
                "Baseline sampled negative peak falls below -0.5 V; the ideal 33 ohm "
                "candidate sampled peak does not. This preliminary model is not a "
                "hardware damage prediction or qualification."
            ),
        },
        "limitations": [
            "Two timestep settings quantify change but do not establish an externally "
            "specified convergence tolerance or complete numerical proof.",
            "All three native logs retain a large-voltage-ratio diagnostic warning; "
            "unsupported relref was ignored in p and removed from q/r.",
            "Same preliminary lossless-dielectric board extraction and typical buffers only; "
            "firmware slew and voltage/temperature corners are not matched.",
            "The 33 ohm candidate is a single ideal circuit resistor without physical "
            "footprint/trace geometry; it is not an approved hardware value.",
            "Driver CSV for the candidate probes the PCB pad after 33 ohms; "
            "n1 before 33 ohms was not in this dataset.",
            "Receiver data is a board-side pin voltage, not die-side voltage; "
            "no threshold/setup/hold/clock-skew/BER/eye or frame test.",
            "No all-net, Ethernet MDI-pair, complete Ethernet link, regulator "
            "or whole-board acceptance.",
        ],
        "board_pass": False,
    }, waves


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--plot", type=Path, required=True)
    args = parser.parse_args()
    metrics.require(not args.output.exists() and not args.plot.exists(), "Choose new output paths")
    result, waves = analyze(args.directory)
    create_plot(waves, result["cases"], args.plot)
    result["plot"] = "plots/" + args.plot.name
    result["metric_and_plot_helper"] = "../../../tools/siwave/analyze_siwizard_refinements.py"
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["timestep_refinement_100ps_to_50ps"]))
    print(json.dumps(result["candidate_comparison_0_to_33ohm"]))


if __name__ == "__main__":
    main()
