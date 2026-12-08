"""Build meeting figures from completed native evidence; never run a solver.

Run with Python plus matplotlib. Outputs remain a historical case review,
not qualification of the current 15:57 board export or of every signal net.
"""

import csv
import hashlib
import json
import math
import os
import shutil
import tarfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIM = HERE.parent
ROOT = SIM.parents[2]
os.environ.setdefault("MPLCONFIGDIR", str(SIM / "runs/matplotlib-cache"))
CURRENT_FIELD_RECORD = "power-field-10mm-current-2026-12-07.json"
FIELD_POWER_NETS = {"+12V", "GND", "LOGIC_3V3", "LOGIC_5V", "ETH_3V3A"}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rel(path):
    return path.relative_to(ROOT).as_posix()


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def checked_public_allowlist(names):
    """Keep the archive flat and limited to explicit public deliverable types."""
    suffixes = {".py", ".txt", ".csv", ".json", ".png", ".svg", ".pdf"}
    if len(names) != len(set(names)) or any(
        Path(name).name != name
        or "/" in name
        or "\\" in name
        or ":" in name
        or Path(name).suffix.lower() not in suffixes
        for name in names
    ):
        raise ValueError("Public bundle allowlist must contain unique flat safe filenames")
    return names


def validated_current_fields(fields, source_hash):
    if (
        fields.get("status") != "COMPLETED_CURRENT_10MM_NATIVE_EXPORTS_VERIFIED"
        or fields.get("source_raw_sha256") != source_hash
        or fields.get("source_preserved_at_preparation") is not True
        or fields.get("solver_completion_verified") is not True
        or fields.get("board_pass") is not False
        or fields.get("emissions_pass") is not False
        or fields.get("actual_ripple_or_device_load_claim") is not False
        or fields.get("frequency_hz") != 1000000
        or fields.get("observation_geometry", {}).get("all_six_offsets_verified_mm") != [10] * 6
        or fields.get("native_source_count") != {"voltage": 3, "current": 18}
        or not isinstance(fields.get("field_metrics", {}).get("row_count"), int)
        or fields["field_metrics"]["row_count"] <= 0
    ):
        raise ValueError("Current10mm native completion/source/geometry evidence differs")
    return fields


def validated_results(result, config):
    """Reject uncompleted, nonfinite, or mismatched result/config inputs."""
    if result["status"] != "SOLVED_COPPER_CHARACTERIZATION":
        raise ValueError("Combined output case has not completed")
    if not result["convergence_verified"] or result["board_pass"]:
        raise ValueError("Unexpected convergence/sign-off claim")
    if result["temperature_c"] != 100:
        raise ValueError("Expected the documented 100 C copper stress case")
    values = result["load_voltage_v"]
    if len(values) != 18 or result["native_load_voltage_count"] != 18:
        raise ValueError("Expected all 18 transcribed native load voltages")
    if any(not math.isfinite(x) for x in values.values()):
        raise ValueError("Nonfinite native voltage")
    loads = config["current_loads"]
    if len(loads) != 18 or any(x["actual_load_claim"] for x in loads):
        raise ValueError("Expected artificial/equivalent loads, not actual demand")
    expected = {"ARC_C_JETSON", "ARC_C_U29_IN", "ARC_C_5V_L01", "ARC_C_5V_L02"}
    expected.update("ARC_RAIL_L%02d" % i for i in range(1, 15))
    if set(values) != expected:
        raise ValueError("Unexpected native result names")
    return values, {item["id"]: item for item in loads}


def load_rows(result, config):
    values, loads = validated_results(result, config)
    mapping = [
        ("ARC_C_JETSON", "jetson_12v_5a", "Jetson connector"),
        ("ARC_C_U29_IN", "u29_nominal_input_equivalent", "3.3 V module input"),
    ]
    mapping += [("ARC_RAIL_L%02d" % i, "angle_%d" % i, "Angle %d" % i) for i in range(1, 9)]
    mapping += [("ARC_RAIL_L%02d" % (i + 8), "tof_%d" % i, "ToF %d" % i) for i in range(1, 5)]
    mapping += [
        ("ARC_RAIL_L13", "imu_cg", "IMU CG"),
        ("ARC_RAIL_L14", "imu_front", "IMU front"),
        ("ARC_C_5V_L01", "five_volt_led_branch", "LED equivalent"),
        ("ARC_C_5V_L02", "five_volt_feedback_branch", "Divider equivalent"),
    ]
    rows = []
    for native_name, load_id, label in mapping:
        item = loads[load_id]
        rail = item["source_rail"]
        fixture = result["source_fixtures"][rail]
        terminal = item["terminals"]
        rows.append(
            {
                "native_load_name": native_name,
                "label": label,
                "rail": rail,
                "declared_current_a": item["current_a"],
                "source_voltage_v": fixture["voltage_v"],
                "load_terminal_voltage_v": values[native_name],
                "source_minus_load_voltage_v": fixture["voltage_v"] - values[native_name],
                "load_positive_pin": terminal["positive"]["component"]
                + "."
                + terminal["positive"]["pin"],
                "load_negative_pin": terminal["negative"]["component"]
                + "."
                + terminal["negative"]["pin"],
                "source_positive_pin": fixture["positive"],
                "source_negative_pin": fixture["negative"],
                "temperature_c": result["temperature_c"],
                "stimulus_basis": item["stimulus_kind"],
                "actual_load_claim": False,
                "evidence_kind": "RECORDED_NATIVE_RESULT_TRANSCRIPTION_NOT_LOCAL_RAW_TABLE",
                "revision_scope": "EARLIER_OUTPUT_COPPER_SNAPSHOT_NOT_CURRENT_1557_EXPORT",
            }
        )
    return rows


def plot_voltages(rows, result):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {"font.size": 12, "axes.titlesize": 15, "axes.labelsize": 12, "svg.fonttype": "none"}
    )
    fig = plt.figure(figsize=(15, 9), facecolor="#f6f8fb")
    grid = fig.add_gridspec(2, 2, height_ratios=[1, 1.3], hspace=0.52, wspace=0.22)
    axes = [fig.add_subplot(grid[0, 0]), fig.add_subplot(grid[0, 1]), fig.add_subplot(grid[1, :])]
    for ax, rail, title in zip(
        axes,
        ["+12V", "LOGIC_5V", "LOGIC_3V3"],
        [
            "12 V: 5 A Jetson + 0.917 A module-input equivalent",
            "5 V: 2.700 mA captured branch equivalents",
            "3.3 V: 3 A divided equally across 14 sensor connectors",
        ],
    ):
        data = [row for row in rows if row["rail"] == rail]
        nominal = data[0]["source_voltage_v"]
        ys = [row["load_terminal_voltage_v"] for row in data]
        xs = list(range(len(data)))
        ax.set_facecolor("white")
        ax.axhline(
            nominal, color="#637185", linestyle="--", linewidth=1.5, label="Ideal source setting"
        )
        ax.vlines(xs, ys, nominal, color="#9ebbd7", linewidth=3)
        ax.scatter(xs, ys, s=70, color="#1264a3", zorder=3)
        for x, y in zip(xs, ys):
            ax.annotate(
                "%.6f V" % y,
                (x, y),
                xytext=(0, -19),
                textcoords="offset points",
                ha="center",
                fontsize=10,
            )
        ax.set_xticks(xs, [row["label"] for row in data])
        span = max(max(ys + [nominal]) - min(ys + [nominal]), 0.0003)
        ax.set_ylim(min(ys + [nominal]) - span * 0.45, max(ys + [nominal]) + span * 0.35)
        ax.set_xlim(-0.7, len(xs) - 0.3)
        ax.ticklabel_format(axis="y", style="plain", useOffset=False)
        ax.set_ylabel("Local load voltage (V); zoomed axis")
        ax.set_title(title, loc="left", pad=14)
        ax.grid(axis="y", alpha=0.2)
        ax.legend(loc="upper left", fontsize=10, frameon=False)
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle(
        "Completed DCIR: voltage at output load terminals",
        x=0.06,
        ha="left",
        y=0.985,
        fontsize=23,
        fontweight="bold",
        color="#16304e",
    )
    fig.text(
        0.06,
        0.935,
        "100 °C imposed copper stress • ideal output sources • "
        "shared physical ground • earlier board snapshot",
        fontsize=13,
        color="#43546b",
    )
    fig.text(
        0.06,
        0.055,
        "Artificial/equivalent load case, not measured worst-case demand. "
        "MCU/PHY operating loads and input power path are unqualified.\n"
        "5 V local readings include shared-ground/source-fixture offsets; "
        "no regulator overshoot or thermal prediction is implied.",
        fontsize=11,
        color="#43546b",
    )
    fig.subplots_adjust(top=0.86, bottom=0.15, left=0.075, right=0.97)
    fig.savefig(HERE / "completed-output-dcir-load-voltages.png", dpi=180)
    fig.savefig(HERE / "completed-output-dcir-load-voltages.svg")
    plt.close(fig)


def net_rows(raw, coverage_path, audit, result, mdi=None, pb12=None, pb13=None, nf10=None):
    with tarfile.open(raw) as archive:
        text = archive.extractfile("job/steps/pcb/eda/data").read().decode("utf-8")
    names = [line[4:].strip() for line in text.splitlines() if line.startswith("NET ")]
    if len(names) != 209 or len(set(names)) != 209:
        raise ValueError("Unexpected current ODB net census")
    with coverage_path.open(newline="", encoding="utf-8-sig") as stream:
        baseline = {row["net_name"]: row for row in csv.DictReader(stream)}
    if set(names) != set(baseline):
        raise ValueError("Old category census differs from current net set")
    if mdi is None:
        mdi = read_json(SIM / "fresh-mdi-eight-port-results-2026-12-07-1703.json")
    if pb12 is None:
        pb12 = read_json(SIM / "siwizard-pb12-damping-sweep-2026-12-07.json")
    if pb13 is None:
        pb13 = read_json(SIM / "siwizard-pb13-damping-sweep-2026-12-07.json")
    if nf10 is None:
        nf10 = read_json(SIM / CURRENT_FIELD_RECORD)
    validated_current_fields(nf10, audit["sources"]["current_odb"]["sha256"])
    if (
        mdi.get("status") != "NUMERIC_COPPER_NETWORK_ANALYZED_NOT_ELECTRICAL_ACCEPTANCE"
        or mdi.get("source_odb_sha256") != audit["sources"]["current_odb"]["sha256"]
        or mdi.get("source_preserved") is not True
        or mdi.get("board_pass") is not False
        or mdi.get("native_completion_evidence", {}).get("observed_native_solve_return_code") != 0
    ):
        raise ValueError("Fresh MDI completion/source evidence differs")
    if (
        pb12.get("status") != "ACTUAL_FRESH_PIN73_TRANSIENT_CHARACTERIZATION"
        or not pb12.get("route", "").startswith("U1.73/PB12")
        or pb12.get("board_pass") is not False
        or not all(
            pb12["cases"][case]["native_solver"]["simulation_succeeded"]
            for case in ("p73b", "p73r", "p73s", "p73t")
        )
    ):
        raise ValueError("Fresh PB12 completion/route evidence differs")
    if (
        pb13.get("status") != "ACTUAL_FRESH_PIN74_TRANSIENT_CHARACTERIZATION"
        or not pb13.get("route", "").startswith("U1.74/PB13 to U9.18")
        or pb13.get("board_pass") is not False
        or pb13.get("source_raw_odb_sha256") != audit["sources"]["current_odb"]["sha256"]
        or set(pb13.get("cases", {})) != {"p74b", "p74r", "p74s", "p74t"}
        or not all(
            pb13["cases"][case]["native_solver"]["simulation_succeeded"] is True
            and pb13["cases"][case]["native_solver"]["fit_passive"] is True
            and pb13["cases"][case]["native_solver"]["actual_maxstep_s"] == 5e-11
            and pb13["cases"][case]["stimulus_derivation"]["original_ui"] == "5ns"
            and pb13["cases"][case]["stimulus_derivation"]["derived_ui"] == "20ns"
            and pb13["cases"][case]["stimulus_derivation"]["ui_changed_in_new_netlist_only"]
            is True
            and pb13["cases"][case]["s2p_sha256"]
            == "df820817643d4d50c93705c5ad74fb667620f5370f0f43bc85a58d199f27b2f8"
            for case in ("p74b", "p74r", "p74s", "p74t")
        )
    ):
        raise ValueError("Fresh PB13 completion/route/stimulus evidence differs")
    mdi_nets = {
        endpoint[polarity]["net"]
        for endpoint in mdi["port_order"]
        for polarity in ("positive", "negative")
    }
    if len(mdi_nets) != 8:
        raise ValueError("Expected eight current MDI conductor names")
    dc12 = read_json(SIM / "fresh-output12-dcir-2026-12-07.json")
    if (
        dc12.get("status") != "COMPLETED_FRESH_OUTPUT12_COPPER_CHARACTERIZATION"
        or not dc12.get("native_convergence_verified")
        or dc12.get("source_odb_sha256") != audit["sources"]["current_odb"]["sha256"]
    ):
        raise ValueError("Fresh12V completion/source evidence differs")
    connectivity = {}
    for section in ("current_source_contact_audit", "changed_rmii_source_contact_audit"):
        for entry in audit[section]["nets"]:
            if entry["positive_contact_graph_component_count"] != 1:
                raise ValueError("Unexpected source contact graph")
            connectivity[entry["net"]] = (
                "SOURCE_AUDIT_ONE_POSITIVE_CONTACT_GROUP_NOT_NATIVE_SIGNOFF"
            )
    rails = {
        "+12V": (12, result["loads"]["jetson_a"] + result["loads"]["u29_input_a"]),
        "LOGIC_3V3": (3.3, result["loads"]["external_sensor_total_a"]),
        "LOGIC_5V": (5, result["loads"]["captured_5v_total_a"]),
    }
    output = []
    for net_id, name in enumerate(names):
        category = baseline[name]["analysis_category"]
        voltage, current, model = "TBD", "TBD", "TBD"
        historical = "NO_COMPLETED_SIMULATION_EVIDENCE_ASSIGNED"
        if name in rails:
            voltage, current = rails[name]
            model = "HISTORICAL_IDEAL_OUTPUT_VRM_AND_FIXED_CURRENT_EQUIVALENTS"
            historical = "COMPLETED_EARLIER_OUTPUT_DCIR_AND_1MHZ_POWER_FIELD_STRESS"
        elif name == "GND":
            voltage = 0
            model = "HISTORICAL_PHYSICAL_SHARED_RETURN_ONE_IDEAL_REFERENCE"
            historical = "COMPLETED_EARLIER_OUTPUT_DCIR_AND_1MHZ_POWER_FIELD_STRESS"
        elif name == "ETH_3V3A":
            model = "HISTORICAL_BEAD_RESISTOR_0.045_OHM_UNLOADED_BRANCH"
            historical = "EARLIER_OUTPUT_DCIR_BRANCH_HAD_NO_APPLIED_PHY_LOAD"
        elif name == "ETH_TXD0":
            model = "HISTORICAL_PG13_STM32_LAN8742_IBIS_NEW_PB12_NOT_VALIDATED_HERE"
            historical = "OLD_PG13_ROUTE_TRANSIENT_DIAGNOSTICS_ONLY"
        if name == "$NONE$":
            status = "UNCONNECTED_SENTINEL_DO_NOT_EXCITE"
            contact = "NOT_A_CONDUCTOR_GROUP"
        else:
            status = "NOT_RUN_OR_NOT_COMPLETED_FOR_CURRENT_REVISION_IN_THIS_BUNDLE"
            contact = connectivity.get(name, "NOT_VERIFIED_FOR_THIS_NET")
        scope = "TBD_UNLESS_EXPLICIT_HISTORICAL_CASE_NOT_REAL_DEMAND"
        current_load = "TBD"
        if name in ("+12V", "GND"):
            status = "COMPLETED_FRESH_OUTPUT12_COPPER_DCIR_NOT_SUPPLY_OR_INPUT_ACCEPTANCE"
            model = "FRESH_QH2_U7_IDEAL12V_SOURCE_DC1_5A_ONLY_U29_ABSENT"
            scope = "ACTUAL100C_OUTPUT_COPPER_ONLY_NO_INPUT_CONNECTOR_OR_ACTIVE_CONVERTER_MODEL"
            current_load = dc12["ideal_load_current_a"]
            contact = "CURRENT_NATIVE_OUTPUT_TOPOLOGY_GUARD_AND_DC_SOLUTION_NOT_DRC"
        elif name in mdi_nets:
            status = "COMPLETED_NATIVE_COUPLED_COPPER_EXTRACTION_NOT_ELECTRICAL_ACCEPTANCE"
            model = "FRESH_8_BALANCED_PORT_COPPER_NETWORK_100_OHM_REFERENCE_DF0"
            scope = "ACTUAL_1_TO_200_MHZ_EXTRACTION_NO_PHY_MAGNETICS_ESD_CABLE_IBIS_MODELS"
        elif name == "ETH_TXD0":
            status = "COMPLETED_FRESH_PIN73_0_33_47_68_OHM_NATIVE_TRANSIENT_DIAGNOSTICS"
            voltage = 3.3
            model = "FRESH_PB12_TYPICAL_STM32_LAN8742_IBIS_ALTERNATING_20NS_UI"
            scope = "ACTUAL_P73B_P73R_P73S_P73T_DIAGNOSTICS_NO_PVT_TIMING_OR_IO_PASS"
        elif name == "ETH_TXD1":
            status = "COMPLETED_FRESH_PIN74_0_33_47_68_OHM_NATIVE_TRANSIENT_DIAGNOSTICS"
            voltage = 3.3
            model = "FRESH_PB13_TYPICAL_STM32_LAN8742_IBIS_DERIVED_20NS_UI_ORIGINAL_5NS_PRESERVED"
            scope = "ACTUAL_P74B_P74R_P74S_P74T_DIAGNOSTICS_NO_PVT_TIMING_OR_IO_PASS"
        elif name in FIELD_POWER_NETS:
            status = "COMPLETED_CURRENT_10MM_POWER_FIELD_DIAGNOSTIC_NOT_DCIR_OR_EMC_ACCEPTANCE"
            model = "CURRENT_THREE_VRMS_18_CURRENTS_FULL_COPHASAL_1MHZ_DIAGNOSTIC"
            scope = "SELECTED_POWER_NETWORK_FIELD_ONLY_NO_REAL_RIPPLE_OR_OPERATING_RAIL_PASS"
        output.append(
            {
                "current_odb_net_id": net_id,
                "net_name": name,
                "native_name": "DUMMY" if name == "$NONE$" else name,
                "category": category,
                "category_basis": (
                    "OLDER_PLANNING_CLASSIFICATION_CURRENT_NET_SET_EXACTLY_RECONCILED"
                ),
                "known_nominal_voltage_v": voltage,
                "historical_applied_total_load_current_a": current,
                "current_case_applied_total_load_current_a": current_load,
                "model_or_stimulus": model,
                "source_connectivity_status": contact,
                "current_revision_simulation_status": status,
                "historical_evidence": historical,
                "stimulus_scope": scope,
                "current_10mm_near_field_status": (
                    "COMPLETED_ARTIFICIAL_PHASOR_FIELD_DIAGNOSTIC_NO_EMC_ACCEPTANCE"
                    if name in FIELD_POWER_NETS
                    else "NOT_SELECTED_FOR_THIS_FIELD_DIAGNOSTIC"
                ),
                "source": "CURRENT_1557_ODB_FRESH_MDI_PB12_PB13_NF10_AND_HISTORICAL_POWER",
                "missing_inputs": baseline[name]["missing_inputs"] or "TBD",
            }
        )
    return output


def main():
    result_path = SIM / "native-inspection-2026-12-07.json"
    config_path = SIM / "combined-output-dcir-case.json"
    audit_path = SIM / "updated-ethernet-route-audit-2026-12-07-1557.json"
    field_path = SIM / "power-field-stress-2026-12-07.json"
    nf10_path = SIM / CURRENT_FIELD_RECORD
    coverage_path = SIM / "net-labels/all-net-simulation-coverage.csv"
    raw = SIM / "input/odb++_pcb_2026-12-07.tgz"
    audit = read_json(audit_path)
    if digest(raw) != audit["sources"]["current_odb"]["sha256"]:
        raise ValueError("Current ODB changed since route audit")
    result = read_json(result_path)["power_integrity_priority"][
        "combined_output_shared_ground_dcir"
    ]
    config = read_json(config_path)
    current_fields = validated_current_fields(
        read_json(nf10_path), audit["sources"]["current_odb"]["sha256"]
    )
    rows = load_rows(result, config)
    write_csv(HERE / "dcir-load-voltages.csv", rows)
    plot_voltages(rows, result)
    census = net_rows(raw, coverage_path, audit, result)
    write_csv(HERE / "net-stimulus-status.csv", census)
    fields = read_json(field_path)
    if fields["status"] != "COMPLETED_NATIVE_EXPORTS_RETRIEVED":
        raise ValueError("Power-field native data is not completed/retrieved")
    copies = [
        "power-fields-1mhz-top-bottom-2026-12-07.png",
        "3v3-3a-dcir-load-voltages-2026-12-07.png",
    ]
    for name in copies:
        shutil.copyfile(SIM / "plots" / name, HERE / ("historical-" + name))
    fresh_files = [
        "fresh-mdi-eight-port-results-2026-12-07-1703.json",
        "fresh-mdi-eight-port-results-2026-12-07-1703.csv",
        "siwizard-pb12-baseline-2026-12-07.json",
        "siwizard-pb12-33ohm-comparison-2026-12-07.json",
        "siwizard-pb12-damping-sweep-2026-12-07.json",
        "siwizard-pb13-damping-sweep-2026-12-07.json",
        "siwizard-txd0-txd1-wide-comparison-2026-12-07.json",
        CURRENT_FIELD_RECORD,
        "fresh-output12-dcir-2026-12-07.json",
        "field-reference-examples-2026-12-07.json",
    ]
    fresh_plots = [
        "fresh-mdi-eight-port-2026-12-07-1703.png",
        "fresh-mdi-eight-port-2026-12-07-1703.cross-coupling.png",
        "fresh-mdi-meeting-summary-2026-12-07-1703.png",
        "fresh-mdi-meeting-summary-2026-12-07-1703.svg",
        "siwizard-pb12-baseline-vs-pin128-2026-12-07.png",
        "siwizard-pb12-33ohm-comparison-2026-12-07.png",
        "siwizard-pb12-damping-sweep-2026-12-07.png",
        "siwizard-pb13-damping-sweep-2026-12-07.png",
        "siwizard-pb13-damping-sweep-2026-12-07.svg",
        "siwizard-txd0-txd1-wide-comparison-2026-12-07.png",
        "siwizard-txd0-txd1-wide-comparison-2026-12-07.svg",
        "power-fields-10mm-current-2026-12-07.png",
        "power-fields-10mm-current-2026-12-07.svg",
        "fresh-output12-dcir-2026-12-07.png",
        "fresh-output12-dcir-2026-12-07.svg",
        "field-loop-pickup-example-2026-12-07.png",
        "field-loop-pickup-example-2026-12-07.svg",
    ]
    for name in fresh_files:
        shutil.copyfile(SIM / name, HERE / name)
    for name in fresh_plots:
        shutil.copyfile(SIM / "plots" / name, HERE / name)
    # Explicit public deliverables only. Never recurse into Google connector
    # responses, .draft, raw native models/IBIS files or private solver bundles.
    allowlist = (
        [
            "build_bundle.py",
            "test_build_bundle.py",
            "READ-ME.txt",
            "completed-output-dcir-load-voltages.png",
            "completed-output-dcir-load-voltages.svg",
            "dcir-load-voltages.csv",
            "net-stimulus-status.csv",
            "12v-rail-connector-review.json",
            "12v-rail-fix-list.txt",
            "current-12v-input-component-inventory.json",
            "ethernet-and-12v-actions.txt",
            "google-slides-delivery.json",
            "presenter-cheat-sheet.txt",
            "schematic-walkthrough-review-2026-12-07.json",
            "field-reference-presenter-notes.txt",
            "build_field_reference_figure.py",
            "arc-motherboard-meeting-2026-12-07.pdf",
            "arc-motherboard-10mm-fields-addendum-2026-12-07.pdf",
            "field-addendum-delivery.json",
            "build_field_addendum.py",
        ]
        + fresh_files
        + fresh_plots
        + ["historical-" + name for name in copies]
    )
    checked_public_allowlist(allowlist)
    if not all((HERE / n).is_file() for n in allowlist):
        raise ValueError("Missing or duplicate public bundle deliverable")
    inputs = [result_path, config_path, audit_path, field_path, coverage_path, raw]
    inputs += [SIM / name for name in fresh_files]
    provenance = {
        "status": "MEETING_REVIEW_BUNDLE_NOT_BOARD_SIGNOFF",
        "recorded_on": "2026-12-07",
        "all_net_simulation_claim": False,
        "board_pass": False,
        "current_source_net_count": len(census),
        "current_source_connectivity_audited_net_count": sum(
            row["source_connectivity_status"].startswith("SOURCE_AUDIT") for row in census
        ),
        "result_source_kind": (
            "RECORDED_NATIVE_TRANSCRIPTIONS_FOR_HISTORICAL_DCIR; "
            "PARSED_NATIVE_TABLES_AND_SIMLOG_FOR_FRESH_OUTPUT12; "
            "DOWNLOADED_NATIVE_COMPLEX_FIELD_DATA_FOR_POWER_PLOT; "
            "DOWNLOADED_FRESH_NATIVE_S8P_AND_PB12_PB13_WAVEFORM_EXPORTS; "
            "CURRENT_10MM_NATIVE_NFD_COORDINATES_AND_COMPLETION_VERIFIED"
        ),
        "combined_dcir": {
            "project": result["project"],
            "simulation_name": result["simulation_name"],
            "temperature_c": result["temperature_c"],
            "adaptive_passes": result["adaptive_passes"],
            "final_error_percent": result["adaptive_error_percent_by_pass"][-1],
            "voltage_count": len(rows),
            "source_revision": "EARLIER_OUTPUT_COPPER_SNAPSHOT",
        },
        "whole_input_path_status": "STOPPED_BEFORE_DCIR_SOLVE_AFTER_MATERIAL_PREPARATION",
        "current_1557_waveform_status": "FRESH_PB12_PB13_0_33_47_68_OHM_DIAGNOSTICS_COMPLETED",
        "current_1557_mdi_status": "ACTUAL_COUPLED_8PORT_COPPER_EXTRACTION_COMPLETED",
        "current_completed_signal_net_count": 10,
        "current_completed_output_power_net_count": 2,
        "current_completed_near_field_power_net_count": 5,
        "current_10mm_near_field_status": current_fields["status"],
        "current_10mm_actual_sigma": current_fields["actual_sigma"],
        "current_10mm_actual_adaptive_convergence": current_fields["actual_adaptive_convergence"],
        "current_10mm_full_numerical_validation": current_fields["full_numerical_validation"],
        "fresh_output12_status": "COMPLETED_5A_JETSON_ONLY_COPPER_CHARACTERIZATION",
        "current_not_run_signal_nets_remain": True,
        "inputs": [{"path": rel(path), "sha256": digest(path)} for path in inputs],
        "artifacts": [
            {"path": rel(path), "sha256": digest(path)}
            for path in sorted(HERE / name for name in allowlist)
        ],
        "limits": [
            "Historical DCIR voltages are native transcriptions; "
            "fresh12V values are independently parsed from downloaded native tables/log.",
            "Historical solved cases are not reruns of the current 15:57 export.",
            "100 C is an imposed copper stress, not predicted operating temperature.",
            "5 A Jetson and 3 A sensor loads characterize copper; "
            "actual complete worst-case device demand remains unallocated.",
            "Normal supply ratings and IBIS availability do not establish a stimulus "
            "or completed run for every net.",
            "Net classification reuses older planning labels only after exact 209-name "
            "reconciliation; old pin memberships are not copied.",
            "Source positive-contact graphs are separate from native topology checks "
            "and electrical performance.",
            "1 MHz fields use full supply/current phasor stress on an offset observation "
            "cuboid; no actual ripple or emissions pass.",
            "Only five explicitly selected power nets are assigned the current 10 mm field "
            "diagnostic. Automatically coupled auxiliary input nets are not excited-input "
            "or power-delivery qualification. Actual adjusted conductivity and final "
            "adaptive error remain unverified unless the current field record says otherwise.",
            "Exact header vendor listings conflict2A/3A; actual mating cable, fuse coordination "
            "and full futureNX power delivery remain unqualified.",
        ],
    }
    (HERE / "source-provenance.json").write_text(
        json.dumps(provenance, indent=2) + "\n", encoding="utf-8"
    )
    with zipfile.ZipFile(
        HERE / "arc-motherboard-verified-meeting-plots-2026-12-07.zip",
        "w",
        zipfile.ZIP_DEFLATED,
    ) as archive:
        for name in sorted(allowlist + ["source-provenance.json"]):
            archive.write(HERE / name, name)
    print(
        json.dumps(
            {
                "net_rows": len(census),
                "load_rows": len(rows),
                "directory": str(HERE),
                "board_pass": False,
            }
        )
    )


if __name__ == "__main__":
    main()
