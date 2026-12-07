"""Plot recorded native DCIR voltages; does not run or emulate a solver.

Requires Matplotlib. From the repository root:
    python tools/siwave/plot_dcir_sensor_voltages.py
The source JSON is a transcription of native output, not a retrieved raw export.
"""

import argparse
import json
import math
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = ROOT / "hardware/motherboard/simulation/native-inspection-2026-12-07.json"
DEFAULT_OUTPUT = ROOT / "hardware/motherboard/simulation/plots"
STEM = "3v3-3a-dcir-load-voltages-2026-12-07"
ROWS = tuple(
    [("U%d" % (17 + i), "Angle %d" % (1 + i), "#17618a") for i in range(8)]
    + [("U%d" % (25 + i), "ToF %d" % (1 + i), "#2f8068") for i in range(4)]
    + [("CN1", "IMU CG", "#87569a"), ("CN2", "IMU front", "#87569a")]
)


def recorded_case(path):
    record = json.loads(path.read_text(encoding="utf-8"))
    case = record["power_integrity_priority"]["three_volt_distributed_dcir"]
    if not (
        case["status"] == "SOLVED_COPPER_CHARACTERIZATION"
        and case["case_id"] == "3v3_external_equal_3a"
        and case["source_pins"] == ["C53.2", "C53.1"]
        and case["source_voltage_v"] == 3.3
        and case["ideal_total_load_a"] == 3
        and case["temperature_c"] == 100
        and case["convergence_verified"] is True
    ):
        raise ValueError("The expected completed capacitor-terminal fixture was not recorded")
    volts = case["load_voltage_by_connector_v"]
    if set(volts) != {ref for ref, _, _ in ROWS}:
        raise ValueError("Expected exactly fourteen sensor connector voltages")
    values = [float(volts[ref]) for ref, _, _ in ROWS]
    if not all(math.isfinite(value) and 0 < value <= 3.3 for value in values):
        raise ValueError("Invalid terminal voltage")
    if not (
        math.isclose(min(values), case["minimum_load_voltage_v"], abs_tol=1e-12)
        and math.isclose(max(values), case["maximum_load_voltage_v"], abs_tol=1e-12)
        and math.isclose(3.3 - min(values), case["largest_loop_drop_v"], abs_tol=1e-12)
    ):
        raise ValueError("Voltage extrema disagree with the native-inspection record")
    return case, values


def render(source, output):
    os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "arc-matplotlib"))
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    case, volts = recorded_case(source)
    drops_mv = [(case["source_voltage_v"] - value) * 1000 for value in volts]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "svg.fonttype": "none"})
    fig, (voltage_ax, drop_ax) = plt.subplots(
        1, 2, figsize=(12.4, 9.3), sharey=True, gridspec_kw={"width_ratios": [1.7, 1]}
    )
    fig.subplots_adjust(left=0.15, right=0.97, top=0.78, bottom=0.34, wspace=0.30)
    fig.set_facecolor("white")
    fig.text(
        0.045,
        0.955,
        "3.3 V copper DCIR: voltage at sensor connectors",
        fontsize=19,
        weight="bold",
        color="#153246",
    )
    fig.text(
        0.045,
        0.915,
        "3 A total, shared equally across 14 ideal loads (214.286 mA each) | 100 °C copper stress",
        fontsize=11,
        color="#354b59",
    )
    fig.text(
        0.045,
        0.882,
        "Ideal source: C53.2 / C53.1 | 3.300 V | "
        "Fixed-temperature copper model; actual demand excluded",
        fontsize=10,
        color="#354b59",
    )
    colors = [color for _, _, color in ROWS]
    y = list(range(len(ROWS)))
    for index, (value, color) in enumerate(zip(volts, colors)):
        voltage_ax.plot([value, 3.3], [index, index], color="#d6e0e6", linewidth=2, zorder=1)
        voltage_ax.scatter(value, index, s=47, color=color, zorder=3)
        voltage_ax.annotate(
            "%.6f" % value,
            (value, index),
            xytext=(-7, 0),
            textcoords="offset points",
            ha="right",
            va="center",
            fontsize=9,
            color="#183747",
        )
    voltage_ax.axvline(3.3, color="#5a6873", linestyle="--", linewidth=1.2)
    voltage_ax.annotate(
        "3.300 V source",
        (3.3, 1),
        xycoords=("data", "axes fraction"),
        xytext=(0, 13),
        textcoords="offset points",
        ha="center",
        fontsize=10,
    )
    voltage_ax.set_xlim(3.16, 3.32)
    voltage_ax.set_xticks([3.16, 3.20, 3.24, 3.28, 3.32])
    voltage_ax.set_xlabel("Local supply-to-GND terminal voltage (V)", labelpad=10)
    voltage_ax.set_yticks(y, ["%s · %s" % (name, ref) for ref, name, _ in ROWS])
    voltage_ax.invert_yaxis()
    drop_ax.barh(y, drops_mv, height=0.48, color=colors)
    for index, value in enumerate(drops_mv):
        drop_ax.text(value + 2.2, index, "%.3f" % value, va="center", fontsize=9, color="#183747")
    drop_ax.set_xlim(0, 138)
    drop_ax.set_xticks([0, 40, 80, 120])
    drop_ax.set_xlabel("Source-to-load loop drop (mV)", labelpad=10)
    drop_ax.tick_params(axis="y", left=False, labelleft=False)
    for ax in (voltage_ax, drop_ax):
        ax.set_axisbelow(True)
        ax.grid(axis="x", color="#e1e7eb", linewidth=0.8)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.spines["bottom"].set_color("#a5b3bd")
        ax.tick_params(axis="both", color="#a5b3bd")
    fig.legend(
        handles=[
            Line2D([], [], marker="o", linestyle="none", color=color, label=label)
            for label, color in (("Angle", "#17618a"), ("ToF", "#2f8068"), ("IMU", "#87569a"))
        ],
        loc="upper right",
        bbox_to_anchor=(0.97, 0.86),
        ncol=3,
        frameon=False,
    )
    fig.text(
        0.045,
        0.185,
        "SOURCE-FIXTURE WARNING\n"
        "The C53 capacitor-terminal source forces the entire 3 A return "
        "through its narrow GND spur.\n"
        "Actual regulator return is U29.4 PGND. Compare the source-location "
        "sensitivity case before routing decisions.",
        fontsize=10,
        color="#684713",
        linespacing=1.5,
        bbox={"facecolor": "#fff5df", "edgecolor": "#e5bf71", "boxstyle": "round,pad=0.65"},
    )
    fig.text(
        0.045,
        0.083,
        (
            "Native simulation %s · m611a4ad5bc6d · %d passes, "
            "%.6f%% final error (%.1f%% target).\n"
            % (
                case["simulation_name"],
                case["adaptive_passes"],
                case["adaptive_error_percent_by_pass"][-1],
                case["requested_error_percent"],
            )
        )
        + "Native terminal readings transcribed in native-inspection-2026-12-07.json; "
        "raw exports remain remote.\n"
        "No converter, cable/contact, MCU/PHY, self-heating or E/H-field qualification; "
        "no acceptance threshold is asserted.",
        fontsize=9,
        color="#536673",
        linespacing=1.5,
    )
    output.mkdir(parents=True, exist_ok=True)
    for suffix in ("png", "svg"):
        fig.savefig(
            output / (STEM + "." + suffix),
            dpi=180,
            facecolor="white",
            metadata={"Title": "3.3 V distributed DCIR: capacitor-terminal source fixture"},
        )
    plt.close(fig)
    return {
        "minimum_voltage_v": min(volts),
        "maximum_voltage_v": max(volts),
        "maximum_loop_drop_mv": max(drops_mv),
        "output": str(output / STEM),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    print(json.dumps(render(args.input, args.output_dir), indent=2))


if __name__ == "__main__":
    main()
