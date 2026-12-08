"""Read-only diagnostics for actual Dec8 DC audit failure. NO guard override.

run(manifest_file, reviewed_math_file, NEW_json) prints all nine path states.
No Ansys/COM/process calls; no source or original audit modification.
"""
import hashlib
import json
import math
import os

MANIFEST_SHA = "11c8c958be9511078a1b992938d695a98041ca397c8a3365c9cf69556fec425f"
NETWORK_SHA = "e4550e10d0a5652433a1cb046a20dcf726e8950e641956f9d2c057f824c26606"
MATH_SHA = "a2ff6411e4fecd9bedc24f90033f476f315bcb1937f1eb19daedae06fd08822c"


def read(path):
    with open(path, "rb") as stream:
        return stream.read()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def execute(source, path, namespace):
    exec(compile(source, path, "exec"), namespace)


def pair_diagnostic(module, names, matrix, pair):
    p, n = [names.index(v) for v in module["nodes"](pair)]
    result = {"signal": pair[0], "component": pair[5], "expected_component_ohm": pair[6]}
    try:
        value, rank, residual, ambiguity = module["resistance"](matrix, p, n)
        result.update(original_audit_guard_passed=True, guarded_effective_ohm=value)
    except ValueError as error:
        result.update(original_audit_guard_passed=False, original_failure=str(error))
    size = len(matrix)
    a = [[(1 if i == j else 0) - matrix[i][j] for j in range(size)] for i in range(size)]
    current = [1 if i == p else (-1 if i == n else 0) for i in range(size)]
    observable = [50 * ((1 if j == p else 0) + matrix[p][j] - (1 if j == n else 0) - matrix[n][j]) for j in range(size)]
    try:
        x, nulls, rank, residual = module["solve_with_nullspace"](a, current)
        candidate = sum(v * w for v, w in zip(observable, x))
        details = []
        for vector in nulls:
            norm = math.sqrt(sum(abs(v) ** 2 for v in vector))
            raw = abs(sum(v * w for v, w in zip(observable, vector)))
            null_residual = max(abs(sum(v * w for v, w in zip(row, vector))) for row in a)
            details.append({"raw_voltage_response_v": raw, "unit_l2_voltage_response_v": raw / norm, "vector_l2_norm": norm, "max_abs_component": max(abs(v) for v in vector), "unit_l2_null_current_residual_a": null_residual / norm})
        result.update(matrix_rank=rank, nullity=len(nulls), max_current_residual_a=residual, gauge_dependent_candidate_ohm=candidate.real, candidate_imaginary_ohm=candidate.imag, candidate_is_trusted=result["original_audit_guard_passed"], null_modes=details, max_null_l2_norm=max([0.0] + [v["vector_l2_norm"] for v in details]), max_unit_null_current_residual_a=max([0.0] + [v["unit_l2_null_current_residual_a"] for v in details]))
    except ValueError as error:
        result["linear_system_failure"] = str(error)
    result["pair_s0"] = {"s_pp_real": matrix[p][p].real, "s_pn_real": matrix[p][n].real, "s_np_real": matrix[n][p].real, "s_nn_real": matrix[n][n].real}
    return result


def run(manifest_file, reviewed_math_file, new_output):
    content = read(manifest_file)
    require(sha(content) == MANIFEST_SHA, "Wrong actual qualified manifest")
    code = read(reviewed_math_file)
    require(sha(code) == MATH_SHA, "Wrong original guarded DC auditor")
    ns = {"__name__": "arc_original_guarded_math"}
    execute(code, reviewed_math_file, ns)
    mf = json.loads(content.decode("utf-8-sig"))
    root = os.path.dirname(os.path.abspath(manifest_file))
    assets = {}
    for role, relative in mf["role_files"].items():
        require(relative and ":" not in relative and "\\" not in relative and all(p not in ("", ".", "..") for p in relative.split("/")), "Unsafe qualified path")
        path = os.path.join(root, *relative.split("/"))
        data = read(path)
        require(sha(data) == mf["source_files"][relative], "Qualified asset changed: " + role)
        assets[role] = (path, data)
    channel = assets["s18p"][1]
    require(sha(channel) == NETWORK_SHA, "Wrong actual coupled network")
    names, matrix = ns["first_dc"](channel)
    require(names == mf["network"]["ports"], "Actual port order differs")
    paths = [pair_diagnostic(ns, names, matrix, pair) for pair in ns["PAIRS"]]
    cfg = assets["cfg"][1].decode("utf-8", "replace")
    cfg_lines = [line.strip()[:600] for line in cfg.splitlines() if any(word in line.lower() for word in ("arc_dec8", "resistor", "discrete", "rlc"))]
    logs = []
    for directory, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith("d8f-")]
        for name in files:
            if not (name.endswith(".simlog") or name.endswith(".log")):
                continue
            path = os.path.join(directory, name)
            if os.path.getsize(path) > 5000000:
                continue
            data = read(path)
            lines = data.decode("utf-8", "replace").splitlines()
            hits = [line.strip()[:600] for line in lines if "arc_dec8" in line.lower()]
            if hits:
                logs.append({"relative_file": os.path.relpath(path, root).replace("\\", "/"), "sha256": sha(data), "matching_lines": hits[:100]})
    result = {"status": "DIAGNOSTIC_ONLY_ORIGINAL_DC_GUARDS_NOT_RELAXED", "manifest_sha256": MANIFEST_SHA, "network_sha256": NETWORK_SHA, "original_math_sha256": MATH_SHA, "ports": names, "s0_max_reciprocity_asymmetry": max(abs(matrix[i][j] - matrix[j][i]) for i in range(18) for j in range(18)), "s0_max_imaginary": max(abs(v.imag) for row in matrix for v in row), "paths": paths, "cfg_sha256": sha(assets["cfg"][1]), "cfg_matching_lines": cfg_lines[:150], "native_log_arc_dec8_lines": logs, "warning_absence_proves_components_consumed": False, "all_nine_original_audit_guards_passed": all(p["original_audit_guard_passed"] for p in paths), "waveform_acceptance": False, "limitations": ["No original numerical guard is relaxed", "Gauge-dependent candidate values from failed paths are not resistance measurements", "Normalized null responses diagnose numerical scaling only; they do not replace the original guard", "Component presence or missing ignore warnings does not prove a component was consumed"]}
    result["s0_real_row_sum_range"] = [min(sum(v.real for v in row) for row in matrix), max(sum(v.real for v in row) for row in matrix)]
    require(read(manifest_file) == content and all(read(path) == data for path, data in assets.values()), "Source changed during diagnosis")
    fd = os.open(new_output, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0))
    with os.fdopen(fd, "wb") as stream:
        stream.write((json.dumps(result, sort_keys=True, indent=2) + "\n").encode("utf-8"))
    print("S0_RECIPROCITY_ASYMMETRY " + str(result["s0_max_reciprocity_asymmetry"]))
    print("S0_ROW_SUM_RANGE " + str(result["s0_real_row_sum_range"]))
    for path in paths:
        raw = max([0.0] + [v["raw_voltage_response_v"] for v in path.get("null_modes", [])])
        unit = max([0.0] + [v["unit_l2_voltage_response_v"] for v in path.get("null_modes", [])])
        print("DC_DIAG " + path["signal"] + " pass=" + str(path["original_audit_guard_passed"]) + " rank=" + str(path.get("matrix_rank")) + " raw_null=" + str(raw) + " unit_null=" + str(unit) + " candidate_UNTRUSTED_if_fail=" + str(path.get("gauge_dependent_candidate_ohm")))
    print("CFG_MATCHES " + str(len(cfg_lines)) + " LOGS_WITH_ARC_LINES " + str(len(logs)))
    print("DC_DIAG_SHA256 " + sha(read(new_output)))
    return result
