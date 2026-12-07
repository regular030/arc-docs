# ARC motherboard SIwave verification

Status recorded on **7 December 2026**. **One preliminary PHY-TX copper-reference
solve completed** in native SIwave 2026 R1. Simulation `txa` and its Touchstone
export both returned 0; two ports and 200 finite frequency records were verified.
This was a native-console continuation on an isolated prepared copy, not a fresh
end-to-end run of the latest automatic script. A separate **12 V, 5 A output-copper
DCIR characterization completed** at a uniform configured 100°C. Native-console
readings give **11.9258 V at the load**, **74.200 mV** loop drop and **0.371 W**
total loss. A **3.3 V, distributed 3 A copper stress** also completed at 100°C:
14 native load readings span **3.18862–3.28057 V**. Its peak-current-density
location needs source-return and mesh sensitivity checks before any hardware
change. The **5 V captured-branch case** completed at 100°C with native terminal
readings of **4.99991849 V and 4.99984913 V**. Local raw-data retrieval and
whole-board input DCIR remain incomplete;
other Ethernet channels, IBIS, AC rail and eye/timing analyses remain unrun. A separate normalized
near-field diagnostic also completed, with finite exports verified at
25/100/200 MHz and actual 100 MHz E/H overlays below. No board-level
pass or actual KETH impedance is claimed.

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
| All-net native connectivity | Raw summary read in SIwave: 209 entries, 111 `NOT_DISJOINT`, 98 `DISJOINT`, 0 `UNKNOWN`; native `DUMMY` is the unassigned pad group. These are imported-model flags, not confirmed physical opens or full DRC. |
| Ethernet routing | One isolated PHY-TX reference solve/export completed: native returns 0, exact two-port order and finite 200-point Touchstone validated. Other three channels remain `NOT_RUN`; full eight-port extraction remains guarded and unrun. |
| STM32 signal integrity | Official model and all pin mappings prepared; waveform cases remain `NOT_RUN` pending the I/O configuration and endpoint models. |
| 12 V output-copper DCIR | Native GUI solve completed for an ideal 12 V source and a 5 A load at configured uniform 100°C. Native-console readings give 11.92579977842 V load voltage, 74.200 mV drop (0.618335%), 14.840 mΩ loop resistance and 0.371 W total loss. Eight iterations reached 0.031674% power-loss delta against a 0.5% target. Raw tables remain remote; current-density/via review is pending. No electrical pass is claimed. |
| Whole-board DCIR, including Jetson | `NOT_RUN`; the completed output-copper case excludes the battery/wall inputs, connector, fuses, ideal-diode switches and converter behavior. Actual load envelopes and reviewed component paths are still required. |
| 3.3 V output-copper DCIR | Native GUI distributed 3 A case completed at uniform 100°C. Fourteen native-console terminal readings span 3.188624230878–3.280568817591 V; six passes reached 0.489550% power-loss delta against a 0.5% target. Source-return location and local current-density interpretation remain under review; no actual-load or thermal pass. |
| 5 V output-copper DCIR | Native GUI captured-branch case completed at uniform 100°C. Two native terminal readings are 4.999918485614 V and 4.99984912658 V; six passes reached 0.293599% against a 0.5% target. The approximately 0.028% source-current consistency residual prevents a precise tiny-loss claim. This does not establish a whole-board worst case. |
| AC rail impedance | `NOT_RUN`; source impedance, fitted decoupling models, excitations and a reviewed sweep are required. |
| Top/bottom E and H | Normalized diagnostic `n54b2b14c014e` completed by native GUI/log evidence, with three finite frequency datasets and four actual 100 MHz overlays. No numeric final adaptive error/pass history or solver-call return code was captured; no 3% convergence pass, actual-emissions or board-pass claim follows. |
| Power switching and functional safety | `NOT_RUN`; circuit/firmware models and separate verification are required. Routing extraction cannot validate these functions. |

## Power integrity priority and current assumptions

The current priority is to retrieve the raw DCIR tables, inspect current
density/return paths and 3.3 V source-location sensitivity, characterize
the remaining output rails, then build the upstream input and converter models.
**All operating voltages are not yet qualified.** The owner-confirmed working scope keeps motor,
motor-controller and steering-actuator power in the external harness; this
motherboard powers the Jetson, logic and sensors. See the owner-confirmed
[working scope](../motherboard-scope.json). The system
[power budget](../../../systems/budgets/power.csv) and
[power-rail ICD](../../../systems/icd/power-rails.md) still contain unresolved
load and acceptance inputs; no simulation replaces those decisions.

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

The completed E/H diagnostic applied **no operating rail-current excitation**.
It used a 1 V differential phasor on the PHY-TX copper network. A 5 A DCIR load
is not a 5 A ripple source at 25/100/200 MHz. Operating power-rail E/H fields
require the converter/load spectrum and return paths; no such powered-rail field
case has run. Remaining PI analyses and all-net active-data SI remain incomplete.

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

## Current guarded extraction modes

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
continuous-plane 72.15 Ω reference. Actual KETH impedance remains unknown.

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

## Hypothetical continuous-plane cross-section reference

[`estimate_keth_cross_section.py`](../../../tools/siwave/estimate_keth_cross_section.py)
produced [preliminary-keth-cross-section.json](preliminary-keth-cross-section.json)
with status **`PRELIM_ESTIMATE_NOT_SIWAVE`**. Its 72.15 Ω differential value is
only a hypothetical reference with a continuous ideal L2 ground plane, **not an
estimate of the actual KETH route impedance**.

The exported GND surfaces on `inner_layer1` and `inner_layer3` contain an explicit
hole spanning x = 12.46886–43.79214 mm and y = −192.63614–−184.0763619 mm. Sampled
KETH routing crosses that hole. The hypothetical model's continuous-reference
assumption is therefore not representative of those routed sections. **Actual
KETH impedance and its difference from 100 Ω are unknown** until a model includes
the real voids and return paths. The reference value is not proof of a 28% PCB
impedance error.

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

All **128 offline Python unit tests passed** through the Nx target: 58 native-script tests,
15 importer-adapter tests and 55 existing tests. Tests cover extraction modes,
selected-net guards, API binding, terminal readback, archive isolation and result
validation. Fixtures do not validate the
Ansys runtime or replace a licensed solve.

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
