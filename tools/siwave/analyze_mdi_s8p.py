"""Analyze the fresh four-channel/eight-balanced-port copper extraction offline.

Reuse reviewed Touchstone token/schema readers and the fresh native helper's
endpoint facts. Touchstone v1 matrices for5+ports are ROW-major, unlike s2p:
https://ibis.org/touchstone_ver2.0/touchstone_ver2_0.pdf#page=17
No threshold, impedance, passivity, timing or whole-Ethernet pass is inferred.
"""

from __future__ import annotations

import argparse
import cmath
import csv
import hashlib
import json
import math
import re
from pathlib import Path

import run_arc_siwave as existing
import siwave_prepare_fresh_mdi as preparation


class AuditError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise AuditError(message)


def expected_ports():
    helper = preparation.load_helper()
    ports = []
    for case, ends, prefix in helper["CASES"]:
        for index, (reference, positive, negative) in enumerate(ends):
            ports.append(
                {
                    "port": len(ports) + 1,
                    "name": "ARC_P%02d_%s_%d" % (len(ports) + 1, case, index + 1),
                    "case": case,
                    "positive": {"component": reference, "pin": positive, "net": prefix + "_P"},
                    "negative": {"component": reference, "pin": negative, "net": prefix + "_N"},
                }
            )
    require(len(ports) == 8, "Reviewed helper must define eight balanced ports")
    return ports


def validate_preparation(record):
    ports = expected_ports()
    require(record.get("source_sha256") == preparation.SOURCE_SHA256, "Native source hash differs")
    require(
        record.get("input_raw_sha256") == preparation.INPUT_RAW_SHA256, "Source ODB hash differs"
    )
    require(
        record.get("import_compat_sha256") == preparation.INPUT_COMPAT_SHA256,
        "Compatibility archive hash differs",
    )
    require(
        record.get("source_preserved") is True, "Pristine native source preservation unverified"
    )
    require(
        record.get("reference_impedance_ohm") == 100, "Expected100ohm balanced-port normalization"
    )
    require(
        record.get("normalization_is_measured_trace_impedance") is False,
        "Normalization scope absent",
    )
    actual = record.get("ports")
    require(isinstance(actual, list) and len(actual) == 8, "Expected eight ordered native ports")
    for expected, native in zip(ports, actual):
        require(
            native.get("name") == expected["name"] and native.get("case") == expected["case"],
            "Prepared port order/name/case differs",
        )
        for polarity in ("positive", "negative"):
            actual_end = native.get(polarity, {})
            require(
                all(actual_end.get(key) == value for key, value in expected[polarity].items()),
                "Prepared endpoint differs: " + expected["name"],
            )
            require(
                isinstance(actual_end.get("part"), str) and actual_end["part"].strip(),
                "Native part identity absent",
            )
        require(
            native.get("terminal_net_readback")
            == {"positive": expected["positive"]["net"], "negative": expected["negative"]["net"]},
            "Native port terminal readback differs",
        )
    return ports


def comment_port_order(text):
    # Native Ansys exports use ! Port[n] = name. Do not guess other comment
    # dialects or silently use file-matrix magnitudes to deduce port order.
    ports = {}
    for line in text.splitlines():
        match = re.fullmatch(r"\s*!\s*Port\[(\d+)\]\s*=\s*(\S+)\s*", line)
        if match:
            number, name = int(match[1]), match[2]
            require(number not in ports, "Duplicate exported port-name comment")
            ports[number] = name
    if not ports:
        return None
    require(set(ports) == set(range(1, 9)), "Incomplete exported port-name comments")
    return [ports[number] for number in range(1, 9)]


def read_network(path, record, verified_export_order=None):
    require(path.suffix.lower() == ".s8p", "Expected an .s8p file")
    original = path.read_bytes()
    try:
        text = original.decode("ascii")
    except UnicodeDecodeError as error:
        raise AuditError("Touchstone export must be ASCII") from error
    ports = validate_preparation(record)
    expected = [port["name"] for port in ports]
    commented = comment_port_order(text)
    if verified_export_order is not None:
        require(
            isinstance(verified_export_order, list) and verified_export_order == expected,
            "Verified exported port order differs",
        )
    require(
        commented is not None or verified_export_order is not None,
        "Export port order is unverified; provide native port-order readback or named comments",
    )
    if commented is not None:
        require(commented == expected, "Touchstone named-port order differs")
    # Existing reviewed native reader verifies complete finite200x(1+128)
    # records, reference100ohm, monotonically increasing1..200MHz grid.
    helper = preparation.load_helper()
    schema = helper["parse_touchstone"](text, 8)
    require(schema["data_format"] == "MA", "Expected the native MA export")
    try:
        reference, encoding, records = existing.read_s_parameters(path, 8)
    except (ValueError, existing.runner.WorkflowError) as error:
        raise AuditError("Invalid existing-parser Touchstone data: " + str(error)) from error
    require(reference == 100 and encoding == "ma", "Touchstone reference/encoding differs")
    frequencies, matrices = [], []
    for frequency, pairs in records:
        require(len(pairs) == 64, "Expected full8x8matrix")
        require(all(magnitude >= 0 for magnitude, _ in pairs), "Negative MA magnitude")
        matrix = [
            [
                cmath.rect(pairs[row * 8 + column][0], math.radians(pairs[row * 8 + column][1]))
                for column in range(8)
            ]
            for row in range(8)
        ]
        require(
            all(
                math.isfinite(value.real) and math.isfinite(value.imag)
                for row in matrix
                for value in row
            ),
            "Nonfinite complex conversion",
        )
        frequencies.append(frequency)
        matrices.append(matrix)
    require(path.read_bytes() == original, "Touchstone changed while being analyzed")
    return {
        "ports": ports,
        "frequencies_hz": frequencies,
        "matrices": matrices,
        "source_sha256": hashlib.sha256(original).hexdigest(),
        "source_bytes": len(original),
        "schema": schema,
        "port_order_evidence": "EXPORTED_NAMED_COMMENTS"
        if commented is not None
        else "CALLER_SUPPLIED_NATIVE_EXPORT_ORDER_READBACK",
    }


def magnitude_db(value):
    require(math.isfinite(value) and value >= 0, "Invalid derived magnitude")
    return 20 * math.log10(value) if value else None


def observation(network, destination, source):
    values = [abs(matrix[destination - 1][source - 1]) for matrix in network["matrices"]]
    gains = [magnitude_db(value) for value in values]
    finite = [
        (value, frequency)
        for value, frequency in zip(gains, network["frequencies_hz"])
        if value is not None
    ]
    low = min(range(len(values)), key=values.__getitem__)
    high = max(range(len(values)), key=values.__getitem__)
    return {
        "s_parameter": "S%d%d" % (destination, source),
        "destination_port": destination,
        "source_port": source,
        "minimum_magnitude": {
            "value": values[low],
            "frequency_hz": network["frequencies_hz"][low],
        },
        "maximum_magnitude": {
            "value": values[high],
            "frequency_hz": network["frequencies_hz"][high],
        },
        "finite_gain_db_min": min(finite)[0] if finite else None,
        "finite_gain_db_max": max(finite)[0] if finite else None,
        "finite_loss_db_min": -max(finite)[0] if finite else None,
        "finite_loss_db_max": -min(finite)[0] if finite else None,
        "zero_magnitude_samples": values.count(0),
        "zero_magnitude_convention": (
            "Gain is -infinity and loss +infinity; JSON uses null for those "
            "dB samples, never an invented plot floor."
        ),
    }


def analyze(network):
    ports = network["ports"]
    channels, partner = [], {}
    for index in range(0, 8, 2):
        first, second = ports[index], ports[index + 1]
        require(first["case"] == second["case"], "Channel endpoint pairing differs")
        a, b = first["port"], second["port"]
        partner[a], partner[b] = b, a
        channels.append(
            {
                "channel": first["case"],
                "end1": first,
                "end2": second,
                "forward_end1_to_end2": observation(network, b, a),
                "reverse_end2_to_end1": observation(network, a, b),
                "end1_reflection": observation(network, a, a),
                "end2_reflection": observation(network, b, b),
            }
        )
    cross = []
    for source in range(1, 9):
        for destination in range(1, 9):
            if destination in (source, partner[source]):
                continue
            item = observation(network, destination, source)
            item["source_endpoint"] = ports[source - 1]
            item["destination_endpoint"] = ports[destination - 1]
            cross.append(item)
    require(len(cross) == 48, "Expected48directed cross-channel transfers")
    reciprocal = max(
        abs(matrix[i][j] - matrix[j][i])
        for matrix in network["matrices"]
        for i in range(8)
        for j in range(i)
    )
    require(math.isfinite(reciprocal), "Nonfinite reciprocity difference")
    return {
        "schema_version": 1,
        "status": "NUMERIC_COPPER_NETWORK_ANALYZED_NOT_ELECTRICAL_ACCEPTANCE",
        "source_touchstone": {
            "sha256": network["source_sha256"],
            "size_bytes": network["source_bytes"],
        },
        "touchstone_schema": network["schema"],
        "port_order": ports,
        "port_order_evidence": network["port_order_evidence"],
        "data_order": "ROW_MAJOR_8PORT_Sij_IS_OUTPUT_i_FROM_INPUT_j",
        "touchstone_order_reference": (
            "https://ibis.org/touchstone_ver2.0/touchstone_ver2_0.pdf#page=17"
        ),
        "reference_impedance_ohm": 100.0,
        "reference_is_trace_impedance": False,
        "differential_trace_impedance_ohm": None,
        "channels": channels,
        "cross_channel_transfers": cross,
        "maximum_reciprocity_complex_residual": reciprocal,
        "thresholds_applied": False,
        "board_pass": False,
        "definitions": {
            "insertion_loss_db": "-20log10(abs(S_end2,end1)); reverse reported separately",
            "return_loss_db": "-20log10(abs(S_end,end))",
            "cross_coupling_db": "20log10(abs(S_destination,source)) for distinct channels",
            "terminations": (
                "All other balanced ports terminated in their 100 ohm reference impedances"
            ),
        },
        "limitations": [
            "Each S8P port is already a balanced P-to-N terminal pair. No single-ended-to-"
            "differential conversion is applied; common-mode behavior is not measured.",
            "100 ohm is the selected port normalization, not an extracted local trace "
            "differential impedance or 100 ohm routing verification.",
            "Four PCB copper segments share a coupled network; disabled PHY/transformer/"
            "ESD/passive/cable/IBIS behavior is not restored by postprocessing.",
            "DF0/reference dielectric and native geometry/material/convergence limitations "
            "remain; this is not actual link attenuation, BER, eye or timing acceptance.",
            "Return/cross-channel metrics use matched other ports, not actual controller "
            "or cable terminations. No acceptance threshold or passivity bound is fabricated.",
            "Native solve completion, source preservation, port ordering and convergence "
            "evidence must accompany the raw numerical export; finite data alone cannot "
            "prove those.",
        ],
    }


def write_csv(path, network):
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "frequency_hz",
                "destination_port",
                "source_port",
                "real",
                "imag",
                "magnitude",
                "gain_db",
                "loss_db",
                "zero_magnitude",
            ]
        )
        for frequency, matrix in zip(network["frequencies_hz"], network["matrices"]):
            for destination in range(8):
                for source in range(8):
                    value = matrix[destination][source]
                    magnitude = abs(value)
                    gain = magnitude_db(magnitude)
                    writer.writerow(
                        [
                            frequency,
                            destination + 1,
                            source + 1,
                            value.real,
                            value.imag,
                            magnitude,
                            gain,
                            -gain if gain is not None else None,
                            magnitude == 0,
                        ]
                    )


def plot_channels(prefix, network, result):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    mhz = [frequency / 1e6 for frequency in network["frequencies_hz"]]
    fig, axes = plt.subplots(4, 2, figsize=(12, 12), sharex=True, constrained_layout=True)
    for row, channel in enumerate(result["channels"]):
        for column, keys in enumerate(
            (
                ("forward_end1_to_end2", "reverse_end2_to_end1"),
                ("end1_reflection", "end2_reflection"),
            )
        ):
            for key in keys:
                item = channel[key]
                gain = [
                    magnitude_db(
                        abs(matrix[item["destination_port"] - 1][item["source_port"] - 1])
                    )
                    for matrix in network["matrices"]
                ]
                loss = [-value if value is not None else math.nan for value in gain]
                axes[row, column].plot(mhz, loss, label=item["s_parameter"], linewidth=1.3)
            axes[row, column].set_title(
                channel["channel"].replace("ethernet_", "").replace("_", " ")
            )
            axes[row, column].set_ylabel(
                "Insertion loss (dB)" if column == 0 else "Return loss (dB)"
            )
            axes[row, column].grid(alpha=0.25)
            axes[row, column].legend()
    for axis in axes[-1]:
        axis.set_xlabel("Frequency (MHz)")
    fig.suptitle(
        "Four balanced copper channels | 100 ohm port reference, not measured trace impedance\n"
        "All other ports matched; DF0/model limitations apply; no acceptance thresholds",
        fontsize=12,
    )
    for extension in ("png", "svg"):
        destination = Path(str(prefix) + "." + extension)
        require(not destination.exists(), "Refuse existing plot " + str(destination))
        fig.savefig(destination, dpi=180)
    plt.close(fig)
    peak = [[math.nan] * 8 for _ in range(8)]
    labels = [["--"] * 8 for _ in range(8)]
    for transfer in result["cross_channel_transfers"]:
        row, column = transfer["destination_port"] - 1, transfer["source_port"] - 1
        gain = transfer["finite_gain_db_max"]
        peak[row][column] = gain if gain is not None else math.nan
        labels[row][column] = "%.1f" % gain if gain is not None else "0"
    fig, axis = plt.subplots(figsize=(9, 8), constrained_layout=True)
    color = axis.imshow(peak, cmap="viridis", aspect="equal")
    fig.colorbar(color, ax=axis, label="Maximum 20 log10 |Sij| (dB) across 1–200 MHz")
    axis.set_xticks(range(8), range(1, 9))
    axis.set_yticks(range(8), range(1, 9))
    axis.set_xlabel("Source balanced port j (see endpoint mapping)")
    axis.set_ylabel("Destination balanced port i")
    axis.set_title(
        "Cross-channel coupling | 100 ohm matched other ports\n"
        "-- excludes reflections/through paths; 0 means exact zero magnitude, no dB floor"
    )
    for row in range(8):
        for column in range(8):
            axis.text(column, row, labels[row][column], ha="center", va="center", color="black")
    for extension in ("png", "svg"):
        destination = Path(str(prefix) + ".cross-coupling." + extension)
        require(not destination.exists(), "Refuse existing plot " + str(destination))
        fig.savefig(destination, dpi=180)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("touchstone", type=Path)
    parser.add_argument("preparation", type=Path)
    parser.add_argument(
        "--export-port-order",
        type=Path,
        help="JSON list of actual native export-order names if not present in S8P comments",
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--plot-prefix", type=Path)
    args = parser.parse_args()
    require(not args.output.exists(), "Refuse existing JSON report")
    if args.csv:
        require(not args.csv.exists(), "Refuse existing CSV")
    record = json.loads(args.preparation.read_text(encoding="utf-8-sig"))
    order = (
        json.loads(args.export_port_order.read_text(encoding="utf-8-sig"))
        if args.export_port_order
        else None
    )
    network = read_network(args.touchstone, record, order)
    result = analyze(network)
    result["source_touchstone"]["file"] = args.touchstone.name
    result["preparation_file"] = args.preparation.name
    result["preparation_sha256"] = hashlib.sha256(args.preparation.read_bytes()).hexdigest()
    if args.csv:
        write_csv(args.csv, network)
    if args.plot_prefix:
        plot_channels(args.plot_prefix, network, result)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print("Analyzed200 points,4 channels,48 directed cross-channel transfers. No electrical pass.")


if __name__ == "__main__":
    main()
