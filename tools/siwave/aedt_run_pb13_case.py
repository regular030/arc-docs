"""Refine and run a NEW PB13/pin74 SIwizard extraction in AEDT IronPython.

No desktop is created or project opened. prepare_refinement(config) writes a
NEW diagnostic SP file from the hash-pinned fresh p74a source. Open that new
file using AEDT File>Open, then call run_case(oDesktop, returned_config).
Preparation config: fresh_source_directory, original_netlist_path/hash, s2p_path/hash, case_stem,
output_netlist_path, output_dir, driver_resistance_ohm (0,33,47,68 diagnostic cases).
output_dir must not exist. Native outputs stay in this isolated directory.
This script is compatible with IronPython 2.7 and CPython for offline tests.
"""

import hashlib
import json
import math
import os
import re
import time

DRIVER_NODE = "ETH_TXD1_74_STM32H723ZGT6_U1"
RECEIVER_NODE = "ETH_TXD1_18_LAN8742AI-CZ-TR_U9"
ALLOWED_CASES = {"p74b": 0, "p74r": 33, "p74s": 47, "p74t": 68}
OLD_S2P_SHA256 = "0c3c6c143e5ca7d07e473e9bea82230bd9c3adb829d51318438205487deab458"
OLD_D0_PIN73_S2P_SHA256 = "2bf642ceddfb940963134c9077156c3eef9f83d47cd00cc7807756084ed4eeab"


def require(value, message):
    if not value:
        raise ValueError(message)


def sha256(path):
    with open(path, "rb") as stream:
        return hashlib.sha256(stream.read()).hexdigest()


def canonical(path):
    return os.path.normcase(os.path.realpath(os.path.abspath(path)))


def require_fresh_path(path, source_directory):
    require(bool(source_directory), "Explicit fresh D1 source directory is required")
    root = canonical(source_directory).replace(chr(92), "/").lower().rstrip("/")
    require(
        re.search(r"/runs/(?:rmb|d174|d1)[0-9a-f]{12}$", root) is not None,
        "Fresh D1 source must be an isolated RMII or D1 derivative",
    )
    value = canonical(path).replace(chr(92), "/").lower()
    require(value.startswith(root + "/"), "File is outside the explicit fresh D1 project")


def inspect_fresh_s2p(path, expected_sha256, source_directory):
    require_fresh_path(path, source_directory)
    require(
        expected_sha256 not in (OLD_S2P_SHA256, OLD_D0_PIN73_S2P_SHA256),
        "Previously simulated TXD0 Touchstone is forbidden",
    )
    require(sha256(path) == expected_sha256, "Fresh Touchstone hash differs")
    with open(path, "rb") as stream:
        text = stream.read().decode("utf-8-sig")
    ports = re.findall(r"^!\s*Port\[(\d+)\]\s*=\s*(\S+)\s*$", text, re.M)
    require(
        ports == [("1", RECEIVER_NODE), ("2", DRIVER_NODE)],
        "Fresh Touchstone endpoint/order mismatch; pin128 data is not reusable",
    )
    tokens, option = [], None
    for raw in text.splitlines():
        line = raw.split("!", 1)[0].strip()
        if not line:
            continue
        if line.startswith("#"):
            require(option is None and not tokens, "Unexpected Touchstone option record")
            option = line[1:].lower().split()
        else:
            require(
                option is not None and not line.startswith("["), "Unsupported Touchstone format"
            )
            tokens.extend(line.split())
    require(option == ["hz", "s", "ri", "r", "50"], "Expected fresh50ohm RI network")
    require(len(tokens) >= 27 and len(tokens) % 9 == 0, "Incomplete two-port records")
    values = [float(value.replace("D", "e").replace("d", "e")) for value in tokens]
    require(all(not math.isnan(x) and not math.isinf(x) for x in values), "Nonfinite S data")
    frequencies = values[::9]
    require(
        frequencies[0] == 0 and abs(frequencies[-1] - 5e9) <= 1,
        "Expected the newly extracted0..5GHz network",
    )
    require(all(b > a for a, b in zip(frequencies, frequencies[1:])), "Frequency not increasing")
    require(sha256(path) == expected_sha256, "Touchstone changed while inspecting")
    return {
        "ports": 2,
        "port_names": [RECEIVER_NODE, DRIVER_NODE],
        "frequency_points": len(frequencies),
        "start_hz": 0,
        "stop_hz": frequencies[-1],
        "normalization_ohm": 50,
        "normalization_is_measured_trace_impedance": False,
    }


def prepare_refinement(config):
    """Write a new50ps/passive SP; no API calls, edits of originals, or solving."""
    case = config["case_stem"]
    require(
        case in ALLOWED_CASES and config["driver_resistance_ohm"] == ALLOWED_CASES[case],
        "Unreviewed fresh pin74 diagnostic",
    )
    original = canonical(config["original_netlist_path"])
    target = canonical(config["output_netlist_path"])
    require_fresh_path(original, config["fresh_source_directory"])
    require_fresh_path(target, config["fresh_source_directory"])
    require(os.path.basename(original) == "p74a.sp", "Expected newly generated p74a source")
    require(os.path.basename(target) == case + ".sp", "Wrong new diagnostic filename")
    require(
        not os.path.exists(target) and os.path.isdir(os.path.dirname(target)),
        "New diagnostic file exists or parent directory missing",
    )
    require(sha256(original) == config["original_netlist_sha256"], "Fresh source hash mismatch")
    s2p_facts = inspect_fresh_s2p(
        config["s2p_path"], config["s2p_sha256"], config["fresh_source_directory"]
    )
    with open(original, "rb") as stream:
        text = stream.read().decode("utf-8-sig")
    original_eyes = [line for line in records(text) if line.startswith("AEYESOURCEEYESRC0 ")]
    require(len(original_eyes) == 1, "Expected exactly one original D1 diagnostic source")
    original_stimulus = fields(original_eyes[0])
    original_ui = original_stimulus.get("ui")
    require(
        original_ui in ("5ns", "20ns") and original_stimulus.get("datalist") == "#10101010",
        "Original D1 source must have the observed 5ns or 20ns UI and known pattern",
    )
    active_ui_count = sum(len(re.findall(r"\bui\s*=", record, re.I)) for record in records(text))
    require(active_ui_count == 1, "Ambiguous active source UI token")
    if original_ui == "5ns":
        # Edit only lines belonging to the active eye-source record. Generated
        # '* .EYE ... ui=...' comments are neither active sources nor edit targets.
        ui_pattern = re.compile(r"\bui\s*=\s*(?:\"5ns\"|'5ns'|5ns)(?=\s|$)", re.I)
        chunks, replacements, in_eye_source = [], 0, False
        for line in text.splitlines(True):
            stripped = line.strip()
            if not stripped or stripped.startswith("*"):
                chunks.append(line)
                continue
            if not stripped.startswith("+"):
                in_eye_source = stripped.startswith("AEYESOURCEEYESRC0 ")
            if in_eye_source:
                line, count = ui_pattern.subn("ui=20ns", line, 1)
                replacements += count
            chunks.append(line)
        text = "".join(chunks)
        require(replacements == 1, "Original 5ns source token differs from observed syntax")
    require(
        "ETH_TXD0_" not in text and not re.search(r"\bpin_name\s*=\s*(?:73|128)\b", text),
        "TXD0 or old pin73/pin128 binding is forbidden",
    )
    require(
        not re.search(r"\b(?:maxstep|relref)\s*=", text, re.I),
        "Generated source already has unreviewed transient overrides",
    )
    require(
        len(re.findall(r"\benforce_passivity=[01]\b", text)) == 1,
        "Expected one original ModelTS passivity setting",
    )
    text = re.sub(r"\benforce_passivity=[01]\b", "enforce_passivity=1", text)
    tran = re.findall(r"^\s*\.TRAN\s+(\S+)\s+(\S+)\s*$", text, re.M | re.I)
    require(len(tran) == 1 and float(tran[0][1]) == 4e-7, "Expected original400ns transient")
    # IronPython's module-level re.sub lacks the CPython flags argument.
    text = re.compile(r"^\s*\.TRAN\s+\S+\s+\S+\s*$", re.M | re.I).sub(
        ".option maxstep=5E-11\n.TRAN 1E-11 4E-07",
        text,
        1,
    )
    if config["driver_resistance_ohm"] != 0:
        old = "Vcnct1 n1 " + DRIVER_NODE + " DC 0"
        require(text.count(old) == 1, "Original driver link differs")
        text = text.replace(
            old, "R_DAMP n1 " + DRIVER_NODE + " %g" % config["driver_resistance_ohm"]
        )
    result = dict(config)
    result.update(
        netlist_path=target,
        expected_maxstep_s=5e-11,
        fresh_s2p=s2p_facts,
        fresh_driver_pin="74",
        signal_net="ETH_TXD1",
        stimulus_derivation={
            "original_ui": original_ui,
            "derived_ui": "20ns",
            "ui_changed_in_new_netlist_only": original_ui == "5ns",
            "original_pattern": original_stimulus["datalist"],
            "original_netlist_sha256": config["original_netlist_sha256"],
            "scope": "Stimulus-only derivative; extracted PCB S2P is unchanged",
        },
    )
    verify_netlist(text, result)
    fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    with os.fdopen(fd, "wb") as stream:
        stream.write(text.encode("utf-8"))
    result["netlist_sha256"] = sha256(target)
    require(sha256(original) == config["original_netlist_sha256"], "Fresh original changed")
    write_new_json(target + ".preparation.json", result)
    return result


def records(text):
    result = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("*"):
            continue
        if line.startswith("+"):
            require(bool(result), "Continuation without an element")
            result[-1] += " " + line[1:].strip()
        else:
            result.append(line)
    return result


def fields(record):
    return dict(
        (key.lower(), value.strip("\"'"))
        for key, value in re.findall(
            r"([A-Za-z_][A-Za-z_0-9]*)\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s]+)", record
        )
    )


def verify_netlist(text, config):
    driver_model = config.get("driver_model", "io8_ft_hs_3v3")
    require(
        driver_model in ("io8_ft_hs_3v3", "io8_ft_fs_3v3"),
        "Only explicit FS/HS 3.3 V typical sensitivity is supported",
    )
    lines = records(text)
    ibis = [line for line in lines if line.lower().startswith("b_io8_")]
    require(len(ibis) == 2, "Expected exactly the two reviewed IBIS instances")
    expected = [
        (driver_model, "stm32h723_730_733_lqfp144", "74", "__output__"),
        ("diosh8_pupd_3vo_3p3i", "lan8742i", "18", "__input__"),
    ]
    for record, (model, component, pin, mode) in zip(ibis, expected):
        expected_node = "n1" if pin == "74" else "n2"
        require(record.split()[3] == expected_node, "Wrong IBIS board-side node")
        actual = fields(record)
        for key, value in {
            "model": model,
            "comp_name": component,
            "pin_name": pin,
            "buffer_mode": mode,
            "use_buffer_mode": "true",
            "pkg_selector": "2",
            "typ": "typ",
            "buffer": "input_output",
        }.items():
            require(actual.get(key) == value, "IBIS binding mismatch: " + key)
    models = [line for line in lines if line.lower().startswith(".model modelts ")]
    require(len(models) == 1, "Expected one ModelTS model")
    model_fields = fields(models[0])
    require(model_fields.get("enforce_passivity") == "1", "Passivity must be enabled")
    tstone = model_fields.get("tstonefile", "")
    if not os.path.isabs(tstone):
        tstone = os.path.join(os.path.dirname(config["netlist_path"]), tstone)
    require(canonical(tstone) == canonical(config["s2p_path"]), "Wrong Touchstone file")
    require(not re.search(r"\brelref\s*=", text, re.I), "Unsupported relref option")
    tran = [line.split() for line in lines if line.upper().startswith(".TRAN ")]
    require(len(tran) == 1 and len(tran[0]) == 3, "Unexpected transient syntax")
    require(float(tran[0][1]) == 1e-11, "Expected diagnostic 10 ps tstep")
    require(float(tran[0][2]) == 4e-7, "Expected 400 ns stop")
    option_values = [
        fields(line)["maxstep"]
        for line in lines
        if line.lower().startswith(".option ") and "maxstep" in fields(line)
    ]
    require(len(option_values) == 1, "One explicit maximum timestep required")
    require(float(option_values[0]) == config["expected_maxstep_s"], "Wrong maxstep")
    require(config["expected_maxstep_s"] == 5e-11, "Only reviewed 50 ps cases supported")
    resistor = config["driver_resistance_ohm"]
    expected_connection = (
        "Vcnct1 n1 " + DRIVER_NODE + " DC 0"
        if resistor == 0
        else "R_DAMP n1 " + DRIVER_NODE + " %g" % resistor
    )
    require(expected_connection in lines, "Driver connection/resistance mismatch")
    require("Vcnct2 n2 " + RECEIVER_NODE + " DC 0" in lines, "Wrong receiver node")
    require(
        "S1 " + RECEIVER_NODE + " " + DRIVER_NODE + ' FQMODEL="ModelTS"' in lines,
        "Wrong board-port binding",
    )
    components = [line.split()[0] for line in lines if not line.startswith(".")]
    extra_rlc = [name for name in components if name[0].upper() in "RLC"]
    require(extra_rlc == ([] if resistor == 0 else ["R_DAMP"]), "Unexpected added RLC")
    eye = [line for line in lines if line.startswith("AEYESOURCEEYESRC0 ")]
    require(len(eye) == 1, "One reviewed eye source required")
    ef = fields(eye[0])
    require(ef.get("ui") == "20ns" and ef.get("datalist") == "#10101010", "Wrong pattern")
    return {
        "driver_resistance_ohm": resistor,
        "requested_maxstep_s": float(option_values[0]),
        "driver_model": driver_model,
        "corner": "typ",
    }


def parse_log(text, expected_maxstep_s):
    require("Simulation succeeded" in text, "Native simulation did not report success")
    require(not re.search(r"(?:\(error\)|unknown.*relref)", text, re.I), "Native error/relref")
    matches = re.findall(r"\bmaxstep=([0-9.eE+\-]+)", text)
    require(len(matches) == 1, "Expected one actual native maxstep record")
    step = float(matches[0])
    require(abs(step / expected_maxstep_s - 1) < 1e-9, "Native maxstep differs")
    nonpassive = bool(re.search(r"fit is not passive", text, re.I))
    passive = bool(re.search(r"fit (?:is )?passive\b", text, re.I)) and not nonpassive
    require(passive, "Native model fit not confirmed passive")
    steps = re.findall(r"\btimesteps=(\d+)", text)
    return {
        "simulation_succeeded": True,
        "fit_passive": True,
        "actual_maxstep_s": step,
        "native_steps": int(steps[0]) if len(steps) == 1 else None,
        "fit_error_records": [
            float(x) for x in re.findall(r"Final error:\s*([0-9.eE+\-]+)", text)
        ],
        "warnings": [line.strip() for line in text.splitlines() if "(warning)" in line],
    }


def write_new_json(path, value):
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    with os.fdopen(fd, "wb") as stream:
        stream.write((json.dumps(value, indent=2) + "\n").encode("utf-8"))


def create_report(module, name, node):
    module.CreateReport(
        name,
        "Standard",
        "Rectangular Plot",
        "TRAN",
        [
            "NAME:Context",
            "SimValueContext:=",
            [
                1,
                0,
                2,
                0,
                False,
                False,
                -1,
                1,
                0,
                1,
                1,
                "",
                0,
                0,
                "DE",
                False,
                "0",
                "DP",
                False,
                "20000000",
                "DT",
                False,
                "0.001",
                "WE",
                False,
                "4E-07",
                "WM",
                False,
                "4E-07",
                "WN",
                False,
                "0",
                "WS",
                False,
                "0s",
            ],
        ],
        ["Time:=", ["All"]],
        ["X Component:=", "Time", "Y Component:=", ["V(" + node + ")"]],
        [],
    )


def run_case(desktop, config):
    """Operate only on the caller's already-open fresh pin74 diagnostic design."""
    case = config["case_stem"]
    require(case in ALLOWED_CASES, "Only explicit p74b/p74r/p74s/p74t diagnostic cases allowed")
    require(config["driver_resistance_ohm"] == ALLOWED_CASES[case], "Wrong case resistor")
    step = float(config["expected_maxstep_s"])
    require(not math.isnan(step) and not math.isinf(step), "Nonfinite maxstep")
    netlist = canonical(config["netlist_path"])
    s2p = canonical(config["s2p_path"])
    require_fresh_path(netlist, config["fresh_source_directory"])
    inspect_fresh_s2p(s2p, config["s2p_sha256"], config["fresh_source_directory"])
    original = canonical(config["original_netlist_path"])
    require_fresh_path(original, config["fresh_source_directory"])
    require(sha256(original) == config["original_netlist_sha256"], "Fresh original hash differs")
    require(os.path.basename(netlist) == case + ".sp", "Netlist filename differs")
    require(sha256(netlist) == config["netlist_sha256"], "Netlist hash mismatch")
    require(sha256(s2p) == config["s2p_sha256"], "Touchstone hash mismatch")
    with open(netlist, "rb") as stream:
        facts = verify_netlist(stream.read().decode("utf-8-sig"), config)
    project = desktop.GetActiveProject()
    require(project is not None and str(project.GetName()) == case, "Wrong active project")
    design = project.GetActiveDesign()
    require(design is not None, "No active design")
    require(str(design.GetDesignType()) == "Circuit Netlist", "Not a netlist-only design")
    require(
        canonical(str(project.GetPath())) == canonical(os.path.dirname(netlist)),
        "Active project directory differs from netlist directory",
    )
    output = canonical(config["output_dir"])
    require_fresh_path(output, config["fresh_source_directory"])
    require(not os.path.exists(output), "Output directory already exists")
    require(os.path.isdir(os.path.dirname(output)), "Output parent does not exist")
    os.mkdir(output)
    target = os.path.join(output, case + "-run.aedt")
    summary = {
        "case": case,
        "status": "PREPARED",
        "netlist_sha256": sha256(netlist),
        "s2p_sha256": sha256(s2p),
        "fresh_original_netlist_sha256": sha256(original),
        "fresh_driver_pin": "74",
        "old_pin128_route_reused": False,
        "old_txd0_route_reused": False,
        "signal_net": "ETH_TXD1",
        "stimulus_derivation": config.get("stimulus_derivation"),
        "requested": facts,
        "driver_model": facts["driver_model"],
        "model_sensitivity": config.get("model_sensitivity"),
        "firmware_slew_verified": False,
        "board_pass": False,
    }
    try:
        project.SaveAs(target, False)
        require(os.path.isfile(target), "SaveAs project file missing")
        require(str(project.GetName()) == case + "-run", "SaveAs active name mismatch")
        require(canonical(str(project.GetPath())) == output, "SaveAs directory mismatch")
        summary["status"] = "DERIVATIVE_SAVED"
        began = time.time()
        design.Analyze()
        summary["status"] = "ANALYZE_RETURNED"
        fallback = target + "results"
        result_root = fallback
        try:
            reported = str(design.GetResultsDirectory())
            if reported:
                result_root = canonical(reported)
        except Exception:
            summary["results_directory_api_available"] = False
        require(
            canonical(result_root).startswith(output + os.sep), "Results escaped new directory"
        )
        require(os.path.isdir(result_root), "Native results directory missing")
        logs = []
        total = 0
        for directory, _, names in os.walk(result_root):
            total += len(names)
            require(total <= 5000, "Unexpected result-directory size")
            for name in names:
                if name.endswith(".cir.log"):
                    path = os.path.join(directory, name)
                    require(os.path.getmtime(path) >= began - 2, "Stale native circuit log")
                    logs.append(path)
        require(len(logs) == 1, "One fresh native .cir.log required")
        with open(logs[0], "rb") as stream:
            summary["native_log"] = parse_log(
                stream.read().decode("utf-8", "replace"), config["expected_maxstep_s"]
            )
        summary["native_log_sha256"] = sha256(logs[0])
        # Keep result metadata private/ignored; do not publish host/path-bearing native warnings.
        module = design.GetModule("ReportSetup")
        existing = set(str(x) for x in module.GetAllReportNames())
        exports = []
        for role, node in [
            ("driver_pcb_pad", DRIVER_NODE),
            ("driver_before_resistor", "n1"),
            ("receiver", RECEIVER_NODE),
        ]:
            report = "ARC " + case + " " + role
            require(report not in existing, "Report name already exists")
            create_report(module, report, node)
            filename = case + "-" + role + ".csv"
            path = os.path.join(output, filename)
            require(not os.path.exists(path), "Export already exists")
            module.ExportToFile(report, path)
            require(os.path.isfile(path) and os.path.getsize(path) > 100, "CSV export missing")
            exports.append(
                {
                    "role": role,
                    "file": filename,
                    "bytes": os.path.getsize(path),
                    "sha256": sha256(path),
                }
            )
        project.Save()
        summary["exports"] = exports
        summary["status"] = "NATIVE_TRANSIENT_AND_EXPORTS_COMPLETED_NO_ACCEPTANCE"
    except Exception as exc:
        summary["failure_stage"] = summary["status"]
        summary["status"] = "STOPPED"
        summary["error_type"] = type(exc).__name__
        summary["error"] = str(exc)
        raise
    finally:
        summary["source_netlist_preserved"] = sha256(netlist) == config["netlist_sha256"]
        summary["source_s2p_preserved"] = sha256(s2p) == config["s2p_sha256"]
        summary["fresh_original_preserved"] = sha256(original) == config["original_netlist_sha256"]
        write_new_json(os.path.join(output, case + "-run-summary.json"), summary)
    require(
        summary["source_netlist_preserved"]
        and summary["source_s2p_preserved"]
        and summary["fresh_original_preserved"],
        "Source file changed during native run",
    )
    return summary
