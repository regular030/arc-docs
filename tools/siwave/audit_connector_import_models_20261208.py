"""Independent read-only source/CE review of four imported connector RLCs.

The native CE baseline contains empty terminal fields. This parser retains
those fields, rather than dropping them and claiming pad binding preservation.
This script neither disables models nor modifies CAD/native project files.
"""
from collections import Counter
from decimal import Decimal
import ast
import hashlib
import json
from pathlib import Path
import shlex
import tarfile

import easyeda_inventory as inventory

ROOT = Path(__file__).resolve().parents[2]
SIM = ROOT / "hardware/motherboard/simulation"
RUN = SIM / "runs/dec8-model-proof-ce66652b95"
CAD = ROOT / "hardware/motherboard/easyeda/ARC Motherboard.eprj2"
ODB = SIM / "input/odb++_pcb_2026-12-08.tgz"
TARGETS = {"CN1", "CN2", "CN3", "RJ1"}
EXPECTED = {
    CAD: "078496bae71a983015f252ce203d78ac7e586e66020c46fb93c35c5aa8c5058d",
    ODB: "7acf31608e751cdf3d922a3beb9214bbb7ae3ddc49efc22ffd8304dbe6d0b95d",
    RUN / "original-dec8.ce": "b7997cb8762247e39af17bc4906fad94c648c85c136c5829abcbed058a749512",
    RUN / "corrected-dec8.ce": "4c146d535b51e56c77f3a8d045185f1d07ebf1b3a7c1dd1c3d2c7c267a0502a3",
}
OUT = SIM / "connector-import-model-audit-2026-12-08.json"
KINDS = {"Capacitors": "cap", "Inductors": "ind", "Resistors": "res"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ce_rows(path):
    path = Path(path)
    rows = {}
    kind = None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if line in KINDS:
            kind = KINDS[line]
            continue
        if not line.startswith("\t"):
            if line:
                kind = None
            continue
        fields = line.split("\t")
        if fields[1] == "Active":
            continue
        if not (kind and len(fields) == 13 and fields[0] == fields[2] == fields[12] == ""):
            raise ValueError("Unsupported CE row framing or section")
        active, part, ref = fields[1], fields[3], fields[4]
        if not (active in {"YES", "NO"} and ref not in rows):
            raise ValueError("Invalid CE activation or duplicate reference")
        values = tuple(Decimal(x) for x in fields[5:8])
        if not all(x.is_finite() and x >= 0 for x in values):
            raise ValueError("Invalid CE numeric value")
        rows[ref] = {
            "kind": kind, "part": part, "reference": ref, "active": active == "YES",
            "numeric_tokens_in_section_units": fields[5:8],
            "positive_net": fields[8], "negative_net": fields[9],
            "positive_terminal": fields[10], "negative_terminal": fields[11],
        }
    return rows


def source_connectors():
    streams, active = inventory._sqlite_streams(CAD)
    docs = inventory.materialize(streams)
    assert len(active) == 1
    uid = next(iter(active)); pcb = docs[uid]
    board = inventory._board_inventory(uid, pcb, docs)
    result = {}
    for component in board["components"]:
        if component["reference"] in TARGETS:
            result[component["reference"]] = {
                "source_part": component["value"], "source_footprint": component["footprint"],
                "source_pins": [{"pin": p["number"], "net": p["net"]} for p in component["pins"]],
            }
    with tarfile.open(ODB) as archive:
        eda = archive.extractfile("job/steps/pcb/eda/data").read().decode().splitlines()
        packages = []
        for line in eda:
            if line.startswith("PKG "):
                packages.append({"package_record": line, "pins": []})
            elif line.startswith("PIN "):
                packages[-1]["pins"].append(shlex.split(line)[1])
        for side in ("top", "bot"):
            lines = archive.extractfile("job/steps/pcb/layers/comp_+_" + side + "/components").read().decode().splitlines()
            for line in lines:
                if line.startswith("CMP "):
                    fields = shlex.split(line)
                    if fields[6] in TARGETS:
                        package = packages[int(fields[1])]
                        result[fields[6]].update({
                            "odb_package_record": package["package_record"],
                            "odb_package_pin_names": package["pins"],
                            "odb_component_part": fields[7],
                        })
    assert set(result) == TARGETS
    assert all(len(c["odb_package_pin_names"]) > 2 for c in result.values())
    return result


def main():
    assert all(sha(path) == expected for path, expected in EXPECTED.items())
    original = ce_rows(RUN / "original-dec8.ce")
    corrected = ce_rows(RUN / "corrected-dec8.ce")
    fixes = next(ast.literal_eval(n.value) for n in ast.parse((ROOT / "tools/siwave/siwave_prepare_rmii_20261208.py").read_text()).body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "FIXES" for t in n.targets))
    replaced = {row[0] for row in fixes}
    assert len(original) == 197 and len(corrected) == 206 and len(replaced) == 9
    assert all(row["active"] for row in original.values())
    assert sum(row["active"] for row in corrected.values()) == 197
    untouched = sorted(set(original) - TARGETS - replaced)
    assert len(untouched) == 184
    assert all(original[ref] == corrected[ref] for ref in untouched)
    assert set(corrected) == set(original) | {"ARC_DEC8_" + ref for ref in replaced}
    for ref, part, resistance, pnet, nnet in fixes:
        old = corrected[ref]; baseline = original[ref]
        assert {k:v for k,v in old.items() if k != "active"} == {k:v for k,v in baseline.items() if k != "active"}
        assert not old["active"]
        new = corrected["ARC_DEC8_" + ref]
        assert new["active"] and new["kind"] == "res"
        assert tuple(Decimal(x) for x in new["numeric_tokens_in_section_units"]) == (Decimal(str(resistance)), Decimal(0), Decimal(0))
        for key in ("positive_net", "negative_net", "positive_terminal", "negative_terminal"):
            assert new[key] == old[key]
    physical = source_connectors()
    differences = []
    for ref in sorted(TARGETS):
        a,b = original[ref],corrected[ref]
        assert a["kind"] == ("res" if ref == "RJ1" else "cap")
        assert a["numeric_tokens_in_section_units"] == b["numeric_tokens_in_section_units"]
        assert a["active"] and b["active"]
        assert a["part"] == b["part"] == physical[ref]["source_part"]
        differences.append({
            "reference": ref, **physical[ref],
            "original_imported_rlc": a, "corrected_imported_rlc": b,
            "binding_preserved": a == b,
            "classification": "Physical connector; source package has more than two pins, not a placed two-terminal capacitor/resistor. The shown lumped value and pair are imported simulation artifacts.",
        })
    assert all(sha(path) == expected for path, expected in EXPECTED.items())
    result = {
        "date": "2026-12-08",
        "status": "FOUR_CONNECTOR_MODEL_ARTIFACTS_CONFIRMED_NARROW_DEACTIVATION_REVIEW_REQUIRED",
        "scope": "Independent read-only source-package and two CE export comparison. Does not perform native model cleanup, solver, CAD edit or part selection.",
        "source_hashes_preserved": True,
        "evidence_hashes": {str(p.relative_to(ROOT)).replace("\\", "/"): h for p,h in EXPECTED.items()},
        "original_ce_defined_active": 197, "corrected_ce_defined": 206, "corrected_ce_active": 197,
        "other184_complete_numeric_activation_and_binding_rows_exactly_unchanged": True,
        "untouched184_refs": untouched,
        "nine_corrected_physical_resistor_models_verified": True,
        "nine_originals_only_deactivated_numeric_and_binding_preserved": True,
        "connector_values_preserved_but_native_binding_auto_changed": True,
        "connectors": differences,
        "review_boundaries": [
            "Only the four explicitly identified connector circuit models are candidates for deactivation in a separate simulation derivative.",
            "Do not remove connector physical copper pads, terminals or source CAD components.",
            "Do not remove real C3 (1 nF isolation capacitor) or any other similarly valued physical capacitor/resistor.",
            "Final followup CE must show exactly these four inactive, all 184 untouched original rows preserved and all nine intended resistor replacements retained.",
            "Original CE blank terminal fields remain blank in this audit; no invented pad attachment or claim of full197 binding preservation.",
        ],
        "cad_modified": False, "native_modified_by_this_audit": False, "solver_ran_by_this_audit": False, "board_pass": False,
    }
    with OUT.open("x",encoding="utf-8") as handle:
        json.dump(result,handle,indent=2);handle.write("\n")
    print(json.dumps({k:v for k,v in result.items() if k not in {"untouched184_refs","connectors"}},indent=2))
    for r in differences:
        print(r["reference"],r["source_part"],r["source_footprint"],len(r["odb_package_pin_names"]),r["original_imported_rlc"]["numeric_tokens_in_section_units"],r["corrected_imported_rlc"]["positive_terminal"],r["corrected_imported_rlc"]["negative_terminal"])


if __name__ == "__main__":
    main()
