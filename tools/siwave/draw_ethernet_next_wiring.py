"""Render the owner's proposed Ethernet edits; never modify PCB/source designs."""

from html import escape
from pathlib import Path

NEW = (
    ("73 / PB12", "17 / TXD0", "ETH_TXD0", 68, "C27592", False),
    ("74 / PB13", "18 / TXD1", "ETH_TXD1", 68, "C27592", False),
    ("126 / PG11", "16 / TXEN", "ETH_TX_EN", 47, "C23182", False),
    ("27 / PC1", "13 / MDC", "ETH_MDC", 68, "C27592", False),
    ("36 / PA2", "12 / MDIO", "ETH_MDIO", 68, "C27592", True),
)
KEEP = (
    ("35 / PA1", "14 / REFCLKO", "ETH_REF_CLK", "R21", 33),
    ("44 / PC4", "8 / RXD0", "ETH_RXD0", "R31", 10),
    ("45 / PC5", "7 / RXD1", "ETH_RXD1", "R30", 10),
    ("43 / PA7", "11 / CRS_DV", "ETH_CRS_DV", "R32", 10),
)
PARTS = {
    "C27592": ("0603WAF680JT5E", "68 \u03a9", "https://www.lcsc.com/product-detail/C27592.html"),
    "C23182": (
        "0603WAF470JT5E",
        "47 \u03a9",
        "https://jlcpcb.com/partdetail/0603WAF470JT5E/C23182",
    ),
}


def render_diagram(base):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

    plt.rcParams.update({"svg.fonttype": "none", "font.family": "DejaVu Sans"})
    fig, ax = plt.subplots(figsize=(16, 13), facecolor="#f7f9fc")
    ax.set(xlim=(0, 1600), ylim=(1300, 0))
    ax.axis("off")
    ink, muted, orange, blue = "#17304a", "#526479", "#a75810", "#126b87"
    ax.text(55, 48, "Ethernet: what to change next", fontsize=24, weight="bold", color=ink)
    ax.text(
        55,
        83,
        "Proposed wiring \u2022 resistor values TBC after owner review "
        "\u2022 existing net names stay",
        fontsize=12,
        color=muted,
    )
    for x, title, subtitle in (
        (70, "U1 \xb7 STM32H723ZGT6", "MCU pin / port"),
        (1160, "U9 \xb7 LAN8742AI-CZ-TR", "PHY pin / signal"),
    ):
        ax.add_patch(
            FancyBboxPatch(
                (x, 150),
                365,
                1045,
                boxstyle="round,pad=0,rounding_size=14",
                facecolor="#e7eef7",
                edgecolor="#a4b6c9",
                linewidth=1,
            )
        )
        ax.text(x + 18, 186, title, fontsize=13, weight="bold", color=ink)
        ax.text(x + 18, 214, subtitle, fontsize=10, color=muted)
    ax.text(475, 170, "1  ADD FIVE FOOTPRINTS", fontsize=14, weight="bold", color=orange)
    ax.text(475, 198, "Place each resistor beside its MCU pin.", fontsize=10.5, color=muted)
    for index, (mcu, phy, net, value, _, both) in enumerate(NEW):
        y = 275 + 88 * index
        ax.text(92, y + 5, mcu, fontsize=12, color=ink)
        ax.text(1180, y + 5, phy, fontsize=12, color=ink)
        ax.plot([435, 1160], [y, y], color=orange, linewidth=1.9)
        ax.add_patch(
            Rectangle(
                (470, y - 14),
                132,
                28,
                facecolor="#fff0d9",
                edgecolor=orange,
                linewidth=1.6,
                linestyle="--",
                zorder=4,
            )
        )
        ax.text(
            536,
            y + 4,
            f"{value} \u03a9 \xb7 TBC",
            ha="center",
            fontsize=10.5,
            color=orange,
            zorder=5,
            weight="bold",
        )
        ax.text(536, y + 35, "NEW 0603", ha="center", fontsize=9, color=orange)
        ax.text(860, y - 16, net, fontsize=12, ha="center", color=orange, weight="bold")
        ax.add_patch(
            FancyArrowPatch(
                (720, y),
                (790, y),
                arrowstyle="<->" if both else "-|>",
                mutation_scale=17,
                color=orange,
                linewidth=1.8,
            )
        )
        if both:
            ax.text(860, y + 33, "bidirectional data", fontsize=9.5, ha="center", color=muted)
    ax.text(475, 743, "2  KEEP THESE VALUES", fontsize=14, weight="bold", color=blue)
    ax.text(
        475, 771, "Keep / move each resistor beside its PHY output.", fontsize=10.5, color=muted
    )
    for index, (mcu, phy, net, ref, value) in enumerate(KEEP):
        y = 846 + 88 * index
        ax.text(92, y + 5, mcu, fontsize=12, color=ink)
        ax.text(1180, y + 5, phy, fontsize=12, color=ink)
        ax.plot([435, 1160], [y, y], color=blue, linewidth=1.9)
        ax.add_patch(
            Rectangle(
                (994, y - 14),
                132,
                28,
                facecolor="#eff8fc",
                edgecolor=blue,
                linewidth=1.6,
                zorder=4,
            )
        )
        ax.text(
            1060,
            y + 4,
            f"{ref} \xb7 {value} \u03a9",
            fontsize=10.5,
            ha="center",
            color=blue,
            weight="bold",
            zorder=5,
        )
        ax.text(1060, y + 35, "EXISTING", fontsize=9, ha="center", color=blue)
        ax.text(725, y - 16, net, fontsize=12, ha="center", color=blue, weight="bold")
        ax.add_patch(
            FancyArrowPatch(
                (825, y), (755, y), arrowstyle="-|>", mutation_scale=17, color=blue, linewidth=1.8
            )
        )
    ax.text(
        56,
        1238,
        "New resistors: keep the existing ETH_* label on the PHY side; "
        "leave the short MCU-to-resistor stub unlabeled.",
        fontsize=10.5,
        color=ink,
    )
    ax.text(
        56,
        1270,
        "These are single-ended lines. Shorten / simplify the clock route over contiguous GND. "
        "Refill, DRC and export fresh ODB++ after edits.",
        fontsize=10,
        color=muted,
    )
    fig.subplots_adjust(left=0.012, right=0.988, top=0.99, bottom=0.01)
    fig.savefig(base.with_suffix(".png"), dpi=170, facecolor=fig.get_facecolor())
    fig.savefig(base.with_suffix(".svg"), facecolor=fig.get_facecolor())
    plt.close(fig)
    svg = base.with_suffix(".svg")
    svg.write_text(
        "\n".join(line.rstrip() for line in svg.read_text(encoding="utf-8").splitlines()) + "\n",
        encoding="utf-8",
    )


def render_html(path):
    new_rows = "\n".join(
        "<tr><td>U1.%s</td><td><strong>%s \u03a9 \u2014 TBC</strong></td>"
        "<td><code>%s</code></td><td>U9.%s</td><td>%s</td></tr>"
        % (escape(mcu.split(" / ")[0]), value, net, escape(phy.split(" / ")[0]), part)
        for mcu, phy, net, value, part, _ in NEW
    )
    keep_rows = "\n".join(
        "<tr><td>%s = %s \u03a9</td><td>U9.%s \u2192 %s \u2192 U1.%s</td>"
        "<td><code>%s</code></td></tr>"
        % (ref, value, phy.split(" / ")[0], ref, mcu.split(" / ")[0], net)
        for mcu, phy, net, ref, value in KEEP
    )
    part_rows = "\n".join(
        '<tr><td><a href="%s">%s</a></td><td>%s</td><td>%s \xb7 1%% \xb7 0603</td>'
        "<td>%s</td></tr>" % (url, code, manufacturer, value, 4 if code == "C27592" else 1)
        for code, (manufacturer, value, url) in PARTS.items()
    )
    template = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ARC Ethernet \u2014 next wiring edits</title>
<style>
:root{color-scheme:light;
font-family:system-ui,-apple-system,Segoe UI,sans-serif;
color:#17304a;
background:#f3f6fa}

body{max-width:1120px;
margin:0 auto;
padding:28px 20px 60px;
line-height:1.55}
h1{font-size:2.1rem;
line-height:1.15;
margin-bottom:10px}

h2{font-size:1.35rem;
margin-top:34px}
p{max-width:88ch}
.sub{color:#526479}
.tag{display:inline-block;
background:#fff0d9;
border:1px solid #edc89c;
border-radius:6px;
padding:5px 10px;
color:#87400a;
font-weight:650}

.card{background:#fff;
border:1px solid #d8e2ec;
border-radius:12px;
padding:18px 22px;
margin:20px 0}
.diagram{width:100%;
height:auto;
display:block;
border-radius:8px}
a{color:#126b87}
code{font-size:.95em;
background:#edf3f8;
padding:2px 5px;
border-radius:4px}

table{width:100%;
border-collapse:collapse;
background:#fff;
font-size:.95rem}
th,td{text-align:left;
vertical-align:top;
padding:11px 12px;
border-bottom:1px solid #dce5ef}
th{background:#e7eef7}
.scroll{overflow-x:auto}
li{margin:9px 0}
details{background:#edf3f8;
border-radius:8px;
padding:12px 16px;
margin-top:20px}
summary{font-weight:650;
cursor:pointer}
.small{font-size:.9rem;
color:#526479}

@media print{body{padding:0}
.card{break-inside:avoid}
details{display:block}
a{color:inherit}
}

</style>
</head>
<body>
<p class="sub">ARC motherboard \xb7 Ethernet wiring guide \xb7 7 December 2026</p>
<h1>What to change next</h1>
<p>Add five small resistor footprints beside the STM32, retain the PHY output resistor values,
and improve their placement and the clock route.</p>
<p class="tag">Proposed values \u2014 TBC after owner review</p>
<div class="card">
<img class="diagram" src="plots/ethernet-next-wiring-2026-12-07.png" alt="Nine single-ended
connections between STM32 U1 and LAN8742 PHY U9. Five proposed MCU-side resistor footprints:
four 68 ohm and one 47 ohm; four existing PHY-side source resistors retain their values.">
<p class="small">
<a href="plots/ethernet-next-wiring-2026-12-07.png">Full-size PNG</a> \xb7 <a
href="plots/ethernet-next-wiring-2026-12-07.svg">Vector SVG</a>
</p>
</div>
<h2>1. Add five footprints at the MCU</h2>
<p>Break each existing direct connection and insert one series resistor. Keep the existing
global <code>ETH_*</code> label only on the PHY side of that new resistor. Leave the short
MCU-pad-to-resistor segment unlabeled. This keeps both sides electrically distinct.</p>
<div class="scroll">
<table>
<thead>
<tr>
<th>STM32 pad</th>
<th>New series footprint</th>
<th>Existing net, PHY side</th>
<th>PHY pad</th>
<th>Candidate part</th>
</tr>
</thead>
<tbody>NEW_ROWS</tbody>
</table>
</div>
<p>
<code>ETH_MDIO</code> carries data in both directions. Place its proposed resistor beside U1.36.
Retain the existing <strong>R28 = 1.5 k\u03a9</strong> pull-up to <code>LOGIC_3V3</code> on the
existing named-net side.</p>
<h2>2. Keep the PHY output values; improve placement</h2>
<div class="scroll">
<table>
<thead>
<tr>
<th>Existing part</th>
<th>Direction</th>
<th>Existing net</th>
</tr>
</thead>
<tbody>KEEP_ROWS</tbody>
</table>
</div>
<ul>
<li>Move <strong>R30, R31 and R32</strong> close to their respective PHY output pins. Their
short PHY-pad-to-resistor stubs remain on their current local nets.</li>
<li>Keep <strong>R21</strong> near the PHY clock output. Shorten and simplify
<code>ETH_REF_CLK</code>, with a continuous ground reference along its route.</li>
<li>Keep all current global net names. These nine RMII and management lines are
<strong>single-ended</strong>; TXD0 and TXD1 are separate data bits.</li>
</ul>
<h2>3. Candidate parts to place</h2>
<div class="scroll">
<table>
<thead>
<tr>
<th>LCSC / JLC code</th>
<th>Manufacturer part</th>
<th>Value and package</th>
<th>Quantity for this proposal</th>
</tr>
</thead>
<tbody>PART_ROWS</tbody>
</table>
</div>
<p class="small">Part identities are verified. Live availability is not claimed; check current
assembly stock when ordering. Select each part's matching 0603 library footprint and verify
symbol-to-pad mapping.</p>
<h2>4. After the wiring and placement edits</h2>
<p>Refill copper, run DRC, and export a fresh ODB++ file. Recheck the new routes and
clock-relative timing before treating the resistor combination as final.</p>
<details>
<summary>What this proposal does and does not establish</summary>
<p>The four 68 \u03a9 candidates and the 47 \u03a9 TX_EN candidate are a proposed
mixed configuration.
The drawing is not an as-built PCB image, and this exact new footprint geometry has not been
extracted or validated.</p>
<p>Current simulations are typical-model shape diagnostics. They do not establish all operating
corners, real internal MAC/PHY timing, complete RMII setup/hold, or a working Ethernet link.</p>
<p>The current extracted MDIO supply/pull-up representation is unqualified. Forward and reverse
active-drive shape cases do not validate powered idle bias, high-impedance intervals or bus
turnaround. Do not add a second pull-up to the extracted simulation without resolving that
representation.</p>
<p>Preserve the separate PHY-side ground-reference and cable-side isolation guidance for the
analog ETH/KETH differential pairs. The clock route instruction above applies to the MCU-to-PHY
digital interface.</p>
</details>
<h2>Completed simulation results</h2>
<p><a href="ethernet-rmii18-comparison-findings-2026-12-07.txt">
Baseline / 47 / 68 ohm coupled comparison</a> and
<a href="ethernet-rmii18-management-findings-2026-12-07.txt">
800 ns forward / active-reverse management results</a>.</p>
<p class="small">These completed shape diagnostics support the proposed review choices above;
they do not qualify the new mixed footprint layout, clock-relative timing or MDIO turnaround.</p>
<p class="small">Pin-map evidence: <a
href="ethernet-connection-reset-strap-audit-2026-12-07.json">schematic connection audit</a> \xb7
<a href="ethernet-route-geometry-audit-2026-12-07.json">saved route audit</a> \xb7 <a
href="rmii-mdio-bias-scope-2026-12-07.json">MDIO bias scope</a>. Source snapshot: saved 7
December schematic and qualified 15:57 ODB++; later live CAD edits are not implied.</p>
</body>
</html>
"""
    path.write_text(
        template.replace("NEW_ROWS", new_rows)
        .replace("KEEP_ROWS", keep_rows)
        .replace("PART_ROWS", part_rows),
        encoding="utf-8",
    )


def main():
    root = Path(__file__).resolve().parents[2]
    simulation = root / "hardware/motherboard/simulation"
    base = simulation / "plots/ethernet-next-wiring-2026-12-07"
    render_diagram(base)
    render_html(simulation / "ethernet-next-wiring-2026-12-07.html")


if __name__ == "__main__":
    main()
