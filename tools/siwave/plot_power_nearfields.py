"""Plot actual native NFD samples; no solver, source scaling or invented fields.

Run with Ansys Python plus the ignored workspace plotting dependencies. Source
NFDs and solver logs stay ignored; derived metrics/PNGs contain no IBIS tables.
"""

import argparse
import csv
import hashlib
import json
import math
import re
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SIM = ROOT / "hardware/motherboard/simulation"


def read_nfd(path):
    rows, frequencies = [], []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# F = "):
            frequencies.append(float(line.split("=", 1)[1].strip().removesuffix("Hz")))
        if not line.strip() or line.startswith("#"):
            continue
        columns = next(csv.reader([line], skipinitialspace=True))
        if len(columns) != 16 or not all(value.endswith("mm") for value in columns[1:4]):
            raise ValueError("Expected 16 columns and explicit millimetre coordinates")
        index = int(columns[0])
        xyz = [float(value.removesuffix("mm")) for value in columns[1:4]]
        components = list(map(float, columns[4:]))
        if not all(math.isfinite(v) for v in xyz + components):
            raise ValueError("Non-finite field sample")
        # Three complex Cartesian components: sqrt(sum(real^2 + imag^2)).
        e = math.sqrt(sum(v * v for v in components[:6]))
        h = math.sqrt(sum(v * v for v in components[6:]))
        rows.append([index, *xyz, e, h])
    if not rows or len(frequencies) != 1 or frequencies[0] != 1e6:
        raise ValueError("Expected exactly one 1 MHz NFD dataset")
    if [r[0] for r in rows] != list(range(1, len(rows) + 1)):
        raise ValueError("NFD indices are not unique and sequential")
    if len({tuple(r[1:4]) for r in rows}) != len(rows):
        raise ValueError("Repeated observation coordinates")
    return rows


def describe(rows):
    low, high = min(r[3] for r in rows), max(r[3] for r in rows)
    result = {"row_count": len(rows), "global": {}, "top": {}, "bottom": {}}
    for name, group in (
        ("global", rows),
        ("top", [r for r in rows if r[3] == high]),
        ("bottom", [r for r in rows if r[3] == low]),
    ):
        result[name]["row_count"] = len(group)
        if name != "global":
            result[name]["z_mm"] = group[0][3]
        for field, column, unit in (("E", 4, "V/m"), ("H", 5, "A/m")):
            maximum = max(group, key=lambda row: row[column])
            result[name][field] = {
                "maximum": maximum[column],
                "minimum": min(row[column] for row in group),
                "units": unit,
                "maximum_sample_index": maximum[0],
                "maximum_coordinate_mm": maximum[1:4],
            }
    return result


def context_geometry(archive):
    with tarfile.open(archive) as stream:
        profile = stream.extractfile("job/steps/pcb/profile").read().decode()
        outline = [
            tuple(map(float, line.split()[1:3]))
            for line in profile.splitlines()
            if line.startswith(("OB ", "OS "))
        ]
        features = stream.extractfile("job/steps/pcb/layers/top_layer/features").read().decode()
        tracks = [
            (tuple(map(float, row.split()[1:3])), tuple(map(float, row.split()[3:5])))
            for row in features.splitlines()
            if row.startswith("L ")
        ]
    return outline, tracks


def plot(rows, outline, tracks, output):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.tri as tri
    import numpy as np
    from matplotlib.collections import LineCollection
    from matplotlib.colors import LogNorm

    array = np.asarray(rows)
    low, high = array[:, 3].min(), array[:, 3].max()
    fig, axes = plt.subplots(1, 4, figsize=(14, 12), sharex=True, sharey=True)
    for ax, (field, column, side, z) in zip(
        axes,
        [("E", 4, "Top", high), ("E", 4, "Bottom", low),
         ("H", 5, "Top", high), ("H", 5, "Bottom", low)],
    ):
        points = array[array[:, 3] == z]
        norm = LogNorm(vmin=array[:, column].min(), vmax=array[:, column].max())
        mesh = tri.Triangulation(points[:, 1], points[:, 2])
        art = ax.tripcolor(mesh, points[:, column], shading="gouraud", norm=norm, cmap="magma")
        ax.add_collection(LineCollection(tracks, colors="white", linewidths=0.2, alpha=0.28))
        ox, oy = zip(*outline)
        ax.plot(ox, oy, color="#70e4ff", linewidth=0.9)
        maximum = points[points[:, column].argmax()]
        ax.plot(maximum[1], maximum[2], "o", ms=5, mfc="none", mec="cyan", mew=1.2)
        ax.set_title(
            f"{side} |{field}|\nz = {z:.3f} mm\nmax {maximum[column]:.4g}", fontsize=11
        )
        ax.set_aspect("equal")
        ax.set_xlabel("X (mm)")
        ax.set_xlim(array[:, 1].min(), array[:, 1].max())
        ax.set_ylim(array[:, 2].min(), array[:, 2].max())
        unit = "V/m" if field == "E" else "A/m"
        bar = fig.colorbar(art, ax=ax, orientation="horizontal", pad=0.045, fraction=0.035)
        bar.set_label(f"|{field}| ({unit}), logarithmic", fontsize=9)
    axes[0].set_ylabel("Y (mm)")
    fig.suptitle("Native SIwave fields: 1 MHz regulated-output AC stress", fontsize=17, y=0.97)
    fig.text(
        0.5, 0.925,
        "3 ideal VRMs; 18 fixed-current sinks; all phases 0 degrees; "
        "full-load amplitudes, not actual converter ripple\n"
        "Fitted AC decoupler models are absent; source/return fixture sensitivity remains unqualified.",
        ha="center", fontsize=10,
    )
    fig.text(
        0.5, 0.065,
        "Actual exported NFD samples; triangulated display between irregular samples. "
        "Cyan: exported PCB outline and maxima.\n"
        "White: top-copper trace centrelines for location context, not an additional field solve. "
        "Top/bottom share each field's scale.\n"
        "Observation box is 5 mm beyond outer copper. RMS/peak convention not inferred. "
        "Earlier output-only snapshot; no whole-board or emissions pass.",
        ha="center", fontsize=9,
    )
    fig.subplots_adjust(left=0.065, right=0.98, bottom=0.14, top=0.84, wspace=0.25)
    fig.savefig(output, dpi=180)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=SIM / "plots")
    args = parser.parse_args()
    nfd = args.raw_dir / "p_0.nfd"
    rows = read_nfd(nfd)
    descriptor = (args.raw_dir / "p.and").read_text(encoding="utf-8")
    if not re.search(r"fsweep='1\.0000000000000000e\+06Hz'", descriptor):
        raise ValueError("Descriptor frequency differs")
    metrics = describe(rows)
    metrics["frequency_hz"] = 1000000
    metrics["source_nfd_sha256"] = hashlib.sha256(nfd.read_bytes()).hexdigest()
    metrics["magnitude_definition"] = "sqrt(sum(real^2+imag^2) over 3 Cartesian components)"
    metrics["convention"] = "Complex-phasor vector norm; RMS/peak convention not inferred"
    args.output_dir.mkdir(parents=True, exist_ok=True)
    output = args.output_dir / "power-fields-1mhz-top-bottom-2026-12-07.png"
    outline, tracks = context_geometry(SIM / "input/odb++_pcb_2026-12-06.tgz")
    plot(rows, outline, tracks, output)
    metrics["plot"] = str(output.relative_to(SIM)).replace("\\", "/")
    with (args.raw_dir / "field-metrics.json").open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(metrics, stream, indent=2)
        stream.write("\n")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
