"""Draw the proposed Ethernet finishing plan; does not edit CAD or choose R values."""

from pathlib import Path


def main():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

    root = Path(__file__).resolve().parents[2]
    output = root / "hardware/motherboard/simulation/plots"
    output.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(16, 12), facecolor="#f8fafc")
    ax.set(xlim=(0, 1600), ylim=(1200, 0))
    ax.axis("off")
    ax.text(55, 44, "Ethernet finishing plan", fontsize=23, weight="bold", color="#142b43")
    ax.text(
        55,
        76,
        "Proposed TX resistor footprints; existing pin map and RX/clock values retained.",
        fontsize=12,
        color="#45576b",
    )
    ax.text(
        55,
        103,
        "Current 15:57 ODB snapshot: 0e2dc43c...  |  "
        "Final TX values: TBC after slew/timing checks",
        fontsize=10,
        color="#45576b",
    )
    for x, title, subtitle in (
        (70, "STM32H723ZGT6 / U1", "MCU"),
        (1160, "LAN8742AI-CZ-TR / U9", "Ethernet PHY"),
    ):
        ax.add_patch(
            FancyBboxPatch(
                (x, 142),
                365,
                824,
                boxstyle="round,pad=0,rounding_size=12",
                facecolor="#e8eff6",
                edgecolor="#8ca3ba",
                linewidth=1.1,
            )
        )
        ax.text(x + 18, 177, title, fontsize=13, weight="bold", color="#142b43")
        ax.text(x + 18, 203, subtitle, fontsize=10, color="#45576b")

    rows = [
        (260, "PB12 / pin 73", "TXD0 / pin 17", "ETH_TXD0", "tx", "New R / TBC"),
        (331, "PB13 / pin 74", "TXD1 / pin 18", "ETH_TXD1", "tx", "New R / TBC"),
        (402, "PG11 / pin 126", "TXEN / pin 16", "ETH_TX_EN", "tx", "New R / TBC"),
        (493, "PC4 / pin 44", "RXD0 / pin 8", "ETH_RXD0", "rx", "R31 / 10 ohm"),
        (564, "PC5 / pin 45", "RXD1 / pin 7", "ETH_RXD1", "rx", "R30 / 10 ohm"),
        (635, "PA7 / pin 43", "CRS_DV / pin 11", "ETH_CRS_DV", "rx", "R32 / 10 ohm"),
        (726, "PA1 / pin 35", "REFCLKO / pin 14", "ETH_REF_CLK", "rx", "R21 / 33 ohm"),
        (817, "PC1 / pin 27", "MDC / pin 13", "ETH_MDC", "direct", ""),
        (888, "PA2 / pin 36", "MDIO / pin 12", "ETH_MDIO", "both", ""),
    ]
    for y, mcu, phy, net, kind, resistor in rows:
        color = "#b36509" if kind == "tx" else "#156484"
        ax.text(92, y + 5, mcu, fontsize=11, color="#142b43")
        ax.text(1180, y + 5, phy, fontsize=11, color="#142b43")
        ax.plot([435, 1160], [y, y], color=color, linewidth=1.8)
        if kind in ("tx", "rx"):
            rx = 480 if kind == "tx" else 1020
            ax.add_patch(
                Rectangle(
                    (rx, y - 12),
                    92,
                    24,
                    facecolor="#fff2d8" if kind == "tx" else "#f8fafc",
                    edgecolor=color,
                    linewidth=1.6,
                    linestyle="--" if kind == "tx" else "-",
                    zorder=4,
                )
            )
            ax.text(rx + 46, y + 30, resistor, fontsize=9, ha="center", color=color)
        ax.text(770, y - 14, net, fontsize=11, ha="center", color=color, weight="bold")
        start, end = ((850, y), (920, y)) if kind in ("tx", "direct") else ((690, y), (620, y))
        ax.add_patch(
            FancyArrowPatch(
                start,
                end,
                arrowstyle="<->" if kind == "both" else "-|>",
                mutation_scale=17,
                linewidth=1.8,
                color=color,
            )
        )
        if kind == "both":
            ax.text(
                770, y + 30, "Existing R28: 1.5 kohm pull-up to LOGIC_3V3", fontsize=9, ha="center"
            )

    notes = [
        "ORANGE: place a separate new series-resistor footprint close to each STM32 TX output.",
        "Keep each existing ETH_TX* label on the PHY side of its new resistor; "
        "leave the short MCU stub unlabeled.",
        "BLUE: move R30/R31/R32 close to their PHY outputs; retain 10 ohm for the next checks. "
        "Review R21's placement.",
        "PHY_NRST: U1 pin 1 / PE2 drives U9 pin 15; existing R29 = 4.7 kohm to GND. "
        "Firmware controls release.",
        "The PHY supplies the 50 MHz reference clock here. Configure PA1 to receive ETH_REF_CLK.",
        "Route these RMII lines as single-ended signals. "
        "Keep differential routing for the ETH/KETH P and N pairs.",
        "Preserve the documented PHY-side ground and cable-side isolation layout. "
        "Re-export ODB++ after CAD edits.",
        "Clock-route audit: 95.72 mm total ETH_REF_CLK trace and 5 vias on this snapshot; "
        "review a shorter route.",
    ]
    for i, note in enumerate(notes):
        ax.text(58, 1000 + i * 26, note, fontsize=10, color="#263e54")
    fig.subplots_adjust(left=0.015, right=0.985, top=0.985, bottom=0.015)
    base = output / "ethernet-finishing-wiring-2026-12-07"
    fig.savefig(base.with_suffix(".png"), dpi=160)
    fig.savefig(base.with_suffix(".svg"))
    plt.close(fig)


if __name__ == "__main__":
    main()
