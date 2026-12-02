# ARC motherboard

**Owner-confirmed working scope, 2 December 2026:** this is one low-voltage/sync motherboard. A branch of the external battery harness feeds the board; the board still supplies the **12 V Jetson**, STM32, Ethernet PHY and sensors. Motors, motor controllers and servo/steering power stay on the separate heavy-wire harness. This PCB carries controller data and stop/reference signals; it has **no motor power distribution, precharge or braking resistor, motor-bus switch or steering power fuse**.

The [replacement workbench](finish-wiring.html) now includes inline pin diagrams and a [copyable replacement parts/footprint list](replacement-parts.txt). The confirmed compute target is future Orin NX40W mode plus carrier and peripherals; input fuse/TVS and startup ratings remain TBC.

The [sheet 04 supply wiring](page-04-supply.html) replaces the deleted sheet03 auxiliary feed while preserving the existing AP2112/reference/reset blocks.

Start with the [current scope and removal guide](sync-board-scope.html), [updated wiring workbench](finish-wiring.html) and [text removal checklist](schematic-removal-checklist.txt). The [scope record](motherboard-scope.json) stores the confirmed boundary and open interfaces. The native project has not been edited to apply these changes.

The existing four-pin ZX-XH2.54-4PZZ is **2 A rated**. Its known cable order is 1 GND, 2/3 NC, 4 raw 4S. The owner requests a higher-current connector in similar space because this branch also supplies the Jetson; replacement footprint/cable and branch fuse rating remain under review. Retain wall/battery ORing, the 12 V/5 V/3.3 V converters and their required protection.

A monitor inside this supply branch measures only Jetson/board/sensor current. It cannot measure motor/servo current or provide whole-pack fuel-gauge percentage while those loads bypass it. Whole-pack and cell telemetry need an external measurement/interface if required.

**Architecture reconciliation:** this owner scope differs from the recorded combined E-41/E-46 allocation in ADR-0042 and the stop/power contracts in systems/. Accepted decisions are unchanged; the external independent-stop/power-cut implementation and disconnected-pack case remain open. A harness splitter alone does not implement those functions. Historical motor-power worksheets below are archived references, not the current purchasing or wiring plan.

**Recorded system baseline, 2026-10-09 (allocation under review):** one PCB combines the power circuitry and sync MCU circuitry. The Jetson carrier remains a separate PCB in [orin-carrier](../orin-carrier/README.md). Owner: **Kunshpreet Baweja** (`kunshpreet`). ADR-0042 records this packaging direction; a later split into two PCBs remains possible after review.

This folder is the working location for the combined motherboard design. The [native Altium scaffold](altium/README.md) and [ARC-Motherboard project](altium/ARC-Motherboard.PrjPcb) contain draft schematic sections and an empty PCB placeholder. Circuit capture and layout remain unfinished; the separate future carrier's [provenance and conversion audit](../orin-carrier/README.md) remain available after its deferred reference CAD was removed.

**Current EasyEDA project, updated 2 December 2026:** download [ARC Motherboard.eprj2](<easyeda/ARC Motherboard.eprj2>) and open it in the EasyEDA Pro desktop client. On GitHub's file page, use **Download raw file**; the browser cannot edit this binary project. Keep the `.eprj2` extension. The project contains 15 schematic sheets and a PCB document; capture and layout remain unfinished. The upload snapshot omits an embedded local account password field while preserving the design tables and the original local working file.

Historical detailed references: [remaining wiring workbench](finish-wiring.html), [page 03 cost-reduction guide](page-03-cost-reduction.html), [pin-by-pin pages 03/04/05/14](wiring-03-04-05-14.html), [sheet 05 requirements and first wiring block](page-05-monitoring.html), [schematic review checklist](schematic-review-2026-12-02.txt), and [STM32 net map](STM32-net-map.txt) beside the editor. The [sheet-by-sheet capture guide](sync-mcu-easyeda-guide.md) records the working eight-angle/four-ToF and drive-UART scope and identifies differences from the recorded system interfaces. The older `.epro` template links are superseded by the current native project. EasyEDA and Altium are maintained separately.

The [personal browser reference](https://arc-motherboard-reference-regular030.brawnyarmadillo1.chatgpt.site) provides the viewable guides and a GitHub project download link. It requires the owner's ChatGPT sign-in. The GitHub project and guides live on `regular030/arc-docs`, branch `codex/feat/easyeda-motherboard`; this working upload does not change the club's main repository.

| Motherboard section | Scope | Design inputs |
| --- | --- | --- |
| Power — E-41 / E-46 | Battery/wall input, protected LV rails, switching, voltage/current and cell monitoring, e-stop circuitry and shutdown sequencing | [Power rails](../../systems/icd/power-rails.md), [electrical handoff §1](../../systems/handoff/electrical.md#1-power-board--e-stop-circuit-and-bus-clamp-board) |
| Sync — E-30 | STM32H723, Ethernet PHY, sensor interfaces, camera triggers/PPS, watchdog, classic command CAN, four 2 Mbit/s A50S UARTs and separate steering FD | [Electrical handoff §2](../../systems/handoff/electrical.md#2-sync-mcu-board), [controller UART](../../systems/icd/controller-telemetry.md) |
| Internal power/sync interface | Monitor buses, alerts, logic supplies and shutdown signals connect within this PCB; no stacking header in the current plan | [Logical signal contract](../../systems/icd/power-sync-stack.md) |
| Carrier connection | Compute supply, triggers/PPS, shutdown request and acknowledgement; Ethernet follows the recorded network plan | [Carrier/sync interface](../../systems/icd/carrier-sync.md) |

The four bought A50S controllers stay separate and send telemetry over four 2 Mbit/s UARTs under ADR-0034. UART firmware, pin/DMA assignment, references and protection still need qualification. The bus clamp’s placement remains open.

Grounding/isolation, power-stage parts and sizing remain **TBD for later review**. Combining the circuits does not remove noise, return-current, power-loss or independent-stop requirements. Board envelope, copper stack, connectors, pin map, layout and verification remain TBD. Refer to the [parts list](../../systems/bom/pcb-parts-selection.md) for candidates; the sync and power component sections belong to this same PCB and must not be counted as two boards.

Native Altium files live in `altium/`; its README records the template provenance, validation and placeholder geometry/stackup. Use Git LFS for large CAD binaries, preserve source attribution, and release fabrication outputs only after the [fab gate](../../systems/reviews/fab-gate.md).

The [proposed wiring diagram and conductor schedule](../../systems/bom/motherboard-wiring.md) organize connections for **ten angle, two IMU and five ToF boards**, all assembled in house under ADR-0045. All four wheel, four suspension and two front-knuckle angle locations remain selected. Our [custom remote sensor PCBs](../sensor-boards/README.md), including the [IMU](../sensor-boards/imu/README.md) and [corner-height](../sensor-boards/tof/README.md) designs, remain separate from the motherboard; their 2-layer layouts and connector details remain TBC. The **seventeen-run / 111-conductor sensor minimum TBC** excludes power, carrier and controller wiring. One motherboard is installed from v1.0 and one separate carrier from v1.1 (v1.0 uses the developer kit's carrier, ADR-0046), both assembled by JLC. The costing scenario shows two factory-populated boards per core design: one installed and one minimum-run surplus. Unused bare boards and core minimum-run surplus do not add a second installed sensor set.
