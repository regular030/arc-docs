# ARC motherboard SIwave verification

Status recorded on **7 December 2026**. No electromagnetic solve, numerical
result or whole-board electrical pass has been verified. This record separates
the completed import and offline checks from the analyses that remain unrun.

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
JLC reference Dk values with dielectric loss omitted. The native script records
those assumptions on a new derivative. This approval does not establish actual
laminate loss, finished-board impedance or real signal attenuation.

## Saved-board and model checks

The ODB++ coverage contains 208 physical named nets and the `$NONE$` unconnected
sentinel. The [coverage CSV](net-labels/all-net-simulation-coverage.csv) keeps all
209 entries visible with their pin identities, analysis classes and missing
inputs. Every analysis row is `NOT_RUN`.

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
| All-net native connectivity | Script prepared; runtime inspection not yet verified. Disjointness is not full DRC, clearance, shorts or timing sign-off. |
| Ethernet routing | Native script prepared for one shared eight-balanced-port copper network, 1–200 MHz in 1 MHz steps. No solve/export verified. It omits transformer, PHY, ESD, cable and IBIS behavior. |
| STM32 signal integrity | Official model and all pin mappings prepared; waveform cases remain `NOT_RUN` pending the I/O configuration and endpoint models. |
| Whole-board DCIR, including Jetson | `NOT_RUN`; actual source/load currents and reviewed passive paths are required. No invented Jetson load is used. |
| AC rail impedance | `NOT_RUN`; source impedance, fitted decoupling models, excitations and a reviewed sweep are required. |
| Top/bottom E and H | `NOT_RUN`; driven spectra, terminations, frequencies and observation planes are required. |
| Power switching and functional safety | `NOT_RUN`; circuit/firmware models and separate verification are required. Routing extraction cannot validate these functions. |

The native script saves a timestamped derivative, checks the 16 endpoint
bindings and relevant net connectivity, assigns the approved reference material
model, disables imported passive behavior only in the derivative, and requests a
native SYZ solve. It accepts success only after a fresh, finite 200-point `.s8p`
export is validated. A completed extraction would remain a preliminary routing
result; `board_pass` is always false and unrun classes remain `NOT_RUN`.

## Offline validation and next evidence

All **90 offline Python unit tests passed** locally, including 35 tests of the
native script's guards and export validation. Fixtures do not validate the
Ansys runtime or replace a licensed solve.

Run [`siwave_gui_reference.py`](../../../tools/siwave/siwave_gui_reference.py)
through SIwave **Tools → Scripting → Run Script** with the corrected inspection
project open. Its source path is fixed to the file above. Review the actual
`reference-summary.json`, native messages, port order and fresh Touchstone output
before updating any result status. Retain raw projects, logs, exports and plots
in the ignored `runs/` directory; commit only a concise evidence-backed report.
The CPython launcher remains an alternative when process startup is available.
