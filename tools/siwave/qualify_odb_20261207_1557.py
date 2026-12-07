"""Pinned 15:57 source qualification using reviewed metadata/unit transforms.

Only creates new SIMULATION-ONLY archives and manifests. The user CAD/ODB and
previous qualified exports are immutable. No solver or native importer runs.
"""

from collections import defaultdict
from pathlib import Path

import normalize_odb_for_ansys as compatibility
import restore_odb_fill_net_membership as membership

ROOT = Path(__file__).resolve().parents[2]
SIM = ROOT / "hardware/motherboard/simulation"
SOURCE = SIM / "input/odb++_pcb_2026-12-07.tgz"
CAD = ROOT / "hardware/motherboard/easyeda/ARC Motherboard.eprj2"
ODB_SHA256 = "0e2dc43c90338ca04d2399c10538eb9e6928f913ef61ae4a39ded27dca2ee208"
CAD_SHA256 = "b54efa126e952547669603cf462e88872a193ddbae7a431e7a5a1c1caeecf7aa"
QUALIFIED = SIM / "input/odb++_pcb_2026-12-07-1557.fill-net-qualified.tgz"
QUALIFIED_MANIFEST = QUALIFIED.with_suffix(".manifest.json")
COMPATIBLE = SIM / "input/odb++_pcb_2026-12-07-1557.fill-net-qualified.ansys-compat.tgz"
COMPATIBLE_MANIFEST = COMPATIBLE.with_suffix(".manifest.json")


def qualify_inputs():
    membership.require(membership.digest(SOURCE) == ODB_SHA256, "15:57 source ODB hash changed")
    membership.require(membership.digest(CAD) == CAD_SHA256, "15:57 saved CAD hash changed")
    _, data = membership.read_archive(SOURCE)
    matches, layer = membership.qualify(data, CAD)
    membership.require(
        len(matches) == 3
        and [row["vertices_including_closure"] for row in matches] == [26, 9, 12]
        and all(row["changed_coordinate_count"] == 0 for row in matches),
        "15:57 qualification must have three exact, unowned source fill contours",
    )
    return matches, layer


def check_restored_ownership():
    _, data = membership.read_archive(QUALIFIED)
    eda = data[membership.EDA].decode("utf-8")
    layers = next(row for row in eda.splitlines() if row.startswith("LYR ")).split()[1:]
    owners = defaultdict(list)
    net = None
    for row in eda.splitlines():
        if row.startswith("NET "):
            net = row[4:].split(";", 1)[0].strip()
        elif row.startswith("FID C "):
            _, _, layer, feature = row.split()
            owners[layers[int(layer)], int(feature)].append(net)
    for layer in membership.CU:
        content = data["job/steps/pcb/layers/" + layer + "/features"]
        for feature, _ in enumerate(membership.features(content)):
            membership.require(
                len(owners[layer, feature]) == 1, "Unowned/duplicate copper after restoration"
            )
    for feature in range(3):
        membership.require(
            owners["top_layer", feature] == ["LV_RUN_RAW"], "Restored surface owner differs"
        )


def main():
    for output in (QUALIFIED, QUALIFIED_MANIFEST, COMPATIBLE, COMPATIBLE_MANIFEST):
        membership.require(not output.exists(), "Refuse existing15:57 output " + str(output))
    qualify_inputs()
    # Reuse the reviewed transform with a new explicit source pair and new
    # exclusive output paths; do not edit its historical pinned source file.
    membership.SOURCE = SOURCE
    membership.CAD = CAD
    membership.ODB_SHA = ODB_SHA256
    membership.CAD_SHA = CAD_SHA256
    membership.OUT = QUALIFIED
    membership.MANIFEST = QUALIFIED_MANIFEST
    membership.main()
    check_restored_ownership()
    compatibility.normalize_archive(
        QUALIFIED,
        COMPATIBLE,
        COMPATIBLE_MANIFEST,
        expected_source_sha256=membership.digest(QUALIFIED),
    )
    membership.require(
        membership.digest(SOURCE) == ODB_SHA256, "User ODB changed during qualification"
    )
    membership.require(
        membership.digest(CAD) == CAD_SHA256, "User CAD changed during qualification"
    )
    print("15:57 SIMULATION-ONLY compatibility archive: " + str(COMPATIBLE))
    print("SHA256 " + membership.digest(COMPATIBLE))


if __name__ == "__main__":
    main()
