"""Wide D0/D1 figure from independently verified native transient exports.

Reuses both strict waveform analyzers; does not solve, scale or synthesize data.
The output table contains sampled receiver extrema, not acceptance limits.
"""

import argparse
import hashlib
import json
from pathlib import Path

import analyze_pb12_siwizard as d0
import analyze_pb13_siwizard as d1


def verified_cases(d0_directory, d1_directory):
    cases0 = d0.analyze(
        d0_directory,
        d0_directory / "b/p73b-run-summary.json",
        [d0_directory / c / ("p73" + c + "-run-summary.json") for c in "rst"],
    )
    cases1 = d1.analyze(
        d1_directory,
        d1_directory / "p74b-results/p74b-run-summary.json",
        [
            d1_directory / ("p74" + c + "-results") / ("p74" + c + "-run-summary.json")
            for c in "rst"
        ],
    )
    records = [cases0[0], cases1[0]]
    waves = [cases0[1], cases1[1]]
    required_hashes = [
        "2bf642ceddfb940963134c9077156c3eef9f83d47cd00cc7807756084ed4eeab",
        "df820817643d4d50c93705c5ad74fb667620f5370f0f43bc85a58d199f27b2f8",
    ]
    for data, digest in zip(records, required_hashes):
        d0.metrics.require(
            {case["s2p_sha256"] for case in data["cases"].values()} == {digest},
            "Comparison requires the two independently verified fresh channel extractions",
        )
    return records, waves


def sampled_ranges(records):
    rows = []
    for suffix, resistance in (("b", 0), ("r", 33), ("s", 47), ("t", 68)):
        row = {"ideal_series_resistance_ohm": resistance}
        for label, data, prefix, node in (
            ("txd0", records[0], "p73", d0.native.RECEIVER_NODE),
            ("txd1", records[1], "p74", d1.native.RECEIVER_NODE),
        ):
            case = data["cases"][prefix + suffix]
            facts = case["waveforms"]["receiver"]["columns"]["V(" + node + ") [V]"]
            row[label] = {
                "sample_min_v": facts["sample_min_v"],
                "sample_max_v": facts["sample_max_v"],
                "formatted_range_v": "%.4f to %.4f"
                % (facts["sample_min_v"], facts["sample_max_v"]),
            }
        rows.append(row)
    return rows


def plot(waves, output):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    styles = [
        ("b", "No added resistor", "#1565c0"),
        ("r", "33 ohm ideal", "#00897b"),
        ("s", "47 ohm ideal", "#8e24aa"),
        ("t", "68 ohm ideal", "#e65100"),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(14, 650 / 180), sharey=True, facecolor="#f8fafc")
    for ax, data, prefix, title in zip(
        axes,
        waves,
        ("p73", "p74"),
        ("TXD0: U1.73 / PB12 to U9.17", "TXD1: U1.74 / PB13 to U9.18"),
    ):
        for suffix, label, color in styles:
            time, voltage = data[prefix + suffix]
            ax.plot([t * 1e9 for t in time], voltage, label=label, color=color, lw=1.65)
        ax.axhline(0, color="#64748b", ls=":", lw=0.65)
        ax.axhline(3.3, color="#64748b", ls=":", lw=0.65)
        ax.set_xlim(20, 50)
        ax.set_ylim(-1, 4.25)
        ax.set_title(title, fontsize=12, loc="left")
        ax.set_xlabel("Time (ns)", fontsize=11)
        ax.tick_params(labelsize=10)
        ax.grid(alpha=0.18)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("PHY input pad voltage (V)", fontsize=11)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        ncol=4,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.93),
        frameon=False,
        fontsize=11,
    )
    fig.suptitle(
        "Native SIwizard receiver waveforms: TXD0 and TXD1",
        fontsize=17,
        fontweight="bold",
        y=0.995,
    )
    fig.text(
        0.5,
        0.015,
        "Typical IBIS, per-pin packages, ideal supplies, 20 ns UI; passive fits, "
        "50 ps maximum timestep.\n"
        "Independent signal diagnostics; ideal resistor candidates only. "
        "No clock-relative timing, PVT or complete-link acceptance.",
        ha="center",
        fontsize=9,
        color="#43546b",
    )
    fig.subplots_adjust(left=0.065, right=0.985, bottom=0.23, top=0.72, wspace=0.13)
    fig.savefig(output, dpi=180)
    fig.savefig(output.with_suffix(".svg"))
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--d0-directory", type=Path, required=True)
    parser.add_argument("--d1-directory", type=Path, required=True)
    parser.add_argument("--plot", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    d0.metrics.require(
        not any(p.exists() for p in (args.plot, args.plot.with_suffix(".svg"), args.output)),
        "Refuse existing comparison outputs",
    )
    records, waves = verified_cases(args.d0_directory, args.d1_directory)
    rows = sampled_ranges(records)
    plot(waves, args.plot)
    result = {
        "schema_version": 1,
        "status": "ACTUAL_NATIVE_TXD0_TXD1_DIAGNOSTIC_COMPARISON",
        "sampled_receiver_range_table": rows,
        "editable_table_columns": ["Series R", "TXD0 range (V)", "TXD1 range (V)"],
        "editable_table_rows": [
            [
                "0 ohm"
                if row["ideal_series_resistance_ohm"] == 0
                else str(row["ideal_series_resistance_ohm"]) + " ohm",
                row["txd0"]["formatted_range_v"],
                row["txd1"]["formatted_range_v"],
            ]
            for row in rows
        ],
        "case_evidence": [
            {
                "route": r["route"],
                "cases": {
                    name: {
                        key: case[key]
                        for key in (
                            "sources",
                            "s2p_sha256",
                            "original_netlist_sha256",
                            "native_solver",
                            "verified_ibis_bindings",
                            "actual_logic_excitation",
                        )
                    }
                    for name, case in r["cases"].items()
                },
            }
            for r in records
        ],
        "plot": "plots/" + args.plot.name,
        "plot_sha256": hashlib.sha256(args.plot.read_bytes()).hexdigest(),
        "display_window_ns": [20, 50],
        "common_display_voltage_range_v": [-1, 4.25],
        "display_limits_are_acceptance_limits": False,
        "board_pass": False,
        "limitations": [
            "Separate typical-buffer diagnostic cases, not coupled simultaneous frame traffic.",
            "20 ns UI in all derived cases; TXD1 original 5 ns source and S2P preserved.",
            "Candidate resistors are ideal circuit elements, not selected PCB values.",
            "Preliminary Dk/DF0, ideal supplies and omitted physical mask remain limits.",
            "No clock-relative timing, PVT, continuous-time peak or complete-link approval.",
        ],
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(result["status"])


if __name__ == "__main__":
    main()
