"""Actual zero-frequency branch-admittance diagnostic; no gauge or model edits.

run(qualified_manifest, original_math_file, NEW_output_json).
This is NOT the failed open-other-ports effective-resistance audit.
"""
import hashlib
import json
import os

MANIFEST_SHA = "11c8c958be9511078a1b992938d695a98041ca397c8a3365c9cf69556fec425f"
NETWORK_SHA = "e4550e10d0a5652433a1cb046a20dcf726e8950e641956f9d2c057f824c26606"
MATH_SHA = "a2ff6411e4fecd9bedc24f90033f476f315bcb1937f1eb19daedae06fd08822c"


def require(value, message):
    if not value:
        raise ValueError(message)


def read(path):
    with open(path, "rb") as stream:
        return stream.read()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def execute(source, path, namespace):
    exec(compile(source, path, "exec"), namespace)


def branch_matrix(s, solve):
    count = len(s)
    plus = [[(1 if i == j else 0) + s[i][j] for j in range(count)] for i in range(count)]
    minus = [[(1 if i == j else 0) - s[i][j] for j in range(count)] for i in range(count)]
    columns = []
    for j in range(count):
        vector, nulls, rank, residual = solve(plus, [1 if i == j else 0 for i in range(count)])
        require(rank == count and not nulls and residual <= 1e-7, "I+S inverse is not resolved")
        columns.append(vector)
    inverse = [[columns[j][i] for j in range(count)] for i in range(count)]
    left = max(abs(sum(plus[i][k] * inverse[k][j] for k in range(count)) - (1 if i == j else 0)) for i in range(count) for j in range(count))
    right = max(abs(sum(inverse[i][k] * plus[k][j] for k in range(count)) - (1 if i == j else 0)) for i in range(count) for j in range(count))
    require(max(left, right) <= 1e-7, "I+S inverse residual is excessive")
    condition = max(sum(abs(v) for v in row) for row in plus) * max(sum(abs(v) for v in row) for row in inverse)
    y = [[sum(minus[i][k] * inverse[k][j] for k in range(count)) / 50.0 for j in range(count)] for i in range(count)]
    return y, {"rank_i_plus_s": count, "inverse_left_max_residual": left, "inverse_right_max_residual": right, "i_plus_s_infinity_condition_number": condition}


def path_rows(module, names, y):
    rows = []
    for pair in module["PAIRS"]:
        p, n = [names.index(v) for v in module["nodes"](pair)]
        coupling = y[p][n]
        is_resistive = coupling.real < 0 and abs(coupling.imag) <= 1e-10
        value = -1.0 / coupling.real if is_resistive else None
        other_entries = [abs(y[p][j]) for j in range(len(y)) if j not in (p, n)]
        other = sum(other_entries)
        rows.append({"signal": pair[0], "component": pair[5], "nominal_component_ohm": pair[6], "mac_phy_y_real_siemens": coupling.real, "mac_phy_y_imag_siemens": coupling.imag, "phy_mac_y_real_siemens": y[n][p].real, "reciprocal_pair_error_siemens": abs(y[p][n] - y[n][p]), "negative_real_resistive_coupling": is_resistive, "coupling_resistance_ohm": value, "difference_from_nominal_ohm": value - pair[6] if value is not None else None, "mac_diagonal_y_real_siemens": y[p][p].real, "mac_diagonal_plus_paired_y_magnitude_siemens": abs(y[p][p] + coupling), "mac_other_offdiagonal_abs_sum_siemens": other, "mac_other_offdiagonal_abs_max_siemens": max([0.0] + other_entries), "mac_other_to_paired_admittance_ratio": other / abs(coupling) if abs(coupling) > 0 else None, "mac_row_sum_real_siemens": sum(v.real for v in y[p])})
    return rows


def run(manifest_file, reviewed_math_file, new_output):
    content = read(manifest_file)
    require(sha(content) == MANIFEST_SHA, "Wrong actual qualified manifest")
    code = read(reviewed_math_file)
    require(sha(code) == MATH_SHA, "Wrong reviewed math dependency")
    m = {"__name__": "arc_original_guarded_math"}
    execute(code, reviewed_math_file, m)
    mf = json.loads(content.decode("utf-8-sig"))
    root = os.path.dirname(os.path.abspath(manifest_file))
    originals = []
    for role, relative in mf["role_files"].items():
        require(relative and ":" not in relative and "\\" not in relative and all(p not in ("", ".", "..") for p in relative.split("/")), "Unsafe qualified relative path")
        path = os.path.join(root, *relative.split("/"))
        data = read(path)
        require(sha(data) == mf["source_files"][relative], "Qualified source changed: " + role)
        originals.append((path, data))
        if role == "s18p":
            channel = data
    require(sha(channel) == NETWORK_SHA, "Wrong actual S18P")
    names, s = m["first_dc"](channel)
    require(names == mf["network"]["ports"], "Qualified port order differs")
    y, numeric = branch_matrix(s, m["solve_with_nullspace"])
    rows = path_rows(m, names, y)
    result = {"status": "ACTUAL_DC_BRANCH_ADMITTANCE_DIAGNOSTIC_NOT_GLOBAL_EFFECTIVE_R", "manifest_sha256": MANIFEST_SHA, "network_sha256": NETWORK_SHA, "frequency_hz": 0, "method": "Y=(I-S)(I+S)^-1/50; coupling R=-1/Y_MAC,PHY only for negative real offdiagonal; full-rank two-sided inverse residual checked", "normalization_ohm": 50, "normalization_is_measured_impedance": False, "numerical_checks": numeric, "y_max_reciprocity_error_siemens": max(abs(y[i][j] - y[j][i]) for i in range(18) for j in range(18)), "paths": rows, "original_failed_effective_resistance_guard_unchanged": True, "nominal_matching_tolerance_applied": False, "board_pass": False, "timing_pass": False, "limitations": ["Branch offdiagonal admittance is not the open-other-ports effective resistance", "Coupling values include copper and any paths represented in the reduced channel", "An interpretation as one isolated series branch requires negligible other branches at that MAC terminal; all row residuals are reported", "This diagnostic does not ground, symmetrize or alter the source network", "No broadband, protocol, PVT or hardware acceptance is inferred"]}
    require(read(manifest_file) == content and all(read(path) == data for path, data in originals), "Source changed during branch audit")
    fd = os.open(new_output, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0))
    with os.fdopen(fd, "wb") as stream:
        stream.write((json.dumps(result, sort_keys=True, indent=2) + "\n").encode("utf-8"))
    print("Y_INVERSE_CHECKS " + str(numeric))
    for row in rows:
        print("Y_BRANCH " + row["signal"] + " R=" + str(row["coupling_resistance_ohm"]) + " expected=" + str(row["nominal_component_ohm"]) + " other_ratio=" + str(row["mac_other_to_paired_admittance_ratio"]) + " diagonal_plus_pair=" + str(row["mac_diagonal_plus_paired_y_magnitude_siemens"]))
    print("Y_AUDIT_SHA256 " + sha(read(new_output)))
    return result
