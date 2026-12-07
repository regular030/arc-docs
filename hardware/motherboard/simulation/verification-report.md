# ARC motherboard SIwave verification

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

## Fresh 15:57 Ethernet results

**Both fresh PB12 waveform diagnostics and the shared eight-port MDI copper
extraction completed.** The current source is the preserved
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

**Historical 13:22 import:** the [preserved raw ODB++](input/odb++_pcb_2026-12-07-1322.tgz)
was imported through a qualified simulation derivative. Its three existing TOP
fills still have no original EDA owner.
The date-only raw filename now contains the 15:57 export. The separate13:22
copy preserves the prior Git blob exactly, SHA-256 `1a402…`.
Only their net associations were added; copper coordinates were preserved.
The separate Ansys compatibility copy changes six copper thickness attributes.
Native readback matches all13 reviewed layer thicknesses and209 net entries.
The original export and saved CAD were not edited.

The initial native connectivity diagnostic separated `R66.1`,
`U4.9`, nine 3.3 V pads including `U1.33` and `U1.121`, and `R74.2` on 5 V.
The downloaded native ANF shows exact shared trace endpoints at one flagged
R66 break. A separate source audit verifies positive same-net TOP pad/trace
contact for all 11 other flagged pads in both CAD and ODB++; minimum overlap
is 0.127 mm. R74.2 reaches the 5 V output inductor and capacitors entirely on
TOP. These flags do not establish physical PCB opens. Reopening the pristine
native import then returned zero disjoint flags for all five checked power/GND
nets, before any Boolean operation. The preserved pre-unite model subsequently
passed all participating net/stack/endpoint guards and produced prepared input
case `runs/b0b7a3c09f8ad/p.siw`. Its GUI launch stopped on imported Dk=0 material
validation. Material-only derivative `runs/m6b6b35a43c945/p.siw` now reports
`MATERIALS_PREPARED_REQUIRES_GUI_DC_REVIEW` and `STOPPED_BEFORE_DCIR_SOLVE`,
with source preservation and unchanged geometry confirmed. Preliminary JLC
reference Dk/DF0 materials are assigned and `100cel` is requested; actual copper
temperature/conductivity, mesh settings and solver convergence remain to be
verified. **The input case is still `NOT_RUN`; the 2 A XH input hold remains.**
No full-input DCIR or automatic copper bridging was performed.
[Flagged-pad source contact evidence](source-flagged-power-pad-contact-audit-2026-12-07.json)
· [Native reopen readback](native-reopen-connectivity-2026-12-07.json)
[Updated native import evidence](qualified-input-import-2026-12-07.json)
· [Metadata-only derivative manifest](input/odb++_pcb_2026-12-07.fill-net-qualified.manifest.json)

**The separate regulated-output E/H stress case completed at 1 MHz.** Actual
local exports contain 30,401 finite field samples. Bottom/global sampled maxima
are **1,851.88 V/m electric field** and **11.6787 A/m magnetic field**, 5 mm
below the PCB. The three VRMs and 18 fixed-current sinks include 5 A Jetson,
3 A total artificial sensor demand, the U29 input equivalent and two small 5 V
branches; all phases are 0°. These are full-load AC phasors, not actual
converter ripple, a guaranteed emissions bound or a current-board pass.
The inherited DCIR fixture has no fitted AC decoupler models; source/return
fixture sensitivity must be checked before choosing a PCB change from these fields.
Battery/wall paths are unexcited and the earlier output-only snapshot is used.
[Field-case record](power-field-stress-2026-12-07.json)
· [Actual exported-field plot](plots/power-fields-1mhz-top-bottom-2026-12-07.png)

Status recorded on **7 December 2026**. The **combined output-copper DCIR case
completed at uniform 100°C** in native SIwave 2026 R1. The 5 A Jetson terminal
reads **11.91329 V**, fourteen artificial sensor loads totaling 3 A read
**3.19788–3.28678 V**, and the two captured 5 V branch equivalents read
**5.00094088 / 5.00034599 V**. Five passes reached a **0.129611%** power-loss
delta against the configured 0.5% target. The small 5 V offsets are shared-return
effects in this ideal-source model, not regulator-overshoot predictions.

**The battery/wall input path remains unexcited, and MCU/PHY demand is
unallocated. No whole-board operating-voltage or thermal pass is claimed.**
The first input-path preparation stopped on a native `LV_RUN_RAW` disjoint flag
before Save As or model changes; no input solve ran. The subsequent source audit
confirmed ten groups in the old archive's EDA-assigned pad/track subset. The
first07 re-export had identical electrical bytes, including three physically
present TOP surfaces with no EDA
owner. Their saved-CAD net assignment joins those pads. All three input-reference
cases remain `NOT_RUN`; later source reopening and guarded input/material
preparation are recorded above. No copper healing or guard bypass was performed.
Earlier isolated output-copper cases remain below as separate comparisons.

**Ethernet remains not signed off.** A native local-cross-section scan of the
exported copper completed at 100 MHz and showed selected flagged records from
168.688 to 235.192 Ω. These are observed local values, not full pair ranges or
current-CAD qualification. The old `U1.128 → U9.17` route has completed
`ETH_TXD0` SIwizard p/q/r transient diagnostics. All three native fits are
verified passive; all retain a large-voltage-ratio warning. q at a 50 ps maximum
timestep has sampled receiver extrema **−0.8771318 / 4.1423142 V**. r adds a
single ideal 33 Ω series resistor and gives **−0.3017837 / 3.4481166 V**;
that circuit-only candidate is not an approved hardware value or PCB change.
Changing p's maximum timestep from 100 ps to q's 50 ps shifts sampled
minimum/maximum by 10.51 / 5.33 mV, but the common-grid maximum waveform
difference is 71.29 mV. This comparison does not establish numerical signoff.
See the [native p/q/r record](siwizard-t04-refinement-comparison-2026-12-07.json)
and [waveform comparison](plots/siwizard-t04-refinement-comparison-2026-12-07.png).
The [initial-run evidence](siwizard-t04-native-receiver-evidence-2026-12-07.json)
remains historical; its original nonpassive-fit/timestep issues are not the
current p/q/r fit status.
One preliminary PHY-TX two-port copper-reference solve also completed at
1–200 MHz with 100 Ω normalization. Other channel extractions were then unrun; the fresh shared eight-port
result above supersedes that state. AC rail impedance and eye/timing acceptance
remain unqualified. The separate normalized E/H diagnostic has
finite exports at 25/100/200 MHz and actual 100 MHz overlays below; neither it
nor the normalized PHY-TX result establishes current-CAD KETH impedance.

## Export and local saved-project connectivity discrepancy

This section preserves the earlier investigation and its then-pending import
steps. The qualified import, reopened connectivity readback and material-only
input preparation recorded above supersede those historical follow-up steps;
an input solve still has not run.

The comparison below is the **historical first07 export**, SHA`84e911…`,
against the `d688…` saved-CAD snapshot. The separately preserved
[13:22 replacement export](input/odb++_pcb_2026-12-07-1322.tgz) was
519,373 bytes, SHA`1a402e1a66f5b0269676b904c1f71ec97718b42354568c4438971f7b7b9495f0`;
its then-current saved CAD was13,381,632bytes,
SHA`0bf6943ff631cddba66e23c757357d3b854f65109655dc0581435bddbfd4a91b`.
Only the job info and TOP feature file differ from6December; EDA membership
remains unchanged. One TOP polygon boundary moved. The derivative's pinned
CAD/ODB qualification accepts a maximum0.118nm coordinate difference within
half the changed source coordinate's0.0001mil quantization. No geometry moves
in the derivative. Its native-import results are recorded above.

The [fresh-export comparison](reexported-odb-comparison-2026-12-07.json), produced
by [the read-only helper](../../../tools/siwave/audit_reexported_odb.py), compares
all regular members of both archives. That first supplied
7 December ODB++ was 519,368 bytes with SHA-256
`84e91163eecbc7a6a46254be6250f1659b01c38a8a1e97c530ed5275fe0dc644`.
Each archive has 75 regular members. **All 74 members other than `job/misc/info`
are byte-identical**, including EDA net membership, copper feature files,
components, symbols, matrix and drills. The info file changes the job name and
creation/save dates; both identify EasyEDA Pro v3.2.209. Independent archive
comparison reproduced this result. Therefore the fresh export has the same
59-shape, ten-group net-assigned `LV_RUN_RAW` subset as the old one. The full
TOP copper also contains three surface features, numbered **0, 1 and 2**, that
have **no EDA `FID` reference on any net**. Those are the saved CAD fills; they
were not physically omitted. All other copper features across the six layers
have unique EDA ownership.

The [current saved-project audit](latest-saved-input-path-contact-audit-2026-12-07.json)
materializes the active history of
`hardware/motherboard/easyeda/ARC Motherboard.eprj2` read-only. The audited file
is 13,275,136 bytes with SHA-256
`d688e98c155da478ca0b9d24a927b32e943813743366926bc80ebf995b26ded9`.
The materialization contains **29 physical pad shapes, 30 tracks and three SOLID TOP polygons**
for `LV_RUN_RAW`, forming **one contact group**. The fills are simple and
non-self-intersecting. All 30 tracks match the old ODB++ to 1 nm rounding; the
key difference is the three missing net associations in both archives. This describes the
reconstructed local saved document; independent history review confirmed the
active-parent chain, record precedence and tombstones retain all three FILL
objects. It does not independently prove which PCB
the live editor exported. The independent archive check proves that the fill
contours themselves are already present in both ODB++ archives.

The committed project used by the saved inventory, SHA-256
`6be9e09282548baa4233a9890a1f6c4e2917ec2f08ea4f5b3c6fabdae14c209b`,
already contains identical **four FILL payloads, including these three
`LV_RUN_RAW` fills**, plus unchanged **eight POUR and ten POURED payloads**.
The committed-versus-working comparison therefore does not establish later
fill additions. The defensible finding is physical polygons present in both
exports but absent from EDA net membership. The mechanism that produced the
missing associations and its chronology remain unresolved.

![Current saved-project LV_RUN_RAW connectivity including the three solid fills](plots/lv-run-raw-latest-saved-contact-audit-2026-12-07.png)

This is source-geometry connectivity, not a DRC/clearance, current-capacity,
thermal, fresh native-import or solver pass. It does not inspect unsaved UI
edits. The file's filesystem modification time is not a design-revision
timestamp. Do not add duplicate fills, redundant traces or solver bridges. A
hash-guarded simulation derivative may correct only TOP feature 0/1/2 EDA
memberships to their exact saved-CAD net, preserving all copper bytes and the
original archives. Independently review that change, import it as a new model
and repeat native connectivity guards before solving. No corrected import or
input solve is claimed here. Manufacturing requires its separate Gerber/DRC
check; the net-mapping diagnosis does not establish a manufacturing pass.
No Altium/EDB import or pass has been performed.
[Reproducible current-project helper](../../../tools/siwave/audit_latest_input_contacts.py)

### Historical ten-group result from the exported net-assigned subset

The [source audit](source-input-path-contact-audit-2026-12-07.json), generated by
[the read-only helper](../../../tools/siwave/audit_input_path_contacts.py),
examines the committed [ODB++ archive](input/odb++_pcb_2026-12-06.tgz), SHA-256
`bd2c39a058211d593118552b62e7ee7adea7e3c22aa106b147def4b591d585dd`.
An independent analytic source-archive check reproduced the shape counts,
component-pin membership, island groups and measured clearances.

In that archive the net's EDA-owned subset has **59 copper shapes: 29 pads and 30 straight round-ended tracks**.
Every conductive feature is on `top_layer`. It has **no assigned copper
surfaces/planes, inner/bottom copper or drill/via features**. This is only the
net-owned subset: the three matching TOP surfaces exist but lack EDA ownership.
The separate 29 solder-mask and six paste
records are nonconductive and were excluded. Exact Decimal pad-centre checks
match the ODB component-pin positions, and all 29 physical pad records match
the independent saved [pin CSV](net-labels/pins.csv), including duplicate drain
pad numbers.

Rectangular and oval pad orientation is accounted for; straight tracks use
their actual round-ended widths. A no-snap contact graph produces **10
components**. The result is still ten when considering gaps up to **1 µm** as
contacts, and when replacing every shape by its conservative bounding box.
The millimetre-scale separation therefore does not depend on submicrometre
coordinate rounding. This is a net-specific connectivity audit, not a complete
unrelated-net clearance/short DRC or native primitive audit.

![Historical LV_RUN_RAW EDA-owned pad/track subset, excluding the three physically present unassigned TOP surfaces](plots/lv-run-raw-source-copper-islands-2026-12-07.png)

[Vector diagram](plots/lv-run-raw-source-copper-islands-2026-12-07.svg)

| Island | Component pads sharing that copper |
| --- | --- |
| 1 | C20.1, C22.2, C23.2, C24.2, C25.2, C26.2 and QH1 drain pads 5/6/7/8 |
| 2 | C32.2 only |
| 3 | C45.2 only |
| 4 | C46.2 only |
| 5 | C48.2 only |
| 6 | C49.2 only |
| 7 | D3.2, R15.2 and R18.1 |
| 8 | Q4 drain pads 5/6/7/8 only |
| 9 | R66.1, R68.1 and U38.8 |
| 10 | U8.1 and U8.20 |

The nearest copper between **R68's output island and the QH1 input island**
is separated by **1.101968 mm**, between R68.1's pad and C26.2's pad. The
**Q4 drain island and U8 VIN/EN island** have a nearest gap of **0.970051 mm**.
These measurements describe the EDA-owned pad/track subset, not gaps in the
full exported copper when its unassigned surfaces are included. The previous
routing-completion interpretation is withdrawn. The review action is to restore
the three exact net associations in a distinct simulation derivative, not to
add copper. This selects no new parts, gate wiring, fuse values or trace widths;
the existing 2 A XH qualification issue remains.

The default input attempt was correctly blocked in preflight at
`runs/ba6479394367a/input-case-summary.json`, before Save As, model creation or
solver launch. **All battery-12 V, battery-16.8 V and wall-19 V input cases remain
`NOT_RUN`.** Completed isolated and combined output-copper cases retain their
recorded scopes on the old model because their local ideal sources bypass input
delivery. They do not validate the current saved project's pours or establish
whole-board power delivery.

## Routed import and stackup correction

The committed
[ODB++ archive](input/odb++_pcb_2026-12-06.tgz), SHA-256
`bd2c39a058211d593118552b62e7ee7adea7e3c22aa106b147def4b591d585dd`,
was imported through the native SIwave translator on the university desktop.
The observed application is university SIwave 2026 R1. The isolated native
PHY-TX reference solve and export completed as detailed below.

The translator interpreted the export's copper numbers in micrometres as
millimetres. The initial physical total was 132.1667918 mm. Correcting the outer
copper to 0.0350012 mm and each inner copper to 0.0151892 mm, with the layer
elevations updated, produced the saved-source total of 1.538351 mm. The dielectric
thicknesses remained 0.0993902, 0.5500116, 0.1087882, 0.5500116 and 0.0993902 mm.
The owner's selected JLC06161H-3313 stackup is nominally 1.6 mm; the model retains
the actual saved thickness sequence instead of forcing that nominal total.

The corrected inspection file was saved as:

```text
C:\Users\kunshpreetbaweja\arc\arc-docs\hardware\motherboard\simulation\runs\arc-gui-import-2026-12-07-0029.siw
```

The export and source design store zero dielectric Dk/Df, so an unmodified import
is not a usable electromagnetic material model. The owner approved preliminary
JLC reference Dk values with dielectric loss omitted. The initial full-mode run
stopped before material assignment. The later isolated PHY-TX run assigned and
read back the reference materials. This does not establish actual laminate loss,
finished-board impedance or real signal attenuation.

## Saved-board and model checks

The ODB++ coverage contains 208 physical named nets and the `$NONE$` unconnected
sentinel. The [coverage CSV](net-labels/all-net-simulation-coverage.csv) keeps all
209 entries visible with their pin identities, analysis classes and missing
inputs. The raw summary was read inside SIwave: 209 entries, 111 `NOT_DISJOINT`,
98 `DISJOINT` and 0 `UNKNOWN`. The native list contains `DUMMY`, not literal
`$NONE$`. These counts must not be interpreted as 98 physical PCB opens. A local
full-report copy has not yet been retrieved. The coverage CSV retains its unrun
baseline; the completed scope-limited solves are recorded separately here.

The source `$NONE$` group has 80 unique component-pin names. Native `DUMMY` has
81 labels because the source's two `DC1` pads numbered 0 become `DC1.0` and
`DC1.0_1`. Normalizing **only** `DC1.0_1` to `DC1.0` yields the same 80 unique
members. Sorted unique `ref.pin` strings joined with LF and encoded as UTF-8 have
SHA-256 `34810c0ec90eb37cf3e02349e6ef9d004ba86cfc738708f8f6af126db44b18b6`.
The raw native 81-label hash is
`582f74743246c1233eac7228092408cd44e0e041a19912c9ee832b511cc60484`.
This verifies unassigned pad membership, not physical conductor equivalence.
Neither group must be joined or excited as an electrical net.

All 16 Ethernet endpoint pin/net bindings match the ODB++ export. The saved
optional DCIR source and DC1 load terminal assignments match the native pin
inventory. The board has 257 physical component records but 256 unique reference
designators: the top-side LED and bottom-side test point both use `3V3`. Their
identities must remain distinct when assigning models.

The official ST [STM32H7 IBIS archive](https://www.st.com/resource/en/ibis_model/stm32h7_ibis.zip)
provided component `stm32h723_730_733_lqfp144`, which matches U1's LQFP144 package.
Its [144-pin mapping](models/stm32h723-lqfp144/u1-ibis-pin-map.csv),
[provenance](models/stm32h723-lqfp144/provenance.json), vendor model and BSD notice
are retained. All pins were mapped against the board, but no active buffer has
been selected or simulated. Preserve per-pin package parasitics. Firmware slew,
direction, patterns, receiver/cable/load models and operating conditions remain
inputs to establish.

The vendor `io8_i2c_ft_3v3` model has 2.5 V typical references despite its 3.3 V
name, and its type is `I/O` rather than `I/O_open_drain`. Its use as a validated
3.3 V open-drain driver remains unresolved. IBIS does not model firmware, MCU
internal function, ADC operation, consumption or stop/watchdog correctness.

## Analysis status

| Analysis | Current status and remaining inputs |
| --- | --- |
| All-net native connectivity | Historical initial-session summary: 209 entries, 111 `NOT_DISJOINT`, 98 `DISJOINT`, 0 `UNKNOWN`; native `DUMMY` is the unassigned group. Later reopening returned zero flags for the checked power/GND nets and all six input preparation guards passed. No refreshed all-net count, physical-open count or full DRC pass is inferred. |
| Ethernet routing | Fresh eth73 eight-balanced-port copper extraction completed and downloaded; all four PCB channels and 48 directed cross-channel transfers analyzed over 1-200 MHz. See [numeric record](fresh-mdi-eight-port-results-2026-12-07-1703.json) and [wide plot](plots/fresh-mdi-meeting-summary-2026-12-07-1703.png). 100 ohm is normalization, not Zdiff; no whole-link/timing pass. The earlier z scan 340 flagged records remain historical local cross-section observations. |
| STM32 signal integrity | Fresh U1.73/PB12 to U9.17 p73b/p73r/p73s/p73t completed with verified typical bindings, passive fits and a 50 ps maximum timestep. Ideal series candidates 0/33/47/68 ohm all completed; the 68 ohm case samples -0.060564 to 3.320430 V but is not an approved hardware value. Large-voltage-ratio warnings, PVT and timing remain unresolved. See [fresh sweep](siwizard-pb12-damping-sweep-2026-12-07.json). Old PG13 results remain historical. |
| Combined output-copper DCIR | `c` in `runs/c5e3200da9692/p.siw` completed at uniform 100°C, 10:09:42–10:10:46. Five passes reached 0.129611% against the 0.5% target. Eighteen native terminal voltages were read from nonempty source/load exports. Jetson reads 11.91328664450 V at 5 A; artificial sensor loads read 3.197882272639–3.286779106208 V. Local ideal output sources and shared physical GND do not qualify input delivery, regulator behavior or unallocated MCU/PHY loads. |
| 12 V output-copper DCIR | Native GUI solve completed for an ideal 12 V source and a 5 A load at configured uniform 100°C. Native-console readings give 11.92579977842 V load voltage, 74.200 mV drop (0.618335%), 14.840 mΩ loop resistance and 0.371 W total loss. Eight iterations reached 0.031674% power-loss delta against a 0.5% target. Raw tables remain remote; current-density/via review is pending. No electrical pass is claimed. |
| Whole-board input DCIR, including Jetson | `NOT_RUN`. Earlier13:22 native input guards passed and `runs/b0b7a3c09f8ad/p.siw` was prepared; its launch stopped on zero-Dk validation. Material-only `runs/m6b6b35a43c945/p.siw` reports `MATERIALS_PREPARED_REQUIRES_GUI_DC_REVIEW` / `STOPPED_BEFORE_DCIR_SOLVE`, geometry unchanged and source preserved. Preliminary JLC Dk/DF0 and100°C are requested; actual temperature/sigma, mesh and convergence remain unverified. That old-revision preparation does not qualify the new15:57 import. Fixed-current/cold-component limitations and the2A connector hold remain. |
| 3.3 V output-copper DCIR | Native GUI distributed 3 A case completed at uniform 100°C. Fourteen native-console terminal readings span 3.188624230878–3.280568817591 V; six passes reached 0.489550% power-loss delta against a 0.5% target. Source-return location and local current-density interpretation remain under review; no actual-load or thermal pass. |
| 5 V output-copper DCIR | Native GUI captured-branch case completed at uniform 100°C. Two native terminal readings are 4.999918485614 V and 4.99984912658 V; six passes reached 0.293599% against a 0.5% target. The approximately 0.028% source-current consistency residual prevents a precise tiny-loss claim. This does not establish a whole-board worst case. |
| AC rail impedance | `NOT_RUN`; source impedance, fitted decoupling models, excitations and a reviewed sweep are required. |
| Top/bottom E and H | Normalized diagnostic `n54b2b14c014e` completed by native GUI/log evidence, with three finite frequency datasets and four actual 100 MHz overlays. No numeric final adaptive error/pass history or solver-call return code was captured; no 3% convergence pass, actual-emissions or board-pass claim follows. |
| Power switching and functional safety | `NOT_RUN`; circuit/firmware models and separate verification are required. Routing extraction cannot validate these functions. |

## Power integrity priority and current assumptions

**The missing exported net associations are now the first blocker.** Fresh07
still repeats the same ten-group EDA-owned subset and three unassigned TOP
surfaces. Exact saved-CAD membership joins those groups through the existing
fills. Independently review a metadata-only simulation derivative and repeat
native connectivity checks before input-path DCIR; no new copper or current-PCB
reroute is inferred.
The [comparison above](#export-and-local-saved-project-connectivity-discrepancy)
preserves the archive and reconstructed-source audits with their distinct scopes.

The combined output-rail case now captures simultaneous current flow through
shared physical GND. Next retrieve the raw DCIR tables, inspect current
density/return paths and source-fixture sensitivity, then build the upstream
input and converter models.
**All operating voltages are not yet qualified.** The owner-confirmed working scope keeps motor,
motor-controller and steering-actuator power in the external harness; this
motherboard powers the Jetson, logic and sensors. See the owner-confirmed
[working scope](../motherboard-scope.json). The system
[power budget](../../../systems/budgets/power.csv) and
[power-rail ICD](../../../systems/icd/power-rails.md) still contain unresolved
load and acceptance inputs; no simulation replaces those decisions.

### Completed combined output case with shared ground

Native GUI simulation **`c`** in **`runs/c5e3200da9692/p.siw`** ran from
**10:09:42 to 10:10:46** on 7 December 2026. The
[configuration](combined-output-dcir-case.json) declares the intended stimulus;
the [native inspection record](native-inspection-2026-12-07.json), under
`power_integrity_priority.combined_output_shared_ground_dcir`, records what ran.
These are configuration and observed-result records, respectively.

The isolated derivative retains the earlier fourteen current sinks but replaces
the C53 proxy source with the local U29 output fixture. It adds simultaneous
12 V and 5 V source/load cases. Selected copper is `+12V`, `LOGIC_3V3`,
`LOGIC_5V`, `ETH_3V3A` and `GND`.

| Ideal source | Positive / negative terminal | Nominal voltage | Absolute reference |
| --- | --- | --- | --- |
| `ARC_C_V12` | QH2.5 / U7.1 | 12 V | Negative terminal only |
| `ARC_C_V33` | U29.3 / U29.4 | 3.3 V | Neither terminal |
| `ARC_C_V5` | L2.2 / R41.2 | 5 V | Neither terminal |

All current sources use Neither as their absolute-reference selection. Their
return terminals connect through physical GND copper; no ideal interconnect
ground wires are added. QH2.5 is a **single-pad fixture**, so source-group and
local current-crowding sensitivity still require review. L3 is represented by
one explicit **45 mΩ initial-maximum DCR reference** with its imported model
inactive. That fixed resistance is not a verified hot DCR or its 220 Ω RF
impedance. The PHY analog branch is connected but has no allocated load.

The simultaneous ideal sinks are 5 A at DC1.1/DC1.2, equal 3/14 A at each of
fourteen sensor connectors, 0.9166666667 A at U29.1/U29.4, and the two captured
5 V branch equivalents totaling 0.002699724518 A. The U29 input equivalent uses
`(3.3 V × 3 A) / (TBC 90% efficiency × nominal 12 V)`. It is a fixed-current
approximation, not an active converter or guaranteed input-current bound.

The native log reported **100°C** and copper conductivity
**4.39394 × 10⁷ S/m** using its default thermal modifier. Adaptive power-loss
changes were **100%, 2.754296%, 2.256199%, 1.523403% and 0.129611%**. The fifth
pass crossed the 0.5% target; this does not establish local peak-J accuracy,
temperature rise or thermal capacity.

The native result dialog reports **0.724 W total copper power loss**. Rounded
layer contributions are TOP 0.142 W, inner layer 1 0.0351 W, inner layer 3
0.0310 W, inner layer 4 0.492 W, bottom 0.0170 W, and bondwires/vias 0.00716 W.
These displayed values are rounded and are not component, converter or
whole-board input losses.

![Native combined-output DCIR results dialog showing rounded copper power by layer and 0.724 W total](plots/combined-output-dcir-power-summary-2026-12-07.jpg)

This is a native power-summary screenshot. A usable colored V/J geometry
overlay has not been captured; no substitute heatmap is presented. Hotspot and
via-current review remain incomplete.

Load/source exports returned **0 / 0** and were nonempty. Eighteen load
voltages were read in the native console. The following values are transcribed
from those readings; raw exports have not been independently parsed locally.

| Load | Local terminal voltage | Difference from its nominal source |
| --- | --- | --- |
| Jetson, 5 A | 11.91328664450 V | 86.713356 mV below 12 V; 0.722611% |
| U29 input equivalent, 0.916666667 A | 11.9434537594 V | 56.546241 mV below 12 V |
| Captured 5 V branch L01 | 5.000940882391 V | 0.940882 mV above 5 V |
| Captured 5 V branch L02 | 5.000345989313 V | 0.345989 mV above 5 V |

The 5 V results compare each load's **local positive-minus-negative terminals**
with the ideal source's local terminal difference. Shared GND offsets allow
these small positive differences; they are not a prediction of converter
overshoot, regulation or ripple.

Each sensor sink remains the artificial 3/14 A allocation. The connector pairs
are unchanged from the earlier isolated 3.3 V table below.

| Load | Local terminal voltage, V | Difference below 3.3 V, mV |
| --- | --- | --- |
| L01, angle 1 | 3.201817692 | 98.182308 |
| L02, angle 2 | 3.201961986 | 98.038014 |
| L03, angle 3 | 3.205106385 | 94.893615 |
| L04, angle 4 | 3.212009510 | 87.990490 |
| L05, angle 5 | 3.233694599 | 66.305401 |
| L06, angle 6 | 3.257266777 | 42.733223 |
| L07, angle 7 | 3.283146196 | 16.853804 |
| L08, angle 8 | 3.286779106 | 13.220894 |
| L09, ToF 1 | 3.200904121 | 99.095879 |
| L10, ToF 2 | 3.201567320 | 98.432680 |
| L11, ToF 3 | 3.201221763 | 98.778237 |
| L12, ToF 4 | 3.202468322 | 97.531678 |
| L13, IMU CG | 3.197882273 | 102.117727 |
| L14, IMU front | 3.200114514 | 99.885486 |

The lowest sensor reading is **3.197882272639 V at IMU CG**, a
**102.117727 mV / 3.094477%** loop difference from the nominal 3.3 V source.
No released acceptance limit or real sensor-current envelope has been applied.
Compared with the earlier isolated case, source placement, simultaneous loads
and reference point changed together; this is not a source-location-only
sensitivity result or proof that a routing change is required.

Native exported voltage-source currents were **5.916662715322 A** for
`ARC_C_V12`, **3.000005133202 A** for `ARC_C_V33`, and
**0.002700062395888 A** for `ARC_C_V5`. These are source-export readings, distinct
from the tiny current-source parallel-resistor currents. Do not sum source
powers as whole-board input consumption: the model has separate ideal outputs
and an explicit U29 input equivalent rather than a physical coupled converter.

`VBAT`, `VWALL`, `LV_OR_RAW`, `BOARD_PWR_RAW`, `LV_RUN_RAW` and `VBUS_USBC`
remain **unexcited and unqualified**. MCU/PHY and miscellaneous loads are
unallocated; regulator regulation, tolerance, transients, ripple and self-heating
are not modeled. The native baseline-file hash recheck returned **True**; its
saved project was preserved. The preparer itself
never launched a solver; the reviewed GUI launched `c`. Its native preparation
used the old-source reference-clear-before-disable correction now recorded in
the published script and regression tests. **No whole-board pass follows.**

### Completed 12 V, 5 A output-copper characterization

Native SIwave 2026 R1 launched the DCIR solve at desktop clock **08:40:25** and
reported completion at **08:41:17** on 7 December 2026. The isolated project is
`runs/d35570014298b/p.siw`, simulation `d`. An ideal 12 V source is placed at
**C27.2 relative to C27.1**, and a 5 A sink at **DC1.1 relative to DC1.2**.
This is an explicitly selected stress case, not a measured Jetson current or a
verified worst-case whole-board load.

| Setting | Observed native configuration |
| --- | --- |
| Temperature | Uniform 100°C, set in both the main DCIR dialog and its Temperature tab; a stress assumption, not a measured board temperature |
| Copper conductivity | Native solver warning reported 4.39394 × 10⁷ S/m at 100°C using its default thermal modifier; this is a model assumption, not measured finished-board conductivity |
| Geometry/void discard threshold | 0 mm² |
| Snap tolerance | 0.1 µm |
| Maximum mesh edge | 2 mm |
| Adaptive passes | Minimum 2, maximum 10 |
| Power-loss convergence target | 0.5% |
| Via refinement | Enabled, 32 sides |
| Observed convergence | Eight iterations; native final power-loss delta 0.031674%, below the configured target; the plotted endpoint is approximately 0.03% |

![Native 12 V, 5 A DCIR convergence history, showing eight iterations and a final power-loss delta below the 0.5% target](plots/12v-5a-dcir-convergence-2026-12-07.jpg)

Native-console inspection produced the following readings. The HTML result
export was empty/failed; `loads.dc` and `sources.dc` remain on the remote desktop.
These values are a transcription of native results, **not independently parsed
local raw tables**.

| Quantity | Native reading or calculation |
| --- | --- |
| Ideal source voltage | 12 V |
| Imposed ideal load | 5 A |
| Load positive-minus-negative terminal voltage | 11.92579977842 V |
| Supply-and-return loop drop | 74.200 mV, calculated as 12 V minus the load-terminal voltage |
| Drop relative to 12 V | 0.618335%, calculated |
| Effective loop resistance at this operating point | 14.840 mΩ, calculated as loop drop / 5 A |
| Native total power loss | 0.371 W |
| Native voltage-source export current | 4.999998637345 A |
| Native voltage-source export power | 59.99998367341 W delivered |
| Native current-source export resistor current | 2.385159955685 × 10⁻⁷ A through its parallel 50 MΩ resistance; **not the ideal 5 A sink current** |

The tiny current in the last row equals load voltage / 50 MΩ. It must not be
misread as proof that the 5 A load was absent. The native source current is
approximately 5 A. The source-preservation hash check returned `True` after the
solve. Current-density hotspots, individual return rise and via currents still
require inspection, and the raw exports still require retrieval and validation.

The imposed uniform 100°C changes the electrical model; it does not solve
self-heating, predict actual board temperature or establish thermal capacity.
Neither convergence nor the 0.618335% loop drop alone establishes acceptable
operating voltage against a released load requirement. The ideal source at C27 excludes the
12 V converter's tolerance, ripple, current limit, stability and thermal behavior,
and all upstream battery/wall delivery. SIwave's DC result maps must be read for
both supply and return paths. [Ansys DCIR results](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIwave/Content/ViewingDCSolutionResultsinSIwave.htm)

### Completed distributed 3.3 V, 3 A copper stress

Native GUI simulation `r` in `runs/m611a4ad5bc6d/p.siw` ran from desktop clock
**09:14:24 to 09:15:40** on 7 December 2026. The selected case is
`3v3_external_equal_3a`: ideal **3.3 V at C53.2 relative to C53.1**, with
**3/14 A = 0.214285714 A** at each of eight angle, four ToF and two IMU
connector pairs. Only `LOGIC_3V3` and physical `GND` copper participate. This
is an artificial stress allocation; it includes neither MCU/PHY demand nor
external cable/contact resistance, and does not represent actual sensor draw.

Uniform imposed temperature was 100°C. The native log explicitly reported
copper conductivity **4.39394 × 10⁷ S/m** with its default thermal modifier.
Six adaptive passes reported power-loss changes of **100%, 2.300762%,
1.734331%, 0.942112%, 0.663750% and 0.489550%**, crossing the configured 0.5%
target on the sixth pass. This criterion does not establish local peak-current
accuracy or thermal capacity.

The native Current Source and Voltage Source exports returned 0. Fourteen
finite load voltages were parsed in the native console; the following table is
transcribed from those readings, with allocation order checked against the
[case configuration](rail-characterization-cases.json). The raw export files
are still remote and have not been independently parsed locally.

| Load | Board terminal pair, positive / negative | Load voltage, V | Loop drop from 3.3 V, mV |
| --- | --- | --- | --- |
| L01, angle 1 | U17.6 / U17.1 | 3.189544166 | 110.455834 |
| L02, angle 2 | U18.6 / U18.1 | 3.191079802 | 108.920198 |
| L03, angle 3 | U19.6 / U19.1 | 3.195818895 | 104.181105 |
| L04, angle 4 | U20.6 / U20.1 | 3.203988368 | 96.011632 |
| L05, angle 5 | U21.6 / U21.1 | 3.226543062 | 73.456938 |
| L06, angle 6 | U22.6 / U22.1 | 3.250747544 | 49.252456 |
| L07, angle 7 | U23.6 / U23.1 | 3.276958093 | 23.041907 |
| L08, angle 8 | U24.6 / U24.1 | 3.280568818 | 19.431182 |
| L09, ToF 1 | U25.2 / U25.1 | 3.188624231 | 111.375769 |
| L10, ToF 2 | U26.2 / U26.1 | 3.188936297 | 111.063703 |
| L11, ToF 3 | U27.2 / U27.1 | 3.189068502 | 110.931498 |
| L12, ToF 4 | U28.2 / U28.1 | 3.189434453 | 110.565547 |
| L13, IMU CG | CN1.2 / CN1.1 | 3.190337375 | 109.662625 |
| L14, IMU front | CN2.2 / CN2.1 | 3.189882269 | 110.117731 |

The source export reported **3.000000468911 A** and **9.900001548307 W**.
The largest terminal loop drop is **111.375769 mV, or 3.375023%**, at ToF 1.
From the supplied terminal readings, the ideal-load-weighted drop estimate
`sum((3/14 A) × (3.3 V − Vload))` is **0.267529 W**. This is a calculated
estimate, not an independently verified native metallization-loss total; it
omits the 50 MΩ parallel branches and solver current-balance residuals. The
source's extra fractional-microampere current must not be confused with the
ideal 3 A sink allocation. These voltages apply at the motherboard connectors,
before any harness drop or regulator tolerance.

### 3.3 V current-density location and source-return caution

The native current-density search used **10⁷ A/m² as a query threshold**, not
an acceptance limit. The selected highest displayed entry is **5.28442304 × 10⁸ A/m²**
on `top_layer` near **(32.622, −115.32) mm**. The screenshot preserves the native
units and coordinate precision:

![Native distributed 3.3 V, 3 A DCIR current-density search table; its query threshold is not a design acceptance limit](plots/3v3-3a-dcir-current-density-table-2026-12-07.jpg)

The native GUI export `metal-j-above1e7.dc` contains only the **selected
Metallization row**, not all regions found by the threshold query. Its 784 lines
also include other element sections, including 675 vias. A complete spatial
current-density distribution has not been retrieved; the selected-row export
must not be reported as a full hotspot inventory or board-wide peak validation.

Read-only inspection of the committed ODB++ geometry finds:

| Source geometry | Position or dimensions |
| --- | --- |
| C53.2, positive source-pad center | (27.6950043, −115.19079324) mm |
| C53.1, negative source-pad center | (30.7297963, −115.19079324) mm |
| TOP GND trace, feature 1913 | C53.1 center to (32.893, −115.19079324) mm; width 0.254 mm |
| Ground via at the trace end, TOP feature 1142 | Center (32.893, −115.19079324) mm; 0.61000132 mm copper pad, 0.30499812 mm plated drill, matching pad stack on all six copper layers |

The displayed peak coordinate is approximately 0.300 mm from the via center,
near its outer pad/trace junction; it is approximately 4.929 mm from the positive
source-pad center and 1.897 mm from the negative source-pad center. Thus the
saved source contains a genuine narrow return trace and a current-crowding
junction near this location. It is not established as a point-contact singularity
at the positive source pad. The screenshot's rounded coordinates and unreviewed
native local mesh still limit that identification.

The excitation forces the entire ideal source return through **C53.1**, an
output capacitor's ground path. The real converter's steady DC return is
**U29.4/PGND**, and its output is **U29.3/VOUT**. A separate case using those
physical regulator terminals, with otherwise identical loads and numerical
settings, is needed to assess source-location sensitivity. Local mesh refinement
and source-area treatment are also needed before treating the maximum as stable.
The current case remains valid as C53-terminal copper characterization; it does
not show that the real regulator drives 3 A through that capacitor-ground trace.
**No trace-width change, reroute or thermal-failure conclusion is justified by
this peak alone.** Remaining PI qualification and active-data SI remain incomplete.

### Completed 5 V captured-branch characterization

Native GUI simulation `r` in `runs/m09b032473d69/p.siw` ran from desktop clock
**09:30:06 to 09:30:35** on 7 December 2026. The ideal 5 V source is at
**C21.2 relative to C21.1**. Two current sinks replace the saved LED and divider
branches; all imported RLC elements remain inactive to avoid double-counting.
This case includes only `LOGIC_5V` and physical `GND` copper, with imposed uniform
100°C and the verified default copper conductivity **4.39394 × 10⁷ S/m**.

| Load equivalent | Terminal pair | Ideal current, mA | Native load voltage, V | Loop drop, mV |
| --- | --- | --- | --- | --- |
| L01, captured LED branch bound | R74.2 / 5V0.2 | 2.2956841 | 4.99991849 | 0.0815 |
| L02, captured feedback branch bound | R46.1 / R47.1 | 0.4040404 | 4.99984913 | 0.1509 |

The native readings before rounding are 4.999918485614 V and 4.99984912658 V.
Six adaptive passes reported power-loss changes of **100%, 3.238883%,
1.724499%, 1.508029%, 0.600182% and 0.293599%**, meeting the configured 0.5%
criterion on the sixth pass. The source export reported **0.002699174217469 A**
and **0.01349587108735 W**. Its current differs by approximately **0.028%**
from the sum of ideal sink currents plus their two 50 MΩ parallel branches.
Accordingly no microwatt-resolution copper-loss estimate is claimed from a
source-minus-load power subtraction. The raw native exports remain remote;
these numbers are native-console transcriptions, not independently parsed local
result files.

This is a low-current characterization of the captured 5 V branch feeds and
return copper. It omits intermediate resistor/LED dissipation, bias/leakage,
capacitor charging, converter behavior, any future external loads and interactions
with the other powered rails. The capacitor-terminal source placement remains
a proxy for the physical power stage; the case is not a full-board power pass.

### Loads for combined and subsequent cases

| Rail or input | Traceable assumption and limit of the claim |
| --- | --- |
| Jetson 12 V | The working budget records a 40 W future Orin NX mode plus 18 W of carrier/peripheral estimates: **58 W, or 4.833 A at 12 V**. This is planning, not measured startup or peak demand. U29's 3.3 V converter input is another load on this rail and must not be omitted or double-counted. |
| Whole motherboard input | The working scope's **62.38 W** proxy, with an illustrative 90% conversion efficiency, gives **5.776 A at 12 V** or **3.648 A at 19 V**. Cascaded efficiency, inrush, source impedance and the actual simultaneous loads remain unqualified. |
| `LOGIC_3V3` | The prepared [characterization cases](rail-characterization-cases.json) use 1 A or 3 A copper stress levels, concentrated at CN2 or divided equally among the 14 sensor connectors. These are artificial allocations, exclude MCU/PHY demand, and do not identify the worst route. The module's 3 A rating is capability, not a system load budget or thermal pass. [TI TPSM863253](https://www.ti.com/lit/ds/symlink/tpsm863253.pdf) |
| `LOGIC_5V` | The saved inventory has no external connector or active IC load on this net. Its LED branch is R74 = 2.2 kΩ to `5V0`; its feedback path is R46 = 10.5 kΩ plus R47 = 2 kΩ to ground. At exactly 5 V, taking both resistor paths at −1% and LED forward voltage conservatively ≥0 V gives **2.296 mA LED + 0.404 mA divider = 2.700 mA**. This calculated branch bound excludes feedback bias, capacitor leakage, startup and future loads. R49/C47 is capacitive feedforward and draws no ideal steady DC. Collapsed current-load equivalents must replace, not duplicate, the modeled resistor branches. |

The complete 3.3 V operating envelope remains **TBD**. The LAN8742A supply table
lists typical currents, not a guaranteed maximum. VL53L3CX's 18 mA ranging-average
maximum and possible 40 mA peak are specified under stated 2.8 V/23°C conditions;
they do not establish a 3.3 V, full-temperature bound. ISM330DHCX's 1.5 mA
high-performance value is a characterization limit under its stated conditions.
STM32H723 demand depends on clock, voltage scale, active peripherals and I/O
activity; those operating settings and external cable loads still need definition.
[Microchip LAN8742A](https://ww1.microchip.com/downloads/en/DeviceDoc/DS_LAN8742_00001989A.pdf)
· [ST VL53L3CX](https://www.st.com/resource/en/datasheet/vl53l3cx.pdf)
· [ST ISM330DHCX](https://www.st.com/resource/en/datasheet/ism330dhcx.pdf)
· [ST STM32H723](https://www.st.com/resource/en/datasheet/stm32h723zg.pdf)

### Known input qualification problems and missing power models

The guarded [input-path preparer](../../../tools/siwave/siwave_gui_input_path.py)
and [three static-reference configurations](input-path-dcir-cases.json), published
in `fd6073c`, cover 12 V / 16.8 V battery and 19 V wall cases. The default
`battery_12v_cold_reference` attempt on reviewed source `runs/i0824a/p.siw`
stopped on **`ScrNetIsDisjoint('LV_RUN_RAW') == True`**. The failure summary is
`runs/ba6479394367a/input-case-summary.json`. This was a preflight stop **before
Save As, component-model creation or solver launch**, not a failed DCIR solution.
All three input references remain `NOT_RUN`.

The subsequent [source-copper audit](source-input-path-contact-audit-2026-12-07.json)
confirmed ten disconnected `LV_RUN_RAW` pad/track islands in the committed
export, with an independent geometry crosscheck. The local saved-history
materialization assigns three existing TOP surfaces to the net, joining them;
both old and fresh07 physically contain those contours but lack their EDA net
associations. This is an exported net-mapping defect, not evidence that the live
PCB needs more copper. No automatic bridging or geometry
repair has been performed. Earlier isolated and combined output-copper solves remain valid for
their recorded scopes. They do not clear this input-path hold or establish a
whole-board pass.

The mandatory existing four-pin XH interface is recorded as **2 A**, with only
pin 1 GND and pin 4 battery carrying current; pins 2/3 remain NC. That permits
only 24 W at 12 V before losses, below the 58 W compute estimate alone. The saved
F1 is `0997015.WXN`, a **15 A** fuse. It does not establish protection of the
2 A contact/cable path. Full future NX battery operation remains **HOLD**; no
alternative feed, connector substitution or load reduction is selected here.
The wall supply rating, feed wire gauge and contact resistance are also unresolved.
[Connector record](../board-input-connector.json)
· [Connector manufacturer's drawing](https://atta.szlcsc.com/upload/public/pdf/source/20260512/44DCAD64372E1BD5858607BB49F0D805.pdf)
· [Littelfuse 997 fuse family](https://www.littelfuse.com/products/fuses-overcurrent-protection/fuses/automotive-fuses/blade-fuses-shunt/mini/997)

The saved battery path uses Q1 and Q3; the wall path uses Q2 and Q3. Their
current must not be assumed to share equally. The saved switch output is
`BOARD_PWR_RAW`, followed by R68 to `LV_RUN_RAW`; retain these net names.
A whole-input case requires the actual positive and return cable/contact/fuse
resistances, temperature, source voltage/impedance, switch/controller state,
R68, converter efficiency and quiescent currents. The PHY branch also requires
an explicit L3 DC path. Relevant component data are:

| Component | Sourced model input and caution |
| --- | --- |
| Q1–Q3, CSD18540Q5B | Maximum on-resistance **2.2 mΩ at VGS = 10 V, 25°C**, or **3.3 mΩ at 4.5 V**. Hot resistance and actual gate enhancement need treatment. [TI FET data](https://www.ti.com/lit/ds/symlink/csd18540q5b.pdf) |
| U2/U4 ideal-diode control | LM74700 regulates the forward drop near **20 mV**; LM74800 DGATE near **10.5 mV**. A fully enhanced resistance alone is not always a representative Q1/Q2 model. Q3's HGATE state must also be verified. [TI LM74700](https://www.ti.com/lit/ds/symlink/lm74700-q1.pdf?ts=1786351313368) · [TI LM74800](https://www.ti.com/lit/ds/symlink/lm7480-q1.pdf) |
| R68, WSL2512R0100FEA | **10 mΩ ±1%, 1 W at 70°C**, derated above that temperature. At the illustrative 5.776 A, nominal drop is **57.8 mV**, dissipation **0.334 W**; this is arithmetic, not thermal qualification. [Vishay WSL](https://www.vishay.com/docs/30100/wsl.pdf) |
| L1, FXL1360-4R7-M | **9 mΩ maximum DCR** is consistent in the available manufacturer data. Published current ratings differ between catalog revisions, so the selected revision/current envelope still needs confirmation. [Manufacturer FXL1360 sheet hosted by TI](https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/196/FXL1360.pdf) · [Manufacturer catalog hosted by LCSC](https://datasheet.lcsc.com/datasheet/pdf/40dfb6cb4606b2ccaa4e89438a42f563.pdf?productCode=C53426745) |
| L2, IHLP4040DZER6R8M8A | **22.36 mΩ maximum DCR at 25°C**; 8 A heating and 9 A saturation currents are typical values under the stated test criteria, not guaranteed hot operation. [Vishay exact 8A family](https://www.vishay.com/docs/34363/ihlp-4040dz-8a.pdf) |
| L3, BLM21PG221SN1D | Initial **45 mΩ maximum DCR**, 90 mΩ after the specified tests. Its **220 Ω at 100 MHz is not DC resistance**. AC analysis needs the impedance/bias model. [Murata specification](https://www.murata.com/products/productdata/8796738977822/ENFA0005.pdf) |

The copper-reference SI model deliberately deactivated 192 imported RLC elements.
It cannot qualify the complete power circuit with those paths absent. Use a
separate reviewed power derivative; capacitors are open for ideal steady DC,
but shunts, ferrite DCR, fuse/contact paths and switch states must be represented.
Never bridge switching nodes or shunt terminals to make a model solve. Converter
voltage hold additionally needs active circuit models, effective capacitance,
inductor loss/saturation, compensation, source/load transients and thermal data.

The earlier normalized E/H diagnostic applied **no operating rail-current excitation**.
It used a 1 V differential phasor on the PHY-TX copper network. A 5 A DCIR load
is not a 5 A ripple source at 25/100/200 MHz. Operating power-rail E/H fields
require the converter/load spectrum and return paths. The new 1 MHz output-rail
case uses declared full-load AC phasors instead of that unknown ripple spectrum;
it is a stress diagnostic, not actual switching emissions or voltage validation.
Remaining PI analyses and all-net active-data SI remain incomplete.

## Native execution and unresolved connectivity

Script revision `7347776` ran inside SIwave 2026 R1 through **Tools → Scripting →
Run Script**. Its guard reported: `Critical Ethernet net is missing, disjoint or
unknown`. The failure occurred before Save As, material assignment, port creation
or solver launch. That initial run produced no SYZ result. The later isolated
PHY-TX continuation completed as recorded below; the original corrected
inspection project was preserved.

A 28 KB `reference-summary.json` was observed in the remote GUI at:

```text
C:\Users\kunshpreetbaweja\arc\arc-docs\hardware\motherboard\simulation\runs\arc-prelim-reference-20261207T0611473411353Z\reference-summary.json
```

The raw JSON was read inside SIwave's console but has not been retrieved as a
local file. Its native net count is 209, with 111 `NOT_DISJOINT`, 98 `DISJOINT`
and 0 `UNKNOWN`. Its unassigned group is named `DUMMY`; no native entry is
literally named `$NONE$`. A separate
[GUI transcription](native-inspection-2026-12-07.json) is not the raw report.
Direct native API reads confirmed the following flags:

| Net | `ScrNetIsDisjoint` flag |
| --- | --- |
| `ETH_TX_P` | 0 |
| `ETH_TX_N` | 0 |
| `ETH_RX_P` | 0 |
| `ETH_RX_N` | 1 |
| `KETH_TX_P` | 0 |
| `KETH_TX_N` | 1 |
| `KETH_RX_P` | 1 |
| `KETH_RX_N` | 1 |

Flag 1 means disjoint in SIwave. Diagnostic mutation was confined to a separate
saved copy, leaving the original corrected inspection project unchanged:

```text
C:\Users\kunshpreetbaweja\arc\arc-docs\hardware\motherboard\simulation\runs\arc-disjoint-diagnostic-20261207-0630-a1d3.siw
C:\Users\kunshpreetbaweja\arc\arc-docs\hardware\motherboard\simulation\runs\arc-disjoint-diagnostic-20261207-0630-a1d3.anf
```

| Net | Observed native diagnostic fragments |
| --- | --- |
| `ETH_RX_N` | Main fragment connects D4.3, U9.22 and U10.8. R33.2 is on an additional fragment; the net still reports disjoint. |
| `KETH_RX_P` | RJ1.3, U10.11 and a trace fragment without pins are separate. |
| `KETH_TX_N` | RJ1.2 and U10.14 are separate; the transformer-side fragment still reports disjoint. |
| `KETH_RX_N` | RJ1.6 and U10.9 are separate; the transformer-side fragment still reports disjoint. |

No copper was bridged. A separate ODB++ endpoint and drill graph did not reproduce
the splits, so the cause remains unresolved. Native validation and a fresh import
are investigation paths, not established explanations. Do not suppress the guard
or treat these imported-model splits as proven source-PCB opens.

The reproducible [source contact audit](source-ethernet-contact-audit-2026-12-07.json)
and [helper](../../../tools/siwave/audit_ethernet_contacts.py) find one positive-contact
graph component on each of the eight Ethernet nets. All 24 component-pin contacts
have positive copper overlap; 12 plated stacks link the relevant layers. A
center-only test would incorrectly split ETH_TX_N at R35.2, whose trace endpoint
is 0.127 mm from the pad center but still lies fully inside its pad. This source
audit does not validate SIwave's translated primitives or unrelated-net clearance.

The native endpoint API output binding was corrected to plain Python lists;
`ScrGetPinsOnNet` reads using those lists were observed to work. CLR `StrongBox`
references were incompatible with those output arguments in this installation.
`ScrGetPinsOnPart` still returns failure. The current endpoint guard instead
compares unique wildcard and exact-part `ScrGetPinsOnNet` results; both calls
use the same API and are not independent part-query evidence. After creating
ports, the script reads back positive and negative terminal net names and rejects
mismatches. These terminal outputs require `System.Text.StringBuilder`, while
pin-array outputs require lists; the script now uses separate factories. These
API guards do not resolve the geometry/connectivity discrepancy.

## Fresh importer compatibility comparison

The metric `.copper_weight` source encoding is standards-correct. A separate
[Ansys-only adapter](../../../tools/siwave/normalize_odb_for_ansys.py) created
`input/odb++_pcb_2026-12-06.ansys-copper-mm-compat.tgz`, SHA-256
`be96605a6cadb97734bcad5cbf90363eadaf98a95a79b21f5798053cb0d18fdd`.
It is a **nonstandard importer-only experiment**, not a repaired or publishable
manufacturing export. Only the six reviewed copper-attribute numeric tokens are
scaled; every other archive-member content is byte-identical. The source archive
is preserved. The reviewed derivative and
[creation manifest](input/odb++_pcb_2026-12-06.ansys-copper-mm-compat.manifest.json)
are committed with narrow ignore exceptions. The manifest records member hashes
and the explicit fabrication prohibition. Its `NOT_IMPORTED_NOT_SIMULATED`
status is the historical creation-time state, not the outcome of the later
native comparison. The
[native inspection record](native-inspection-2026-12-07.json) records this
provenance and the subsequent GUI outcome separately.

The fresh native import was saved as:

```text
C:\Users\kunshpreetbaweja\arc\arc-docs\hardware\motherboard\simulation\runs\arc-compat-import-20261207-0659-c3f5.siw
```

Before any GUI thickness changes, its outer copper was 0.0350012 mm and inner
copper 0.0151892 mm. Dielectric dimensions were unchanged, and the observed GUI
top elevation was 1.53835 mm. Dk/Df remained zero. All eight Ethernet flags were
identical to the original corrected import: the same four conductors were
disjoint. The fresh native inventory again contained 209 entries, 98 disjoint
and 111 not disjoint, including one `DUMMY` unassigned group. Avoiding GUI thickness resizing did not resolve that condition. This
comparison does not identify the translator cause or prove physical PCB opens.
No electrical solve was run during this import comparison. The current script
defaults to strict PHY-TX-only mode. The later manual derivative described below
has one completed `txa` preliminary PHY-TX reference solve/export after return
codes 64 and 61 were addressed. The full eight-port extraction remains unrun.

The native validation diagnostic uses another isolated copy at
`runs/arc-validation-diagnostic-20261207-0640-b2e4.siw`, with a `.iew` transcript.
Its No Associated Simulation/strict-disjoint results are scope-limited: the
transcript contains no Ethernet lines and warns that some nets may not be
included. It is not complete Ethernet validation or a replacement for resolving
the directly observed flags.

## Historical guarded extraction modes

The current native entry point uses `RUN_MODE = "phy_tx_only"`. It accepts only
the reviewed original corrected project or the reviewed fresh compatibility
import in the fixed remote directory. All-net inspection and `DUMMY` membership
verification still run. Selected ETH_TX_P/N must be non-disjoint, and the two
balanced endpoints are U9.21/U9.20 and U10.1/U10.3. Setup occurs only on a saved
`runs/r<12hex>/p.siw` derivative, selecting those signals and reviewed power/ground nets; unselected
signal coupling is not qualified. Other Ethernet cases remain `NOT_RUN`.

`RUN_MODE = "all_ethernet"` explicitly requests the shared eight-balanced-port
network. It still requires all eight reviewed Ethernet conductors to be present
and non-disjoint, so the current known flags block it. Neither mode bypasses its
selected-net guard or claims to repair connectivity. Both use the preliminary
reference materials and 1–200 MHz sweep, with no active device/IBIS behavior.
Success requires the mode-appropriate fresh 200-point `.s2p` or `.s8p` export,
finite numerical values, expected port inventory and frequency grid. The current
material-corrected `txa` continuation completed with validated two-port output;
the latest automatic script has not been verified in a fresh end-to-end run.

## Completed preliminary PHY-TX reference and attempt history

Revision `4f3915d` ran automatically in
`runs/arc-prelim-reference-20261207T0725223289746Z/`. It passed all source,
stackup, all-net, selected-net and endpoint guards. Selected-net setup completed,
all 192 imported passive circuit elements were deactivated, and reference
material assignment/readback completed. The first port was created, but the run
failed at terminal-net readback because that API needs
`System.Text.StringBuilder`, not list outputs.

Using the proper terminal output type in the native console, both the first
port and a manually added second port returned code 0 and terminal names
positive `ETH_TX_P`, negative `ETH_TX_N`. The active inventory contained exactly
two ports and no active RLC. A new manual project was saved without overwriting
the prior automatic derivative:

```text
C:\Users\kunshpreetbaweja\arc\arc-docs\hardware\motherboard\simulation\runs\arc-prelim-reference-20261207T0725223289746Z\MANUAL_PHY_TX_REFERENCE.siw
```

The 1–200 MHz, 1 MHz-step sweep and 100 Ω port normalization were configured and
saved. The original source hash was rechecked unchanged. The run folder also
contains `manual-phy-tx-summary.json`. The native
`ScrRunSyzParameterSimulation` call returned native `Int16` code **64**. The UI
reported a File System Error and said the solver input path may exceed the
Windows 260-character limit, recommending shorter output, project and simulation
names. No completed solve or export followed. The old manual report was
preserved with status `FAILED_WINDOWS_PATH_LENGTH`.

The prepared model was then saved separately as:

```text
C:\Users\kunshpreetbaweja\arc\arc-docs\hardware\motherboard\simulation\runs\t0740a\p.siw
```

The short-path call used simulation `tx` and report `runs/t0740a/summary.json`.
It returned **61** because both imported zero-thickness mask dielectric
placeholders retained Dk=0. Native warnings explicitly state that layers of
thickness 0 are ignored. On this isolated manual model, both placeholders were
assigned existing `ARC_PRELIM_REF_AIR_DF0` (Dk=1, Df=0). Their material names and
unchanged zero thickness were verified. This is a placeholder-only material
correction, not a physical solder-mask model.

The next call used simulation `txa` on the same `runs/t0740a/p.siw`, with report
`runs/t0740a/air-summary.json`. `ScrRunSyzParameterSimulation` returned **0**.
`GetNetworkDataSolutionDefinition` returned the exact ordered names:

1. `ARC_P01_ethernet_phy_tx_1`
2. `ARC_P02_ethernet_phy_tx_2`

`ScrExportNamedSimToTouchstone` returned **0** and the exported
`runs/t0740a/txa.s2p` was confirmed present. The current parser validated two
ports, 200 finite MA-format records, 1 MHz to 200 MHz inclusive in 1 MHz steps,
and 100 Ω reference impedance. The original source `.siw` hash was rechecked
unchanged after solving. The saved remote `air-summary.json` records
`SOLVED_PRELIMINARY_REFERENCE_NETWORK`; only its ETH_TX_P/N signal rows were
updated to preliminary copper-network status. The other three Ethernet cases
remain `NOT_RUN`.

This was a **native-console continuation on the isolated copy of the `4f3915d`
preparation**. It does not establish a fresh end-to-end pass for the latest
`575f998` script. The raw report and Touchstone remain remote pending retrieval.
Actual native S11/S21 screenshots are now saved locally and visually checked
below; detailed raw-data review still awaits retrieval. The
reference-Dk, Df=0 model omits physical solder mask, PHY, transformer, ESD, cable
and IBIS behavior. It provides one preliminary routing result, not a board pass,
Ethernet compliance decision or actual KETH impedance.

The current automatic script includes separate `StringBuilder` terminal outputs
and the zero-thickness AIR placeholder assignment; it is committed in
[575f998](https://github.com/regular030/arc-docs/commit/575f998de6a160580f63d8197fa1e36836096cf6).
Physical solder mask remains omitted, and the historical 64/61 failures and
reports remain preserved.

The updated automatic script uses a unique `r<12hex>` run directory, `p.siw`
project and `tx`/`eth` simulation names. It checks the native result prefix plus
a conservative 128-character generated-suffix budget against 259 usable legacy-
path characters before mutation, and rejects existing output folders. This
launch-path guard is separately tested; the completed result above came from the
observed native-console continuation. Historical long-path
projects and reports remain intact.

## First PHY-TX interpretation and next checks

The following values were read from the native result plots/points. Full native
S11/S21 sweep screenshots have been saved and visually checked; the raw 45 KB
Touchstone file remains remote, so local full-data retrieval and review remain
separate work. dB values use
20 log10 of the reported S-parameter magnitude.

| Frequency | S21 magnitude, dB | S11 magnitude, dB |
| --- | --- | --- |
| 1 MHz | −0.006, approximate | −61.5, approximate |
| 200 MHz | −0.0834 from magnitude 0.99044369 | −18.62 from magnitude 0.11718948 |

The table's S11 column is reflection magnitude in dB; positive return loss at
200 MHz is 18.62 dB. These two frequency readings show transmission close to unity
in the solved reference model and greater reflection at 200 MHz than at 1 MHz.
They are not a pass against an approved electrical criterion. The 100 Ω reference,
Df=0 and omitted active devices, transformer, ESD, cable and IBIS behavior prevent
claims about actual channel attenuation, receiver eye margin or link compliance.
No trace reroute is justified solely by these values or by the hypothetical
continuous-plane 72.15 Ω reference. The native local scan below adds flagged
exported-geometry values; current-CAD KETH qualification remains open.

The screenshots below are the actual Ansys NDE displays of all 200 sweep points.
Their axes show frequency in MHz and S-parameter magnitude in dB. The screenshots
are evidence of the native plots, not substituted or regenerated simulation data.

![Native PHY-TX S21 transmission magnitude in dB across the 1–200 MHz sweep](plots/phy-tx-s21-2026-12-07.jpg)

![Native PHY-TX S11 reflection magnitude in dB across the 1–200 MHz sweep](plots/phy-tx-s11-2026-12-07.jpg)

Next checks are to review the whole exported curve and port ordering, retain the
source/material/normalization record, reconcile the still-flagged channels
before full-network extraction, and complete realistic source/load models before
making claims about signal quality in the operating hardware. These are verification steps,
not new routing dimensions or part choices.

## Completed 1 MHz regulated-output E/H stress

Native simulation `p` in `runs/pc610964c7804/p.siw` ran from **13:56:49 to
14:15:21**. Its `.and` descriptor and NFD header agree on **1 MHz**. The
downloaded NFD has **30,401 unique, sequentially indexed, finite 16-column
samples**: 15,632 on the top face, 11,626 on the bottom, and 3,143 on side faces.
The observation box is 5 mm beyond the outer copper; the fields are not sampled
directly on the copper. Raw files remain in the ignored
`runs/power-fields-downloaded-20261207T142438/` directory. The bundle SHA-256 is
`23c5c591c7d98f70b0d91ca63cfad4456c70d6b4182ab3697bd30f3f399734a0`.

| Sampled face | Maximum E, V/m | E maximum coordinate (X, Y, Z), mm | Maximum H, A/m | H maximum coordinate (X, Y, Z), mm |
| --- | --- | --- | --- | --- |
| Top | 387.049 | (35.6891, −37.5533, 6.53835) | 4.99042 | (38.3759, −35.9090, 6.53835) |
| Bottom and global | 1,851.88 | (39.3872, −46.3254, −5) | 11.6787 | (38.7205, −45.4577, −5) |

The magnitudes are the complex Cartesian vector norm,
`sqrt(sum(real² + imag²))`, over the three components. No RMS/peak convention
is inferred. These are maxima over exported samples, not guaranteed continuous
spatial maxima. The plot uses actual samples and a triangulated display, with
the original exported board outline and top-trace centrelines for location
context; it is a scientific plot, not a native GUI screenshot.

![Actual 1 MHz full-load AC-stress field samples above and below the exported PCB](plots/power-fields-1mhz-top-bottom-2026-12-07.png)

The `.acinfo` independently confirms **three voltage-source and 18 current-source
identities**. Numeric amplitudes and phase come from the recorded native setup:
12 V / 3.3 V / 5 V sources; 5 A Jetson; fourteen 3/14 A sensor sinks; 0.916667 A
U29 input equivalent; and the two captured 5 V branches totaling 2.6997245 mA.
All phases are 0°. The preparation JSON's 19-source statement was a counting
error; its `PREPARED_NOT_SOLVED` status predates the actual completion log.

Actual solver configuration sets **100°C**, maximum edge 2 mm, 1–10 adaptive
passes, 3% global-error target and 20% refinement. The retrieved log does not
provide an explicit temperature-adjusted conductivity or final adaptive-error
history, so neither a material-temperature crosscheck nor achieved 3% error is
claimed. It includes `+12V`, `ETH_3V3A`, `GND`, `LOGIC_3V3`, `LOGIC_5V` and
`LV_OR_RAW` geometry; the latter is not an excited battery/wall path. The cfg
also skips DC-short and disjoint-net error checks. This completion therefore
does not validate continuity, regulation, actual converter ripple, thermal
behavior, emissions compliance or the newer qualified input model.

[Full numeric evidence and limitations](power-field-stress-2026-12-07.json)
· [Reproducible plot/parser](../../../tools/siwave/plot_power_nearfields.py)

## Completed normalized E/H diagnostic

The separate derivative `runs/n54b2b14c014e/p.siw` was launched through the native
GUI at desktop clock 03:39. Native GUI results and the simulation log confirm
completion at 03:51:07. The remote summary was saved with status
`SOLVED_NORMALIZED_FIELD_DIAGNOSTIC`. The source `runs/t0740a/p.siw` hash was
rechecked unchanged after the field solve.

| Setting | Observed configuration |
| --- | --- |
| Excitation and termination | Ideal 1 V differential phasor source, phase 0°, and 100 Ω load; RMS/peak convention not inferred and not 1 W incident power |
| Frequencies | 25, 100 and 200 MHz |
| Observation surface | All six cuboid faces offset 5 mm from the design bounding box |
| Maximum observation-mesh edge | Manually specified 2 mm |
| Adaptive settings | Minimum 1 pass; maximum 10 passes; 3% global error tolerance; 20% triangles added per pass |

Native-console validation found that all three NFD headers match their descriptor
frequencies. Each dataset has 29,510 records with 16 columns; all x/y/z coordinates
and 12 real/imaginary field components were finite. The top observation face is
at z = 6.538351058959961 mm and the bottom at z = −5 mm. At 100 MHz the parsed
face subsets contain 17,371 top and 8,848 bottom records.

The following maxima are computed from complex-vector magnitudes of the sampled
field components at 100 MHz, not from screenshot colors:

| Face | Maximum E, V/m | Maximum H, A/m |
| --- | --- | --- |
| Top | 1.95547 | 0.00396146 |
| Bottom | 0.00164330 | 0.000382846 |

The native log contains no numeric final adaptive-error or pass-history entries,
and the GUI launch did not capture a scripting return code. Therefore completion
and finite exports are verified, but **meeting the configured 3% convergence
target is not verified**. This distinction remains part of the result record.
The raw field datasets remain remote; the native screenshots below are saved
locally. Rounded maxima and record counts are retained in the
[native result record](native-inspection-2026-12-07.json).

All four screenshots are actual native 3D-viewer captures at 100 MHz, with the
PCB overlaid and quantity/face/frequency/units/range controls visible. Both top-
and bottom-face datasets use a top-camera projection. E uses a logarithmic range
of 10⁻⁵–2 V/m; H uses 10⁻⁸–0.005 A/m. Plot opacity is 51%, and each quantity uses
the same range for both faces. The native rendering is pixelated, the color-
legend tick labels are not legible, and these are not publication-quality spatial
maps. Numeric range controls remain visible; no quantitative pixel or hotspot
inference is made.

![Native normalized E field at 100 MHz, top face, top-camera projection](plots/phy-tx-E-top-100MHz-2026-12-07.jpg)

![Native normalized E field at 100 MHz, bottom face, top-camera projection](plots/phy-tx-E-bottom-100MHz-2026-12-07.jpg)

![Native normalized H field at 100 MHz, top face, top-camera projection](plots/phy-tx-H-top-100MHz-2026-12-07.jpg)

![Native normalized H field at 100 MHz, bottom face, top-camera projection](plots/phy-tx-H-bottom-100MHz-2026-12-07.jpg)

The reference-Dk/Df=0, copper-only model still omits physical mask, real PHY,
transformer, ESD, cable and IBIS behavior. These normalized field results are not
actual board emissions, regulatory compliance or a board pass. No hardware or
routing change is justified by the first PHY-TX result alone. The other three
Ethernet cases remain `NOT_RUN` and require their own validated models and
connectivity reconciliation.

## Native local Ethernet impedance scan

Native simulation `z` in `runs/z152236/p.siw` completed from **10:26:41 to
10:35:53** at **100 MHz, 20°C**, with 0.1 mm minimum processed trace length.
All four differential pairs were set to 100 Ω nominal, with 10% warning and
20% violation thresholds. Additional nets were included; `DUMMY` was ignored.

| Selected flagged native record | Displayed local differential impedance |
| --- | --- |
| ETH_TX_P and ETH_TX_N | 235.192 Ω |
| ETH_RX_P and ETH_RX_N | 234.643 Ω |
| KETH_RX_P and KETH_RX_N | 224.352 Ω |
| KETH_TX_N | 168.688 Ω |

These are actual observed warning/violation records, **not complete per-pair
ranges, averages or measured end-to-end impedance**. The flagged-table CSV has
now been retrieved and independently parsed: **340 leg records, comprising
186 violations and 154 warnings**. This is the warning/violation subset, not the
complete processed-segment profile or an electrical channel acceptance result.
[Observation record](ethernet-impedance-scan-observations-2026-12-07.json)
· [Setup screenshot](plots/ethernet-differential-impedance-scan-setup-2026-12-07.jpg)

![Actual selected native Ethernet impedance violation records](plots/ethernet-differential-impedance-violations-2026-12-07.jpg)

**Ethernet is not signed off.** The scan is a preliminary 2D local cross-section
calculation on the exported copper, with reference Dk, Df=0 and omitted physical
solder mask. It is not full 3D launch/via extraction, TDR or a data waveform.
Current-CAD qualification remains open. **A separate `ETH_TXD0` SIwizard
extraction and transient completed**, with generated STM32 output and LAN8742
input bindings verified. The later p/q/r passive-fit/timestep diagnostics are
linked in the current status above. No complete range or validated rerouting
dimension follows from the flagged subset.

## First completed RMII SIwizard diagnostic

This is the **historical first t04 run on 7 December**, before the later p/q/r
comparison. The refinement actions in this subsection were pending at that
checkpoint; current passive-fit evidence and remaining limitations are above.

The [native case record](siwizard-rmii-txd0-2026-12-07.json) identifies
U1.128 `io8_ft_hs_3v3` as driver and U9.17 `diosh8_pupd_3vo_3p3i` as receiver,
both at the typical corner with ideal internal model supplies. The downloaded
netlist confirms output and input buffer modes and the correct two pin bindings.
Both use `pkg_selector=2`, corroborated as Pin by an installed official Ansys
example; the exact 2026 scalar enum implementation is not independently retrieved.
The 1 V `Source-1` is a logic-control pulse, not a specified 1 V PCB output swing:
40 ns period, 50% duty cycle, 1 ns delay, with a 400 ns transient window and
100 ps first interval. The actual solver maximum step was 1.5 ns; the first
`.TRAN` argument is not that maximum. The extraction spans DC to 5 GHz; this is a diagnostic alternating
pattern, not packet traffic or a PRBS eye.

The initial 16-core Pack attempt failed on missing `anshpc_pack`
(FlexNet −5,234). The retry uses four Workgroup cores and a 75% memory limit;
the native extraction completed at 15:00:09 and Nexxim transient at 15:02:11.
The [actual receiver export](siwizard-t04-native-receiver-evidence-2026-12-07.json)
has 1,463 samples, with sampled extrema −0.8803028 and 4.1362338 V. The fitted
S-element was not passive (reported violation 9.6081e−6; fit error 0.0016712),
and the solver also warned about a large voltage ratio. A passive-fit rerun and
maximum-step refinement are required before recommending damping or treating
these sampled extrema as device-limit violations. The selected high-speed I/O
model does not establish the firmware's slew setting or an all-net SI pass.

![Actual sampled receiver waveform, numerical refinement pending](plots/siwizard-t04-receiver-waveform-2026-12-07.png)

## Hypothetical continuous-plane cross-section reference

[`estimate_keth_cross_section.py`](../../../tools/siwave/estimate_keth_cross_section.py)
produced [preliminary-keth-cross-section.json](preliminary-keth-cross-section.json)
with status **`PRELIM_ESTIMATE_NOT_SIWAVE`**. Its 72.15 Ω differential value is
only a hypothetical reference with a continuous ideal L2 ground plane, **not an
estimate of the actual KETH route impedance**.

The exported GND surfaces on `inner_layer1` and `inner_layer3` contain an explicit
hole spanning x = 12.46886–43.79214 mm and y = −192.63614–−184.0763619 mm. Sampled
KETH routing crosses that hole. The hypothetical model's continuous-reference
assumption is therefore not representative of those routed sections. The native
scan above now reports local high-impedance records from the exported geometry;
this hypothetical reference cannot replace them. Current-CAD impedance remains
unqualified while the export discrepancy persists. The reference value is not
proof of a 28% PCB impedance error.

| Hypothetical model input | Value |
| --- | --- |
| Trace width | 0.254 mm |
| Edge-to-edge gap | 0.1524 mm |
| Substrate height | 0.0993902 mm |
| Copper thickness | 0.0350012 mm |
| Reference dielectric constant | 4.1 |
| Return plane | Continuous ideal L2 ground, contrary to the sampled exported voids |
| Solder mask and losses | Omitted |

The expanded-domain reference is 72.14923055466147 Ω. Last mesh refinement changed
it by 0.07308%; domain expansion changed it by 0.005232%. These quantify numerical
sensitivity for the hypothetical case, not routed-board or manufacturing
accuracy. Analytic parallel-plate checks passed. The model also omits etch
shape/tolerance, nearby copper, meanders, pads, vias, ESD, magnetics, connectors,
cable and frequency dispersion, and does not apply to inner-layer ETH routing.
Fabrication acceptance remains `NOT_ASSESSED`; no link-operation, eye-margin or
board-acceptance conclusion follows.

## Offline validation and next evidence

The latest offline run passed **282 Python unit tests**, without skips, using
the installed Ansys CPython 3.10 and local reader dependencies. This includes
the source-fill/contact and export-identity guards, metadata-qualification tests
and the native field-data parser regressions.
Coverage includes input-path preparation, extraction modes,
selected-net restoration and minimal-write guards, native API binding,
terminal readback, active-source reference ordering, archive isolation and
result validation. These fixtures do not validate the Ansys runtime or replace
a licensed solve. The source-location and combined-output scripts also passed
Ruff checks.

The independent cross-section tool also passed its uniform and layered analytic
plate checks. The native script, its tests and the cross-section tool pass the
repository's Ruff checks. The firmware board description remains a peripheral
configuration skeleton, so it cannot yet supply the pin directions, slew rates
and external loads needed for representative STM32 waveform cases.

Retrieve local copies of `txa.s2p` and the solved remote summary for detailed
numerical review. Actual native S11/S21 plot screenshots are already saved locally. Reconcile the four flagged nets against SIwave's imported pads, copper, vias and geometry. Include the actual
GND-plane voids in any subsequent impedance model. Keep the source and
corrected inspection project unchanged. Full eight-port extraction must wait for
connectivity reconciliation. The separate PHY-TX-only case may be exercised with
its strict selected-net guards; do not extend its conclusions to the other
channels. Keep all guards enabled.
Keep raw projects, logs, numerical exports and plots under ignored `runs/` paths.
Update result status only from actual fresh output and its observed setup. The
CPython launcher remains an alternative when process startup is available.
