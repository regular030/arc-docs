"""Pinned Dec8 source-faithful simulation-only metadata/unit derivatives.

Preserve the owner's export/CAD and every prior artifact. A stable, private CAD
snapshot permits read-only qualification while EasyEDA keeps the live file open.
Only three exactly matching unowned TOP surfaces receive LV_RUN_RAW membership;
then the separate reviewed six-attribute Ansys copper-unit adapter is applied.
Neither derivative is a fabrication export or a native/simulation acceptance.
"""

from collections import defaultdict
from pathlib import Path

import normalize_odb_for_ansys as compatibility
import restore_odb_fill_net_membership as membership

ROOT = Path(__file__).resolve().parents[2]
SIM = ROOT / "hardware/motherboard/simulation"
SOURCE = SIM / "input/odb++_pcb_2026-12-08.tgz"
CAD = ROOT / "hardware/motherboard/easyeda/ARC Motherboard.eprj2"
SNAPSHOT = SIM / "runs/dec8-export-qualification/motherboard-readonly-snapshot.eprj2"
ODB_SHA256 = "7acf31608e751cdf3d922a3beb9214bbb7ae3ddc49efc22ffd8304dbe6d0b95d"
CAD_SHA256 = "078496bae71a983015f252ce203d78ac7e586e66020c46fb93c35c5aa8c5058d"
QUALIFIED = SIM / "input/odb++_pcb_2026-12-08-0215.fill-net-qualified.tgz"
QUALIFIED_MANIFEST = QUALIFIED.with_suffix(".manifest.json")
COMPATIBLE = SIM / "input/odb++_pcb_2026-12-08-0215.fill-net-qualified.ansys-compat.tgz"
COMPATIBLE_MANIFEST = COMPATIBLE.with_suffix(".manifest.json")


def qualify_inputs():
    membership.require(membership.digest(SOURCE) == ODB_SHA256, "Fresh raw ODB changed")
    # Python read opens with sharing compatible with the already-open EasyEDA file.
    # Two identical complete reads plus pinned digest prevent a changing snapshot.
    first, second = CAD.read_bytes(), CAD.read_bytes()
    membership.require(
        first == second and compatibility.sha256_bytes(first) == CAD_SHA256,
        "Saved CAD is changing or differs from the reviewed Dec8 source",
    )
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    if SNAPSHOT.exists():
        membership.require(
            membership.digest(SNAPSHOT) == CAD_SHA256, "Private CAD snapshot changed"
        )
    else:
        with SNAPSHOT.open("xb") as stream:
            stream.write(first)
    _, data = membership.read_archive(SOURCE)
    matches, layer = membership.qualify(data, SNAPSHOT)
    membership.require(
        len(matches) == 3
        and [m["vertices_including_closure"] for m in matches] == [26, 9, 12]
        and all(m["changed_coordinate_count"] == 0 for m in matches),
        "Dec8 requires three exact source-assigned orphan surface contours",
    )
    return matches, layer


def check_ownership():
    _, data = membership.read_archive(QUALIFIED)
    rows = data[membership.EDA].decode().splitlines()
    layers = next(r for r in rows if r.startswith("LYR ")).split()[1:]
    owners, net = defaultdict(list), None
    for row in rows:
        if row.startswith("NET "):
            net = row[4:].split(";", 1)[0].strip()
        elif row.startswith("FID C "):
            _, _, layer, feature = row.split()
            owners[layers[int(layer)], int(feature)].append(net)
    for layer in membership.CU:
        content = data["job/steps/pcb/layers/" + layer + "/features"]
        for feature, _ in enumerate(membership.features(content)):
            membership.require(
                len(owners[layer, feature]) == 1,
                "Unowned/duplicate copper after membership restoration",
            )
    for feature in range(3):
        membership.require(
            owners["top_layer", feature] == ["LV_RUN_RAW"], "Restored surface net differs"
        )


def main():
    for output in (QUALIFIED, QUALIFIED_MANIFEST, COMPATIBLE, COMPATIBLE_MANIFEST):
        membership.require(not output.exists(), "Refuse an existing Dec8 output: " + str(output))
    qualify_inputs()
    # Existing pinned implementations are reused in this process only, never edited.
    membership.SOURCE, membership.CAD = SOURCE, SNAPSHOT
    membership.ODB_SHA, membership.CAD_SHA = ODB_SHA256, CAD_SHA256
    membership.OUT, membership.MANIFEST = QUALIFIED, QUALIFIED_MANIFEST
    membership.main()
    check_ownership()
    compatibility.normalize_archive(
        QUALIFIED,
        COMPATIBLE,
        COMPATIBLE_MANIFEST,
        expected_source_sha256=membership.digest(QUALIFIED),
    )
    membership.require(
        membership.digest(SOURCE) == ODB_SHA256 and membership.digest(CAD) == CAD_SHA256,
        "Owner raw ODB/CAD changed during qualification",
    )
    print("Dec8 SIMULATION-ONLY compatibility archive: " + str(COMPATIBLE))
    print("SHA256 " + membership.digest(COMPATIBLE))


if __name__ == "__main__":
    main()
