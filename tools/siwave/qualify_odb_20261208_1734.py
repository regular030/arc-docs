"""Qualify the immutable 17:34 Dec8 export in NEW simulation-only derivatives.

Reuse the exact reviewed fill-membership and unit adapters without editing them.
The source copies are byte-pinned, including the saved CAD snapshot; no live CAD
file is opened for writing. Outputs are exclusive and are not fabrication data.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SIM = ROOT / "hardware/motherboard/simulation"
SNAPSHOT = SIM / "runs/d8j-1734-source-fe22f72aa5"
RAW = SNAPSHOT / "source-raw.tgz"
CAD = SNAPSHOT / "source-cad.eprj2"
RAW_SHA = "fe22f72aa5873ef2729d7850c0dd1f76416e1b063a135a6692d15fc987d470d5"
CAD_SHA = "5a61c0d8e7b2bfbbfffa7f5cd130355fdc670900336e58f0431b568e1ce8e2f4"
PINS = {
    "qualify_odb_20261208_0215.py": (
        "3095866e7c427ace2f5bbef4ad8d00e9705c049ca1741c075dc4fac8d10e73ca"
    ),
    "restore_odb_fill_net_membership.py": (
        "31e223e203816154238a61c64a7d9e8a2bf946bc510b3310e7426c81f818fd4d"
    ),
    "normalize_odb_for_ansys.py": (
        "ff68bd5ed6e6e6500c50d42da1aabef9e91cae7714799795b0ac9da92f031ec4"
    ),
}
QUALIFIED = SIM / "input/odb++_pcb_2026-12-08-1734.fill-net-qualified.tgz"
COMPAT = SIM / "input/odb++_pcb_2026-12-08-1734.fill-net-qualified.ansys-compat.tgz"
REPORT = SIM / "odb-1734-qualification-2026-12-08.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def main():
    scripts = Path(__file__).resolve().parent
    for name, expected in PINS.items():
        require(digest(scripts / name) == expected, "Reviewed dependency changed: " + name)
    require(digest(RAW) == RAW_SHA and RAW.stat().st_size == 528685, "Wrong fresh raw snapshot")
    require(digest(CAD) == CAD_SHA and CAD.stat().st_size == 16191488, "Wrong saved CAD snapshot")
    require(not REPORT.exists(), "Refuse an existing public qualification record")
    sys.path.insert(0, str(scripts))
    spec = importlib.util.spec_from_file_location(
        "arc_1734_qualification", scripts / next(iter(PINS))
    )
    reviewed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reviewed)
    reviewed.SOURCE = RAW
    reviewed.CAD = CAD
    reviewed.SNAPSHOT = CAD
    reviewed.ODB_SHA256 = RAW_SHA
    reviewed.CAD_SHA256 = CAD_SHA
    reviewed.QUALIFIED = QUALIFIED
    reviewed.QUALIFIED_MANIFEST = QUALIFIED.with_suffix(".manifest.json")
    reviewed.COMPATIBLE = COMPAT
    reviewed.COMPATIBLE_MANIFEST = COMPAT.with_suffix(".manifest.json")
    reviewed.main()
    # Exact copper-byte preservation and all net owners are checked by the
    # pinned adapters. Independently inventory the actual artifact differences.
    _, raw = reviewed.membership.read_archive(RAW)
    _, qualified = reviewed.membership.read_archive(QUALIFIED)
    _, compatible = reviewed.membership.read_archive(COMPAT)
    require(set(raw) == set(qualified) == set(compatible), "Archive membership changed")
    fill_changes = sorted(name for name in raw if raw[name] != qualified[name])
    unit_changes = sorted(name for name in qualified if qualified[name] != compatible[name])
    require(
        fill_changes == [reviewed.membership.EDA], "Fill adapter changed more than EDA ownership"
    )
    expected_attrs = sorted(
        "job/steps/pcb/layers/" + layer + "/attrlist" for layer in reviewed.membership.CU
    )
    require(unit_changes == expected_attrs, "Unit adapter changed more than six copper attrlists")
    require(digest(RAW) == RAW_SHA and digest(CAD) == CAD_SHA, "Source snapshot changed")
    result = {
        "schema_version": 1,
        "status": "FRESH_1734_SIMULATION_ONLY_ARCHIVE_QUALIFIED_NO_NATIVE_IMPORT_OR_SOLVE",
        "recorded_on": "2026-12-08",
        "raw_snapshot": {"bytes": RAW.stat().st_size, "sha256": RAW_SHA},
        "saved_cad_snapshot": {"bytes": CAD.stat().st_size, "sha256": CAD_SHA},
        "dependencies": PINS,
        "fill_ownership_changed_members": fill_changes,
        "copper_unit_changed_members": unit_changes,
        "all_copper_feature_and_stack_matrix_bytes_unchanged": True,
        "source_files_preserved": True,
        "qualified": {
            "file": "input/" + QUALIFIED.name,
            "bytes": QUALIFIED.stat().st_size,
            "sha256": digest(QUALIFIED),
        },
        "compatible": {
            "file": "input/" + COMPAT.name,
            "bytes": COMPAT.stat().st_size,
            "sha256": digest(COMPAT),
        },
        "native_import_completed": False,
        "solver_started": False,
        "fabrication_export": False,
        "board_pass": False,
        "scope": (
            "Only three exact saved-CAD-matched TOP fill net assignments and six reviewed "
            "copper-unit attributes; no copper, plane, trace, pad, via, component, "
            "or stack geometry change."
        ),
    }
    with REPORT.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print("FRESH_COMPAT_BYTES " + str(COMPAT.stat().st_size))
    print("FRESH_COMPAT_SHA256 " + digest(COMPAT))
    return result


if __name__ == "__main__":
    main()
