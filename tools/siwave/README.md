# SIwave automation

Python tooling for the saved motherboard and the university SIwave desktop.
Start with the [motherboard simulation instructions](../../hardware/motherboard/simulation/README.md).

| File | Purpose |
| --- | --- |
| `siwave_gui_reference.py` | Native SIwave 2026 R1 app-only preliminary Ethernet extraction and all-net connectivity inspection |
| `estimate_keth_cross_section.py` | Local preliminary quasi-TEM KETH cross-section estimate with mesh/domain checks; not a SIwave solve |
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

`siwave_gui_reference.py` is the deliberate exception: run it through **Tools →
Scripting → Run Script** in SIwave 2026 R1. It uses the native IronPython API,
without launching processes, a terminal, installers or an external SDK. Its
source path and stackup guards target the corrected 7 December inspection
project; review them before using another project. It works on an isolated
saved derivative and records all-net connectivity plus a preliminary shared
eight-port Ethernet copper network. See the motherboard instructions for the
lossless reference assumptions, output checks and current result. Revision
`7347776` ran in native SIwave and inspected 209 entries, then failed the
Ethernet connectivity guard before Save As, material assignment, ports or a
solver run. The four directly observed disjoint flags need native import
reconciliation; they do not by themselves prove PCB opens.

`estimate_keth_cross_section.py` is a separate local Python calculation. Its
[JSON result](../../hardware/motherboard/simulation/preliminary-keth-cross-section.json)
is explicitly `PRELIM_ESTIMATE_NOT_SIWAVE`: 72.15 Ω for the exported uniform
0.254 mm / 0.1524 mm top-layer geometry with an assumed continuous L2 ground
plane and reference Dk 4.1. It omits solder mask and losses and does not assess
fabrication acceptance or replace a routed-board solve.

The every-net coverage CSV and 144-pin STM32 IBIS mapping are preparation
artifacts, not simulation results. Drivers, loads and firmware behavior are not
inferred from net names.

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
