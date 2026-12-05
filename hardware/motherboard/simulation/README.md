# Motherboard SIwave workflow

This workflow runs on the **university Windows desktop with full SIwave 2026 R1
or R2**. The local Electronics Student installation does not include the SIwave
solver. The scripts and offline tests are implemented; **no electromagnetic
simulation has been run or passed yet**.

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
   `hardware/motherboard/simulation/input/`. Do not supply only Gerbers, a PDF,
   a schematic netlist, or the standalone `edb.def` file.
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

## Install and check the remote machine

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
and `siwave.exe`, such as `C:\Program Files\AnsysEM\v261\Win64` for an R1 install.
The doctor command checks installed files and dependencies; the license is checked
out only by actual Ansys operations. A successful doctor check is not a license test.

## Inspect the imported board first

Example using an EDB folder:

```powershell
python tools/siwave/run_siwave.py inspect --ansys-version 2026.1 --layout "hardware/motherboard/simulation/input/ARC.aedb" --output "hardware/motherboard/simulation/runs/inspect-01"
```

For ODB++, replace `ARC.aedb` with the complete `.zip` or `.tgz` export. IPC-2581
`.xml`/`.cvg` imports are also accepted. Imports always happen on a new copy.

Review `imported-layout.json`: it lists the actual Ansys net names, every component
pin's net, and the physical layers ordered by elevation. Compare it with the
saved [native inventory](native-layout-inventory.json). Conversion renames or pin
mismatches are errors to resolve, not names the script silently substitutes.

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
- For the optional DCIR case, enable it, enter the load's `current_a`, and review
  passive connections before setting `passive_models_reviewed` to `true`.

```powershell
python tools/siwave/run_siwave.py validate --config hardware/motherboard/simulation/motherboard.local.json
```

The unedited example intentionally fails validation. Do not set confirmation
flags just to get past the input checks. Stackup changes are applied to simulation
copies only, using distinct per-layer materials, then read back and checked.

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

- SYZ: `channel.s2p` for each supplied two-port case.
- DCIR: `dcir.htm`, voltage/current source data and via data.
- Both: logs, exact source hash, configured stackup, job settings and run status.

`status: solved` is written only after successful solver and report processes and
validation of numerical result files. `prepared` is not `solved`, and neither
means the board passed an electrical requirement. Investigate failures in
`solver.log`, `export.log` and `status.json`. The local machine has not exercised
the native solver/reporting runtime; the first licensed desktop run still needs
to verify the installed build's behavior.

Source exports are not modified. Inputs, local configuration, imported projects,
results and logs are ignored by Git until a deliberate reviewed release. No
automatic pull request, club-main update, license configuration or fabrication
approval is performed by these commands.

## Implementation references

- [Pinned PyEDB factory and backend selection](https://github.com/ansys/pyedb/blob/v0.88.0/src/pyedb/generic/design_types.py)
- [SIwave setup/source interfaces](https://github.com/ansys/pyedb/blob/v0.88.0/src/pyedb/dotnet/database/siwave.py)
- [Ansys SIwave import formats](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/SIwave/Content/ImportingProjects.htm)
- [EasyEDA saved-history format](https://github.com/easyeda/easyeda-client-cli/blob/main/easyeda-format.md)
