# ARC motherboard SIwave verification

Status recorded on **7 December 2026**. The native SIwave script inspected the
imported board, then stopped at its Ethernet connectivity guard before solver
launch. No SIwave electromagnetic solve or whole-board electrical pass has been
verified. A separate local cross-section estimate is reported below with its
scope and assumptions.

## Routed import and stackup correction

The committed
[ODB++ archive](input/odb++_pcb_2026-12-06.tgz), SHA-256
`bd2c39a058211d593118552b62e7ee7adea7e3c22aa106b147def4b591d585dd`,
was imported through the native SIwave translator on the university desktop.
The observed application is SIwave 2026 R1. An actual solver licence checkout
has not yet been demonstrated by a completed solve.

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
JLC reference Dk values with dielectric loss omitted. The native script is designed
to record those assumptions on a new derivative; the actual run stopped before
this step. This approval does not establish actual laminate loss, finished-board
impedance or real signal attenuation.

## Saved-board and model checks

The ODB++ coverage contains 208 physical named nets and the `$NONE$` unconnected
sentinel. The [coverage CSV](net-labels/all-net-simulation-coverage.csv) keeps all
209 entries visible with their pin identities, analysis classes and missing
inputs. Native inspection ran over all 209 entries. The raw summary has not been
retrieved, so no full disjoint/connected/unknown count is claimed here. Electrical
analysis rows remain `NOT_RUN`.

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
| All-net native connectivity | Native inspection ran for all 209 entries. Raw summary awaits retrieval; no aggregate connectivity counts claimed. Disjointness is not full DRC, clearance, shorts or timing sign-off. |
| Ethernet routing | Native execution stopped at the connectivity guard before Save As, materials, ports or solver launch. The intended shared eight-port extraction remains unrun; no Touchstone was produced. |
| STM32 signal integrity | Official model and all pin mappings prepared; waveform cases remain `NOT_RUN` pending the I/O configuration and endpoint models. |
| Whole-board DCIR, including Jetson | `NOT_RUN`; actual source/load currents and reviewed passive paths are required. No invented Jetson load is used. |
| AC rail impedance | `NOT_RUN`; source impedance, fitted decoupling models, excitations and a reviewed sweep are required. |
| Top/bottom E and H | `NOT_RUN`; driven spectra, terminations, frequencies and observation planes are required. |
| Power switching and functional safety | `NOT_RUN`; circuit/firmware models and separate verification are required. Routing extraction cannot validate these functions. |

## Native execution and unresolved connectivity

Script revision `7347776` ran inside SIwave 2026 R1 through **Tools → Scripting →
Run Script**. Its guard reported: `Critical Ethernet net is missing, disjoint or
unknown`. The failure occurred before Save As, material assignment, port creation
or solver launch. A solver licence checkout and native SYZ results remain
unverified. The original corrected inspection project was preserved.

A 28 KB `reference-summary.json` was observed in the remote GUI at:

```text
C:\Users\kunshpreetbaweja\arc\arc-docs\hardware\motherboard\simulation\runs\arc-prelim-reference-20261207T0611473411353Z\reference-summary.json
```

The raw JSON has not been retrieved. A separate
[GUI transcription](native-inspection-2026-12-07.json) records the observed native
error and direct API reads below; it is not the raw report.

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

Flag 1 means disjoint in SIwave. A separate ODB++ endpoint and drill graph did not
reproduce these splits. This discrepancy requires native import reconciliation;
it is not proof that the source PCB contains physical opens. Do not suppress the
guard, bridge nets or claim a routed solve while the discrepancy is unresolved.
The user stopped browser work; no further remote GUI work was performed.

## Separate local cross-section estimate

[`estimate_keth_cross_section.py`](../../../tools/siwave/estimate_keth_cross_section.py)
produced [preliminary-keth-cross-section.json](preliminary-keth-cross-section.json)
with status **`PRELIM_ESTIMATE_NOT_SIWAVE`**. The uniform top-layer odd-mode model
estimates **72.15 Ω differential** from the exported geometry:

| Input | Value |
| --- | --- |
| Trace width | 0.254 mm |
| Edge-to-edge gap | 0.1524 mm |
| Substrate height | 0.0993902 mm |
| Copper thickness | 0.0350012 mm |
| Reference dielectric constant | 4.1 |
| Return plane | Assumed continuous ideal L2 ground |
| Solder mask and losses | Omitted |

The expanded-domain result is 72.14923055466147 Ω. The last mesh refinement changed
impedance by 0.07308%; domain expansion changed it by 0.005232%. These quantify
numerical sensitivity, not model or manufacturing accuracy. Analytic parallel-
plate checks passed. The actual routed return plane has not been proven
continuous by this model. It omits solder mask, etch shape/tolerance, nearby
copper, meanders, pads, vias, ESD, magnetics, connectors, cable and frequency
dispersion. It does not apply to the inner-layer ETH routing. Fabrication
acceptance is `NOT_ASSESSED`; this calculation cannot determine link operation,
eye margin or board acceptance.

## Offline validation and next evidence

All **90 offline Python unit tests passed** locally, including 35 tests of the
native script's guards and export validation. Fixtures do not validate the
Ansys runtime or replace a licensed solve.

The independent cross-section tool also passed its uniform and layered analytic
plate checks. The native script, its tests and the cross-section tool pass the
repository's Ruff checks. The firmware board description remains a peripheral
configuration skeleton, so it cannot yet supply the pin directions, slew rates
and external loads needed for representative STM32 waveform cases.

Retrieve and review the raw native summary, then reconcile the four flagged nets
against SIwave's imported pads, copper, vias and geometry. Keep the source and
corrected inspection project unchanged. Only rerun the extraction after the
connectivity discrepancy is resolved; the current guard must remain enabled.
Keep raw projects, logs, numerical exports and plots under ignored `runs/` paths.
Update result status only from actual fresh output and its observed setup. The
CPython launcher remains an alternative when process startup is available.
