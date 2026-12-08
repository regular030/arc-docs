# SIwave automation

Python tooling for the saved motherboard and the university SIwave desktop.
Start with the [motherboard simulation instructions](../../hardware/motherboard/simulation/README.md).

| File | Purpose |
| --- | --- |
| `siwave_gui_reference.py` | Native all-net inspection; guarded PHY-TX two-port default or explicit full eight-port preliminary extraction |
| `siwave_gui_nearfield.py` | Prepare a separate normalized PHY-TX E/H diagnostic; stop for native GUI review before solving |
| `siwave_gui_dcir.py` | Prepare an isolated 12 V / 5 A output-copper DCIR characterization; stop for solver-setting review |
| `siwave_gui_rail_cases.py` | Prepare a selected 3.3 V / 5 V copper characterization from guarded embedded endpoint facts; stop before solving |
| `siwave_gui_source_sensitivity.py` | Compare regulator-terminal excitation with the capacitor-terminal 3.3 V baseline; prepare a new case without solving |
| `siwave_gui_combined_outputs.py` | Prepare simultaneous output-rail sources and loads with shared physical GND; input/harness and unallocated loads remain unqualified |
| `siwave_gui_power_field_reference.py` | Prepare a separate1MHz regulated-output full-load AC-phasor stress reference; not actual converter ripple, all-input or EMI qualification; stop for GUI review |
| `siwave_gui_fresh_input_path.py` | Prepare the pinned fresh-import battery-input reference in a new derivative; verify models and stop before solving |
| `siwave_gui_input_materials.py` | Correct only dielectric/filler assignments on a new prepared-input derivative; preserve copper and stop before DCIR |
| `aedt_run_refinement_case.py` | Run an already-open, hash-pinned old-route RMII netlist in native AEDT; export passive-fit 50 ps diagnostics |
| `analyze_siwizard_refinements.py` | Verify native waveform, circuit and log identities; compare the 100/50 ps baseline with an ideal 33 ohm candidate |
| `siwave_prepare_pb12_siwizard.py` | Guard the updated 15:57 export and U1.73 TXD0 endpoint; preserve imported passives and prepare a new native SI copy without solving |
| `aedt_run_pb12_case.py` | Verify the fresh pin73 circuit and run isolated 0/33/47/68 ohm native transient diagnostics; preserve originals and export actual receiver/driver data |
| `analyze_pb12_siwizard.py` | Verify fresh circuit, package, native log and CSV identities; compare the completed damping candidates without selecting a PCB value |
| `analyze_rmii_s18p.py` | Verify the coupled 18-port channel and embedded clock/receive resistors; distinguish network diagnostics from trace impedance |
| `aedt_run_rmii18_case.py` | Run a guarded fresh 18-port, nine-path typical IBIS diagnostic in native AEDT, preserving sources and exporting 400 ns pad/control data |
| `aedt_prepare_rmii18_management.py` | Prepare the explicit 800 ns, 23-pad management-resistor diagnostic using the byte-pinned base runner |
| `aedt_prepare_rmii18_mdio_reverse.py` | Prepare a separate active PHY-to-MCU MDIO direction; does not model turnaround or idle bias |
| `analyze_rmii18_case.py` | Verify actual baseline/47/68-ohm native circuit, model, log and waveform exports; retain strict 400 ns/21-pad identities |
| `analyze_rmii18_management.py` | Verify only the reviewed 800 ns/23-pad management and reverse profiles, with native units and model-scope checks |
| `draw_ethernet_next_wiring.py` | Draw the proposed nine-path wiring and parts guide with unchanged net names; does not modify CAD or select final values |
| `siwave_prepare_fresh_mdi.py` | Prepare four balanced Ethernet copper segments as a coupled eight-port network on the pinned current board; stop before solving |
| `analyze_mdi_s8p.py` | Parse native row-major eight-port exports and verified port order; report insertion/return loss and cross-channel coupling, not trace impedance or full-link acceptance |
| `siwave_prepare_rmii_batch.py` | Preserve imported series parts and prepare the thirteen physical nets for nine logical RMII/management signals; stop before manual SIwizard model review |
| `siwave_gui_fresh_1557_input_path.py` | Prepare a source-preserving current-board input-delivery reference and preliminary material derivative; stop before DCIR review/solve |
| `siwave_gui_fresh_1557_output12.py` | Prepare a separate current-board 12 V/5 A output-copper case with guarded material assignments; not an active converter simulation |
| `analyze_fresh_output12.py` | Verify actual native source/load tables and completed convergence log; publish the fresh Jetson-only output-copper result and plot |
| `qualify_odb_20261207_1557.py` | Create and verify separately named simulation import copies for the pinned 15:57 CAD/ODB pair; leave originals unchanged |
| `plot_power_nearfields.py` | Validate native AND/NFD exports and plot actual top/bottom E/H samples with board-location context; does not launch a solver |
| `normalize_odb_for_ansys.py` | Create an isolated nonstandard Ansys copper-unit import comparison and member-hash manifest; never fabrication input |
| `restore_odb_fill_net_membership.py` | Restore three source-qualified orphan TOP-surface EDA net associations in a separate pinned07 simulation copy; preserve all copper bytes and original inputs |
| `audit_ethernet_contacts.py` | Reproduce the eight-net source copper-contact audit; does not validate the translated SIwave model |
| `estimate_keth_cross_section.py` | Hypothetical continuous-plane cross-section reference with mesh/domain checks; actual KETH impedance remains unknown |
| `test_siwave_gui_reference.py` | Offline native-API fixtures and result-validation regression tests |
| `run_arc_siwave.ps1` | Windows entry point for preflight, inspection, validation, solves and reports |
| `run_arc_siwave.py` | Launcher orchestration, inventory comparison and Ethernet plots |
| `run_siwave.py` | Check the installation, inspect imported nets/pins/layers, prepare isolated jobs, run SIwave and verify exported results |
| `easyeda_inventory.py` | Read the active saved EasyEDA history and list actual nets, component pins and physical layers without modifying the project |
| `snapshot_project.py` | Make a verified publishing copy with the cached account-password field cleared; preserve the local working project |
| `requirements-ansys.txt` | Pinned optional Ansys adapter for the full Windows 2026 R1/R2 installation |
| `requirements-inventory.txt` | Optional reader dependency for encrypted EasyEDA SQLite histories |

The launcher and inventory commands are ordinary CPython scripts. Do not run
`run_siwave.py` inside the SIwave IronPython console. It creates its own small
reporting script for that console.

`plot_power_nearfields.py` runs in CPython after the native field exports have
been retrieved. It checks frequency, sample identities and finite complex field
components, then produces a scientific plot from those samples. The plot is not
a native GUI screenshot, and it does not infer an RMS/peak convention or a board
acceptance result.

The `siwave_gui_*.py` preparers use native SIwave IronPython. In particular, run
`siwave_gui_reference.py` through **Tools →
Scripting → Run Script** in SIwave 2026 R1. It uses the native IronPython API,
without launching processes, a terminal, installers or an external SDK. Its
source path and stackup guards accept only the original corrected inspection
project or the reviewed fresh compatibility import. Review the guards before
using another project. It inspects all nets and works on an isolated saved
derivative. `RUN_MODE = "phy_tx_only"` is the native entry-point default: two
balanced ports on ETH_TX_P/N, with selected-net disjointness, `DUMMY` membership,
endpoint identity and port-terminal readback checks. Other Ethernet cases remain
`NOT_RUN`. Explicit `RUN_MODE = "all_ethernet"` requests the shared eight-port
network and retains its strict eight-conductor guard. See the motherboard instructions for the
lossless reference assumptions, output checks and current result. Revision
`7347776` ran in native SIwave and inspected 209 entries, then failed the
Ethernet connectivity guard before Save As, material assignment, ports or a
solver run. The raw native summary was read inside SIwave: 111 `NOT_DISJOINT`,
98 `DISJOINT` and 0 `UNKNOWN`. The native list contains `DUMMY`, not literal
`$NONE$`; its unassigned membership matches the source after the documented
duplicate-pad normalization. Diagnostics were
saved to a separate `.siw`/`.anf` copy, preserving the corrected source. The four
Ethernet disjoint flags still need import reconciliation and do not by themselves
prove physical PCB opens. Native endpoint-output binding now uses plain Python
lists, which were observed to work; CLR `StrongBox` output references were not
compatible with these native calls in this installation. `ScrGetPinsOnPart`
still fails, so endpoint confirmation uses wildcard and exact-part queries
through the same `ScrGetPinsOnNet` API rather than claiming an independent
part-level check. Created port terminal nets are read back separately using
`System.Text.StringBuilder`, unlike pin-array outputs, which use Python lists.
The script has separate output factories for these API argument types.

The fresh-input and material-only preparers are pinned to the reviewed 7 December
import and prepared project. They create separate derivatives, retain source
hashes and stop before solving. A successful material-preparation result is not
a completed DCIR run. Check its saved status and active project before any
further invocation; re-running the material helper on its derivative correctly
fails the source-identity guard. Do not relax these guards to accept a new PCB.

`aedt_run_refinement_case.py` belongs in the native **Electronics Desktop**
IronPython console, where `oDesktop` is supplied. It does not open projects or
edit circuits. The caller must first import the reviewed `t04q.sp` or `t04r.sp`,
load the helper and call `run_case(oDesktop, config)` with the pinned file hashes
and a new output directory. Only those two old U1.128-to-U9.17 cases are accepted.
The completed [comparison](../../hardware/motherboard/simulation/siwizard-t04-refinement-comparison-2026-12-07.json)
is an ideal damping diagnostic on the old U1.128 route. The 15:57 export now
contains PB12/U1.73 and requires its own extraction and endpoint/model checks.
The analysis helper runs separately in CPython
against the downloaded native exports; it does not launch Ansys.

`siwave_prepare_pb12_siwizard.py` accepts the specifically qualified new source
and import archive through a runtime configuration. It preserves all 192 native
imported RLC entries, guards TXD0 U1.73/U9.17 and TXD1 U1.74/U9.18, and assigns
the approved reference materials, a 20°C temperature request and native resource
settings only in a new copy. It does not match IBIS components, configure
SIwizard, reuse the old S-parameters or launch a solver. Read the saved preparation
report, then verify the new generated driver uses physical pin 73 and its package
parasitics. Ethernet MDI pins in the available LAN8742 IBIS file are clamp-only
inputs; this is not an analog Ethernet transmitter or complete link model.

`estimate_keth_cross_section.py` is a separate local Python calculation. Its
[JSON result](../../hardware/motherboard/simulation/preliminary-keth-cross-section.json)
is `PRELIM_ESTIMATE_NOT_SIWAVE`. The 72.15 Ω value is a **hypothetical continuous-
plane reference**, using the KETH width/gap and reference Dk 4.1. Export inspection
found explicit GND holes beneath sampled KETH routing, so the model does not
estimate actual KETH impedance or prove a 28% error. Actual impedance is unknown
until a solve includes the actual voids and return paths. Solder mask and losses
are omitted; fabrication acceptance remains unassessed.

`normalize_odb_for_ansys.py` preserves the standards-correct source and creates
a **nonstandard Ansys-import-only** derivative plus an archive-member hash
manifest. The reviewed
[derivative](../../hardware/motherboard/simulation/input/odb++_pcb_2026-12-06.ansys-copper-mm-compat.tgz)
and [creation manifest](../../hardware/motherboard/simulation/input/odb++_pcb_2026-12-06.ansys-copper-mm-compat.manifest.json)
are committed under narrow ignore exceptions; other working inputs remain
ignored. It scales only six reviewed copper attribute
values; no routes, pads, holes, components, netlists, dielectrics or materials
change. Run `python tools/siwave/normalize_odb_for_ansys.py` from the repo root on
a machine with Python process access. Existing output and manifest paths are
rejected; use fresh `--output` and `--manifest` paths for another comparison.
Never send the derivative for fabrication. See the
[native comparison record](../../hardware/motherboard/simulation/native-inspection-2026-12-07.json)
for provenance and observed outcome: a fresh import had the correct raw copper
thicknesses before any GUI resizing, but all eight Ethernet flags were unchanged.
The fresh inventory retained 209 entries, 98 disjoint and 111 not disjoint,
including one `DUMMY` unassigned group. The manifest records creation-time state;
the later import outcome belongs to the separate native inspection record.
No electrical solve was run during that import comparison. Later revision
`4f3915d` passed the PHY-TX setup guards, disabled all 192 imported RLC elements
and verified assigned materials, then failed a terminal-output binding call.
Both ports were subsequently verified with `StringBuilder` outputs in a new
manual derivative, with exactly two active ports and no active RLC. The sweep
was saved. That solver call returned native `Int16` code 64 with a File System
Error warning about Windows' 260-character path limit. The old report is
preserved as `FAILED_WINDOWS_PATH_LENGTH`. The short-path `tx` call from
`runs/t0740a/p.siw` then returned 61: its zero-thickness mask dielectric
placeholders still had imported Dk=0. Both placeholders were assigned existing
AIR Dk=1/Df=0 and verified at unchanged zero thickness. Native warnings say those
layers are ignored; physical solder mask is still omitted.

The `txa` continuation on that isolated short-path project completed with native
return 0 and export return 0. Its ordered ports matched the two intended PHY-TX
ports. `runs/t0740a/txa.s2p` was validated as two ports, 200 finite MA records,
1–200 MHz at 1 MHz spacing and 100 Ω normalization. The original source project
hash remained unchanged. Remote `air-summary.json` records
`SOLVED_PRELIMINARY_REFERENCE_NETWORK`; the other three Ethernet cases remain
`NOT_RUN`.

This was a native-console continuation of an isolated `4f3915d` preparation,
not a fresh end-to-end run of the latest script. The raw report and data remain
remote pending retrieval. It is a copper-only reference Dk/Df=0 result, with
physical mask, active devices, transformer, ESD, cable and IBIS behavior omitted;
it is not board acceptance or an actual KETH impedance result.
The script's placeholder-only AIR correction is committed in
[575f998](https://github.com/regular030/arc-docs/commit/575f998de6a160580f63d8197fa1e36836096cf6).

The current script uses short unique `runs/r<12hex>/p.siw` paths and simulation
names `tx`/`eth`. Before model mutation it checks the result-prefix length plus a
128-character generated-suffix allowance against 259 usable legacy-path
characters, and rejects existing output folders. Historical long-path results
are preserved; new automatic runs use the short names.

The every-net coverage CSV and 144-pin STM32 IBIS mapping are preparation
artifacts, not simulation results. Drivers, loads and firmware behavior are not
inferred from net names.

`siwave_gui_nearfield.py` also runs inside native SIwave, using the completed
`runs/t0740a/p.siw` as its guarded source. It creates a new derivative, deactivates
the SYZ ports and adds an ideal 1 V differential source and a 100 Ω load. It
prepares 25/100/200 MHz fields on a cuboid offset 5 mm from the design. Before
launch, confirm project-defined sources, select **Manual Maximum Edge Length →
2 mm**, and record the actual adaptive settings. The numeric spacing setter
alone did not select that radio button in the observed GUI.

The reviewed native GUI continuation completed in `runs/n54b2b14c014e/p.siw`.
All three exported NFD files had matching frequency headers and 29,510 finite
records each; the source file hash remained unchanged. Actual top/bottom
observation-surface screenshots at 100 MHz and the numerical summary are in the
[verification report](../../hardware/motherboard/simulation/verification-report.md).
Final adaptive error/pass history was not reported in the inspected log, so
achievement of the configured 3% tolerance is not independently verified. These
are normalized copper diagnostics, not actual PHY/car emissions or board acceptance.

Offline tests, from the repository root:

```powershell
python -m unittest discover -s tools/siwave -p "test_*.py"
```

Or use `npx nx test siwave` in an environment where `python` points to a working
Python installation. Tests exercise configuration, real saved-file parsing,
input protection and solver-result checks with synthetic fixtures. They do not
replace a licensed electromagnetic solve.

No solver target is run or cached by CI. Raw input exports, solver projects,
results and logs stay under the ignored motherboard simulation working folders.

## Native project publishing

The EasyEDA project is a SQLite database with account metadata. Do not use
`git add -A` to publish the native file or its recovery directories. Make a new
snapshot first:

```powershell
python tools/siwave/snapshot_project.py SOURCE.eprj2 NEW_COPY.eprj2 --manifest manifest.json
```

The snapshot verifier checks every table and the schema, excluding only
`users.password` from the retained-data comparison, and runs SQLite integrity
checks. It also removes freed credential pages. The `--allow-metadata-placeholder`
exception is deliberately narrow: it is only accepted when the same ordinary
placeholder is present in the username, nickname and an existing design attribute
key. The manifest records that exception; it is not a general secret scanner.

The published snapshot and local working database can therefore have different
binary hashes while retaining identical design records. Regenerate the public
inventory from the sanitized snapshot so its source hash matches the published file.
