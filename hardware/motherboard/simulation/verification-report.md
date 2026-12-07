# ARC motherboard SIwave verification

The managed Windows session blocked process startup at `Get-Date`. No run
directory was created in this session. The C: checkout, any existing local
run, the routed export on W:, the installed SIwave build and license, and
the ODB++ import remain unverified.

```text
exec_command failed: CreateProcess { message: "UnsupportedOperation(\"windows unelevated restricted-token sandbox cannot enforce split writable root sets directly; refusing to run unsandboxed\")" }
```

## Saved-board checks

Compared the case template against the tracked EasyEDA inventory at
`2e27f0e1d75c56a990a093ef2a724cfb7b19c199`. The saved inventory contains
208 named nets, 257 component records and 1,015 pads. The four Ethernet
cases match all 16 terminal pin assignments. The DCIR source and DC1 load
match all four terminal assignments. Each expected terminal triple occurs
once. The top-side LED and bottom-side test point both use the `3V3`
reference. Reconcile them by placement and pin bindings in CAD.

The saved stackup has six positive-thickness copper layers and five
positive-thickness dielectric layers. All five dielectric records have
zero stored Dk and Df. Obtain the fabricator's materials and fill data.
The template leaves the sweep unset and DCIR disabled.

## Analysis status

- **Solved** — None.
- **Failed during an attempted analysis** — None.
- **Skipped in this session**
  - `ethernet_phy_tx`, `ethernet_phy_rx`, `ethernet_cable_tx` and
    `ethernet_cable_rx` await a reconciled routed import, verified solver
    and license, confirmed stackup and selected sweep.
  - `jetson_12v_copper` also requires a traceable DC1 current and reviewed
    passive models.
  - AC rail impedance requires a supported desktop setup, source impedance,
    fitted decoupling and a selected sweep.
  - Top and bottom E and H require a supported desktop setup with documented
    excitation, terminations, frequency points and observation offsets.

## Next desktop evidence

From the C: checkout, review the latest existing run or launch
`tools/siwave/run_arc_siwave.ps1 -InspectOnly` from Windows PowerShell.
The inspection report now includes the tracked cases' imported endpoint
checks, even when no local configuration is present. The added Python
regression test awaits execution. Keep the run directory, configuration,
numeric exports and plots under the ignored simulation paths. Compare the
Ethernet exports and plots to the actual sweep and reference impedance.
Verify the DCIR terminal voltages and layer maps, the AC impedance export,
and the four field views if those analyses run.
