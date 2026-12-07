"""Read-only SIwizard output inventory and explicitly selected waveform metrics.

Generated circuit syntax has not yet been observed for this run. Text matches
are evidence locations, never proof of pin binding, receiver mode or package
inclusion. CSV columns and units must be supplied explicitly; this tool does
not interpret proprietary AEDT/Nexxim databases or claim electrical acceptance.
"""

import argparse
import csv
import hashlib
import io
import json
import math
import re
import statistics
from pathlib import Path

TIME_UNITS = {"s": 1.0, "ms": 1e-3, "us": 1e-6, "ns": 1e-9, "ps": 1e-12}
VOLTAGE_UNITS = {"V": 1.0, "mV": 1e-3}
MODEL_TOKENS = (
    "io8_ft_hs_3v3",
    "diosh8_pupd_3vo_3p3i",
    "stm32h723_730_733_lqfp144",
    "lan8742i",
    "InputBuffer",
    "Input Buffer",
    "buffer_mode",
    "pkg_selector",
    "pin_name",
)
TEXT_FORMATS = {".cir", ".sp", ".spice", ".net", ".ckt", ".sph", ".scs", ".aedt"}
INVENTORY_FORMATS = TEXT_FORMATS | {".log", ".simlog", ".csv", ".s2p", ".s4p", ".json"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def file_identity(path):
    before = path.stat()
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    after = path.stat()
    require(
        (before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns),
        "File changed while inspecting it; wait for the writer and retry",
    )
    return {"bytes": after.st_size, "sha256": digest.hexdigest()}


def literal_time(value):
    match = re.fullmatch(
        r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)"
        r"(s|sec|ms|us|ns|ps|fs|m|u|n|p|f)?",
        value.strip(),
        re.I,
    )
    if not match:
        return None
    scale = {
        "": 1,
        "s": 1,
        "sec": 1,
        "m": 1e-3,
        "ms": 1e-3,
        "u": 1e-6,
        "us": 1e-6,
        "n": 1e-9,
        "ns": 1e-9,
        "p": 1e-12,
        "ps": 1e-12,
        "f": 1e-15,
        "fs": 1e-15,
    }[str(match[2] or "").lower()]
    result = float(match[1]) * scale
    return result if math.isfinite(result) else None


def text_evidence(text):
    lines = text.splitlines()
    tokens = {
        token: [i for i, line in enumerate(lines, 1) if token.lower() in line.lower()]
        for token in MODEL_TOKENS
    }
    records = []
    for number, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped or stripped.startswith(("*", ";")):
            continue
        if stripped.startswith("+") and records:
            records[-1][1] += " " + stripped[1:]
        else:
            records.append([number, stripped])
    transient, pulses = [], []
    for number, line in records:
        if re.match(r"^\.tran\s", line, re.I):
            values = line.split()[1:3]
            if len(values) == 2:
                step, stop = map(literal_time, values)
                transient.append({"line": number, "step_s": step, "stop_s": stop})
        for match in re.finditer(r"\bpulse\s*\(([^()]*)\)", line, re.I):
            fields = re.split(r"[\s,]+", match[1].strip())
            if len(fields) == 7:
                times = [literal_time(value) for value in fields[2:]]
                pulses.append(
                    {
                        "line": number,
                        "delay_s": times[0],
                        "rise_s": times[1],
                        "fall_s": times[2],
                        "width_s": times[3],
                        "period_s": times[4],
                        "literal_times_understood": all(value is not None for value in times),
                    }
                )
    return {
        "token_line_numbers": tokens,
        "literal_tran_candidates": transient,
        "literal_pulse_candidates": pulses,
        "semantics_verified": False,
        "scope": "Token/directive evidence only; no model-to-instance or source-to-pin binding",
    }


def inspect_directory(root):
    root = root.resolve()
    require(root.is_dir(), "Provide the isolated generated-run directory")
    files = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in INVENTORY_FORMATS:
            continue
        require(path.resolve().is_relative_to(root), "Refusing an out-of-directory symlink")
        item = {"file": str(path.relative_to(root)), **file_identity(path)}
        if path.suffix.lower() in TEXT_FORMATS and item["bytes"] <= 16 * 1024 * 1024:
            raw = path.read_bytes()
            require(
                hashlib.sha256(raw).hexdigest() == item["sha256"],
                "Text file changed after hashing",
            )
            try:
                text = (
                    raw.decode("utf-16")
                    if raw.startswith((b"\xff\xfe", b"\xfe\xff"))
                    else raw.decode("utf-8-sig")
                )
                require("\x00" not in text, "Binary text candidate")
                item["text_evidence"] = text_evidence(text)
            except (UnicodeError, ValueError):
                item["text_evidence_status"] = "UNSUPPORTED_BINARY_OR_ENCODING"
        files.append(item)
    return {
        "status": "INVENTORY_AND_EVIDENCE_ONLY_NO_CIRCUIT_BINDING_VERIFIED",
        "files": files,
        "required_manual_or_format_specific_checks": [
            "U1.128 uses io8_ft_hs_3v3 as active driver; confirm actual instance binding",
            "U9.17 uses diosh8_pupd_3vo_3p3i in Input Buffer mode, output driver disabled",
            "Typical model supplies and physical supply connections are as intended",
            "Per-pin package RLC is instantiated once, with no second manual package network",
            "Requested pulse is 40 ns period / 20 ns width; transient step 0.1 ns / stop 400 ns",
            (
                "Confirm actual logic_in/source connections; 1 V internal logic "
                "is not the 3.3 V pad supply"
            ),
            "Retrieve actual completed transient log and explicitly labeled board/die node CSVs",
        ],
        "board_pass": False,
    }


def crossings(time, voltage, threshold):
    up, down = [], []
    for t0, t1, v0, v1 in zip(time, time[1:], voltage, voltage[1:]):
        if v0 < threshold <= v1:
            up.append(t0 + (threshold - v0) * (t1 - t0) / (v1 - v0))
        elif v0 > threshold >= v1:
            down.append(t0 + (threshold - v0) * (t1 - t0) / (v1 - v0))
    return up, down


def waveform_metrics(
    path, time_column, time_unit, columns, voltage_unit, low_v, high_v, start_s=None, stop_s=None
):
    require(time_unit in TIME_UNITS and voltage_unit in VOLTAGE_UNITS, "Explicit units required")
    require(
        math.isfinite(low_v) and math.isfinite(high_v) and high_v > low_v, "Invalid nominal levels"
    )
    require(
        columns and len(set(columns)) == len(columns) and time_column not in columns,
        "Ambiguous selected columns",
    )
    raw = path.read_bytes()
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    require(
        reader.fieldnames and len(set(reader.fieldnames)) == len(reader.fieldnames),
        "Ambiguous CSV header",
    )
    require(
        time_column in reader.fieldnames and all(c in reader.fieldnames for c in columns),
        "Selected CSV columns are absent",
    )
    time, samples = [], {c: [] for c in columns}
    for row in reader:
        require(None not in row, "Unexpected additional CSV fields")
        t = float(row[time_column]) * TIME_UNITS[time_unit]
        values = {c: float(row[c]) * VOLTAGE_UNITS[voltage_unit] for c in columns}
        require(
            math.isfinite(t) and all(math.isfinite(v) for v in values.values()),
            "Nonfinite waveform sample",
        )
        require(not time or t > time[-1], "Time must increase; split parameter sweeps first")
        time.append(t)
        for column, value in values.items():
            samples[column].append(value)
    selected = [
        i
        for i, t in enumerate(time)
        if (start_s is None or t >= start_s) and (stop_s is None or t <= stop_s)
    ]
    require(len(selected) >= 3, "At least three selected samples required")
    time = [time[i] for i in selected]
    result = {}
    threshold = (low_v + high_v) / 2
    for column, values in samples.items():
        voltage = [values[i] for i in selected]
        up, down = crossings(time, voltage, threshold)
        period = [b - a for a, b in zip(up, up[1:])]
        integral = sum(
            (v0 + v1) / 2 * (t1 - t0)
            for t0, t1, v0, v1 in zip(time, time[1:], voltage, voltage[1:])
        )
        result[column] = {
            "sample_min_v": min(voltage),
            "sample_max_v": max(voltage),
            "time_weighted_mean_v": integral / (time[-1] - time[0]),
            "sample_overshoot_above_nominal_v": max(0, max(voltage) - high_v),
            "sample_undershoot_below_nominal_v": max(0, low_v - min(voltage)),
            "diagnostic_midpoint_v": threshold,
            "rising_midpoint_crossings_s": up,
            "falling_midpoint_crossings_s": down,
            "median_rising_crossing_interval_s": statistics.median(period) if period else None,
        }
    require(path.read_bytes() == raw, "Waveform file changed during parsing")
    return {
        "status": "NUMERIC_CHARACTERIZATION_NOT_ELECTRICAL_ACCEPTANCE",
        "source": {
            "file": path.name,
            "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
        },
        "explicit_units": {"time": time_unit, "voltage": voltage_unit},
        "selected_samples": len(time),
        "actual_time_window_s": [time[0], time[-1]],
        "nominal_reference_levels_v": [low_v, high_v],
        "columns": result,
        "limitations": [
            "Column names are caller-selected; no automatic circuit-node or buffer binding",
            "Extrema are sampled values, not guaranteed continuous-time peaks",
            "Midpoint crossings are diagnostics, not receiver VIH/VIL or setup/hold acceptance",
            "Uniform sampling is not assumed; no eye, jitter, packet or whole-board pass",
        ],
        "board_pass": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    scan = sub.add_parser("inventory")
    scan.add_argument("directory", type=Path)
    scan.add_argument("--output", type=Path, required=True)
    wave = sub.add_parser("waveform")
    wave.add_argument("csv", type=Path)
    wave.add_argument("--time-column", required=True)
    wave.add_argument("--time-unit", choices=TIME_UNITS, required=True)
    wave.add_argument("--voltage-column", action="append", required=True)
    wave.add_argument("--voltage-unit", choices=VOLTAGE_UNITS, required=True)
    wave.add_argument("--nominal-low-v", type=float, required=True)
    wave.add_argument("--nominal-high-v", type=float, required=True)
    wave.add_argument("--start-s", type=float)
    wave.add_argument("--stop-s", type=float)
    wave.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    require(not args.output.exists(), "Refusing an existing output path; choose a new result file")
    if args.command == "inventory":
        result = inspect_directory(args.directory)
    else:
        result = waveform_metrics(
            args.csv,
            args.time_column,
            args.time_unit,
            args.voltage_column,
            args.voltage_unit,
            args.nominal_low_v,
            args.nominal_high_v,
            args.start_s,
            args.stop_s,
        )
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(result["status"])


if __name__ == "__main__":
    main()
