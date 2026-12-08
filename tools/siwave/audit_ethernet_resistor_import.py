"""Read-only, snapshot-pinned CAD/ODB/native resistor-value comparison.

This audits existing design values; it does not choose parts or change a model.
Only R19..R40 are published. Account metadata and unrelated components are omitted.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
import tarfile
from collections import defaultdict
from pathlib import Path

import easyeda_inventory as cad

REFS = tuple("R" + str(i) for i in range(19, 41))
ROLES = (
    "PHY RBIAS",
    "crystal XTAL2 series",
    "RMII REF_CLK series",
    "nINTSEL strap",
    "REGOFF strap",
    "PHYAD0 strap",
    "MODE0 pullup",
    "MODE2 pullup",
    "MODE1 pullup",
    "MDIO pullup",
    "reset pulldown",
    "RMII RXD1 series",
    "RMII RXD0 series",
    "RMII CRS_DV series",
    "MDI RX_N termination",
    "MDI RX_P termination",
    "MDI TX_N termination",
    "MDI TX_P termination",
    "cable TX center-tap branch",
    "RJ7/8 branch",
    "RJ4/5 branch",
    "cable RX center-tap branch",
)
ALIASES = {"RJ7/8": "RJ7_8", "RJ4/5": "RJ4_5"}
CAD_HASH = "b54efa126e952547669603cf462e88872a193ddbae7a431e7a5a1c1caeecf7aa"
ODB_HASH = "0e2dc43c90338ca04d2399c10538eb9e6928f913ef61ae4a39ded27dca2ee208"
COMPAT_HASH = "b4de2fb1299f578cfbc070ba3f7ce140d15c6cffde51159fdc22792603a0cc7e"
NATIVE_CE_HASH = "5306833c122fd206e965254ea33a688fac2d4d81d5490ab4a0d95225da7c08d5"
API_ROOT = (
    "https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/"
    "Subsystems/SIwave/Content/"
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def resistance(value):
    """Decode only the observed unit escape, then require a complete ohms token."""
    value = value.replace("_u03a9", "\u03a9")
    match = re.fullmatch(r"(\d+(?:\.\d+)?)([kmM]?)(?:\u03a9|ohm)", value)
    require(match is not None, "Unsupported resistance token")
    scale = {"": 1, "k": 1000, "m": 0.001, "M": 1000000}[match[2]]
    result = float(match[1]) * scale
    require(math.isfinite(result) and result > 0, "Invalid resistance")
    return result


def native_resistors(text):
    """Read the actual exported CE resistor section; preserve activation state."""
    result, section = {}, False
    for raw in text.splitlines():
        if raw == "Resistors":
            require(not section, "Duplicate resistor section")
            section = True
            continue
        if not section:
            continue
        if raw and not raw.startswith("\t"):
            break
        fields = [item.strip() for item in raw.split("\t") if item.strip()]
        if not fields or fields[0] == "Active":
            continue
        require(len(fields) == 10, "Unsupported CE resistor row")
        active, part, ref, r, c, inductance, positive, negative, ppin, npin = fields
        if ref not in REFS:
            continue
        require(ref not in result, "Duplicate CE resistor reference")
        require(active in {"YES", "NO"}, "Invalid CE activation state")
        values = [float(x) for x in (r, c, inductance)]
        require(all(math.isfinite(x) and x >= 0 for x in values), "Invalid CE RLC value")
        pins = []
        for token in (ppin, npin):
            match = re.fullmatch(r"([^()]+)\(" + re.escape(ref) + r"\)", token)
            require(match is not None, "CE terminal reference mismatch")
            pins.append(match[1])
        result[ref] = {
            "part": part,
            "active_in_exported_derivative": active == "YES",
            "resistance_ohm": values[0],
            "parasitic_capacitance_f": values[1],
            "parasitic_inductance_h": values[2],
            "positive": {"pin": pins[0], "net": positive},
            "negative": {"pin": pins[1], "net": negative},
        }
    require(section and result, "CE resistor section missing or empty")
    return result


def odb_components(component_text, eda_text):
    """Join explicit ODB TOP pad net indices to the EDA net sequence."""
    nets = [line.split()[1] for line in eda_text.splitlines() if line.startswith("NET ")]
    require(len(nets) == len(set(nets)), "Duplicate ODB net name")
    result, component = {}, None
    for line in component_text.splitlines():
        fields = line.split()
        if not fields:
            continue
        if fields[0] == "CMP":
            require(len(fields) == 8, "Unsupported ODB component record")
            ref = fields[6]
            if ref not in REFS:
                component = None
                continue
            require(ref not in result, "Duplicate ODB component reference")
            component = {"part": fields[7], "pins": {}}
            result[ref] = component
        elif component is not None and line.startswith("PRP Value "):
            require("encoded_value" not in component, "Duplicate ODB value property")
            match = re.fullmatch(r"PRP Value '([^']*)'", line)
            require(match is not None, "Unsupported ODB value property")
            component["encoded_value"] = match[1]
        elif component is not None and fields[0] == "TOP":
            require(len(fields) == 9, "Unsupported ODB pad record")
            index = int(fields[6])
            require(0 <= index < len(nets), "ODB pad net index outside EDA table")
            pin = fields[8]
            require(pin not in component["pins"], "Duplicate ODB pad number")
            component["pins"][pin] = nets[index]
    return result


def odb_read(path):
    with tarfile.open(path, "r:gz") as archive:
        names = archive.getnames()
        data = []
        for suffix in ("/layers/comp_+_top/components", "/eda/data"):
            matches = [name for name in names if name.endswith(suffix)]
            require(len(matches) == 1, "Ambiguous ODB member")
            data.append(archive.extractfile(matches[0]).read())
    return odb_components(*(x.decode("utf-8") for x in data)), data[0]


def saved_cad(path):
    streams, active = cad._sqlite_streams(path)
    documents = cad.materialize(streams)
    boards = [
        (uid, doc) for uid, doc in documents.items() if uid in active and doc.doc_type == "PCB"
    ]
    require(len(boards) == 1, "Ambiguous saved PCB")
    uid, board = boards[0]
    inventory = cad._board_inventory(uid, board, documents)
    pins = {item["reference"]: item["pins"] for item in inventory["components"]}
    attrs = defaultdict(dict)
    for _, payload in cad._active_items(board, "ATTR"):
        attrs[payload.get("parentId")][payload.get("key")] = payload.get("value")
    result = {}
    for cid, _ in cad._active_items(board, "COMPONENT"):
        a = attrs[cid]
        ref = a.get("Designator")
        if ref not in REFS:
            continue
        require(ref not in result, "Duplicate saved CAD reference")
        device = documents[a["Device"]]
        attributes = cad._metadata(device).get("attributes", {})
        result[ref] = {
            "value": attributes.get("Value"),
            "part": attributes.get("Manufacturer Part"),
            "pins": {p["number"]: p["net"] for p in pins[ref]},
        }
    require(set(result) == set(REFS), "Incomplete saved CAD Ethernet resistor set")
    return result


def compare(cad_rows, odb_rows, native_rows):
    rows = []
    for ref, role in zip(REFS, ROLES):
        c, o, n = cad_rows[ref], odb_rows[ref], native_rows[ref]
        require(c["part"] == o["part"], "CAD/ODB manufacturer part mismatch: " + ref)
        intended, odb_value = resistance(c["value"]), resistance(o["encoded_value"])
        require(intended == odb_value, "Saved CAD and decoded ODB value disagree: " + ref)
        require(c["pins"] == o["pins"], "CAD/ODB terminal net mismatch: " + ref)
        for terminal in ("positive", "negative"):
            odb_net = o["pins"].get(n[terminal]["pin"])
            require(
                ALIASES.get(odb_net, odb_net) == n[terminal]["net"],
                "ODB/native terminal net mismatch: " + ref,
            )
        ratio = n["resistance_ohm"] / intended
        rows.append(
            {
                "reference": ref,
                "role": role,
                "cad_value": c["value"],
                "cad_part": c["part"],
                "odb_value_token": o["encoded_value"],
                "intended_resistance_ohm": intended,
                "native": n,
                "native_to_intended_ratio": ratio,
                "status": "MATCH" if math.isclose(ratio, 1, rel_tol=1e-12) else "MISMATCH",
                "cad_pins": c["pins"],
                "odb_pins": o["pins"],
            }
        )
    return rows


def audit(root):
    base = root / "hardware/motherboard/simulation"
    paths = {
        "saved_cad": root / "hardware/motherboard/easyeda/ARC Motherboard.eprj2",
        "raw_odb": base / "input/odb++_pcb_2026-12-07.tgz",
        "qualified_compat_odb": base
        / "input/odb++_pcb_2026-12-07-1557.fill-net-qualified.ansys-compat.tgz",
        "native_current_ce": base
        / "runs/power10mm-downloaded-20261207T1842/nf10-current-sources.ce",
        "native_voltage_ce": base
        / "runs/power10mm-downloaded-20261207T1842/nf10-voltage-sources.ce",
    }
    before = {key: digest(path) for key, path in paths.items()}
    require(
        before["saved_cad"] == CAD_HASH, "Saved CAD snapshot changed; review before updating hash"
    )
    require(before["raw_odb"] == ODB_HASH, "Raw ODB snapshot changed")
    require(before["qualified_compat_odb"] == COMPAT_HASH, "Qualified ODB snapshot changed")
    require(
        before["native_current_ce"] == before["native_voltage_ce"] == NATIVE_CE_HASH,
        "Native CE bytes differ from verified download manifest",
    )
    c = saved_cad(paths["saved_cad"])
    o, raw_component = odb_read(paths["raw_odb"])
    qualified, qualified_component = odb_read(paths["qualified_compat_odb"])
    require(raw_component == qualified_component, "Compatibility changed component bytes")
    n = native_resistors(paths["native_current_ce"].read_text(encoding="utf-8-sig"))
    nv = native_resistors(paths["native_voltage_ce"].read_text(encoding="utf-8-sig"))
    require(all(n[ref] == nv[ref] for ref in REFS), "Native CE exports disagree")
    require(
        all(o[ref] == qualified[ref] for ref in REFS), "ODB component interpretations disagree"
    )
    rows = compare(c, o, n)
    after = {key: digest(path) for key, path in paths.items()}
    require(before == after, "Input changed during read-only audit")
    mismatch = [r for r in rows if r["status"] == "MISMATCH"]
    require(
        len(mismatch) == 13
        and all(
            math.isclose(r["native_to_intended_ratio"], 1e-6, rel_tol=1e-12) for r in mismatch
        ),
        "Observed import pattern differs from this reviewed snapshot",
    )
    direct = {}
    streams, active = cad._sqlite_streams(paths["saved_cad"])
    documents = cad.materialize(streams)
    for uid in active:
        if documents[uid].doc_type == "PCB":
            board = cad._board_inventory(uid, documents[uid], documents)
            for net in board["nets"]:
                if net["name"] in {"ETH_TXD0", "ETH_TXD1"}:
                    direct[net["name"]] = net["pins"]
    require(digest(paths["saved_cad"]) == CAD_HASH, "CAD changed during endpoint verification")
    require(
        {(p["component"], p["pin"]) for p in direct["ETH_TXD0"]} == {("U1", "73"), ("U9", "17")},
        "TXD0 direct endpoint set changed",
    )
    require(
        {(p["component"], p["pin"]) for p in direct["ETH_TXD1"]} == {("U1", "74"), ("U9", "18")},
        "TXD1 direct endpoint set changed",
    )
    return {
        "schema_version": 1,
        "date": "2026-12-07",
        "status": "READ_ONLY_IMPORT_VALUE_AUDIT",
        "scope": "Only22 Ethernet-page resistors R19..R40; not a whole-board RLC qualification",
        "source_files": {
            key: {"file": path.name, "bytes": path.stat().st_size, "sha256": before[key]}
            for key, path in paths.items()
        },
        "input_hashes_unchanged": True,
        "raw_vs_compat_component_bytes_identical": True,
        "component_member_sha256": hashlib.sha256(raw_component).hexdigest(),
        "component_member": "job/steps/pcb/layers/comp_+_top/components",
        "component_escape_count": raw_component.count(b"_u03a9"),
        "native_ce_derivative": (
            "n33734481fa45; imported passives intentionally inactive for field fixture"
        ),
        "native_values_preserved_but_activation_not_original_fixture": True,
        "count": 22,
        "match_count": 9,
        "mismatch_count": 13,
        "rows": rows,
        "net_aliases": ALIASES,
        "cause": {
            "direct_observation": (
                "Raw user ODB already encodes the ohm symbol as _u03a9; compatibility preserves "
                "component bytes. Bare-ohm values import 1e-6 low; kilo-ohm values match."
            ),
            "inference": (
                "The unit parser appears to consume the u in the escaped ohm suffix "
                "as the micro prefix."
            ),
            "confidence": (
                "Strongly consistent numerical/string pattern; "
                "internal translator parser not instrumented"
            ),
        },
        "completed_direct_channels": {
            name: [{"component": p["component"], "pin": p["pin"]} for p in pins]
            for name, pins in direct.items()
        },
        "result_scope": [
            "TXD0/TXD1 direct endpoints contain no audited resistor; do not reinterpret "
            "their completed traces as containing R21/R30..32.",
            "Indirect coupled-network sensitivity has not been tested; this audit alone "
            "does not invalidate or certify completed TXD0/TXD1 waveforms.",
            "The completed eight-port MDI model is copper-only with imported RLCs disabled; "
            "this value error does not change its explicitly passive copper fixture.",
            "Remaining RMII cases using R21/R30/R31/R32 must not use these imported "
            "magnitudes as 33/10 ohm.",
        ],
        "recommended_new_derivative_only": {
            "status": "PROPOSED_NOT_EXECUTED",
            "first_scope": ["R21", "R30", "R31", "R32"],
            "method": (
                "Disable each original by reference/type; add a uniquely named explicit "
                "numeric-ohm resistor at exactly its original pads. "
                "Zero added L/C is an ideal diagnostic assumption."
            ),
            "values_ohm": {"R21": 33, "R30": 10, "R31": 10, "R32": 10},
            "guards": [
                "Hash-pin source project/input and SaveAs to a nonexistent new derivative "
                "before any changes.",
                "Read exact part/reference/pins/net identities and original RLC census; "
                "refuse ambiguities.",
                "ScrActivateCktElem(reference,'res',False) must return integer 0.",
                "ScrPlaceCircuitElement(unique_ref,unique_part,2,0,original_part,reference,pinA,"
                "0,original_part,reference,pinB,0,0,R_ohm,0,0,0) must return true.",
                "Read back terminal nets; export CE and verify originals inactive, "
                "replacements active exactly once at 33/10 ohm with zero declared L/C.",
                "Keep verified pullups unchanged; do not autoextend across R28 into LOGIC_3V3. "
                "Preserve copper/materials/stack and all original files.",
                "Record all other wrong Ethernet resistor values as unresolved for later "
                "appropriate crystal/analog models; no global guessed rescaling.",
            ],
            "why_not_blind_set_rlc": (
                "ScrSetRLCValues is documented by partName, not clearly per-reference; "
                "shared MPNs make uncontrolled part-level updates ambiguous."
            ),
            "official_2026r1_api": [
                API_ROOT + name + ".htm"
                for name in ("ScrActivateCktElem", "ScrPlaceCircuitElement", "ScrSetRLCValues")
            ],
        },
        "cad_or_native_model_modified": False,
        "solver_run": False,
    }


def write_outputs(result, output):
    output.parent.mkdir(parents=True, exist_ok=True)
    output.with_suffix(".json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(
        [
            "reference",
            "role",
            "cad_value",
            "odb_value_token",
            "intended_ohm",
            "native_ohm",
            "native_to_intended_ratio",
            "status",
            "positive_pin",
            "positive_net",
            "negative_pin",
            "negative_net",
            "native_active_in_export",
        ]
    )
    for row in result["rows"]:
        native = row["native"]
        writer.writerow(
            [
                row["reference"],
                row["role"],
                row["cad_value"],
                row["odb_value_token"],
                row["intended_resistance_ohm"],
                native["resistance_ohm"],
                row["native_to_intended_ratio"],
                row["status"],
                native["positive"]["pin"],
                native["positive"]["net"],
                native["negative"]["pin"],
                native["negative"]["net"],
                native["active_in_exported_derivative"],
            ]
        )
    output.with_suffix(".csv").write_text(buffer.getvalue(), encoding="utf-8")
    lines = [
        "ETHERNET RESISTOR IMPORT AUDIT -2026-12-07",
        "",
        "13 of 22 audited resistors import one million times too small; 9 match.",
        "This is a simulation-import issue, not a proposed PCB resistor-value change.",
        "Raw ODB contains _u03a9; compatibility preserves the component file byte for byte.",
        "Micro-prefix misinterpretation is a strong inference, not instrumented parser proof.",
        "",
        "Reference  CAD/decoded ODB(ohm)  native(ohm)  status",
    ]
    for row in result["rows"]:
        lines.append(
            "{:<8} {:>20g} {:>13g}  {}".format(
                row["reference"],
                row["intended_resistance_ohm"],
                row["native"]["resistance_ohm"],
                row["status"],
            )
        )
    lines += [
        "",
        "First correction scope: R21=33ohm; R30/R31/R32=10ohm.",
        "Use a NEW derivative: disable originals by exact reference/type and place explicit "
        "numeric-ohm replacements on the same pads; verify exported CE values before solving.",
        "Keep verified pullups and copper unchanged. No model or source CAD/archive was modified.",
        "TXD0 U1.73-U9.17 and TXD1 U1.74-U9.18 have no series resistor in their direct nets; "
        "indirect coupled sensitivity remains untested.",
        "Completed MDI eight-port extraction disabled imported RLCs and remains copper-only.",
        "No hardware, timing, PVT or Ethernet-link approval follows from this audit.",
    ]
    output.with_suffix(".txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    target = (
        args.output
        or args.root / "hardware/motherboard/simulation/ethernet-resistor-import-audit-2026-12-07"
    )
    result = audit(args.root)
    write_outputs(result, target)
    print("READ_ONLY_AUDIT:22 resistors;13 mismatches;9 matches; inputs unchanged")


if __name__ == "__main__":
    main()
