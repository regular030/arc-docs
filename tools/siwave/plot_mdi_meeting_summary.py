"""Wide meeting figure from the verified fresh eight-port native extraction."""

import argparse
import json
import math
from pathlib import Path

import analyze_mdi_s8p as analysis


def plot(network, output_prefix):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    labels = ["PHY TX: U9 ↔ U10", "PHY RX: U9 ↔ U10", "RJ45 TX: U10 ↔ RJ1", "RJ45 RX: U10 ↔ RJ1"]
    colors = ["#0066a1", "#c64b21", "#248752", "#7857a6"]
    mhz = [f / 1e6 for f in network["frequencies_hz"]]
    plt.rcParams.update({"font.size": 12, "svg.fonttype": "none"})
    figure, axes = plt.subplots(1, 2, figsize=(14, 7), facecolor="#f6f8fb")
    for channel, label, color in zip(range(4), labels, colors):
        first, second = 2 * channel, 2 * channel + 1
        insertion, return_loss = [], []
        for matrix in network["matrices"]:
            il = analysis.magnitude_db(abs(matrix[second][first]))
            reflection = [analysis.magnitude_db(abs(matrix[i][i])) for i in (first, second)]
            insertion.append(-il if il is not None else math.nan)
            # Smaller return loss = larger reflection. This is the conservative
            # endpoint envelope at EACH frequency, not a curve from a new solve.
            return_loss.append(min(-r if r is not None else math.inf for r in reflection))
        axes[0].plot(mhz, insertion, color=color, linewidth=2, label=label)
        axes[1].plot(mhz, return_loss, color=color, linewidth=2, label=label)
    axes[0].set_title("Forward insertion loss", loc="left", fontsize=17, pad=16)
    axes[1].set_title("Lower return loss of the two endpoints", loc="left", fontsize=17, pad=16)
    axes[0].set_ylabel("Forward insertion loss (dB)")
    axes[1].set_ylabel("Lower endpoint return loss (dB)")
    for axis in axes:
        axis.set_facecolor("white")
        axis.set_xlabel("Frequency (MHz)")
        axis.set_xlim(1, 200)
        axis.grid(alpha=0.2)
        axis.legend(fontsize=11, frameon=False)
        axis.spines[["top", "right"]].set_visible(False)
    figure.suptitle(
        "Fresh Ethernet PCB copper extraction",
        x=0.065,
        y=0.96,
        ha="left",
        fontsize=23,
        fontweight="bold",
        color="#16304e",
    )
    figure.text(
        0.065,
        0.89,
        "Four segments in one coupled 8-port network • 1–200 MHz • reference dielectrics, DF0",
        color="#43546b",
        fontsize=13,
    )
    figure.text(
        0.065,
        0.06,
        "100 Ω is the matched port normalization, not measured trace impedance. "
        "PHY, magnetics, ESD and external cable models are excluded.\n"
        "Return-loss envelope uses the lower endpoint value at each frequency. "
        "No timing, eye, BER or whole-link acceptance is claimed.",
        fontsize=11,
        color="#43546b",
    )
    figure.subplots_adjust(left=0.075, right=0.98, top=0.78, bottom=0.22, wspace=0.25)
    for extension in ("png", "svg"):
        destination = Path(str(output_prefix) + "." + extension)
        analysis.require(not destination.exists(), "Refuse existing figure " + str(destination))
        figure.savefig(destination, dpi=180)
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("touchstone", type=Path)
    parser.add_argument("preparation", type=Path)
    parser.add_argument("export_port_order", type=Path)
    parser.add_argument("output_prefix", type=Path)
    args = parser.parse_args()
    network = analysis.read_network(
        args.touchstone,
        json.loads(args.preparation.read_text(encoding="utf-8-sig")),
        json.loads(args.export_port_order.read_text(encoding="utf-8-sig")),
    )
    plot(network, args.output_prefix)


if __name__ == "__main__":
    main()
