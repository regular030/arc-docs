"""Read-only, hash-guarded comparison of the 6/7 December ODB++ exports.

No archive is extracted or modified. Connectivity is transferred from the
reviewed older audit only when every electrical member is byte-identical.
"""

import hashlib
import json
import tarfile
from pathlib import Path

import audit_input_path_contacts as old
import audit_latest_input_contacts as saved

ROOT = Path(__file__).resolve().parents[2]
SIM = ROOT / "hardware/motherboard/simulation"
NEW = SIM / "input/odb++_pcb_2026-12-07.tgz"
NEW_HASH = "84e91163eecbc7a6a46254be6250f1659b01c38a8a1e97c530ed5275fe0dc644"
OUTPUT = SIM / "reexported-odb-comparison-2026-12-07.json"
INFO = "job/misc/info"
INFO_KEYS = {
    "JOB_NAME",
    "ODB_VERSION_MAJOR",
    "ODB_VERSION_MINOR",
    "ODB_SOURCE",
    "CREATION_DATE",
    "SAVE_DATE",
}


def read_members(path):
    """Hash every regular member; duplicate names are rejected, not hidden."""
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    files, metadata = {}, {}
    with tarfile.open(path) as archive:
        for member in archive:
            if not member.isfile():
                continue
            if member.name in files:
                raise ValueError("Duplicate regular archive member: " + member.name)
            content = archive.extractfile(member).read()
            files[member.name] = {
                "size_bytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
            }
            if member.name == INFO:
                metadata = {
                    key: value
                    for row in content.decode("utf-8").splitlines()
                    if "=" in row
                    for key, value in [row.split("=", 1)]
                    if key in INFO_KEYS
                }
    if before != hashlib.sha256(path.read_bytes()).hexdigest():
        raise ValueError("Archive changed during read")
    return files, metadata, before


def compare_members(left, right):
    return {
        "added_regular_members": sorted(right.keys() - left.keys()),
        "removed_regular_members": sorted(left.keys() - right.keys()),
        "changed_regular_members": sorted(
            name for name in left.keys() & right.keys() if left[name] != right[name]
        ),
        "identical_regular_members": sorted(
            name for name in left.keys() & right.keys() if left[name] == right[name]
        ),
    }


def audit():
    previous, previous_info, previous_digest = read_members(old.ARCHIVE)
    fresh, fresh_info, fresh_digest = read_members(NEW)
    if previous_digest != old.EXPECTED_SHA256 or fresh_digest != NEW_HASH:
        raise ValueError("Archive differs from the reviewed source")
    comparison = compare_members(previous, fresh)
    if (
        comparison["added_regular_members"]
        or comparison["removed_regular_members"]
        or comparison["changed_regular_members"] != [INFO]
    ):
        raise ValueError("Electrical archive contents differ; connectivity cannot be transferred")
    objects, counts, _ = old.read_geometry(old.ARCHIVE)
    groups = old.connected_groups(objects)
    source = saved.audit()
    electrical = {name: value for name, value in fresh.items() if name != INFO}
    return {
        "schema_version": 1,
        "recorded_on": "2026-12-07",
        "status": "FRESH_EXPORT_REPEATS_OLD_ELECTRICAL_GEOMETRY_SAVED_FILLS_ABSENT",
        "net": "LV_RUN_RAW",
        "previous_export": {
            "file": str(old.ARCHIVE.relative_to(ROOT)).replace("\\", "/"),
            "size_bytes": old.ARCHIVE.stat().st_size,
            "sha256": previous_digest,
            "allowlisted_info": previous_info,
        },
        "fresh_export": {
            "file": str(NEW.relative_to(ROOT)).replace("\\", "/"),
            "size_bytes": NEW.stat().st_size,
            "sha256": fresh_digest,
            "allowlisted_info": fresh_info,
        },
        "archive_comparison": comparison,
        "regular_member_count_each": len(fresh),
        "electrical_member_count_identical": len(electrical),
        "electrical_member_hashes": electrical,
        "lv_run_raw_in_both_exports": {
            "copper_shape_count": len(objects),
            "physical_pad_shapes": sum("pin" in obj for obj in objects),
            "track_shapes": sum("pin" not in obj for obj in objects),
            "solid_fill_count": 0,
            "contact_groups": len(groups),
            "all_fid_counts": [
                {"kind": kind, "layer": layer, "shape": shape, "count": count}
                for (kind, layer, shape), count in sorted(counts.items())
            ],
            "pad_groups": [
                sorted(objects[i]["pin"] for i in group if "pin" in objects[i])
                for group in groups
            ],
            "connectivity_basis": (
                "Reviewed no-snap rectangle/capsule audit of the older archive; "
                "all EDA, feature, symbol, component, drill and matrix bytes are "
                "identical in the fresh archive"
            ),
        },
        "current_saved_project": {
            "source": source["source"],
            "geometry": source["latest_saved"],
            "audit": "latest-saved-input-path-contact-audit-2026-12-07.json",
        },
        "interpretation": (
            "The fresh archive has updated job name/export dates, but unchanged "
            "electrical contents. The three SOLID FILL primitives present in the "
            "audited working project are absent from both exports. Re-exporting "
            "by date alone does not resolve the discrepancy. This supports an "
            "export-format inclusion or different-document/source-selection diagnosis, "
            "not a claim that the current saved board needs redundant routing."
        ),
        "required_next_evidence": [
            "Open the exact audited local EPRJ2, confirm its PCB/document, "
            "save all and rebuild pours.",
            "Export default Gerbers with all manufacturing copper primitives enabled and "
            "independently verify the three assigned SOLID FILL regions in the copper.",
            "Then obtain a new ODB++ and compare actual feature/net contents, not only the date.",
            "Obtain a faithful geometry export/import including the fills before input DCIR.",
            "Keep native disjoint guards enabled; do not add artificial solver bridges.",
        ],
        "limits": [
            "No PCB edit, archive extraction/modification, guard bypass or solve was performed.",
            "Current saved-project contact geometry is not full DRC or ampacity approval.",
            "The exact export-format inclusion mechanism and live editor document are not proven.",
            "No assumption is made that all three top-layer surface records belong to this net; "
            "LV_RUN_RAW EDA copper membership contains only its pads and tracks.",
        ],
        "read_only_source_hashes_preserved": True,
    }


if __name__ == "__main__":
    result = audit()
    with OUTPUT.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(result["status"])
    print("Fresh export copper/contact groups: {copper_shape_count}/{contact_groups}".format(
        **result["lv_run_raw_in_both_exports"]
    ))
    print("Saved project fills/contact groups: {solid_fill_polygons}/{contact_groups}".format(
        **result["current_saved_project"]["geometry"]
    ))
