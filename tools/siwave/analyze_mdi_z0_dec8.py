"""Read the native Dec8 Z0 flagged-record CSV without implying a channel pass.

The table contains warning/violation leg records, not every processed section.
Run identity must come from independently retrieved native project/log evidence;
the CSV itself has no embedded project identity. No CAD or solver operations.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
from collections import Counter
from pathlib import Path

SOURCE_SHA256 = "263d32840610dd203f5e58adf4721f54d8bb9844bc1dae8b66a1e48d2973ec0b"
INPUT_SHA256 = "7acf31608e751cdf3d922a3beb9214bbb7ae3ddc49efc22ffd8304dbe6d0b95d"
PROJECT = "runs/z8565661de7642/p.siw"
SIMULATION = "DEC8_MDI_100MHz"
NETS = tuple(f"{prefix}_{direction}_{leg}" for prefix in ("ETH", "KETH")
             for direction in ("TX", "RX") for leg in ("P", "N"))
HEADER = [
    "Type", "Net", "Layer", "Start Point X (mm)", "Start Point Y (mm)",
    "End Point X (mm)", "End Point Y (mm)", "Impedance (ohms)",
    "Impedance Deviation (%)",
]


def require(value, message):
    if not value:
        raise ValueError(message)


def parse_flagged_csv(data: bytes, expected_sha256: str):
    digest = hashlib.sha256(data).hexdigest()
    require(digest == expected_sha256, "Native CSV hash mismatch")
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""))
    require(reader.fieldnames == HEADER, "Unsupported native impedance-table schema")
    parsed = []
    for number, row in enumerate(reader, 2):
        require(None not in row and all(v is not None for v in row.values()),
                "Malformed native CSV row")
        require(row["Type"] in ("Warning", "Violation"), "Expected flagged rows only")
        require(row["Net"] in NETS, "Unexpected net in four-pair result")
        require(bool(row["Layer"].strip()), "Missing native layer")
        values = [float(row[key]) for key in HEADER[3:]]
        require(all(math.isfinite(x) for x in values), "Nonfinite native result")
        x1, y1, x2, y2, impedance, deviation = values
        require(impedance > 0 and deviation >= 0, "Invalid impedance or deviation")
        require(abs(abs(impedance - 100.0) - deviation) <= 0.02,
                "Native deviation does not match the observed100ohm setting")
        parsed.append({
            "csv_row": number, "type": row["Type"], "net": row["Net"],
            "layer": row["Layer"], "start_mm": [x1, y1], "end_mm": [x2, y2],
            "impedance_ohm": impedance, "deviation_percent": deviation,
        })
    return {"bytes": len(data), "sha256": digest, "records": parsed}


def summarize(parsed):
    rows = parsed["records"]
    per_leg = {}
    for net in NETS:
        selected = [r for r in rows if r["net"] == net]
        per_leg[net] = {
            "flagged_leg_records": len(selected),
            "types": dict(sorted(Counter(r["type"] for r in selected).items())),
            "minimum_flagged_ohm": min((r["impedance_ohm"] for r in selected), default=None),
            "maximum_flagged_ohm": max((r["impedance_ohm"] for r in selected), default=None),
            "layers": sorted({r["layer"] for r in selected}),
        }
    return {
        "flagged_leg_records": len(rows),
        "types": dict(sorted(Counter(r["type"] for r in rows).items())),
        "per_leg": per_leg,
        "complete_processed_segment_statistics": False,
        "paired_records_are_not_independent_channel_measurements": True,
    }


def analyze(data, expected_sha256, native_evidence):
    require(native_evidence.get("source_native_sha256") == SOURCE_SHA256,
            "Wrong native source evidence")
    require(native_evidence.get("input_odb_sha256") == INPUT_SHA256,
            "Wrong current exported-board evidence")
    require(native_evidence.get("project") == PROJECT and
            native_evidence.get("simulation_name") == SIMULATION,
            "Wrong native run evidence")
    require(native_evidence.get("completion_observed") is True,
            "Native completion not observed")
    require(native_evidence.get("csv_sha256") == expected_sha256,
            "CSV is not the native-run evidence member")
    parsed = parse_flagged_csv(data, expected_sha256)
    return {
        "schema_version": 1,
        "recorded_on": "2026-12-08",
        "status": "COMPLETED_NATIVE_LOCAL_DIFFERENTIAL_SCAN_FLAGGED_TABLE_AUDIT",
        "board_pass": False,
        "hardware_order_approval": False,
        "full_channel_end_to_end_qualified": False,
        "csv_has_embedded_project_identity": False,
        "native_run_identity_source": "Independent native project/log/operator evidence",
        "native_evidence": native_evidence,
        "csv": {k: parsed[k] for k in ("bytes", "sha256")},
        "summary": summarize(parsed),
        "records": parsed["records"],
        "scope": [
            "Local 2D differential cross-section diagnostic at 100 MHz; "
            "no 3D launch/TDR or IBIS/protocol test.",
            "Native nominal 100 ohm setting classifies records; "
            "it does not force the solved impedance.",
            "This table contains warning/violation leg records only; "
            "missing rows do not establish a complete profile or a pass.",
            "Authorized preliminary dielectric constants, zero dielectric loss, "
            "and omitted zero-thickness solder mask remain material-model limitations.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--csv-sha256", required=True)
    parser.add_argument("--native-evidence", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), "Refusing to overwrite a historical result")
    result = analyze(args.csv.read_bytes(), args.csv_sha256,
                     json.loads(args.native_evidence.read_text(encoding="utf-8-sig")))
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main()
