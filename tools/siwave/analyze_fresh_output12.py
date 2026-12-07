"""Verify retrieved fresh12V native DCIR tables/log and plot the actual result."""

import argparse
import csv
import hashlib
import json
import math
import re
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def table(path, title, name, required):
    lines = [line for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    require(lines[0] == title, "Unexpected native table title")
    rows = list(csv.DictReader(lines[1:], delimiter="\t"))
    require(
        len(rows) == 1 and rows[0].get("Source Name") == name,
        "Expected exactly the reviewed source/load",
    )
    result = {key: float(rows[0][key]) for key in required}
    require(all(math.isfinite(value) for value in result.values()), "Nonfinite native table")
    return result


def analyze(directory):
    prepared_path = directory / "fresh-output12-summary.json"
    p = json.loads(prepared_path.read_text(encoding="utf-8-sig"))
    require(
        p["status"] == "OUTPUT12_AND_MATERIALS_PREPARED_REQUIRES_GUI_DC_REVIEW"
        and p["source_preserved"]
        and p["original_pristine_source_preserved"],
        "Prepared case/source preservation differs",
    )
    require(
        p["source_sha256"] == "202ab97cb197e67f6575567d67aea4c8a000f2cea9d08466aa55e2f8c7a13314",
        "Current native source differs",
    )
    require(
        p["input_raw_sha256"]
        == "0e2dc43c90338ca04d2399c10538eb9e6928f913ef61ae4a39ded27dca2ee208",
        "Current ODB source differs",
    )
    source, loads = p["voltage_source"], p["current_loads"]
    require(
        len(loads) == 1 and source["magnitude"] == 12 and loads[0]["magnitude"] == 5,
        "Expected12V source and one5A load only",
    )
    require(loads[0]["parasitic_resistance_ohm"] == 50000000, "Sink parasitic R differs")
    for item, positive, negative in (
        (source, ("QH2", "5", "+12V"), ("U7", "1", "GND")),
        (loads[0], ("DC1", "1", "+12V"), ("DC1", "2", "GND")),
    ):
        for polarity, expected in (("positive", positive), ("negative", negative)):
            end = item[polarity]
            require(
                (end["reference"], end["pin"], end["net"]) == expected,
                "Source/load physical endpoint differs",
            )
    material = p["material_preparation"]
    require(
        not material["geometry_changed"]
        and not material["conductivity_or_conductor_material_setter_called"],
        "Prepared material scope differs",
    )
    current_path, voltage_path = (
        directory / "current-sources.csv",
        directory / "voltage-sources.csv",
    )
    current = table(
        current_path,
        "Current Sources",
        "ARC_OUT12_LOAD",
        ("Parallel R Current / A", "Voltage / V"),
    )
    voltage = table(
        voltage_path,
        "Voltage Sources",
        "ARC_OUT12_VRM",
        ("Current / A", "Series R Voltage / V", "Power Output / W"),
    )
    log_path = directory / "p.siwaveresults/0000_v/0000_v.simlog"
    log = log_path.read_text(encoding="utf-8-sig")
    require(
        re.search(r"DC simulation [\"\x27]v[\"\x27] completed", log),
        "Native DC completion marker absent",
    )
    errors = [
        (int(n), float(value))
        for n, value in re.findall(r"Iteration (\d+): Estimated global error = ([\d.E+-]+) %", log)
    ]
    converged = re.findall(r"Solution converged after (\d+) passes", log)
    require(
        errors
        and len(converged) == 1
        and int(converged[0]) == len(errors)
        and [n for n, _ in errors] == list(range(1, len(errors) + 1))
        and errors[-1][1] <= 0.5,
        "Native convergence evidence differs",
    )
    sigma = re.findall(
        r"Conductivity of copper has been changed to ([\d.E+-]+) S/m.*?"
        r"at ([\d.]+) deg C",
        log,
    )
    require(
        len(sigma) == 1 and float(sigma[0][1]) == 100 and float(sigma[0][0]) > 0,
        "Actual100C conductivity evidence absent",
    )
    loaded = current["Voltage / V"]
    drop = source["magnitude"] - loaded
    expected_parallel = loaded / loads[0]["parasitic_resistance_ohm"]
    require(
        abs(expected_parallel - current["Parallel R Current / A"]) < 1e-15,
        "Native parallel-current/voltage data inconsistent",
    )
    inputs = [prepared_path, current_path, voltage_path, log_path]
    return {
        "schema_version": 1,
        "recorded_on": "2026-12-07",
        "status": "COMPLETED_FRESH_OUTPUT12_COPPER_CHARACTERIZATION",
        "board_pass": False,
        "actual_load_claim": False,
        "source_revision": "Current15:57 export, not the earlier combined output case",
        "native_project": "runs/m5ead8b51a265/p.siw",
        "simulation_name": "v",
        "source_native_sha256": p["source_sha256"],
        "source_odb_sha256": p["input_raw_sha256"],
        "source_preserved_at_preparation": p["source_preserved"],
        "source_fixture": {
            "positive": "QH2.5",
            "negative": "U7.1",
            "negative_is_sole_ideal_reference": True,
        },
        "load_fixture": {
            "positive": "DC1.1",
            "negative": "DC1.2",
            "ground_uses_physical_copper": True,
        },
        "nominal_source_voltage_v": source["magnitude"],
        "ideal_load_current_a": loads[0]["magnitude"],
        "load_terminal_voltage_v": loaded,
        "nominal_to_load_drop_v": drop,
        "nominal_to_load_drop_mv": 1000 * drop,
        "nominal_to_load_drop_percent": 100 * drop / source["magnitude"],
        "effective_loop_resistance_ohm_at_nominal5a": drop / loads[0]["magnitude"],
        "current_source_parallel_resistance_ohm": loads[0]["parasitic_resistance_ohm"],
        "parallel_resistor_current_a": current["Parallel R Current / A"],
        "exported_vrm_current_a": voltage["Current / A"],
        "exported_vrm_series_resistor_voltage_v": voltage["Series R Voltage / V"],
        "exported_vrm_power_w": voltage["Power Output / W"],
        "source_minus_ideal_and_parallel_sink_current_a": voltage["Current / A"]
        - 5
        - current["Parallel R Current / A"],
        "native_completed_marker_verified": True,
        "native_convergence_verified": True,
        "adaptive_passes": len(errors),
        "adaptive_error_percent_by_pass": [v for _, v in errors],
        "final_error_percent": errors[-1][1],
        "requested_error_percent": 0.5,
        "actual_temperature_c_from_native_log": float(sigma[0][1]),
        "actual_copper_conductivity_s_per_m_from_native_log": float(sigma[0][0]),
        "mask_and_dummy_warnings": "Zero-thickness masks and DUMMY ignored, as in prepared model",
        "input_evidence": [
            {
                "file": f.name,
                "bytes": f.stat().st_size,
                "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
            }
            for f in inputs
        ],
        "limitations": [
            "One artificial5A Jetson-terminal copper load; "
            "U29 and other operating demand not included.",
            "100C is imposed copper stress, not a solved operating temperature.",
            "Input harness/header/fuses/ORing/shunt, jack/cable contacts "
            "and active switching regulator omitted.",
            "No whole-input/current-capacity/thermal/transient/fuse/connector "
            "or whole-board qualification.",
            "Nominal-to-load drop references the12V setting; "
            "exported source series drop is separately retained.",
            "Tiny exported current-balance residual is retained "
            "rather than forcing exact conservation.",
        ],
    }


def plot(result, prefix):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 13, "svg.fonttype": "none"})
    fig, axis = plt.subplots(figsize=(14, 5.5), facecolor="#f6f8fb")
    fig.subplots_adjust(left=0.09, right=0.66, top=0.72, bottom=0.25)
    source, load = result["nominal_source_voltage_v"], result["load_terminal_voltage_v"]
    axis.set_facecolor("white")
    axis.axhline(source, linestyle="--", color="#76849a", linewidth=1.5)
    axis.plot([0, 1], [source, load], color="#116ca5", linewidth=3, marker="o", markersize=10)
    axis.set_xticks(
        [0, 1], ["Regulator-output fixture\nQH2.5 / U7.1", "Jetson load fixture\nDC1.1 / DC1.2"]
    )
    axis.set_xlim(-0.3, 1.3)
    axis.set_ylim(load - 0.035, source + 0.025)
    axis.set_ylabel("Voltage (V); zoomed scale")
    axis.ticklabel_format(axis="y", style="plain", useOffset=False)
    axis.grid(axis="y", alpha=0.2)
    axis.spines[["top", "right"]].set_visible(False)
    for x, value in enumerate((source, load)):
        axis.annotate(
            "%.6f V" % value,
            (x, value),
            xytext=(0, 13),
            textcoords="offset points",
            ha="center",
            fontweight="bold",
        )
    fig.suptitle(
        "Fresh 12 V output-copper result",
        x=0.065,
        y=0.96,
        ha="left",
        fontsize=24,
        fontweight="bold",
        color="#16304e",
    )
    fig.text(
        0.065,
        0.86,
        "Current PCB export • 5 A artificial Jetson-only load • 100 °C imposed copper stress",
        fontsize=13,
        color="#43546b",
    )
    fig.text(
        0.72,
        0.64,
        "%.2f mV" % result["nominal_to_load_drop_mv"],
        fontsize=30,
        color="#116ca5",
        fontweight="bold",
    )
    fig.text(
        0.72,
        0.54,
        "nominal source-to-load drop\n%.4f%% of 12 V" % result["nominal_to_load_drop_percent"],
        color="#43546b",
    )
    fig.text(
        0.72,
        0.37,
        "%d adaptive passes\nFinal change: %.6f%%\nTarget: %.1f%%"
        % (
            result["adaptive_passes"],
            result["final_error_percent"],
            result["requested_error_percent"],
        ),
        fontsize=14,
        color="#43546b",
    )
    fig.text(
        0.065,
        0.06,
        "U29 and other loads are absent. Battery connector/input path, contacts "
        "and active converter are not qualified.\n"
        "This is an electrical copper characterization, "
        "not operating-temperature or whole-board acceptance.",
        fontsize=11,
        color="#43546b",
    )
    for extension in ("png", "svg"):
        target = Path(str(prefix) + "." + extension)
        require(not target.exists(), "Refuse existing figure")
        fig.savefig(target, dpi=180)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("plot_prefix", type=Path)
    args = parser.parse_args()
    require(not args.output.exists(), "Refuse existing result record")
    result = analyze(args.directory)
    result["plot"] = "plots/" + args.plot_prefix.name + ".png"
    result["analysis_helper"] = "../../../tools/siwave/analyze_fresh_output12.py"
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    plot(result, args.plot_prefix)
    print(
        "Fresh native12V result verified: %.11fV; %dpasses; %.6fpercent finalerror"
        % (
            result["load_terminal_voltage_v"],
            result["adaptive_passes"],
            result["final_error_percent"],
        )
    )


if __name__ == "__main__":
    main()
