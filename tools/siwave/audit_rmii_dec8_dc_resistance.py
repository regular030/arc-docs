"""Read-only DC resistance diagnostic from the qualified native 18-port channel.

IronPython2.7 stdlib only. No Ansys API, source edits or solver calls.
The balanced 1 A is a mathematical test current, not a new simulation stimulus.
"""

import hashlib
import json
import math
import os
import re

PAIRS = (
    ("TXD0", "ETH_TXD0", "73", "$9N3127", "17", "R91", 68.0),
    ("TXD1", "ETH_TXD1", "74", "$9N3124", "18", "R82", 68.0),
    ("TX_EN", "ETH_TX_EN", "126", "$9N3132", "16", "R94", 47.0),
    ("MDC", "ETH_MDC", "27", "$9N3129", "13", "R92", 68.0),
    ("MDIO", "ETH_MDIO", "36", "$9N685", "12", "R93", 68.0),
    ("REF_CLK", "ETH_REF_CLK", "35", "$9N2035", "14", "R21", 33.0),
    ("RXD0", "ETH_RXD0", "44", "$9N3022", "8", "R31", 10.0),
    ("RXD1", "ETH_RXD1", "45", "$9N2975", "7", "R30", 10.0),
    ("CRS_DV", "ETH_CRS_DV", "43", "$9N3119", "11", "R32", 10.0),
)


def require(value, message):
    if not value:
        raise ValueError(message)


def read(path):
    with open(path, "rb") as stream:
        return stream.read()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def finite(value):
    return not math.isnan(value) and not math.isinf(value)


def nodes(pair):
    return (
        pair[1].replace("$", "_") + "_" + pair[2] + "_STM32H723ZGT6_U1",
        pair[3].replace("$", "_") + "_" + pair[4] + "_LAN8742AI-CZ-TR_U9",
    )


def first_dc(data):
    text = data.decode("ascii")
    ports = re.findall(r"^!\s*Port\[(\d+)\]\s*=\s*(\S+)\s*$", text, re.M)
    require(
        [p[0] for p in ports] == [str(i) for i in range(1, 19)], "Wrong ordered 18-port comments"
    )
    names = [p[1] for p in ports]
    wanted = set(node for pair in PAIRS for node in nodes(pair))
    require(len(set(names)) == 18 and set(names) == wanted, "Wrong physical RMII endpoints")
    option, tokens = None, []
    for raw in text.splitlines():
        line = raw.split("!", 1)[0].strip()
        if not line:
            continue
        if line.startswith("#"):
            require(option is None and not tokens, "Ambiguous Touchstone option")
            option = line[1:].lower().split()
            continue
        require(option is not None and not line.startswith("["), "Unsupported Touchstone format")
        tokens.extend(line.split())
        if len(tokens) >= 649:
            break
    require(option == ["hz", "s", "ri", "r", "50"], "Require native RI, 50-ohm normalization")
    require(len(tokens) == 649, "Incomplete or ambiguous first DC matrix")
    values = [float(v) for v in tokens]
    require(
        all(finite(v) for v in values) and values[0] == 0,
        "Finite actual zero-frequency matrix required",
    )
    complex_values = [complex(values[i], values[i + 1]) for i in range(1, 649, 2)]
    require(max(abs(v.imag) for v in complex_values) <= 1e-10, "Non-real DC channel")
    return names, [complex_values[i * 18 : (i + 1) * 18] for i in range(18)]


def solve_with_nullspace(matrix, rhs):
    """Rank-revealing elimination; retain null vectors to test observable uniqueness."""
    count = len(matrix)
    require(count > 0 and all(len(row) == count for row in matrix), "Square system required")
    rows = [list(row) + [rhs[i]] for i, row in enumerate(matrix)]
    scale = max([1.0] + [abs(v) for row in matrix for v in row])
    tolerance, pivots, row_index = scale * 1e-10, [], 0
    for column in range(count):
        best = (
            max(range(row_index, count), key=lambda r: abs(rows[r][column]))
            if row_index < count
            else None
        )
        if best is None or abs(rows[best][column]) <= tolerance:
            continue
        rows[row_index], rows[best] = rows[best], rows[row_index]
        pivot = rows[row_index][column]
        rows[row_index] = [v / pivot for v in rows[row_index]]
        for r in range(count):
            if r == row_index:
                continue
            factor = rows[r][column]
            rows[r] = [a - factor * b for a, b in zip(rows[r], rows[row_index])]
        pivots.append(column)
        row_index += 1
    require(
        all(abs(row[-1]) <= 1e-7 for row in rows[row_index:]),
        "Balanced test current has no DC solution",
    )
    solution = [0j] * count
    for r, column in enumerate(pivots):
        solution[column] = rows[r][-1]
    nullspace = []
    for free in set(range(count)) - set(pivots):
        vector = [0j] * count
        vector[free] = 1
        for r, column in enumerate(pivots):
            vector[column] = -rows[r][free]
        nullspace.append(vector)
    residual = max(
        abs(sum(a * b for a, b in zip(row, solution)) - rhs[i]) for i, row in enumerate(matrix)
    )
    require(residual <= 1e-7, "Excessive DC linear-system residual")
    return solution, nullspace, len(pivots), residual


def resistance(s_matrix, positive, negative, reference=50.0):
    count = len(s_matrix)
    a = [[(1.0 if i == j else 0.0) - s_matrix[i][j] for j in range(count)] for i in range(count)]
    rhs = [1.0 if i == positive else (-1.0 if i == negative else 0.0) for i in range(count)]
    x, nulls, rank, residual = solve_with_nullspace(a, rhs)
    observable = [
        reference
        * (
            (1 if j == positive else 0)
            + s_matrix[positive][j]
            - (1 if j == negative else 0)
            - s_matrix[negative][j]
        )
        for j in range(count)
    ]
    ambiguity = max([0.0] + [abs(sum(a * b for a, b in zip(observable, v))) for v in nulls])
    require(ambiguity <= 1e-7, "Terminal voltage difference is not uniquely determined")
    result = sum(a * b for a, b in zip(observable, x))
    require(
        finite(result.real) and finite(result.imag) and abs(result.imag) <= 1e-6,
        "Invalid DC resistance",
    )
    require(result.real >= -1e-7, "Negative DC resistance")
    return result.real, rank, residual, ambiguity


def audit(manifest_file, expected_manifest_sha, new_output):
    require(
        re.match(r"^[0-9a-f]{64}$", expected_manifest_sha), "Independent manifest SHA required"
    )
    content = read(manifest_file)
    require(digest(content) == expected_manifest_sha, "Manifest hash differs")
    mf = json.loads(content.decode("utf-8-sig"))
    require(
        mf["status"] == "FRESH_CHANNEL_ASSETS_QUALIFIED_NO_TRANSIENT"
        and mf["source_run"] == "r89bede8489ceb",
        "Wrong qualified extraction",
    )
    require(
        mf["four_connector_artifacts_inactive"] is True
        and mf["active_rlc_count"] == 193
        and mf["physical_resistors_already_in_network"] is True,
        "Wrong qualified component state",
    )
    relative = mf["role_files"]["s18p"]
    require(
        relative
        and ":" not in relative
        and "\\" not in relative
        and all(p not in ("", ".", "..") for p in relative.split("/")),
        "Unsafe channel path",
    )
    path = os.path.join(os.path.dirname(os.path.abspath(manifest_file)), *relative.split("/"))
    channel = read(path)
    require(digest(channel) == mf["source_files"][relative], "Coupled channel hash differs")
    ports, s = first_dc(channel)
    require(ports == mf["network"]["ports"], "Qualification port order differs")
    rows = []
    for pair in PAIRS:
        p, n = nodes(pair)
        value, rank, residual, ambiguity = resistance(s, ports.index(p), ports.index(n))
        rows.append(
            {
                "signal": pair[0],
                "component": pair[5],
                "expected_lumped_resistance_ohm": pair[6],
                "open_other_ports_effective_resistance_ohm": value,
                "difference_from_lumped_nominal_ohm": value - pair[6],
                "positive_test_terminal": p,
                "negative_test_terminal": n,
                "matrix_rank": rank,
                "max_current_residual_a": residual,
                "max_nullspace_voltage_ambiguity_v": ambiguity,
            }
        )
    result = {
        "schema_version": 1,
        "status": "ACTUAL_DC_CHANNEL_RESISTANCES_COMPUTED_NO_HARDWARE_ACCEPTANCE",
        "qualification_manifest_sha256": expected_manifest_sha,
        "coupled_network_sha256": digest(channel),
        "frequency_hz": 0,
        "port_normalization_ohm": 50,
        "normalization_is_measured_impedance": False,
        "method": (
            "Balanced +1/-1 A mathematical test, all other external port currents zero; "
            "(I-S)x=I and V=50(I+S)x; nullspace observable uniqueness checked"
        ),
        "paths": rows,
        "limitations": [
            "Effective DC resistance includes copper and all retained parallel paths, "
            "not solely the named component",
            "No arbitrary matching tolerance or forced nominal result is applied",
            "Zero-frequency resistance does not prove broadband signal integrity, "
            "source grouping, hardware values or setup/hold timing",
            "The test current is a postprocessing normalization, "
            "not an added native simulation stimulus",
        ],
        "board_pass": False,
        "timing_pass": False,
    }
    require(
        read(path) == channel and read(manifest_file) == content, "Source changed during audit"
    )
    fd = os.open(new_output, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0))
    with os.fdopen(fd, "wb") as stream:
        stream.write((json.dumps(result, sort_keys=True, indent=2) + "\n").encode("utf-8"))
    for row in rows:
        print(
            "DC_PATH "
            + row["signal"]
            + " "
            + row["component"]
            + " expected="
            + str(row["expected_lumped_resistance_ohm"])
            + " effective="
            + str(row["open_other_ports_effective_resistance_ohm"])
            + " ohm"
        )
    print("DC_AUDIT_SHA256 " + digest(read(new_output)))
    return result
