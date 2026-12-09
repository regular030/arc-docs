# Motherboard SIwave workflow

<!-- CURRENT2335_START -->
> **Fresh Ethernet copper and Typical digital diagnostics are complete.**
> The 23:35 8 December export ran an eight-port copper extraction and all nine
> digital paths for 800 ns, with a same-model 50→25 ps maximum-step comparison.
> Keep the current differential routing and series-resistor footprints.
>
> TXD0 reaches −0.3114 V in the finer case; the longest sample-interpolated
> excursion below −0.3 V is 0.125 ns. Conditional RX hold leaves approximately
> 0.23 ns before uncertainty. These are prototype receiver-pad bench follow-ups.
>
> [Actual waveforms, comparison and conditional timing budget](ethernet-2335-digital-channel-2026-12-09.html).
> [Copper reflection/transmission measurements](ethernet-2335-copper-channel-2026-12-09.html).
>
> Ethernet supports a prototype order with those follow-ups. This is not coherent
> RMII/PVT/full analog-link qualification or whole-motherboard approval. The
> copper ports use 100 Ω normalization; trace impedance was not measured by that.
> Original remote CSV/native-PNG receipt remains unverified locally; the public
> figures are genuine native-plot gallery screenshot crops with provenance.
<!-- CURRENT2335_END -->

<details>
<summary>Historical22:13 local impedance/source-launch guidance</summary>

<!-- CURRENT2213_START -->
> **22:13 actual-board scan: long KETH routes now close to 100 Ω.**
> KETH_TX **102.2 Ω /10.920 mm**; KETH_RX **102.6 Ω /19.996 mm**.
> Both native summaries are green. No Inner2 flagged rows remain.
> [Current native screenshots and exact scope](ethernet-2213-native-2026-12-08.html) ·
> [Selected local flag/source locations](fresh2213-selected-native-source-correlation-2026-12-08.txt).

Keep the applied KETH 0.254 mm width /0.100 mm edge gap /0.354 mm pitch and
cable-side plane clearance. The old KETH-width and internal-gap tasks are complete
in this diagnostic. No further main-pair resizing is requested.

Keep the current U10.6/U10.8 RX launch: 0.127 mm traces, pads, existing vias and
required GND antipads. The source has positive 0.2032 mm GND boundary strokes;
the effective round void radius is about 0.56154 mm, with about 0.25654 mm
via-pad clearance. Part of the local 0.525 mm interval already has GND below it.
The earlier surface-only interpretation overstated the copper absence. No
mandatory reroute, hole deletion or arbitrary clearance reduction is justified.
[Current source closeup](plots/eth-rx-u10-current-launch-2026-12-08.png) ·
SVG and provenance are linked in the [current report](ethernet-2213-native-2026-12-08.html) ·
[Composite-GND source audit](fresh2213-phy-rx-via-antipad-source-audit-2026-12-08.txt).

Keep valid footprint pads. A short pad/via launch needs whole-channel/reflection
context; do not force every local fragment to 100 ohms. The 69 ohm TX interval
is U9 pad geometry, separate from the ordinary spread and wide D4 exit trace.

The strict reader accepted 66 flagged P/N fragments, all Top. KETH_TX has zero;
KETH_RX has one per leg at 260.574 Ω over 0.02649 mm, separate from the green
summary and good long runs. No exact Inner2 normal-profile value
is claimed. Native originals remain remote; no ZIP generation or receipt was
attempted for this run. Full-link, PVT, fabrication and order checks are separate.
<!-- CURRENT2213_END -->

</details>

<details>
<summary>Historical21:19 comparison before the corrections</summary>

<!-- CURRENT2119_START -->
> **21:19 actual-board scan completed: long cable routes remain about 121 Ω.**
> KETH_RX 121.1 Ω /22.172 mm; KETH_TX 120.9 Ω /10.960 mm in native longest-flag summaries.
> Current internal flagged rows span 84.718–89.2497 Ω; 178 P/N segment rows matched.
> [Fresh native screenshots and exact observations](ethernet-2119-native-2026-12-08.html) ·
> [Selected current flag/source locations](fresh2119-selected-native-source-correlation-2026-12-08.txt).

1. KETH: actual tracks 0.254 mm wide with 0.100 mm edge gap, 0.354 mm center pitch.
   Reroute both legs; old 0.227 mm centers cannot support that width unchanged.
   Keep the transformer-side fanout coupled. New raw 193.047 Ω /about 0.06 mm and
   summary 136.7 Ω /0.218 mm are separate ordinary-track scopes, not pad causes.
2. Inner2: next candidate 0.127 mm width /0.2794 mm gap /0.4064 mm pitch from an
   earlier 100.626 Ω calculator example. Validate both actual pairs in current copper.
3. PHY-side fanout/reference: inspect the local U10 RX hole and keep legal antipads;
   finish Top TX 0.127/0.127 mm candidate. Preserve U9/U10/D4/RJ/resistor pads and
   cable-side plane clearance. Do not attribute the 69 Ω PHY pad flag to the D4 trace.

Editing a routing rule alone does not resize existing copper. Change finished
track Line Width or reroute. 178 flagged rows are not 178 distinct design faults
or complete normal profiles. Native original-file custody is still unverified
locally; no full-link/PVT/fabrication/order pass. See the
[routing diagram and separate Q2D trial](ethernet-routing-settings-2026-12-08.html).
<!-- CURRENT2119_END -->

</details>

<details>
<summary>Historical19:38 native checkpoint</summary>

<!-- CURRENT1938_START -->
> **19:38 native board scan completed; three routing changes remain.**
> KETH_RX longest summary 121.9 Ω /19.729 mm; KETH_TX 121.6 Ω /9.944 mm.
> Current Inner2 flagged rows are 84.718–89.1251 Ω. All four Top rows have violations.
> [Actual current results and screenshots](ethernet-1938-native-2026-12-08.html) ·
> [Current flag/source locations](fresh1938-selected-native-source-correlation-2026-12-08.txt).

1. KETH: change actual tracks to 0.254 mm width /0.100 mm edge gap /0.354 mm pitch.
   Keep the RJ approach paired instead of a P-only serpentine; preserve plane clearance.
2. PHY Inner2: next candidate 0.127 mm width /0.2794 mm gap /0.4064 mm pitch.
   This uses an earlier internal TX 100.626 Ω calculator example; current reference
   copper changed, so rerun both actual pairs after applying it.
3. PHY-side fanout/reference: inspect the local RX hole near U10.6/U10.8 and finish
   the Top TX 0.127/0.127 mm candidate. Preserve pads and legal antipads; do not
   blanket-fill cable isolation. The 69 Ω TX interval is U9 pad geometry, not D4.

Editing a routing rule alone leaves existing tracks unchanged: select them and
change Line Width, or reroute. Keep existing length matching. See the
[routing diagram and separate native uniform trial](ethernet-routing-settings-2026-12-08.html).
The strict native review accepted 162 flagged leg records, not a full normal
profile. Original native files remain remote. No full-link, timing/PVT,
manufacturing-tolerance or board-order acceptance is claimed.
<!-- CURRENT1938_END -->

</details>

<details>
<summary>17:34 exported-board findings before the width changes</summary>

<!-- CURRENT1734_START -->
> **Current 17:34 scan completed — NOT READY.** Long cable sections remain above 100 Ω:
> KETH_TX 121.4 Ω /9.681 mm and KETH_RX 131.6 Ω /20.193 mm in the native longest-flag summaries.
> [Actual current result and screenshots](ethernet-1734-native-2026-12-08.html) ·
> [Exact source-correlated fix locations](fresh1734-native-flags-source-map-2026-12-08.txt).

[Three-area source-copper action diagram](plots/fresh1734-ethernet-three-focus-areas-source-2026-12-08.png) ([SVG](plots/fresh1734-ethernet-three-focus-areas-source-2026-12-08.svg), [provenance](plots/fresh1734-ethernet-three-focus-areas-source-2026-12-08.provenance.json)). This is an illustration, not a native overlay or field plot.

Three areas remain: KETH_TX main run plus diagonal, KETH_RX main run, and the
plain Top TX 116.88 Ω /1.375230 mm approach. Keep cable isolation, the repaired RX
connector approach, all footprint pads and current internal routing. Review
small Top remnants and mixed resistor approaches locally. No exact groundless
recipe is selected. The prior Top 0.127 mm width /0.127 mm edge-gap result≈102.912 Ω
is only a same-ground TEST candidate, unapplied to the actual straight and not
fabrication-qualified; it is not a KETH rule.

The 104 DP/DN-matched flagged rows are not a complete normal profile. Native raw
files remain remote. Eighteen digital/control traces are unchanged but GND/copper
context changed; historical digital waveforms do not qualify this 17:34 export.
No timing/PVT, full-link or PCB-order acceptance is claimed.
<!-- CURRENT1734_END -->

</details>

<details>
<summary>Historical 16:54 comparison — proposals for that revision only</summary>

These earlier proposals were unapplied in that 16:54 export. They are not the latest
17:34 instructions; use the current source-correlated list above.

## Completed 16:54 comparison

<!-- CURRENT1654_START -->
> Completed 16:54 scan **completed — NOT READY**. Cable RX improved to 131.6 Ω over 20.193 mm
> in the native longest-flag summary; cable TX remains 169.0 Ω over 3.886 mm.
> Top PHY RX has 120.1 Ω /1.730 mm in the summary; ordinary RX diagonals read 114.435 Ω.
> These are different spans. All four Top pair rows are flagged.
> [16:54 results and screenshots](ethernet-1654-native-2026-12-08.html).

Next: test the Top PHY RX 0.127 mm width /0.127 mm edge-gap candidate over continuous
L2 GND (current correlated gaps are about 0.2794 mm). Preserve pads, the repaired
cable RX approach and current internal ETH routes. KETH requires a dedicated
no-ground-plane cross-section; no exact replacement recipe is selected.

The 196 DP/DN-matched flagged rows are not a complete normal profile. Native raw
CSV/HTML/JSON remain remote; no timing/PVT, full-link or board-order acceptance.
<!-- CURRENT1654_END -->


</details>

## Historical 14:54 checkpoint

> New 14:54 native scan completed — NOT READY. All four pairs have Top flags.
> KETH_RX longest-flag summary 168.4 Ω / 18.406 mm; KETH_TX 169.0 Ω / 3.886 mm.
> Individual KETH_RX sections reach 267.22 Ω over 3.45 mm. Length differences are
> already below 0.25 mm; dedicated cable-side geometry review is still required.
> [Actual new results/overlay](ethernet-1454-native-2026-12-08.html) ·
> [Displayed observations](fresh1454-native-impedance-observations-2026-12-08.json).

The versioned [14:54 original ODB++](input/odb++_pcb_2026-12-08-1454.tgz)
has SHA-256 `b50942163033d2170fa0d12ab5defe53f017038c551d057f499974a3659ef474`.
For SIwave, use the separate [simulation-only compatible archive](input/odb++_pcb_2026-12-08-1454.fill-net-qualified.ansys-compat.tgz)
and its [qualification record](odb-1454-qualification-2026-12-08.json).
The compatible archive is not a fabrication export. Its qualification record is
an immutable archive-preparation checkpoint from before native import/solve;
current completed native 14:54 results are on the [result page](ethernet-1454-native-2026-12-08.html).

## Earlier tested revision — 06:20 export

The [fresh source audit](fresh-source-change-audit-2026-12-08-d8g-0620-851a95eac5.json)
confirms that all 26 Ethernet route, pad and via sets are unchanged in both
the frozen 06:22 CAD snapshot and 06:20 ODB++. CN4 was added and GND was repoured; the internal TX
example remains **0.254 mm width / 0.1524 mm edge gap**. The candidate reroute
has not been applied. [Actual-copper fix map](plots/ethernet-fresh-0620-fix-map-2026-12-08.png)
· [Vector map](plots/ethernet-fresh-0620-fix-map-2026-12-08.svg)
· [Map provenance](plots/ethernet-fresh-0620-fix-map-2026-12-08.provenance.json).
The map is a source-copper plot with an unapplied candidate inset, not a solve.

The fresh native local MDI scan `d8g0620z` in project `z8c2709cdc9aa5`
**completed; the routing improvement is still unapplied**. All four pairs have
flagged sections against 100 ohms. The summary reports internal TX at 66.4 ohms
over 2.028 mm; the longest internal TX flagged section is 68.1 ohms / 3.589 mm.
[Actual native result table, overlay, coordinates and retained setup captures](ethernet-fresh-0620-native-2026-12-08.html)
· [Displayed-precision observations](fresh0620-native-impedance-observations-2026-12-08.json)
· [Byte-preserved screenshot catalog](fresh0620-native-screenshots-manifest-2026-12-08.json).
The coordinate table's 235.192 ohm / 0.13 mm individual TX piece is distinct from
the summary's 232.3 ohm / 0.652 mm aggregate. Raw native report/flag exports were
saved remotely. The native flagged CSV has now been parsed remotely(344 records),
but original-packet local retrieval and independent local parsing remain unverified.
The fresh exported digital model table in `r84a14b99fb9a5` passed the observed 208 defined /193 active /15 inactive
CE proof (SHA 46712c28…). Its digital network completed native qualification;
the separate 800 ns/50 ps diagnostic subsequently completed and exported remote
CSVs. Actual native typical-shape analysis and 15 plots are complete; the
[historical 06:20 gallery](ethernet-fresh-0620-native-2026-12-08.html#baseline-waveforms)
now contains the nine-receiver summary and five actual native graph captures.
[Native outcomes and scope](baseline0620-waveform-observations-2026-12-08.json). These are 06:20 results,
not validation of the rerouted 14:54 differential pairs.

The earlier 07:19 checkpoint recorded a Chrome detachment and unfinished pin setup.
The updated [native resume checkpoint](fresh0620-native-session-state-2026-12-08.txt)
and [machine-readable state](fresh0620-native-session-state-2026-12-08.json)
retain that history separately from the subsequent completed setup and diagnostic.

The new pristine import `n88e66b1762e87` passed a native close/open and hash
verification (SHA-256 `2d81b31ca507537e71096bdd306a5f42567e21c7bd113d480eef152574a9abcd`),
with 199 imported RLC entries, including two additional CN4 model entries.
The [fresh imported-board screenshot](plots/ethernet-d8g0620-imported-board-2026-12-08.png)
shows layout only. The separate historical 06:20 nine-path diagnostic and native
shape analysis completed; no protocol/timing/PVT, full-link or board pass follows.

The 66.3829-ohm scan, calculator references and eleven-image d8f waveform
gallery below are **earlier-revision evidence**. Their local raw-data checks
remain valid for that earlier revision, not a new 06:20 simulation result.
Tested sources: 06:20 ODB `851a95ea…` and frozen 06:22 CAD snapshot
`f84e8a52…` (15,728,640 bytes). The later live/open CAD has changed; this
check does not claim it is byte-identical to the frozen snapshot.

## Earlier-revision Ethernet analysis and remaining routing candidate


Start with the [changes-only guide](ethernet-changes-only-2026-12-08.html) and
[width/gap drawing](plots/ethernet-inner-tx-change-2026-12-08.svg). They use the
unchanged Ethernet copper, with an explicit fresh-revision status, and supersede older routing instructions
below. **Keep R30, R31 and R32 at 10 ohms in their present positions.**

The confirmed uniform internal `ETH_TX_P/N` section is 0.254 mm wide with a
0.1524 mm edge gap and continuous GND references on both sides; the earlier native local
scan reported 66.3829 ohms; the completed fresh summary now independently displays 66.4 ohms over 2.028 mm. The separate native calculator reproduces that
baseline and gives a **preliminary candidate of 0.127 mm width / 0.2794 mm edge
gap**, holding the **0.4064 mm center pitch**, at 100.626 ohms. This is specific
to internal TX. Owner confirmation, the final fabrication stack and a fresh
rerouted export/rerun remain required. Preserve cable-side isolation; do not
apply this as a global rule or add blanket GND fill.
[Native calculator observations](mdi-inner2-width-calculator-observations-2026-12-08.json)
· [Exact source coordinates and reference coverage](independent-mdi-flag-source-map-2026-12-08.json).

The earlier-revision 800 ns RMII/management run and native nine-path typical-shape analysis
have completed. The [native waveform gallery](ethernet-waveforms-2026-12-08.html)
shows eleven actual cropped native-plot screenshots, with green driver and cyan
receiver traces. Its [image manifest](waveform-native-screenshot-manifest-2026-12-08.json)
records dimensions, capture region and file hashes. The actual packet and all 23 manifest assets are hash-verified. Independent
local reparse exactly matched all nine path records and three clock records
(9,117 numeric and 6,499 scalar comparisons; maximum numeric difference 0.0).
[Local waveform verification](d8f-local-waveform-verification-2026-12-08.json)
· [Actual network verification](actual-network-local-verification-2026-12-08.json).
The complete eight-asset source bundle, full native log and actual derived SP
remain outside the completed local verification scope. Clock-relative timing,
PVT, MDIO turnaround and differential MDI routing remain unqualified.
[Actual native completion and scope](actual-dec8-simulation-observations-2026-12-08.txt)
· [Current branch/value findings](ethernet-rmii-dec8-branch-findings-2026-12-08.txt)
· [Operator-observed native setup](rmii-extraction-setup-observations-2026-12-08.json).
No result here is a hardware, complete-link, timing or board-order pass.

A separate optional [top PHY-side calculator reference](mdi-top-width-calculator-observations-2026-12-08.json)
gives 102.912 ohms for 0.127 mm width / 0.127 mm edge gap / 0.254 mm center
pitch, with continuous inner1 GND, preliminary Dk and zero mask thickness.
The current actual top-route baseline was not matched. This is TBC after real
stack/mask/fabrication review and a fresh export; it does not apply to KETH.

## 5 V update — CN4 is present in the 06:20 revision

The fresh source audit records the new CN4, `SM02B-SRSS-TB(LF)(SN)`: pin 1
is GND and pin 2 is `LOGIC_5V`; mechanical pads 3 and 4 are unassigned.
This source check did not audit CN4 power-polygon continuity or qualify its
load/current rating. The earlier [LED-only load audit](logic-5v-load-audit-2026-12-08.txt)
is now historical. The [systems plan](../../../systems/adr/0014-ground-speed-event-camera.md)
still includes 5 V ground-speed illumination; adding CN4 does not qualify that
planned load or select/remove the supply.

## Historical Ethernet finishing proposal — 7 December, routing superseded

The [7 December wiring proposal](ethernet-next-wiring-2026-12-07.html) and
[pin-by-pin diagram](plots/ethernet-next-wiring-2026-12-07.png) are retained as
historical analysis. Their add-resistor and receive-resistor relocation steps
predate the 8 December saved board and owner constraint; use the current guide
above for remaining changes. The proposal evaluated 68 ohms for TXD0/TXD1,
47 ohms for TX_EN and 68-ohm provisions for MDC/MDIO, retaining R21 at 33 ohms
and R30/R31/R32 at 10 ohms. No CAD was edited by that proposal.
[Owner checklist and native invocation](ethernet-fix-checklist-2026-12-07.txt)
· [Connection/reset/strap audit](ethernet-connection-reset-strap-audit-2026-12-07.txt)
· [Measured route geometry](ethernet-route-geometry-audit-2026-12-07.txt).

The [22-resistor import audit](ethernet-resistor-import-audit-2026-12-07.json)
finds 13 values imported one million times too small. The source CAD values
are correct. The isolated R21/R30/R31/R32 simulation corrections passed
[native numeric readback](rmii-resistor-correction-readback-2026-12-07.txt).
The [coupled 18-port audit](rmii-full18port-extraction-audit-2026-12-07.txt)
confirms those resistors are included once in the extracted channel.

Actual native IBIS transients now include all nine logical RMII/management
paths, the 0/47/68-ohm TX comparisons, and separate TXD0/TXD1 FS/HS checks.
See the [coupled comparison](ethernet-rmii18-comparison-findings-2026-12-07.txt),
[FS/HS findings](ethernet-fs-hs-findings-2026-12-07.txt), and completed
[800 ns management/reverse results](ethernet-rmii18-management-findings-2026-12-07.txt).
MDC and active MDIO waveforms improve with the tested 68-ohm provisions;
[MDIO idle bias and turnaround remain unqualified](rmii-mdio-bias-scope-2026-12-07.txt).
These are typical
buffer/package/copper diagnostics with preliminary dielectric data and ideal
buffer supplies; they do not implement internal MAC timing or qualify a complete
Ethernet link. Any new resistor pads or routing require a fresh ODB++ export.

## Fresh 12 V output result

**The current-export 12 V output-copper DCIR case completed.** Native simulation
`v` in `runs/m5ead8b51a265/p.siw` converged after **six passes**, with a final
**0.039069%** energy-change measure against the configured 0.5% target. The native
log verifies **100°C copper** and adjusted conductivity **4.39394×10⁷ S/m**.
The 12 V ideal-source setting gives **11.91641430959 V** at the artificial
5 A Jetson load: **83.58569041 mV drop (0.6965474%)** relative to that setting.

This case uses QH2.5/U7.1 as source terminals and DC1.1/DC1.2 as the load.
**Only the 5 A Jetson fixture is loaded; U29 and other operating demand are
absent.** It is separate from the earlier combined output case. The battery
input/harness/header/fuses, jack contacts and active converter remain
unqualified. 100°C is imposed electrical stress, not predicted operating
heat. The battery-input DCIR case remains `NOT_RUN`.
[Verified fresh result](fresh-output12-dcir-2026-12-07.json)
· [Fresh wide chart](plots/fresh-output12-dcir-2026-12-07.png).

## Current 10 mm power-field result

**The current-export 1 MHz near-field diagnostic completed** in
`runs/n33734481fa45/p.siw`, simulation `n`. All **42,252** finite complex-vector
samples match the exported cuboid, with all six faces verified **10 mm beyond
the native design bounds**. These are sampled field magnitudes, not PCB-surface
values or far-field emissions measurements.

| Observation face | Maximum E (V/m) | Maximum H (A/m) |
| --- | --- | --- |
| Top | 108.962173 | 1.956081 |
| Bottom | 440.443956 | 3.673303 |

The case uses three ideal voltage sources and 18 fixed-current sinks, all
co-phasal, with full supply/load amplitudes at 1 MHz and no fitted AC decouplers.
It is **artificial AC stress, not actual converter ripple**. Native source-table
readback confirms the three VRMs and the 5 A Jetson load; the other 17 current
amplitudes remain verified creation arguments. The five selected power/GND nets
are distinct from automatically included, unexcited `LV_OR_RAW`/`LV_RUN_RAW`
geometry. Earlier 5 mm results used different copper and scope, so their ratio
is not a controlled distance-decay comparison.

**100°C was requested.** The actual native material-input table lists copper
conductivity **58 MS/m**; effective temperature adjustment and the actual final
adaptive error/pass history remain **NOT_VERIFIED**. Completion does not imply
a hardware or EMC pass. The retrieved archive and all 46 manifest entries were
hash-verified. [Verified current field record](power-field-10 mm-current-2026-12-07.json)
· [Four-panel field map](plots/power-fields-10 mm-current-2026-12-07.png)
· [SVG map](plots/power-fields-10 mm-current-2026-12-07.svg).

## Fresh 15:57 Ethernet results

**Fresh TXD0/PB12 and TXD1/PB13 waveform diagnostics and the shared eight-port
MDI copper extraction completed.** The current source is the preserved
`runs/n688a79830e79/p.siw` import, SHA-256
`202ab97cb197e67f6575567d67aea4c8a000f2cea9d08466aa55e2f8c7a13314`.
The [source audit](updated-ethernet-route-audit-2026-12-07-1557.json) confirms
TXD0 at `U1.73 / PB12 / AF11`, TXD1 at `U1.74 / PB13 / AF11`, and U1.128 NC.
The older p/q/r results below remain historical and use `U1.128 / PG13`.

The [fresh four-case waveform record](siwizard-pb12-damping-sweep-2026-12-07.json)
verifies native passive fits and a 50 ps maximum timestep for all four cases.
Sampled U9.17 receiver extrema are:

| Ideal driver-series candidate | Sampled minimum (V) | Sampled maximum (V) |
| --- | --- | --- |
| No added resistor, p73b | -0.855765 | 4.007562 |
| 33 ohm, p73r | -0.487035 | 3.564961 |
| 47 ohm, p73s | -0.266412 | 3.436152 |
| 68 ohm, p73t | -0.060564 | 3.320430 |

All retain a large-voltage-ratio warning. These are typical-model, synthetic
alternating-pattern diagnostics over 400 ns; firmware slew/corners,
continuous-time peaks, timing and electrical acceptance are unqualified.
The 68 ohm case has less ringing in this diagnostic, but no resistor value or
PCB change is approved by this comparison. PVT and clock-relative timing remain
open. [Fresh four-case plot](plots/siwizard-pb12-damping-sweep-2026-12-07.png)
· [Original33ohm subset](siwizard-pb12-33ohm-comparison-2026-12-07.json)
· [Fresh baseline versus old pin128](siwizard-pb12-baseline-2026-12-07.json).

The independent [TXD1 four-case record](siwizard-pb13-damping-sweep-2026-12-07.json)
uses the fresh `U1.74 / PB13 → U9.18` extraction in
`runs/d1798068c5bb79/p.siw`, with each buffer's pin package included once.
All four native transient cases completed with passive fits, a 50 ps maximum
timestep and 8,123 receiver samples over 400 ns:

| Ideal driver-series candidate | Sampled U9.18 minimum (V) | Sampled U9.18 maximum (V) |
| --- | --- | --- |
| No added resistor, p74b | -0.859708 | 3.998831 |
| 33 ohm, p74r | -0.477466 | 3.556444 |
| 47 ohm, p74s | -0.261200 | 3.431454 |
| 68 ohm, p74t | -0.058431 | 3.319348 |

The extracted `p74a.sp` used a 5 ns stimulus UI. Its original bytes and the
fresh PCB S2P were preserved; new diagnostic netlists explicitly use a 20 ns
UI and the `#10101010` pattern, giving a 40 ns alternating period. The
hash-verified source/derived stimulus provenance is recorded separately from
the PCB extraction. This stimulus change does not require another passive
S-parameter solve. All cases retain the large-voltage-ratio warning.
The 68 ohm case damps this typical diagnostic most strongly, but no hardware
resistor, firmware slew or PCB change is selected. Clock-relative timing,
PVT, continuous-time peaks and complete Ethernet operation remain unqualified.
[TXD1 four-case plot](plots/siwizard-pb13-damping-sweep-2026-12-07.png)
· [Vector plot](plots/siwizard-pb13-damping-sweep-2026-12-07.svg).

The fresh `eth73` extraction in `runs/eth49c07c3daf27/p.siw` returned native
solve/export code 0. The retrieved 680,321-byte S8P has SHA-256
`dcc6e4716d8de7b53046b0f079fa0fe5c4a03c0c113e08d8076645c80ed2e72b`.
All eight actual exported port names/order match the prepared endpoint map;
200 finite frequency records cover 1–200 MHz. Metrics below use forward
transmission and the lower return loss of the two channel endpoints across
that band. No acceptance threshold is applied.

| PCB copper segment | Maximum forward insertion loss (dB) | Minimum endpoint return loss (dB) |
| --- | --- | --- |
| PHY TX: U9 ↔ U10 | 0.083455 | 18.619221 |
| PHY RX: U9 ↔ U10 | 0.094258 | 18.487214 |
| RJ45 TX: U10 ↔ RJ1 | 0.029431 | 28.208634 |
| RJ45 RX: U10 ↔ RJ1 | 0.055618 | 23.643935 |

The largest observed directed cross-channel gain is **−64.217052 dB** at
200 MHz, between the PHY-TX and PHY-RX endpoint ports. This is one coupled
network of four PCB segments with other ports matched to 100 Ω. **100 Ω is
port normalization, not extracted trace impedance.** Preliminary reference Dk,
DF0 and omitted physical solder mask remain model limits. PHY, transformer,
ESD, external cable and IBIS behavior are absent from this MDI network. Native
completion/export is verified; final adaptive-error history was not retrieved.
These results do not establish eye, BER, timing, actual attenuation or whole-link
acceptance.
[Sanitized numerical record](fresh-mdi-eight-port-results-2026-12-07-1703.json)
· [Full matrix CSV](fresh-mdi-eight-port-results-2026-12-07-1703.csv)
· [Wide channel plot](plots/fresh-mdi-meeting-summary-2026-12-07-1703.png)
· [All endpoint curves](plots/fresh-mdi-eight-port-2026-12-07-1703.png)
· [Cross-channel plot](plots/fresh-mdi-eight-port-2026-12-07-1703.cross-coupling.png).

**Fresh output12V DCIR is now complete as recorded above.** The
[current-source input helper](../../../tools/siwave/siwave_gui_fresh_1557_input_path.py)
remains unexecuted; no battery/wall-input or active switching-converter solve
has completed. The [output helper](../../../tools/siwave/siwave_gui_fresh_1557_output12.py)
preserved the original source and prepared only isolated electrical/material
derivatives before the separate GUI solver launch. Historical 3.3 V/5 V and
combined E/H results below still use the earlier output snapshot.

The required four-pin XH stays: pin1 GND, pins2/3 NC, pin4 VBAT. The exact
Megastar header's primary vendor listings conflict at 2 A/3 A; the actual mating
cable remains unqualified. Even at 3 A and an illustrative 90% efficiency,
12.0 V permits only 32.4 W output before the 40 W module plus other loads.
The current 15 A battery fuse is not coordinated protection for that cable.
See the [connector/current review](meeting-2026-12-07/12v-rail-connector-review.json)
and [exact fix list](meeting-2026-12-07/12v-rail-fix-list.txt).

**Historical 13:22 import:** the [preserved raw archive](input/odb++_pcb_2026-12-07-1322.tgz)
was imported into a separate SIwave model before the latest revision.
The date-only raw filename now contains the 15:57 export; this 13:22 copy is
byte-identical to the prior Git blob, SHA-256 `1a402…`.
Its three TOP fills still lacked EDA net ownership. The qualified derivative
adds only those associations, preserving every copper feature byte. The separate
Ansys copper-unit compatibility transform changes only six thickness attributes.
The source archive and CAD remain unchanged. Native thickness readback matches
the reviewed 1.538351 mm exported stack. The initial native diagnostic isolated
`R66.1`, `U4.9`, several decoupler/pull-up pads
and STM32 supply pins `U1.33` / `U1.121`. At one flagged break, native ANF
traces have identical shared endpoints, so these flags do not by themselves
prove physical PCB opens. A [CAD/ODB contact audit](source-flagged-power-pad-contact-audit-2026-12-07.json)
also verifies positive same-net TOP trace contact for all 11 other flagged pads,
with 0.127 mm minimum overlap. This does not establish whole-plane continuity.
Reopening the pristine native import later returned zero disjoint flags for the
five checked power/GND nets, before any Boolean operation. The preserved
pre-unite model subsequently passed the complete input preparation guards; see
[native reopen evidence](native-reopen-connectivity-2026-12-07.json).
The battery input reference was prepared in `runs/b0b7a3c09f8ad/p.siw`, but a
GUI launch stopped at validation because the imported dielectric had Dk=0.
The material-only derivative `runs/m6b6b35a43c945/p.siw` is now
`MATERIALS_PREPARED_REQUIRES_GUI_DC_REVIEW`, at `STOPPED_BEFORE_DCIR_SOLVE`.
Its summary confirms source preservation and unchanged geometry. It uses the
previously approved preliminary JLC Dk/DF0 references and requests `100cel`;
actual conductor temperature/conductivity, mesh and convergence remain to be
verified. **The input case remains `NOT_RUN`; no full-input or board pass is
claimed, and the 2 A XH connector hold remains.**

[Updated import evidence](qualified-input-import-2026-12-07.json)
· [Net-mapping manifest](input/odb++_pcb_2026-12-07.fill-net-qualified.manifest.json)
· [Guarded derivative generator](../../../tools/siwave/restore_odb_fill_net_membership.py)

**The regulated-output power E/H stress case completed at 1 MHz.** Retrieved
native exports contain **30,401 finite field samples**; bottom/global sampled
maxima are **1,851.88 V/m** and **11.6787 A/m**, 5 mm below the PCB. The three
ideal output sources and 18 fixed-current sinks include 5 A Jetson, 3 A total
artificial sensor demand, the U29 input equivalent and captured 5 V branches.
All source phases are 0°. These are full-load AC phasors, not actual converter
ripple or a guaranteed emissions bound. Fitted AC decoupler models are absent;
source/return fixture sensitivity must be checked before selecting PCB changes.
Battery/wall paths remain unexcited;
this uses the earlier output-copper snapshot, not current-CAD qualification.
The native configuration requests 100°C, but adjusted conductivity and final
adaptive-error history were not retrieved; continuity checks were skipped in
that field setup. Completion is not a board or operating-voltage pass.
[Native result record](power-field-stress-2026-12-07.json)
· [Actual exported-field plot](plots/power-fields-1mhz-top-bottom-2026-12-07.png)
· [Preparation wrapper](../../../tools/siwave/siwave_gui_power_field_reference.py)

The following saved-project diagram and first re-export comparison describe
the earlier `d688…` CAD / `84e911…` archive snapshots. The historical 13:22
inputs were CAD `0bf694…` and ODB++ `1a402…`; their qualification records a
0.118 nm coordinate-rounding difference without moving copper. Current 15:57
inputs are CAD `b54efa…` and ODB++ `0e2dc4…`; their three source fill contours
match exactly. See the [15:57 manifest](input/odb++_pcb_2026-12-07-1557.fill-net-qualified.manifest.json).

[Earlier saved-project audit](latest-saved-input-path-contact-audit-2026-12-07.json)
· [Earlier connectivity diagram](plots/lv-run-raw-latest-saved-contact-audit-2026-12-07.png)
· [First07-export comparison](reexported-odb-comparison-2026-12-07.json)
· [Evidence and conditional checklist](verification-report.md#export-and-local-saved-project-connectivity-discrepancy)

The **combined 12 V, 3.3 V and 5 V output-copper DCIR case completed** in
university SIwave 2026 R1 at uniform 100°C. Its local load-terminal readings are
**11.91329 V at the 5 A Jetson load**, **3.19788–3.28678 V across fourteen
artificial sensor loads totaling 3 A**, and **5.00094088 / 5.00034599 V** at
the two captured 5 V branch equivalents. The small 5 V offsets arise with the
shared physical return; they are not predictions of regulator overshoot.
Five passes reached a 0.129611% power-loss delta against the 0.5% target; the
native result dialog reports **0.724 W copper loss** for this excitation.

**The battery/wall input path remains unexcited, and MCU/PHY demand is not
allocated. This is not a whole-board operating-voltage or thermal pass.**
The first input-path preparation stopped before Save As or model changes because
SIwave flagged `LV_RUN_RAW` as disjoint. The subsequent source audit confirmed
10 groups in that export's net-assigned pad/track subset. The first07 re-export
had identical contents; the 13:22 replacement changes one TOP polygon boundary.
The three physically exported TOP fills have no EDA owner. Their
saved-CAD net is `LV_RUN_RAW`, and including them produces one contact group.
All three input-path references remain `NOT_RUN`. The later reopened import
passed the native preparation guards, and its input/material derivatives are
prepared as recorded above; no guard was bypassed or simulation copper bridged.
The combined case uses ideal local converter-output sources, a nominal U29
input-current equivalent and a constant bead DCR reference. Earlier isolated
output-copper cases remain recorded below for comparison.

**Ethernet is not signed off.** A native local cross-section scan of the exported
copper found selected flagged values of 168.688–235.192 Ω at 100 MHz; these are
observed local records, not complete pair ranges or current-CAD qualification.
The **`ETH_TXD0` p/q/r transient diagnostics completed** on the old
`U1.128 → U9.17` route. Native logs verify passive fitted models in all three;
all retain a large-voltage-ratio warning. At a 50 ps maximum timestep, q has
sampled receiver extrema **−0.8771318 / 4.1423142 V**. The r diagnostic adds
one ideal 33 Ω series resistor and gives **−0.3017837 / 3.4481166 V**; that
resistor is not an approved physical component or hardware value.
From p at 100 ps to q at 50 ps, the sampled minimum/maximum shift by
10.51 / 5.33 mV, while the maximum waveform difference on the common comparison
grid is 71.29 mV. Two timestep settings do not establish numerical signoff.
See the [native p/q/r comparison](siwizard-t04-refinement-comparison-2026-12-07.json)
and [waveform comparison](plots/siwizard-t04-refinement-comparison-2026-12-07.png).
The [first-run evidence](siwizard-t04-native-receiver-evidence-2026-12-07.json)
is retained as history. This is one diagnostic RMII signal, not an Ethernet
packet, eye or timing pass. One preliminary PHY-TX two-port
copper-reference solve also completed at 1–200 MHz with 100 Ω normalization;
the other three channel extractions were then unrun. The fresh shared
eight-port result is recorded above; AC rail impedance remains unrun.
The separate normalized E/H diagnostic completed at
25/100/200 MHz; its actual 100 MHz overlays are below.

## Current desktop status, 7 December 2026

| Item | Verified state |
| --- | --- |
| Application | Fresh 12 V output-copper simulation v completed at 100 C:11.91641430959V at the artificial 5 A Jetson fixture;6 passes, 0.039069% final change. Fresh PB12 four-candidate and 8-port MDI cases also completed. Input-delivery and active-converter qualification remain open. See [fresh12V evidence](fresh-output12-dcir-2026-12-07.json). |
| Routed input | The current [15:57 user ODB++](input/odb++_pcb_2026-12-07.tgz) has SHA0e2dc4… and source-audited TXD0 at U1.73/PB12. Its [simulation-only compatible copy](input/odb++_pcb_2026-12-07-1557.fill-net-qualified.ansys-compat.tgz) was imported. The [13:22 raw export](input/odb++_pcb_2026-12-07-1322.tgz), SHA1a402…, is preserved separately; earlier output results use the [6 December export](input/odb++_pcb_2026-12-06.tgz). |
| Saved inspection project | `C:\Users\kunshpreetbaweja\arc\arc-docs\hardware\motherboard\simulation\runs\arc-gui-import-2026-12-07-0029.siw` was saved after the copper correction. |
| Stackup correction | The translator treated copper numbers in micrometres as millimetres. All six copper thicknesses were corrected; the physical total changed from 132.1667918 mm to 1.538351 mm, matching the saved source. |
| Material scope | Owner confirmed JLC06161H-3313 and approved preliminary use of JLC's reference Dk with dielectric loss omitted. This does not establish the actual laminate or signal attenuation. |
| Full net coverage | Historical initial-session summary: 209 entries, 111 `NOT_DISJOINT`, 98 `DISJOINT`, 0 `UNKNOWN`; these are not physical-open counts. Later source reopening returned zero flags for the checked power/GND nets and the six-net input preparation guards passed. No new all-net count or full DRC pass follows. The native `DUMMY` membership is reconciled below; the planning [coverage CSV](net-labels/all-net-simulation-coverage.csv) retains its unrun baseline. |
| STM32 | Fresh U1.73/PB12 to U9.17 p73b/p73r/p73s/p73t completed with verified typical bindings, passive fits and a 50 ps maximum timestep. Ideal series candidates 0/33/47/68 ohm all completed; the 68 ohm case samples -0.060564 to 3.320430 V but is not an approved hardware value. Large-voltage-ratio warnings, PVT and timing remain unresolved. See [fresh sweep](siwizard-pb12-damping-sweep-2026-12-07.json). Old PG13 results remain historical. |
| Offline tests | 335 Python unit tests passed without skips after adding the fresh input/output helpers; Ruff passed for the new scripts. These fixtures validate preparation/parser guards, not the licensed solver or PCB. |
| Native execution | Fresh 12 V output-copper simulation v completed at 100 C:11.91641430959V at the artificial 5 A Jetson fixture;6 passes, 0.039069% final change. Fresh PB12 four-candidate and 8-port MDI cases also completed. Input-delivery and active-converter qualification remain open. See [fresh12V evidence](fresh-output12-dcir-2026-12-07.json). |
| Numerical results | Fresh MDI forward loss maxima across 1-200 MHz are 0.083455/0.094258/0.029431/0.055618 dB for PHY TX/PHY RX/RJ45 TX/RJ45 RX; the [full record](fresh-mdi-eight-port-results-2026-12-07-1703.json) retains exact values/order/hash and limitations. These are matched 100 ohm copper segments, not measured Zdiff or a whole-link pass. Historical combined DCIR gives 11.91328664450 V at the 5 A Jetson load and 3.197882272639-3.286779106208 V across 14 artificial sensor loads. |
| Combined output-copper DCIR | Native GUI completed `c` in `runs/c5e3200da9692/p.siw`, 10:09:42–10:10:46, at uniform 100°C. Local ideal sources are 12 V at QH2.5/U7.1, 3.3 V at U29.3/U29.4 and 5 V at L2.2/R41.2. Only the 12 V source negative is the absolute reference; other returns use physical GND copper. Five passes reached 0.129611%; the native dialog reports 0.724 W copper loss. Baseline hash preservation was verified. The 5 A Jetson, 3 A artificial external-sensor allocation, nominal 0.916666667 A U29 input equivalent and 2.6997245 mA captured 5 V loads do not qualify the battery/wall input path or unallocated MCU/PHY loads. |
| Input-path preparation | Battery/wall input solves remain NOT_RUN. Fresh 12 V output-only DCIR completed separately, without U29/other loads. Header 2 A/3 A listing conflict, unknown mating cable rating, 15 A fuse coordination and full compute load remain unresolved. |
| 12 V DCIR characterization | Native GUI completed simulation `d` in `runs/d35570014298b/p.siw`, 08:40:25–08:41:17. Ideal 12 V at C27.2/C27.1, 5 A sink at DC1.1/DC1.2, uniform configured 100°C. Native readings imply 74.200 mV drop (0.618335%), 14.840 mΩ loop resistance; eight iterations reached 0.031674% power-loss delta against a 0.5% target. The solver reported copper conductivity 4.39394 × 10⁷ S/m at 100°C using its default thermal modifier. This is not voltage/current-capacity approval. |
| 3.3 V DCIR characterization | Native GUI completed simulation `r` in `runs/m611a4ad5bc6d/p.siw`, 09:14:24–09:15:40. Ideal 3.3 V at C53.2/C53.1, 3 A divided equally among 14 sensor connector loads, uniform 100°C. Native-console load readings span 3.188624230878–3.280568817591 V; the largest loop drop is 111.376 mV (3.375023%). Six passes reached 0.489550% against a 0.5% target. This artificial allocation excludes MCU/PHY demand, cable/contact losses and converter behavior. |
| 5 V DCIR characterization | Native GUI completed simulation `r` in `runs/m09b032473d69/p.siw`, 09:30:06–09:30:35, at uniform 100°C. The captured-branch equivalents total 2.6997245 mA. Native load readings are 4.999918485614 V and 4.99984912658 V; six passes reached 0.293599% against a 0.5% target. Source-current balance differs by approximately 0.028% when the ideal sinks and parallel resistors are included; no microwatt-resolution loss claim is made. |
| E/H diagnostic | Separate `runs/n54b2b14c014e/p.siw` completed at 03:51:07 by native GUI/log evidence. Three finite NFD datasets match 25/100/200 MHz; actual 100 MHz top/bottom E/H screenshots are below. No final adaptive error/pass history or solver call return code was captured, so the configured 3% tolerance is not a verified convergence result. |

The committed ODB++ input has SHA-256
`bd2c39a058211d593118552b62e7ee7adea7e3c22aa106b147def4b591d585dd`.
Other working inputs, imported projects, raw solver outputs and logs remain
under ignored simulation folders.

## Power integrity priority

The following is the **historical first07 export-mapping diagnosis**, before
the qualified derivative and reopened native preparation described above. The
15:57 export has since completed fresh PB12 and MDI diagnostics as recorded
above; this history is not an instruction to add duplicate copper. The earlier
local saved-project history
materialization contains 29 pads, 30 matching tracks and **three solid TOP fills** joining `LV_RUN_RAW`
into one contact group. Its file SHA-256 is
`d688e98c155da478ca0b9d24a927b32e943813743366926bc80ebf995b26ded9`.
The committed inventory-source project already contains the same three net
fills; all four FILL, eight POUR and ten POURED payloads match the working file.
No later fill addition is established by these files or their timestamps.
This geometry-only check is not DRC, current-capacity, thermal or native-solver
qualification. Both ODB++ archives contain the three matching polygons as TOP
surface features **0, 1 and 2**, but those features have no EDA `FID` owner on
any net. All other copper features are uniquely owned. The fresh archive SHA-256 is
`84e91163eecbc7a6a46254be6250f1659b01c38a8a1e97c530ed5275fe0dc644`;
all 74 non-info files match the old archive byte for byte. A newer filename did
not resolve the missing associations. This does not establish a live-PCB open.
[Reproducible export comparison](../../../tools/siwave/audit_reexported_odb.py)

![Current saved EasyEDA LV_RUN_RAW contact audit, including its three solid fills](plots/lv-run-raw-latest-saved-contact-audit-2026-12-07.png)

Do not add duplicate polygon geometry or redundant routes. For simulation only,
a hash-guarded, independently reviewed derivative can add the three missing
`LV_RUN_RAW` EDA memberships while preserving every copper byte. Import it as a
new model and repeat native connectivity checks with guards enabled before an
input solve. Preserve original archives, source CAD and prior results.
Manufacturing still needs the usual Gerber/DRC check against the saved CAD;
this diagnosis does not qualify unrelated geometry or manufacturing outputs.
Power-route dimensions still require the actual
current/temperature/stackup budget. The current audit does not qualify unrelated
nets or unsaved UI edits. [Current-project helper](../../../tools/siwave/audit_latest_input_contacts.py)
· [Historical old-export diagram](plots/lv-run-raw-source-copper-islands-2026-12-07.png)

The combined case now includes simultaneous output-rail currents and their
shared physical ground return. It gives **86.713 mV** source-to-Jetson loop drop
at 5 A and a lowest 3.3 V connector reading of **3.19788 V at IMU CG** under the
artificial equal 3 A allocation. Its
[configuration](combined-output-dcir-case.json) and
[native result record](native-inspection-2026-12-07.json) preserve the exact
fixtures, eighteen terminal readings and convergence evidence. The full result
table and scope are in
[the combined-case section](verification-report.md#completed-combined-output-case-with-shared-ground).

Next retrieve the raw tables, inspect return rise and current-density/via
hotspots, and review sensitivity to the single QH2.5 source pad before drawing
layout conclusions. The earlier C53 source-neck observation below belongs to
its earlier isolated excitation. Changes between that case and the combined
case cannot be attributed solely to source relocation because the simultaneous
loads and reference point also changed. Current calculations and component limits are in
[the verification report](verification-report.md#power-integrity-priority-and-current-assumptions).
**The board's operating voltages are not yet qualified.** The combined model
leaves the input connector, fuses and ideal-diode stages unexcited and excludes
converter regulation/thermal behavior and unallocated MCU/PHY currents.
Uniform imposed 100°C is not a solved temperature rise or a thermal-capacity pass.

The 3.3 V current-density table reports 5.28442304 × 10⁸ A/m² near
(32.622, −115.32) mm on TOP. Local ODB++ inspection places that point at the
0.254 mm GND trace/via junction feeding C53.1. The ideal source forces its whole
return current through that capacitor-ground path; the real regulator's DC
return is U29.4/PGND. This is a physical neck in the saved geometry under the
chosen excitation, but its peak magnitude and relevance require native mesh and
source-location checks. **No reroute or thermal failure is concluded from it.**

The 5 A load is a selected copper stress, not a measured worst case. The
[working scope](../motherboard-scope.json) records 58 W of planned Jetson/carrier/
peripheral demand, or 4.833 A at 12 V. Its 62.38 W whole-board proxy gives an
illustrative 5.776 A battery input at 12 V with 90% efficiency. Startup, actual
simultaneous loads and cascaded efficiency remain unresolved. Motor/controller/
steering power is external to this board.

The [characterization configurations](rail-characterization-cases.json) explicitly
label 1 A/3 A 3.3 V allocations as artificial copper stress, not real sensor
consumption. MCU/PHY loads and a guaranteed full-range 3.3 V budget remain TBD.
The self-contained native [rail-case preparer](../../../tools/siwave/siwave_gui_rail_cases.py)
embeds these endpoint facts and verifies their native identities before creating
a fresh derivative of the reviewed empty-excitation source. It prepares one
selected allocation and stops before solving; offline tests compare the embedded
facts to the configurations. It does not model regulator behavior or establish a
real worst-case load.
The captured 5 V net powers its LED and feedback divider only: a conservative
calculated steady branch bound at exactly 5 V is 2.700 mA, excluding leakage,
feedback bias, startup and future loads. A regulator's current rating is not
the load it supplies. [TI TPSM863253](https://www.ti.com/lit/ds/symlink/tpsm863253.pdf)

The mandatory XH battery cable is recorded as **2 A**, pins 1/4 carrying power
and pins 2/3 NC, while saved F1 is a **15 A** `0997015.WXN`. Full future NX
battery operation remains **HOLD**: neither a larger fuse nor wider copper
upgrades the existing contacts. Wall current rating and harness details also
remain unresolved. No replacement design is selected here.
[Connector record](../board-input-connector.json)
· [Manufacturer drawing](https://atta.szlcsc.com/upload/public/pdf/source/20260512/44DCAD64372E1BD5858607BB49F0D805.pdf)
· [Littelfuse 997 family](https://www.littelfuse.com/products/fuses-overcurrent-protection/fuses/automotive-fuses/blade-fuses-shunt/mini/997)

Whole-input DCIR needs explicit cable/contact/fuse resistance, Q1–Q3/controller
states, R68 and return-path models. R68 is 10 mΩ; L3's 220 Ω at 100 MHz is not
its DC resistance. Do not reuse a model with all imported RLC elements disabled
as complete power-circuit qualification. The report links the primary component
data and separates DCIR from converter transient and thermal validation.
[Vishay shunt data](https://www.vishay.com/docs/30100/wsl.pdf)
· [Murata L3 specification](https://www.murata.com/products/productdata/8796738977822/ENFA0005.pdf)

The [input-path configurations](input-path-dcir-cases.json) and
[guarded native preparer](../../../tools/siwave/siwave_gui_input_path.py) now
describe three separate static references. The first preparation was rejected
by the `LV_RUN_RAW` native connectivity guard before any model was created.
Both exports have the same separated net-assigned pad/track groups and the same
three physically present but EDA-unassigned TOP fills. All three input cases
remain `NOT_RUN`; resolve the exported net mapping instead of bypassing
the guard. Completed output-rail
results above are unaffected because they use local ideal sources; they do not
resolve this input-path hold or validate the current project revision.

No operating rail currents were applied in the completed normalized E/H case;
its excitation was a 1 V PHY-TX differential phasor. A 5 A DCIR sink does not
mean 5 A ripple at the field-solve frequencies. Powered-rail E/H requires a
reviewed frequency spectrum and has not run. Remaining PI work and active-data
SI across all nets are still incomplete.

The [208-net SI readiness inventory](net-labels/all-net-si-readiness-2026-12-07.csv)
preserves the earlier coverage baseline and records endpoints, analysis families,
model gaps and known connectivity holds for every physical net. It excludes the
unassigned `DUMMY/$NONE$` pad group. The [official PHY model record](models/lan8742/model-readiness.json)
and [SIwizard case plan](models/lan8742/rmii-siwizard-readiness-2026-12-07.json)
identify receiver models and required pin-level configuration. The proprietary
PHY model itself remains in an ignored private cache; model discovery is not a
completed waveform simulation or confirmation of current-part compatibility.

## Current helper index

| Helper | Purpose |
| --- | --- |
| [Fresh MDI preparation](../../../tools/siwave/siwave_prepare_fresh_mdi.py) | Prepare the current eight-balanced-port copper network; stop before solve. |
| [S8P analysis](../../../tools/siwave/analyze_mdi_s8p.py) | Validate actual export order/provenance and compute insertion, reflection and cross-coupling. |
| [Wide MDI figure](../../../tools/siwave/plot_mdi_meeting_summary.py) | Plot four forward curves and the lower-endpoint return-loss envelope from the same S8P. |
| [PB12 waveform analysis](../../../tools/siwave/analyze_pb12_siwizard.py) | Analyze the actual pin73 baseline and circuit-only resistor candidates. |
| [Fresh input 12 V preparation](../../../tools/siwave/siwave_gui_fresh_1557_input_path.py) | Current-source input-delivery diagnostic plus reference materials; prepare-only, not natively run. |
| [Fresh output 12 V preparation](../../../tools/siwave/siwave_gui_fresh_1557_output12.py) | Separate 12 V/5 A copper diagnostic plus reference materials; native preparation and separate5A output solve completed; not whole-input qualification. |
| [Power E/H plotter](../../../tools/siwave/plot_power_nearfields.py) | Plot retrieved native complex field samples without inventing PCB-surface fields. |

The older direct-execution instructions below describe historical source-pinned
experiments. Use the current helper's own guarded source and case profile;
do not replace hashes or bypass a failed endpoint/topology/material guard.

## Run directly inside SIwave (historical workflow)

The app-only script
[`siwave_gui_reference.py`](../../../tools/siwave/siwave_gui_reference.py)
uses **Tools → Scripting → Run Script** in SIwave 2026 R1. It needs neither a
terminal nor an external Python environment. It is an IronPython script for the
native application, separate from the CPython launcher described below.

The script accepts only the two reviewed projects in the fixed remote `runs/`
directory: the original corrected inspection project above, or
`arc-compat-import-20261207-0659-c3f5.siw`. It checks identity, stackup,
all-net connectivity and the reconciled `DUMMY` pin membership before setup.
Moving or replacing either source requires review of the source guards.

The native entry point now defaults to `RUN_MODE = "phy_tx_only"`. This is a
separate two-port experiment on the non-disjoint PHY transmit pair. It checks
`ETH_TX_P` and `ETH_TX_N`, with balanced endpoints U9.21/U9.20 and U10.1/U10.3.
In that historical PHY-TX-only experiment, the other three channels were
`NOT_RUN`; the fresh shared eight-port result above now covers all four copper
segments. Selecting the old mode did not repair or qualify their disjoint flags.

For the full shared eight-port experiment, explicitly set
`RUN_MODE = "all_ethernet"` in a reviewed script copy. That mode retains the
strict guard on all eight Ethernet conductors and currently stops on the known
disjoint flags. It is not four independent two-port solves.

After the selected mode's guards pass, the current script saves a uniquely named
`runs/r<12hex>/p.siw` derivative, disables imported passive circuit behavior only in that derivative,
assigns reference materials and creates either two or eight balanced ports.
PHY-TX-only selects its two signal nets plus the reviewed power/ground nets;
other signal coupling is not qualified. The full mode selects all physical named
nets. `DUMMY` is excluded only after its unassigned membership is checked.
The exploratory sweep is 1–200 MHz in 1 MHz steps. No transformer, PHY, ESD,
cable or STM32 IBIS behavior is included. Each port's negative conductor is its
return; 100 Ω is port normalization, not measured trace impedance.

Endpoint identities are checked through unique wildcard and exact-part
`ScrGetPinsOnNet` queries, using plain Python list outputs. Both queries use the
same native API; they are not an independent part-level check.
`ScrGetPinsOnPart` still returns failure in this installation. After port
creation, the script also reads back each port's positive and negative net names
and rejects mismatches. Pin-array outputs use lists, but terminal-net name
outputs require `System.Text.StringBuilder`; the script now uses a separate
factory for those outputs. The completed manual PHY-TX derivative has both port
terminal pairs verified as ETH_TX_P/N. The short-path `txa` continuation then
completed and exported validated two-port data. This confirms the observed
manual continuation, not a fresh end-to-end run of the latest script.

The reference dielectric values are 4.10 for 3313, 4.16 for 2116 and 4.41 for the
0.55 mm core. All assigned dielectric loss tangents are zero. Outer copper voids
use air, inner L2/L5 voids use 3313, and inner L3/L4 voids use 2116. The imported
top/bottom mask dielectric placeholders retain zero thickness and are assigned
AIR Dk=1/Df=0 so material validation does not encounter imported Dk=0. Native
warnings say these zero-thickness layers are ignored; physical solder mask
remains omitted. These are recorded modelling assumptions for the
owner-approved preliminary extraction, not fabrication-qualified materials.
[JLC reference table](https://jlcpcb.com/jp/help/article/user-guide-to-the-jlcpcb-impedance-calculator)
· [JLC material selection](https://jlcpcb.com/certifications)
· [Ansys native scripting](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIwave/Content/RunningaScript.htm).

A run is marked `SOLVED_PRELIMINARY_REFERENCE_NETWORK` only after successful native
solve/export calls and validation of a fresh, finite 200-point `.s2p` or `.s8p`
file matching the selected mode. Read
`reference-summary.json` in the generated run folder for port order, assumptions,
status and errors. Its `board_pass` remains `false`; untested analysis classes
remain `NOT_RUN`. The **initial full-mode run** stopped before setup or solver
launch. Its historical summary is at:

```text
C:\Users\kunshpreetbaweja\arc\arc-docs\hardware\motherboard\simulation\runs\arc-prelim-reference-20261207T0611473411353Z\reference-summary.json
```

The raw summary was read inside SIwave's console: 209 entries, 111
`NOT_DISJOINT`, 98 `DISJOINT`, 0 `UNKNOWN`. Native names include `DUMMY`, not
literal `$NONE$`; the source ODB++ has 208 named nets plus `$NONE$`. These counts
do not identify 98 physical PCB opens. A full local raw-report copy
has not yet been retrieved. Direct native API reads returned disjoint flags for
`ETH_RX_N`, `KETH_TX_N`, `KETH_RX_P` and `KETH_RX_N`; the other four Ethernet
conductors returned zero. A flag of one means disjoint in SIwave.


The native `DUMMY` group has 81 unique pin labels. Two labels, `DC1.0` and
`DC1.0_1`, correspond to the source connector's two pads both numbered 0.
Normalizing only `DC1.0_1` to `DC1.0` yields 80 unique component-pin names,
matching the source ODB++ `$NONE$` membership. This reconciles unassigned pad
membership only: the group is not one physical conductor and must not be joined
or excited as a net. The observed evidence and membership hash are recorded in
[native-inspection-2026-12-07.json](native-inspection-2026-12-07.json).

Further native diagnostics were saved only in a separate copy:

```text
C:\Users\kunshpreetbaweja\arc\arc-docs\hardware\motherboard\simulation\runs\arc-disjoint-diagnostic-20261207-0630-a1d3.siw
C:\Users\kunshpreetbaweja\arc\arc-docs\hardware\motherboard\simulation\runs\arc-disjoint-diagnostic-20261207-0630-a1d3.anf
```

The original corrected inspection project remains unchanged. In the diagnostic
copy, `ETH_RX_N` keeps D4.3, U9.22 and U10.8 on the main connected fragment, while
R33.2 is on a separate fragment. `KETH_RX_P` separates RJ1.3, U10.11 and a trace
fragment with no pins. `KETH_TX_N` separates RJ1.2 from U10.14; `KETH_RX_N`
separates RJ1.6 from U10.9. Transformer-side fragments still report disjoint.
No copper was bridged. The cause is unresolved: investigate the import and
connectivity interpretation before changing source routing or bypassing guards.

Native endpoint-list binding was also corrected: these output parameters need
plain Python lists rather than CLR `StrongBox` references in this installation.
Direct native `ScrGetPinsOnNet` reads with lists were observed to work. This fixes
API inspection, not the imported copper connectivity discrepancy.

## Completed preliminary PHY-TX reference

The later automatic run of revision `4f3915d` used
`runs/arc-prelim-reference-20261207T0725223289746Z/`. It passed source, stackup,
all-net, selected-net and endpoint guards, configured the selected nets,
deactivated all 192 imported RLC elements and assigned/read back the reference
materials. It created the first port, then stopped because the terminal-net API
requires `System.Text.StringBuilder` rather than list outputs.

The first port and a manually added second port were both verified through that
API in the native console: positive = `ETH_TX_P`, negative = `ETH_TX_N`, return
code = 0. The active port inventory was exactly two and active RLC was empty.
A new manual derivative was saved, preserving the earlier automatic project:

```text
C:\Users\kunshpreetbaweja\arc\arc-docs\hardware\motherboard\simulation\runs\arc-prelim-reference-20261207T0725223289746Z\MANUAL_PHY_TX_REFERENCE.siw
```

The 1–200 MHz sweep in 1 MHz steps and 100 Ω port normalization were configured
and saved. The original source hash was rechecked unchanged. A separate
`manual-phy-tx-summary.json` was saved in the same run folder. The native
`ScrRunSyzParameterSimulation` call returned native `Int16` code **64**. The
File System Error dialog said the solver input path may exceed Windows' 260-
character limit and recommended shorter project/output/simulation names. The
old manual report was preserved with `FAILED_WINDOWS_PATH_LENGTH`. No solve or
export completed.

The already-prepared model was saved to a separate short-path project:

```text
C:\Users\kunshpreetbaweja\arc\arc-docs\hardware\motherboard\simulation\runs\t0740a\p.siw
```

The short-path call used simulation `tx` and report `runs/t0740a/summary.json`.
It returned code **61** because the imported top/bottom zero-thickness mask
placeholders still had Dk=0. Native warnings explicitly say zero-thickness
layers are ignored. On the manual derivative only, both placeholders were
assigned the existing `ARC_PRELIM_REF_AIR_DF0` material, then their material names
and thicknesses of 0 were verified. This validates placeholder material data;
it does not add a physical solder-mask model.

Simulation `txa` then completed on the same short-path `p.siw`, returning native
code **0**. `GetNetworkDataSolutionDefinition` returned the exact ordered ports:

1. `ARC_P01_ethernet_phy_tx_1`
2. `ARC_P02_ethernet_phy_tx_2`

`ScrExportNamedSimToTouchstone` returned 0, and `runs/t0740a/txa.s2p` was confirmed
to exist. The current parser validated two ports and 200 finite MA-format records
from 1 MHz through 200 MHz in 1 MHz steps, normalized to 100 Ω. The original
source `.siw` hash was rechecked unchanged after the solve. The remote
`air-summary.json` was saved as `SOLVED_PRELIMINARY_REFERENCE_NETWORK`, with
only ETH_TX_P/N updated to preliminary copper-network status. The other three
Ethernet cases remain `NOT_RUN`.

This result came from a native-console continuation on the isolated copy of the
`4f3915d` preparation. It does not prove that a fresh run of the latest script
completes end to end. Raw data and the report remain on the remote desktop
pending retrieval. Actual native S11/S21 screenshots have been captured,
saved locally and visually checked; they do not replace the raw numerical file. The result uses reference Dk, Df=0 and no physical mask,
PHY, transformer, ESD, cable or IBIS behavior. It is one preliminary copper
routing result, not board acceptance or actual KETH impedance.

The automatic script now includes the same zero-thickness AIR assignment and
separate `StringBuilder` terminal-output handling. The correction is committed
in [575f998](https://github.com/regular030/arc-docs/commit/575f998de6a160580f63d8197fa1e36836096cf6).

To prevent the same launch failure, the current script uses unique short
`r<12hex>` run directories, project `p.siw`, and simulation names `tx` or `eth`.
Before creating or changing a model it checks the native result-prefix length
plus a conservative 128-character generated-suffix budget against 259 usable
legacy-path characters. It rejects an over-budget path and existing output
folders. Historical long-path project and report names remain preserved as
evidence; new automatic runs use the shorter naming scheme.

## First PHY-TX result: what it supports

The native plot/point readings give approximately −0.006 dB S21 and −61.5 dB S11
at 1 MHz. At 200 MHz, |S21| = 0.99044369 (−0.0834 dB) and |S11| = 0.11718948
(−18.62 dB). These are values of the normalized copper-reference model, using
100 Ω ports and Df=0, with no active PHY, transformer, ESD, cable or IBIS behavior.
They do not verify real attenuation, eye margin or Ethernet compliance. They do
not by themselves justify rerouting, and the hypothetical continuous-plane
72.15 Ω calculation is not actual KETH impedance. See the
[verification report](verification-report.md#first-phy-tx-interpretation-and-next-checks)
for the result scope and next checks.

These are actual native Ansys NDE screenshots of the validated 1–200 MHz sweep,
not recreated curves. S21 is transmission and S11 is reflection; both use the
100 Ω reference and the preliminary model assumptions above.

![Native PHY-TX S21 magnitude in dB versus frequency in MHz](plots/phy-tx-s21-2026-12-07.jpg)

![Native PHY-TX S11 magnitude in dB versus frequency in MHz](plots/phy-tx-s11-2026-12-07.jpg)

The separate near-field diagnostic **completed** at native log time 03:51:07.
All three exported NFD headers match their descriptor frequencies of 25, 100 and
200 MHz. Each has 29,510 records with 16 columns; all coordinates and 12 field
components were finite. The source `runs/t0740a/p.siw` hash remained unchanged.
The remote summary is `SOLVED_NORMALIZED_FIELD_DIAGNOSTIC`. The 3% adaptive error
was a configured target; final error/pass history was not in the log, and no GUI
solver-call return code was captured. No convergence-tolerance pass is claimed.

The diagnostic uses a 1 V phasor source and 100 Ω load, 5 mm offsets on all six
faces, a manual 2 mm maximum mesh edge, minimum 1/maximum 10 adaptive passes and
20% triangles added per pass. It models normalized PHY-TX copper behavior, not
actual emissions or a 1 W excitation. At 100 MHz, parsed maximum complex-vector
magnitudes on the sampled faces were:

| Face | Maximum E, V/m | Maximum H, A/m |
| --- | --- | --- |
| Top | 1.95547 | 0.00396146 |
| Bottom | 0.00164330 | 0.000382846 |

These are actual native viewer screenshots with the PCB overlaid. Both face
datasets use the same top-camera projection. E uses a logarithmic range of
10⁻⁵–2 V/m and H uses 10⁻⁸–0.005 A/m, with 51% plot opacity and the same range for
both faces of each quantity. The native rendering is pixelated and color-legend tick labels are not legible;
use the visible numeric range controls for display ranges and parsed field data
for quantitative values, not screenshot colors or apparent hotspots.

![Native 100 MHz normalized E field, top face, top-camera projection](plots/phy-tx-E-top-100MHz-2026-12-07.jpg)

![Native 100 MHz normalized E field, bottom face, top-camera projection](plots/phy-tx-E-bottom-100MHz-2026-12-07.jpg)

![Native 100 MHz normalized H field, top face, top-camera projection](plots/phy-tx-H-top-100MHz-2026-12-07.jpg)

![Native 100 MHz normalized H field, bottom face, top-camera projection](plots/phy-tx-H-bottom-100MHz-2026-12-07.jpg)

At that historical point the other three cases were `NOT_RUN`; the fresh
shared eight-port numerical case above now includes them. Neither these normalized fields
nor the first PHY-TX result alone justifies a routing change or a board pass.

## Fresh importer compatibility comparison

The original metric ODB++ copper-thickness encoding is standards-correct. The
[Ansys-only adapter](../../../tools/siwave/normalize_odb_for_ansys.py) creates a
separate **nonstandard, importer-only** archive that scales exactly six known
`.copper_weight` numeric tokens. Archive-member hashes verify that routing,
pads, holes, components, netlists, dielectric dimensions and material values are
unchanged. It preserves the original export. The reviewed
[derivative](input/odb++_pcb_2026-12-06.ansys-copper-mm-compat.tgz) and
[creation manifest](input/odb++_pcb_2026-12-06.ansys-copper-mm-compat.manifest.json)
are committed as reproducibility artifacts using narrow ignore exceptions.
Other working inputs remain ignored. The derivative must never be used for
fabrication or described as a repaired manufacturing export.

The fresh comparison imported that derivative without any GUI thickness edits:
outer copper was 0.0350012 mm, inner copper 0.0151892 mm, dielectrics were unchanged
and the GUI top elevation was 1.53835 mm. Dk/Df remained zero. The saved project is:

```text
C:\Users\kunshpreetbaweja\arc\arc-docs\hardware\motherboard\simulation\runs\arc-compat-import-20261207-0659-c3f5.siw
```

All eight Ethernet connectivity flags were identical to the earlier corrected
import: the same four conductors were disjoint. The fresh native inventory also
contained 209 entries, 98 disjoint and 111 not disjoint, including one `DUMMY`
unassigned group. Avoiding GUI resizing therefore
did not resolve those flags. This comparison identifies neither a physical PCB
open nor the translator's underlying cause, and no electrical solve was run.
The [native inspection record](native-inspection-2026-12-07.json) retains the
comparison outcome and derivative hash. The creation manifest's
`NOT_IMPORTED_NOT_SIMULATED` status records its creation-time state; the later
import outcome is recorded separately. It is a member-content audit, not a solver
result.

To reproduce on a machine with Python process access, run from the repo root:

```powershell
python tools/siwave/normalize_odb_for_ansys.py
```

The helper checks the exact source hash and refuses existing output/manifest
paths. For another comparison, pass fresh `--output` and `--manifest` paths under
`hardware/motherboard/simulation/input/`. Import only into a new SIwave project
and compare geometry and connectivity before assigning models. An optional
strict PHY-TX-only two-port case is now the script default. A manual derivative
has one completed `txa` preliminary PHY-TX reference result after return codes
64 and 61 were addressed. The full eight-port case remains unrun.

## Native local Ethernet impedance scan

Native scan `z` in `runs/z152236/p.siw` completed at 100 MHz and 20°C,
10:26:41–10:35:53. The table actually displayed flagged local records of
**235.192 Ω ETH_TX_P/N, 234.643 Ω ETH_RX_P/N, 224.352 Ω KETH_RX_P/N and
168.688 Ω KETH_TX_N**, against a configured 100 Ω differential target.
These are selected records, not complete ranges, averages or an end-to-end
measurement. **Ethernet is not signed off.**

[Native observations and limits](ethernet-impedance-scan-observations-2026-12-07.json)
· [Actual violation table](plots/ethernet-differential-impedance-violations-2026-12-07.jpg)
· [Native scan setup](plots/ethernet-differential-impedance-scan-setup-2026-12-07.jpg)

This preliminary 2D local-cross-section scan uses the exported copper and
reference materials. It is not full 3D launch/via extraction, TDR, SIwizard or
IBIS data-waveform validation. The exported flagged-table CSV has now been
retrieved and independently parsed: **340 leg records, comprising 186 violations
and 154 warnings**. These counts cover only the exported warning/violation
subset, not every processed segment or a complete channel profile. Current-CAD
qualification remains open. The separate `ETH_TXD0` SIwizard extraction and
transient completed. Its later p/q/r fit/timestep diagnostics are recorded in the
[current comparison](siwizard-t04-refinement-comparison-2026-12-07.json).

## First completed RMII SIwizard diagnostic

This is the **historical first t04 run on 7 December**, before the later p/q/r
passive-fit and timestep diagnostics linked above. Its then-pending refinement
statements below describe that first result, not the current p/q/r fit status.

The [native `ETH_TXD0` case](siwizard-rmii-txd0-2026-12-07.json) connects U1.128
using the typical `io8_ft_hs_3v3` driver to U9.17 using the typical
`diosh8_pupd_3vo_3p3i` receiver. Internal model supplies are ideal; PDN noise is
not coupled. `Source-1` supplies a 1 V logic-control pulse with a 40 ns period
and 50% duty cycle; this is not a claim that the PCB output swings only 1 V.
The transient window is 400 ns with a 100 ps first interval, following a DC-to-
5 GHz interpolating extraction. The native log reports a 1.5 ns maximum timestep;
the first `.TRAN` argument is not the maximum step.

The first 16-core Pack attempt failed because `anshpc_pack` was unavailable
(FlexNet −5,234). The four-core Workgroup retry with a 75% memory limit has
completed extraction and a successful Nexxim transient. The generated netlist
verifies both pin bindings and output/input modes. Its `pkg_selector=2` is
corroborated as Pin by an installed official Ansys example; the exact 2026 scalar
enum implementation remains independently unverified. The high-speed driver is
a diagnostic assumption, not a verified firmware slew setting.

The [retrieved receiver CSV evidence](siwizard-t04-native-receiver-evidence-2026-12-07.json)
contains 1,463 samples, with sampled extrema −0.8803028 and 4.1362338 V.
The native S-element fit was not passive (violation 9.6081e−6), and a large
voltage-ratio warning was emitted. Refine passivity and maximum timestep before
interpreting edge extrema or recommending a resistor/routing change.

![Actual receiver samples, numerical refinement pending](plots/siwizard-t04-receiver-waveform-2026-12-07.png)

## Hypothetical continuous-plane cross-section reference

A separate [Python estimator](../../../tools/siwave/estimate_keth_cross_section.py)
produced [preliminary-keth-cross-section.json](preliminary-keth-cross-section.json)
with status `PRELIM_ESTIMATE_NOT_SIWAVE`. Its **72.15 Ω differential** value is
only a hypothetical uniform top-layer reference with a continuous ideal L2 ground
plane. It is **not an estimate of the actual KETH route impedance**.

Inspection of the exported GND surfaces found an explicit hole on `inner_layer1`
and `inner_layer3` spanning x = 12.46886–43.79214 mm and y =
−192.63614–−184.0763619 mm. Sampled KETH routing crosses this hole. The calculation's
continuous-reference assumption therefore does not represent those routed
sections. The native scan above now reports local high-impedance records from
the exported geometry; this hypothetical reference cannot replace them.
Current-CAD impedance remains unqualified while the export discrepancy persists.

For reproducibility, the hypothetical case uses the exported 0.254 mm width,
0.1524 mm edge gap, 0.0993902 mm substrate height, 0.0350012 mm copper and reference
Dk 4.1, with solder mask and losses omitted. Last mesh refinement changed the
reference result by 0.07308%; domain expansion changed it by 0.005232%. Those are
numerical sensitivity checks for that hypothetical model, not uncertainty bounds
on the PCB. The model also omits meanders, fanouts, pads, vias, nearby copper,
ESD, magnetics, connectors and cable. It does not apply to the inner-layer ETH
routing, predict link operation or establish fabrication acceptance. Do not treat
the reference value as proof of a 28% board impedance error or choose replacement
routing dimensions from it.

## Every-net and STM32 model coverage

The [coverage CSV](net-labels/all-net-simulation-coverage.csv) records component
pins, actual ODB++ devices, proposed analysis, missing inputs and scope for every
entry. A connectivity inspection is not a waveform, timing or power simulation.
Keep all unrun entries marked `NOT_RUN`. Preserve the two physical `3V3`
components separately: a top-side LED and a bottom-side test point share that
reference designator.

The [STM32 IBIS pin map](models/stm32h723-lqfp144/u1-ibis-pin-map.csv) maps all 144
U1 package pins to the board without assigning a guessed driver. The
[provenance record](models/stm32h723-lqfp144/provenance.json) records the official
ST download, file hashes, model choices, package parasitics and vendor licence.
Retain the accompanying [ST notice](models/stm32h723-lqfp144/ReadMe.txt).

IBIS covers electrical I/O buffers and package parasitics. It does not model MCU
firmware, internal logic, ADC operation, power consumption or the stop state
machine. Signal direction, configured slew rate, supply, patterns, external
receivers, cables and loads must be established for each driven case. The model
contains individual pin R/L/C values even though its global package values are
zero.

The vendor model named `io8_i2c_ft_3v3` declares a 2.5 V typical reference despite
its 3.3 V name and selector description, and is typed `I/O` rather than
`I/O_open_drain`. Treat its use as a 3.3 V I2C driver as unresolved. Do not silently
rename, modify or use it as a validated open-drain model. I2C cases also need the
fitted pull-ups and correct open-drain behavior. Other open analyses require
appropriate component models and excitations; whole-board DCIR includes the
Jetson only after a traceable load is supplied.

## Alternative CPython launcher

[`run_arc_siwave.ps1`](../../../tools/siwave/run_arc_siwave.ps1) remains available
for a machine that can launch Windows processes. Earlier remote Codex sessions
could not start PowerShell; that is why the current GUI route is being used.
Read [verification-report.md](verification-report.md) for the current evidence,
and use the [PowerShell inspection command](#launch-from-windows-powershell) when
that route is available. Keep credentials and licence details out of reports.

## Saved design and net labels

The publishing snapshot contains **208 named nets, 257 components and 1,015 pad
connections**. These are extracted from the active saved EasyEDA V3 history,
including its updates and deletions, rather than the stale baseline document.

- [All net labels](net-labels/nets.csv)
- [Every component/pin/net connection](net-labels/pins.csv)
- [Layer inventory](net-labels/layers.csv)
- [Complete machine-readable inventory](native-layout-inventory.json)
- [Python runner](../../../tools/siwave/run_siwave.py)
- [Editable simulation configuration](motherboard.example.json)

The source hash in the inventory matches the sanitized native project committed
with this workflow. Account data and editor-user metadata are excluded. Net names,
including `LV_RUN_RAW`, are preserved.

To regenerate the inventory after a new save:

```powershell
python -m pip install -r tools/siwave/requirements-inventory.txt
python tools/siwave/easyeda_inventory.py "hardware/motherboard/easyeda/ARC Motherboard.eprj2" --output hardware/motherboard/simulation/native-layout-inventory.json --csv-dir hardware/motherboard/simulation/net-labels
```

Publishing a native project update also requires the account-metadata snapshot
step described in the [tooling instructions](../../../tools/siwave/README.md).

The saved board has six enabled copper layers. Its five positive-thickness
dielectric layers currently have **zero recorded permittivity and loss tangent**.
Those values are unknown material data, not usable electromagnetic properties.
The imported Ansys defaults must also be checked against the actual fabrication
stackup. A six-layer, 1.6 mm overall specification alone is insufficient.

## What to bring to the university desktop

1. Clone or pull the personal fork's `codex/feat/easyeda-motherboard` branch.
2. Supply the **complete `.aedb` directory**, including `edb.def` and its associated
   files, or an **ODB++ ZIP/TGZ export** of the routed motherboard. Put it under
   `hardware/motherboard/simulation/input/`. For a checkout in your Windows
   profile, the destination is
   `%USERPROFILE%\arc-docs\hardware\motherboard\simulation\input\`.
   The export needs routed geometry and the complete job structure.
3. Supply the selected fabrication stackup: each physical layer's thickness,
   dielectric permittivity/loss, conductor conductivity and copper-void fill
   material. Include the document/code/revision used for the confirmation.
4. Select the frequency sweep to analyze. For DCIR, provide an actual load-current
   budget or measurement; the script intentionally supplies no invented Jetson current.

The requested EasyEDA -> Altium -> Ansys EDB route is supported by the input
interface. Verify the Altium conversion before exporting: component references,
pad numbers, net names, vias, plane splits, copper pours and stackup must agree
with the EasyEDA board. Ansys must create the `.aedb` using the CAD translator or
exporter available on that desktop. A renamed Altium or EasyEDA file is not EDB.

Direct EasyEDA ODB++ export is also supported: **File -> Export -> ODB++** with the
routed PCB active. Export the complete job, not selected fabrication layers.
[Official EasyEDA export instructions](https://prodocs.easyeda.com/en/pcb/export-odb-plus-plus/).
Ansys supports [ODB++, IPC-2581 and EDB imports](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIwave/Content/ImportingProjects.htm).

## Launch from Windows PowerShell

From an open Windows PowerShell 5.1 window at the checkout root, run:

```powershell
& .\tools\siwave\run_arc_siwave.ps1 -InspectOnly
```

Use x64 CPython 3.10–3.14 (3.12 recommended), full SIwave 2026 R1 or R2 with
its EDB runtime and translating tools, access to the university license, and
access to the Python dependency index or cache. The launcher creates a new
virtual environment inside each run and uses its Python directly. It installs
the repository's requirements files, then uses the existing SIwave runner for
discovery checks, validation, import and solves. Run from an existing window
so even errors before Python starts remain visible.

Put one routed ODB++ archive under `input/` or pass an exact path with
`-BoardInput`. If installation discovery needs help, use
`-AnsysRoot` with the directory holding `siwave_ng.exe` and `siwave.exe`.
For a custom directory without a release marker, check the executable release
in File Explorer and supply `-AnsysVersion 2026.1` or `-AnsysVersion 2026.2`.
When both releases are available the launcher prefers the one in the local
configuration, or R2 without a configured version. Use `-PythonExe` with a
full path if Python discovery needs an override.

Review `layout-reconciliation.json` and `inspect/stackup-to-confirm.json`
in the new run directory. The `saved_case_bindings` entries compare the four
Ethernet cases and optional DCIR endpoints from the tracked template against
the import. Resolve meaningful differences against the saved layout in CAD,
including the duplicate `3V3` reference, routed geometry and plane
connectivity. Confirm the installed release from the executable's version
properties and verify license checkout with an Ansys operation. Copy
`motherboard.example.json` to `motherboard.local.json` and complete the
configuration as described below. Save the file as UTF-8.
For DCIR, also enter `load_current_reference` on the enabled case. Cite the
measurement or approved budget and the operating state. After reviewing the
configured materials, ports and passive models, rerun the launcher without
`-InspectOnly` to solve. `-Config` optionally selects a separate reviewed
configuration. `-Cpus` and `-TimeoutSeconds` apply per case.

Each invocation creates `runs/<UTC timestamp>-<unique suffix>/` with
`summary.md`, `launcher-status.json`, per-step logs, and isolated case output.
Ethernet exports include the original Touchstone, CSV magnitudes in dB and
reflection/transmission SVGs when the frequency coverage and reference check
pass. DCIR requests voltage and current-density plots in the setup and retains the
native HTML report and source/via exports. Inspect the maps in SIwave when the
report does not contain them. Confirm the source/load voltage columns before
reporting drop or reading layer-specific current-density hotspots.

## Enable additional analyses

### DCIR maps

If the installed desktop exports DC plot filters, save a filter XML in the
ignored input folder. Select both voltage and current density for the reviewed
power and return nets and conductor layers. Add "dc_report_filter" to the
enabled DCIR case in the local JSON, with a path such as
"input/dcir-report-filters.xml" relative to that JSON file. The launcher passes
a copy to SIwave's DC report exporter. Open dcir.htm alongside its image
assets to verify both quantities and read the layer maps. When the build omits
maps from the report, use the saved native project and the DC IR results menu
to capture them. Verify the source/load voltage columns before calculating
the drop. [Ansys report filter options](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIwave/Content/ScrExportDcSimReportOptions.htm).

### AC impedance and near-field

In the licensed desktop, create two separate, unsolved .siw files from the
same inspected layout and reviewed stackup. Save and reopen each project to
check its setup. Use standalone project copies with the required models
included and disable desktop-configured automatic exports to other paths.
Keep the projects in input/ or another local directory. The launcher copies
each enabled project into its own job folder and checks its SHA-256 before
starting a solve. Leave an entry absent or disabled until its inputs are ready.

- For AC impedance, create one active measurement port between DC1.1 and
  DC1.2. Include the documented regulator source impedance and fitted
  decoupling. Save the SIwave SYZ configuration and record the simulation name,
  port reference impedance, and expected exported frequencies. The runner
  requests the named solve and checks that SIwave reports fresh results and
  exports one-port Touchstone. It converts S11 to complex Z and writes
  impedance.csv and impedance.svg.
- For near-field, save one Near Field setup with the reviewed driven sources,
  amplitudes, terminations, frequencies, and six cuboid offsets. Record the
  absolute top and bottom Z coordinates in meters, measured in the export's
  Cartesian frame. For example, the top coordinate is the board bounding box
  maximum Z plus the confirmed top offset. The batch runner requests an export
  next to the copied project. It requires Cartesian .nfd samples containing
  both complex E and H, with the reviewed frequencies and both Z planes.
  The run retains raw data and writes two face CSVs and four SVG sample maps
  per frequency. A build with a different export format will be reported as
  failed with the available files retained for desktop review.

Add a top-level native_setups object to motherboard.local.json. This
example shows the structure with both jobs disabled. Fill each empty field
with a confirmed value before enabling that job. The project paths are
relative to the local configuration, or can be absolute. Use Get-FileHash
for project_sha256 and copy the launcher summary's **Board fingerprint**
for layout_sha256. The board fingerprint includes the export filename.

~~~json
{
  "native_setups": {
    "ac_rail_impedance": {
      "enabled": false,
      "project": "input/dc1-ac.siw",
      "project_sha256": "",
      "layout_sha256": "",
      "simulation_name": "",
      "source_model_reference": "",
      "decoupling_reference": "",
      "frequencies_hz": [],
      "reference_ohm": null
    },
    "near_field": {
      "enabled": false,
      "project": "input/near-field.siw",
      "project_sha256": "",
      "layout_sha256": "",
      "excitation_reference": "",
      "termination_reference": "",
      "observation_reference": "",
      "frequencies_hz": [],
      "top_z_m": null,
      "bottom_z_m": null
    }
  }
}
~~~

The native projects contain the physical models and settings. The references
record what was reviewed. The launcher checks file identity and supported output
formats, including observed frequencies and near-field plane locations.
The native automation API and export behavior still need a licensed smoke
test on the installed build.
[Ansys scripting](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIwave/Content/RunningaScript.htm)
· [Ansys batch solver](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIwave/Content/RunningSIwaveinNonGraphicalBatchmode.htm)
· [Ansys near-field data](https://ansyshelp.ansys.com/public/views/secured/electronics/v261/en/subsystems/hfss/Content/HFSS/ANSYSNearFieldDataFile.htm).

## Install and check the remote machine manually

Open a normal PowerShell terminal at the repository root. Use a CPython version
supported by the pinned PyEDB package (Python 3.10 or newer; 3.12 is recommended).

```powershell
py -3.12 -m venv .venv-siwave
.\.venv-siwave\Scripts\Activate.ps1
python -m pip install -r tools/siwave/requirements-ansys.txt
python tools/siwave/run_siwave.py doctor --ansys-version 2026.1
```

For 2026 R2 use `2026.2` everywhere, including the configuration below. The
adapter pins `pyedb[dotnet]==0.88.0` and explicitly selects its .NET backend.
It does not rely on version-dependent automatic backend selection.

If discovery cannot find the full installation, pass `--ansys-root` to each
Ansys command. For example, use the directory containing **both** `siwave_ng.exe`
and `siwave.exe`, such as `C:\Program Files\ANSYS Inc\v261\AnsysEM\Win64` or
`C:\Program Files\AnsysEM\v261\Win64` for R1. Check the actual executable build
using `(Get-Item -LiteralPath (Join-Path $ansysRoot 'siwave.exe')).VersionInfo`,
where `$ansysRoot` is the directory reported by `doctor`. The doctor command
checks installed files and dependencies. An actual Ansys operation checks out a
license. [Ansys installation path example](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIXplorer/Content/LoadingFileIntoSIXplorer.htm)

## Inspect the imported board first

Example using an EDB folder:

```powershell
python tools/siwave/run_siwave.py inspect --ansys-version 2026.1 --layout "hardware/motherboard/simulation/input/ARC.aedb" --output "hardware/motherboard/simulation/runs/inspect-01"
```

For ODB++, replace `ARC.aedb` with the complete `.zip` or `.tgz` export. IPC-2581
`.xml`/`.cvg` imports are also accepted. Imports always happen on a new copy.
For ZIP, keep one ODB++ job with its `matrix` and `steps` directories together.
The runner stages that job under the folder name expected by PyEDB.

Review `imported-layout.json` against the saved [native inventory](native-layout-inventory.json).
Compare the exact net-name sets and component/pin/net triples. Resolve or record any
translator-generated mechanical nets, unconnected pads or missing references. The
saved inventory has two records with reference `3V3`, so reconcile them by pad and
placement in the CAD tools. Compare the physical copper and dielectric order and
thickness. Use the positive-thickness saved physical stackup for this comparison.
The EasyEDA layer list also includes disabled and drawing layers. Resolve case
endpoint mismatches in the export or conversion and preserve the source PCB and net names.

## Complete the configuration

```powershell
Copy-Item hardware/motherboard/simulation/motherboard.example.json hardware/motherboard/simulation/motherboard.local.json
```

Edit `motherboard.local.json`:

- Set `ansys_version` to the installed `2026.1` or `2026.2` version.
- Copy the layer list from `inspect-01/stackup-to-confirm.json` into
  `stackup.layers`. Confirm and correct each value against the fabricator data.
  Thickness is in **meters**, conductivity in **S/m**, and permittivity/loss are
  dimensionless. Keep exact imported names and physical order.
- For copper layers, also confirm `dielectric_fill.relative_permittivity` and
  `dielectric_fill.loss_tangent`. These describe the material in copper voids.
- Enter `stackup.reference` and only then set `stackup.confirmed` to `true`.
- Enter positive `sweep_hz.start`, `stop` and `step` for each enabled SYZ case.
  These are analysis settings to choose for the question being tested; no sweep
  has been silently selected as a compliance criterion.
- For the optional DCIR case, enable it after obtaining measured current at DC1
  or an approved 12 V input-load budget for the actual carrier and peripherals.
  Record the source, operating state and whether the value is steady or peak in
  the run record. Use separate runs for distinct load cases. Review passive
  connections before setting `passive_models_reviewed` to `true`. The
  [system power budget](../../../systems/budgets/power.csv) leaves the v1.0
  developer kit's barrel-jack current open pending measurement.

```powershell
python tools/siwave/run_siwave.py validate --config hardware/motherboard/simulation/motherboard.local.json
```

The unedited example intentionally fails validation. Do not set confirmation
flags just to get past the input checks. Stackup changes are applied to simulation
copies only, using distinct per-layer materials, then read back and checked.

The saved nominal thickness sequence matches JLC06161H-3313 to the precision
recorded in EasyEDA. Its center 2116 prepreg is 0.1088 mm. JLCPCB's six-layer
“No requirement” option shows 0.1164 mm for that layer. Use the fabrication
order or drawing to identify the option and revision. [JLCPCB stackup table](https://jlcpcb.com/impedance)

JLCPCB's 4–8-layer impedance calculator uses reference Dk of 4.10 for 3313
prepreg at 57% resin, 4.16 for 2116 at 54%, and 4.41 for 0.55 mm NP-155F core.
The table does not specify a frequency or Df. These are reference values for
planning. Confirm the production Dk/Df and their frequency basis, copper
conductivity, and copper-void fill before completing the solver configuration.
[JLCPCB calculator material table](https://jlcpcb.com/jp/help/article/user-guide-to-the-jlcpcb-impedance-calculator)

## Included cases

| Case | Balanced port 1: P / N | Balanced port 2: P / N |
| --- | --- | --- |
| `ethernet_phy_tx` | U9.21 / U9.20 | U10.1 / U10.3 |
| `ethernet_phy_rx` | U9.23 / U9.22 | U10.6 / U10.8 |
| `ethernet_cable_tx` | U10.16 / U10.14 | RJ1.1 / RJ1.2 |
| `ethernet_cable_rx` | U10.11 / U10.9 | RJ1.3 / RJ1.6 |

Each two-terminal port uses the pair's N conductor as its return and a **100 ohm
differential reference impedance**. That reference is not a measured trace
impedance. These two-port jobs extract balanced passive routing S-parameters;
they do not extract common-mode conversion, complete multi-channel crosstalk, an
eye diagram or a standards pass/fail result. Review imported RLC assignments and
component models in the prepared EDB before treating results as representative.

PHY-side and cable-side cases are separate. The script does not connect through
U10 with an ideal wire or assume that ODB++ supplies a transformer circuit model.
End-to-end channel/eye analysis needs appropriate transformer, PHY/receiver,
IBIS/SPICE and cable models. Surface-roughness, package and connector models also
need explicit treatment for a more complete loss model.

The optional `jetson_12v_copper` case places 12 V at **C27.2 relative to C27.1**, and
a specified current load at **DC1.1 relative to DC1.2**. These pin mappings were
checked against the saved PCB. It tests that output rail's copper voltage drop;
it does not simulate regulator switching/stability, source handover, the battery
connector, external cable or the carrier. It cannot resolve the existing input
connector/fuse rating issue or qualify a full Jetson power budget.

## Exploratory Ethernet sweeps

Use a common linear `sweep_hz` of 1 MHz to 200 MHz in 1 MHz steps for the four
routing cases once the materials are verified. The starting range includes the
edge bandwidth suggested by the LAN8742A's specified 3–5 ns 100BASE-TX rise and
fall times. Compare S11/S22 and S21/S12 over the same frequency grid. Refine around
features with smaller frequency steps and check whether their positions and depths
are stable. If the stackup and any applied models have data through 500 MHz, use
a separate 1–500 MHz sweep to investigate higher-frequency features. Record the
grid, reference impedance and model assumptions with any reported extremes. These
sweeps are exploratory and carry no Ethernet acceptance limits. [LAN8742A data sheet, table 5-8](https://ww1.microchip.com/downloads/aemDocuments/documents/OTH/ProductDocuments/DataSheets/DS_LAN8742_00001989A.pdf#page=107)

## Prepare, inspect, then solve

Prepare one case without running a solve:

```powershell
python tools/siwave/run_siwave.py prepare --layout "hardware/motherboard/simulation/input/ARC.aedb" --config hardware/motherboard/simulation/motherboard.local.json --case ethernet_phy_tx --output hardware/motherboard/simulation/runs/prepared-01
```

Each case produces an isolated configured `.aedb`, imported/configured inventory,
`solve.exec`, the SIwave reporting script and `status.json`. Inspect the configured
EDB in Ansys and check materials, ports, connectivity and component models.

Run the case after those inputs have been reviewed:

```powershell
python tools/siwave/run_siwave.py run --layout "hardware/motherboard/simulation/input/ARC.aedb" --config hardware/motherboard/simulation/motherboard.local.json --case ethernet_phy_tx --output hardware/motherboard/simulation/runs/solve-01
```

Omit `--case` to run all enabled cases. Repeat it to select several named cases.
Use a new output folder each time; the runner rejects existing folders rather
than accepting stale results. `--cpus` defaults to 2 and `--timeout-seconds` to
3600 per process; adjust them within the available university license/resources.

The runner checks process return status and exports fresh numerical results:

- SYZ: `channel.s2p` for each supplied two-port case. For the report, check the
  Touchstone option line, frequency units and reference impedance, numerical row
  count, and coverage of the intended sweep grid. Record the observed frequency
  range and any anomalies alongside the case status.
- DCIR: `dcir.htm`, voltage/current source data and via data.
- Both: logs, exact source hash, configured stackup, job settings and run status.

`status: solved` is written only after successful solver and report processes and
validation of numerical result files. `prepared` is not `solved`, and neither
means the board passed an electrical requirement. Investigate failures in
`solver.log`, `export.log` and `status.json`. The local machine has not exercised
the CPython solver/reporting path. A native-console PHY-TX continuation completed
and exported validated data; the latest automatic script still needs a fresh
end-to-end native run. This preliminary result does not qualify the other
channels or the whole board.

Source exports are not modified. Inputs, local configuration, imported projects,
results and logs are ignored by Git until a deliberate reviewed release. No
automatic pull request, club-main update, license configuration or fabrication
approval is performed by these commands.

## Signal integrity, power integrity and field deliverables

| Analysis | Run and numerical checks | Images to capture |
| --- | --- | --- |
| Ethernet signal integrity | Run all four balanced routing cases. Check each Touchstone export and sweep grid. | Export or capture S11/S22 and S21/S12 versus frequency for each case. Include axis units, case name and reference impedance. |
| DC power integrity | Run the 12 V copper-drop case with the traceable DC1 current. Record the voltages across the source and load terminals, their difference and any current-density hotspots by layer. | Capture voltage and current-density maps of the +12 V and return paths with the load current, layer, units and color bar visible. |
| AC power integrity | At DC1, model the source impedance and fitted decoupling with documented component data. Extract power-to-return driving-point impedance over a range based on the regulator and load transients. Report resonances and compare to a target only if the rail has an approved ripple allowance and transient-current budget. | Capture impedance magnitude versus frequency in ohms and mark the resonances. Include the approved target when available. |
| Near-field E and H | Use a separate SIwave Near Field solve. Record the driven ports or source spectrum, amplitudes, terminations, frequency points, and observation-surface offsets. Label a normalized port drive as such. For operating-field claims use a traceable source spectrum. | In the Near Field results, capture separate top and bottom magnitude views of E and H at the same selected frequencies and observation offsets. Keep frequency, orientation, quantity, units and color scale visible. |

Use frequencies tied to the driven spectrum or identified peaks. For repeated
views of the same field quantity, use the same color range where practical. Save
PNG captures and the source exports in the ignored case run folders. Retain raw
near-field data when the installed solver can export it. The compact report
should identify the solver version, case, model and source assumptions, plot
filenames and numerical findings. Keep any electrical acceptance decision tied to
an explicit requirement and test scope.

The launcher runs Ethernet and DCIR from the imported board and can run AC
impedance and near-field from the reviewed native setups described above.
Use the result menus for any desktop images the installed build does not
export automatically. [Ansys SYZ results](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIwave/Content/ViewingSYZParameterResultsinSIwave.htm)
· [Ansys DCIR maps](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIwave/Content/ViewingDCSolutionResultsinSIwave.htm)
· [Ansys near-field results](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIwave/Content/ViewingNearFieldResultsinSIwave.htm)

## Implementation references

- [Pinned PyEDB factory and backend selection](https://github.com/ansys/pyedb/blob/v0.88.0/src/pyedb/generic/design_types.py)
- [SIwave setup/source interfaces](https://github.com/ansys/pyedb/blob/v0.88.0/src/pyedb/dotnet/database/siwave.py)
- [Ansys SIwave import formats](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIwave/Content/ImportingProjects.htm)
- [EasyEDA saved-history format](https://github.com/easyeda/easyeda-client-cli/blob/main/easyeda-format.md)

Native 06:20 qualification manifest: `qualified-0620.json`, SHA-256 `91af1f3e43a2fe0e70392934c788e337890a269fab6c185af26ce7d414344e3f`.
This is native-observed qualification; original manifest/network bytes are not independently verified locally.

The earlier-source 06:20 800 ns diagnostic was opened and run_case invoked in AEDT at 15:14 (parent observation); no completed waveform result is available.

Latest earlier-source diagnostic checkpoint: the 06:20 800 ns native run completed and exported actual CSVs remotely. Native extrema/crossing/sampled-shape analysis and plots are complete; current 14:54 MDI findings remain separate and NOT READY.

New 14:54 native raw-reader review completed:202 flagged Top records.
[Actual native reader and coordinate fixes](ethernet-1454-native-2026-12-08.html#native-raw-review).
Ranges are flagged-only; original CSV/HTML/JSON local retrieval and complete normal-profile review remain unverified.
