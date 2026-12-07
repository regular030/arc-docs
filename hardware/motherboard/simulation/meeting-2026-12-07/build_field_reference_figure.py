"""Draw a hypothetical Faraday-law example, not a native PCB solve."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle

HERE = Path(__file__).resolve().parent
FACTS = json.loads((HERE.parent / "field-reference-examples-2026-12-07.json").read_text(encoding="utf-8"))
cases = FACTS["magnetic_pickup_example"]["cases"]
assert abs(cases[1]["induced_emf_v_at_1_a_per_m"] / cases[0]["induced_emf_v_at_1_a_per_m"] - 100) < 1e-10
ink, blue, muted, red = "#18212b", "#12689e", "#536171", "#b51f36"
fig = plt.figure(figsize=(14, 7), facecolor="#f5f7fb")
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 1400)
ax.set_ylim(0, 700)
ax.axis("off")
ax.text(65, 640, "The same field can produce very different noise", fontsize=25, color=ink, weight="bold")
ax.text(65, 595, "Teaching example: 1 MHz, uniform H = 1 A/m, field normal to an unloaded loop in air", fontsize=15, color=muted)
for cx, side, label in ((330, 22, "1 mm × 1 mm"), (1010, 220, "10 mm × 10 mm")):
    ax.add_patch(Rectangle((cx-side/2, 345-side/2), side, side, fill=False, linewidth=3, edgecolor=ink))
    ax.add_patch(Circle((cx, 345), 2.5, color=blue))
    ax.add_patch(Circle((cx, 345), 7, fill=False, linewidth=1.7, edgecolor=blue))
    ax.text(cx, 475, label, ha="center", fontsize=20, color=ink, weight="bold")
ax.text(330, 235, "Loop area: 1 mm²", ha="center", fontsize=18, color=ink)
ax.text(1010, 195, "Loop area: 1 cm² = 100 mm²", ha="center", fontsize=18, color=ink)
ax.text(330, 185, "7.90 µV induced", ha="center", fontsize=24, color=blue, weight="bold")
ax.text(1010, 145, "0.790 mV induced", ha="center", fontsize=24, color=blue, weight="bold")
ax.annotate("100× loop area → 100× pickup", xy=(1020, 535), xytext=(330, 535), fontsize=18, color=red, ha="center", va="center", arrowprops={"arrowstyle":"->", "color":red, "lw":2})
ax.text(65, 80, "Useful design question: how much noise can the actual receiving circuit tolerate?", fontsize=17, color=ink, weight="bold")
ax.text(65, 43, "Not an ARC measurement or universal field limit. Same RMS/peak convention for H and voltage; actual loaded inputs and nonuniform fields need their own model.", fontsize=11, color=muted)
ax.text(65, 17, "Source: NBS/NIOSH, Development of Magnetic Near-Field Probes (1975), p. 3, Eq. 3.   |V| = 2πfμ₀HA", fontsize=10, color=muted)
target = HERE.parent / "plots" / "field-loop-pickup-example-2026-12-07"
fig.savefig(target.with_suffix(".png"), dpi=180, facecolor=fig.get_facecolor())
fig.savefig(target.with_suffix(".svg"), facecolor=fig.get_facecolor())
plt.close(fig)
print(target.with_suffix(".png"))
