"""Strict portable native CE reader for the fresh 06:20 model inventory.

Read-only definitions. Empty terminal fields are retained: an unresolved
connector terminal is not equivalent to a physical pad binding. This reader
does not classify a connector, disable a model, or accept a simulation.
"""

import hashlib
import math

UNITS = {
    "Capacitors": ["Capacitance (F)", "Parasitic L (H)", "Parasitic R (ohms)"],
    "Inductors": ["Inductance (H)", "Parasitic C (F)", "Parasitic R (ohms)"],
    "Resistors": ["Resistance (ohms)", "Parasitic C (F)", "Parasitic L (H)"],
}
KINDS = {"Capacitors": "cap", "Inductors": "ind", "Resistors": "res"}


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def parse_ce(data):
    rows, seen, headers = {}, set(), set()
    section = None
    for raw in data.decode("utf-8-sig").splitlines():
        if raw in UNITS:
            require(raw not in seen, "Duplicate CE section")
            seen.add(raw)
            section = raw
            continue
        if raw and not raw.startswith("\t"):
            section = None
        if section is None or not raw:
            continue
        cells = raw.split("\t")
        require(
            len(cells) == 13 and cells[0] == cells[2] == cells[12] == "",
            "Unsupported CE row framing",
        )
        if cells[1] == "Active":
            expected = (
                ["", "Active", "", "Part Number", "RefDes"]
                + UNITS[section]
                + [
                    'Positive "Terminal" Net',
                    'Negative "Terminal" Net',
                    'Positive "Terminal"',
                    'Negative "Terminal"',
                    "",
                ]
            )
            require(cells == expected and section not in headers, "CE header/units differ")
            headers.add(section)
            continue
        require(section in headers and cells[1] in ("YES", "NO"), "Wrong CE active state/header")
        require(all(cells[i] for i in range(3, 8)), "Missing CE identity/numeric field")
        for token in cells[5:8]:
            value = float(token)
            require(
                not math.isnan(value) and not math.isinf(value) and value >= 0,
                "Nonfinite/negative CE numeric field",
            )
        ref = cells[4]
        require(ref not in rows, "Duplicate CE reference")
        rows[ref] = {
            "kind": KINDS[section],
            "part": cells[3],
            "reference": ref,
            "active": cells[1] == "YES",
            "numeric_tokens": cells[5:8],
            "positive_net": cells[8],
            "negative_net": cells[9],
            "positive_terminal": cells[10],
            "negative_terminal": cells[11],
        }
    require(seen == headers == set(UNITS) and rows, "Missing CE section/header/rows")
    return rows


def require_original_inventory(rows, identities):
    """Bind parsed rows to the FULL actual fresh import census, never a filtered view."""
    require(len(rows) == len(identities) == 199, "Fresh original inventory must have199 models")
    require(len(identities) == len(set(identities)), "Duplicate native original identity")
    require(all(row["active"] for row in rows.values()), "Original model must be all active")
    actual = sorted(row["part"] + " " + ref for ref, row in rows.items())
    require(actual == sorted(identities), "CE and actual original native inventory differ")
    for ref in ("CN4_0", "CN4_1"):
        require(
            ref in rows and rows[ref]["part"] == "SM02B-SRSS-TB(LF)(SN)",
            "Wrong observed split CN4 model identity",
        )
    return True
