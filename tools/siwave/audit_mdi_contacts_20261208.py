"""Recompute the reviewed Decimal source-contact audit for the pinned Dec8 ODB.

Does not open SIwave, edit CAD/archive bytes, or clear native disjoint flags.
The output supports only a declared local cross-section diagnostic; native
end-to-end model connectivity remains unreconciled.
"""

import hashlib
import json
import shlex
import tarfile
import uuid
from pathlib import Path

import audit_ethernet_contacts as engine
import siwave_import_dec8 as native_source

ROOT = Path(__file__).resolve().parents[2]
SIM = ROOT / "hardware/motherboard/simulation"
RAW_SHA256 = "7acf31608e751cdf3d922a3beb9214bbb7ae3ddc49efc22ffd8304dbe6d0b95d"
QUALIFIED_SHA256 = "92c60ece12c1b392bfdc7e9817363968e1ba58373af185946970cfd7cdbab4a3"
COMPAT_SHA256 = "ece2a537fafbdc7b8cdd515ddf934a8f99aeee2f85dec61de7c278a2861c743c"
SOURCES = {
    "input/odb++_pcb_2026-12-08.tgz": RAW_SHA256,
    "input/odb++_pcb_2026-12-08-0215.fill-net-qualified.tgz": QUALIFIED_SHA256,
    "input/odb++_pcb_2026-12-08-0215.fill-net-qualified.ansys-compat.tgz": COMPAT_SHA256,
}
NATIVE_FLAGS_BEFORE_REOPEN = {
    "ETH_RX_N": True,
    "ETH_RX_P": False,
    "ETH_TX_N": False,
    "ETH_TX_P": False,
    "KETH_RX_N": True,
    "KETH_RX_P": True,
    "KETH_TX_N": True,
    "KETH_TX_P": False,
}
NATIVE_FLAGS = {name: False for name in NATIVE_FLAGS_BEFORE_REOPEN}
NATIVE_EVIDENCE_SHA256 = "73e30271e77429c194a3ee91dc04cd58716da7291c7744ec1b5fa0dc88fd47aa"
NATIVE_EVIDENCE = SIM / (
    "runs/dec8-model-proof-ce66652b95/dec8-native-reopen-observations.json"
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unassigned_labels(path):
    with tarfile.open(path) as archive:
        components = {}
        for side in ("top", "bot"):
            rows = archive.extractfile(
                "job/steps/pcb/layers/comp_+_" + side + "/components"
            ).read().decode().splitlines()
            items = []
            for row in rows:
                if row.startswith("CMP "):
                    fields = shlex.split(row)
                    items.append({"reference": fields[6], "pins": []})
                elif row.startswith("TOP "):
                    items[-1]["pins"].append(shlex.split(row))
            components[side[0].upper()] = items
        net, labels = "", []
        for row in archive.extractfile("job/steps/pcb/eda/data").read().decode().splitlines():
            if row.startswith("NET "):
                net = row[4:]
            elif net == "$NONE$" and row.startswith("SNT TOP "):
                _, _, side, ci, pi = row.split()
                component = components[side][int(ci)]
                labels.append(component["reference"] + "." + component["pins"][int(pi)][8])
        return labels


def native_reopen_evidence():
    raw = NATIVE_EVIDENCE.read_bytes()
    assert len(raw) == 6306 and hashlib.sha256(raw).hexdigest() == NATIVE_EVIDENCE_SHA256
    observed = json.loads(raw.decode("utf-8-sig"))
    assert observed["source_sha256"] == (
        "263d32840610dd203f5e58adf4721f54d8bb9844bc1dae8b66a1e48d2973ec0b"
    )
    assert observed["proper_native_close_reopen"] is True
    assert observed["source_preserved"] is True and observed["geometry_changed"] is False
    assert set(observed["mdi_flags_after"]) == set(engine.TARGETS)
    assert set(observed["rmii_flags_after"]) == set(native_source.EXPECTED_PINS)
    assert all(v is False for v in observed["mdi_flags_after"].values())
    assert all(v is False for v in observed["rmii_flags_after"].values())
    labels = [
        ref + "." + ("0" if ref == "DC1" and pin == "0_1" else pin)
        for ref, pin, _ in observed["dummy_pins"]
    ]
    assert len(labels) == 80 and len(set(labels)) == 79
    label_hash = hashlib.sha256("\n".join(sorted(set(labels))).encode()).hexdigest()
    assert label_hash == "23d7566c237128d1f556cabc68d0432995eab6ed80e6a86caaf2266da9ec64d4"
    for name in ("input/odb++_pcb_2026-12-08.tgz",
                 "input/odb++_pcb_2026-12-08-0215.fill-net-qualified.ansys-compat.tgz"):
        source_labels = unassigned_labels(SIM / name)
        assert len(source_labels) == 80 and set(source_labels) == set(labels)
    return {
        "file": NATIVE_EVIDENCE.name, "bytes": len(raw), "sha256": NATIVE_EVIDENCE_SHA256,
        "independently_verified": True, "source_sha256": observed["source_sha256"],
        "proper_native_close_reopen": True, "source_preserved": True,
        "geometry_changed": False, "mdi_flags_after": observed["mdi_flags_after"],
        "rmii_flags_after": observed["rmii_flags_after"],
        "dummy_raw_native_count": 80, "dummy_normalized_unique_count": 79,
        "dummy_normalized_label_sha256": label_hash,
        "entire_normalized_label_set_matches_raw_and_compat": True,
        "normalization": "Only DC1.0_1 to DC1.0; all other labels unchanged",
    }


def main():
    for name, expected in SOURCES.items():
        if digest(SIM / name) != expected:
            raise ValueError("Pinned Dec8 input changed: " + name)
    reopen = native_reopen_evidence()
    target = SIM / "source-mdi-contact-audit-2026-12-08.json"
    if target.exists():
        raise ValueError("Refuse to overwrite an existing source-contact audit")
    capture = SIM / "runs" / ("mdi-dec8-contact-" + uuid.uuid4().hex + ".json")
    original = engine.SRC, engine.COMPAT, engine.OUT
    try:
        engine.SRC = SIM / "input/odb++_pcb_2026-12-08-0215.fill-net-qualified.tgz"
        engine.COMPAT = SIM / (
            "input/odb++_pcb_2026-12-08-0215.fill-net-qualified.ansys-compat.tgz"
        )
        engine.OUT = capture
        engine.main()
    finally:
        engine.SRC, engine.COMPAT, engine.OUT = original
    result = json.loads(capture.read_text(encoding="utf-8"))
    assert len(result["nets"]) == 8
    assert all(n["positive_contact_graph_component_count"] == 1 for n in result["nets"])
    assert all(
        p["positive_copper_overlap"] for n in result["nets"] for p in n["component_pad_contacts"]
    )
    result.update(
        recorded_on="2026-12-08",
        status="CURRENT_SOURCE_CONTACTS_CONNECTED_NATIVE_FLAGS_CLEAR_AFTER_CLOSE_REOPEN",
        source_raw_odb_sha256=SOURCES["input/odb++_pcb_2026-12-08.tgz"],
        native_observation={
            "project": "runs/n8fabec480bf3c/p.siw",
            "sha256": "263d32840610dd203f5e58adf4721f54d8bb9844bc1dae8b66a1e48d2973ec0b",
            "flags": NATIVE_FLAGS,
            "recording_method": "Root operator observed native close/reopen readbacks",
            "source_sha256_unchanged_after_close_reopen": True,
            "native_geometry_reconciled_primitive_by_primitive": False,
            "downloaded_evidence": reopen,
        },
        native_before_reopen_observation={
            "flags": NATIVE_FLAGS_BEFORE_REOPEN,
            "source_sha256": "263d32840610dd203f5e58adf4721f54d8bb9844bc1dae8b66a1e48d2973ec0b",
            "subsequent_close_reopen_cleared_all_eight_flags": True,
            "native_flag_values_overridden": False,
        },
        source_hashes_preserved=all(digest(SIM / n) == h for n, h in SOURCES.items()),
        source_contact_graph_is_native_import_connectivity_proof=False,
        local_cross_section_diagnostic_only=True,
        full_channel_end_to_end_qualified=False,
        solver_ran=False,
        board_pass=False,
        reproduction_script_path="tools/siwave/audit_mdi_contacts_20261208.py",
        reproduction_script_sha256=digest(Path(__file__)),
    )
    result["method"]["strict_endpoint_exception"] = (
        "The strict center-only graph gives ETH_TX_N two groups, while the positive-contact "
        "graph gives one; use the current per-pad contained-trace endpoint and margin records "
        "rather than treating an off-center trace endpoint as an open."
    )
    result["method"]["native_flag_interpretation"] = (
        "The official ScrNetIsDisjoint contract returns one Boolean for a net; it does not "
        "identify a pin-to-pin path, segment, physical cause or a cross-section result. "
        "The TRUE flags are retained, not overridden or declared false."
    )
    result["native_api_reference"] = (
        "https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/"
        "SIwave/Content/ScrNetIsDisjoint.htm"
    )
    result["local_solver_reference"] = (
        "https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/"
        "SIwave/Content/ImpedanceScan.htm"
    )
    assert result["source_hashes_preserved"]
    target.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print("CURRENT_DEC8_SOURCE_CONTACT_AUDIT", result["summary"])


if __name__ == "__main__":
    main()
