"""Prepare/run a NEW full18-port RMII diagnostic in native AEDT IronPython2.7.

No project creation/opening or automatic solve. prepare_refinement(config)
creates a new input from exact fresh r9 SP/S18P. Open it manually, then run_case.
Existing source RLCs remain embedded in the coupled channel; never add them twice.
Logic-control source impedance is not an external50ohm trace termination.
"""

import hashlib
import json
import math
import os
import re
import time

ALLOWED_CASES = {"r9b": 0, "r9s": 47, "r9t": 68}
SOURCE_RUN = "rmc425c95f56b8e"
SP_SHA256 = "0910e7fc9913cd896ac66f08e78b1efbb08a09dbfdc3f5de0caf076b0c88694d"
NETWORK_SHA256 = "09baba50c815f4e191f32edf887fd1a6538c012ea296be7ed879bedee9033f4d"
LAN_SHA256 = "364ad0d4bf782733350b9a7e6edbcf3d1d0ea48abc94e37629412f3926faffdc"
ST_LF_SHA256 = "e9746fc78563eaff3bebc55afdac4f5f3b8732f081f8bf264158bd469b7b3261"
PORTS = [
    "ETH_CRS_DV_43_STM32H723ZGT6_U1",
    "ETH_MDC_13_LAN8742AI-CZ-TR_U9",
    "ETH_MDC_27_STM32H723ZGT6_U1",
    "ETH_MDIO_12_LAN8742AI-CZ-TR_U9",
    "ETH_MDIO_36_STM32H723ZGT6_U1",
    "ETH_REF_CLK_35_STM32H723ZGT6_U1",
    "ETH_RXD0_44_STM32H723ZGT6_U1",
    "ETH_RXD1_45_STM32H723ZGT6_U1",
    "ETH_TXD0_17_LAN8742AI-CZ-TR_U9",
    "ETH_TXD0_73_STM32H723ZGT6_U1",
    "ETH_TXD1_18_LAN8742AI-CZ-TR_U9",
    "ETH_TXD1_74_STM32H723ZGT6_U1",
    "ETH_TX_EN_16_LAN8742AI-CZ-TR_U9",
    "ETH_TX_EN_126_STM32H723ZGT6_U1",
    "_9N2035_14_LAN8742AI-CZ-TR_U9",
    "_9N2975_7_LAN8742AI-CZ-TR_U9",
    "_9N3022_8_LAN8742AI-CZ-TR_U9",
    "_9N3119_11_LAN8742AI-CZ-TR_U9",
]
# Instance order is exact generated r9 evidence, not a guessed port order.
BINDINGS = [
    ("U1", "27", True, PORTS[2]),
    ("U1", "36", True, PORTS[4]),
    ("U1", "73", True, PORTS[9]),
    ("U1", "74", True, PORTS[11]),
    ("U1", "126", True, PORTS[13]),
    ("U9", "7", True, PORTS[15]),
    ("U9", "11", True, PORTS[17]),
    ("U9", "8", True, PORTS[16]),
    ("U9", "14", True, PORTS[14]),
    ("U9", "13", False, PORTS[1]),
    ("U9", "12", False, PORTS[3]),
    ("U9", "17", False, PORTS[8]),
    ("U9", "18", False, PORTS[10]),
    ("U9", "16", False, PORTS[12]),
    ("U1", "44", False, PORTS[6]),
    ("U1", "45", False, PORTS[7]),
    ("U1", "43", False, PORTS[0]),
    ("U1", "35", False, PORTS[5]),
]
SOURCE_FILES = {
    "p.siwaveresults/Designer/r9.sp": SP_SHA256,
    "p.siwaveresults/Designer/r9.s18p": NETWORK_SHA256,
    "p.siwaveresults/0000_Siwizard_Sim/0000_Siwizard_Sim.cfg": (
        "0767ee95abc6c4f487eba45a942de29a27fefb79188c360bf9cce5ffb6498866"
    ),
    "corrected-rmii.ce": "ef5ca028efabe003cc02a27bcfa012d2e26cb3073f4f497e7f6f9511f87d45cd",
    "rmii-resistor-correction-preparation.json": (
        "6a964324d62a73171a680fb4a17fdb7671d2b38739ae75e2e0a8900f17ea6fa1"
    ),
    "rmii-batch-preparation.json": (
        "0746edf0d90eb02697185cabaab16e4a636e5c858f65cedf315350f360542756"
    ),
}
UI_NS = (200, 200, 20, 20, 20, 20, 20, 20, 10)


def require_fresh_path(path, source_directory):
    root = canonical(source_directory)
    require(
        os.path.basename(root) == SOURCE_RUN and os.path.basename(os.path.dirname(root)) == "runs",
        "Only the pinned corrected RMII run is allowed",
    )
    require(canonical(path).startswith(root + os.sep), "Path escaped the corrected run")


def preserve_sources(source_directory):
    for relative, expected in SOURCE_FILES.items():
        path = os.path.join(source_directory, *relative.split("/"))
        require_fresh_path(path, source_directory)
        require(sha256(path) == expected, "Original extraction/preparation changed: " + relative)


def inspect_fresh_s2p(path, expected_sha256, source_directory):
    """Historical function name retained only for the reviewed run-core call site."""
    require_fresh_path(path, source_directory)
    require(
        expected_sha256 == NETWORK_SHA256 and sha256(path) == NETWORK_SHA256,
        "Wrong fresh full18-port channel",
    )
    with open(path, "rb") as stream:
        text = stream.read().decode("ascii")
    comments = re.findall(r"^!\s*Port\[(\d+)\]\s*=\s*(\S+)\s*$", text, re.M)
    require(
        comments == [(str(i + 1), node) for i, node in enumerate(PORTS)],
        "Fresh18-port ordered endpoints differ",
    )
    tokens, option = [], None
    for raw in text.splitlines():
        line = raw.split("!", 1)[0].strip()
        if not line:
            continue
        if line.startswith("#"):
            require(option is None and not tokens, "Unexpected network option")
            option = line[1:].lower().split()
        else:
            require(option is not None and not line.startswith("["), "Unsupported network format")
            tokens.extend(line.split())
    require(option == ["hz", "s", "ri", "r", "50"], "Expected native RI/50ohm channel")
    width = 1 + 2 * 18 * 18
    require(len(tokens) == 827 * width, "Expected827 complete18x18 records")
    values = [float(value) for value in tokens]
    require(all(not math.isnan(x) and not math.isinf(x) for x in values), "Nonfinite network")
    frequencies = values[::width]
    require(
        frequencies[0] == 0 and abs(frequencies[-1] - 5e9) < 1,
        "Wrong fresh extraction frequency extent",
    )
    require(all(b > a for a, b in zip(frequencies, frequencies[1:])), "Nonmonotonic frequency")
    return {
        "ports": 18,
        "frequency_points": 827,
        "start_hz": 0,
        "stop_hz": 5e9,
        "normalization_ohm": 50,
        "normalization_is_measured_trace_impedance": False,
    }


def model_files(text):
    found = {}
    for record in records(text):
        if not record.lower().startswith("b_io8_"):
            continue
        value = fields(record)
        path = value["file"]
        name = os.path.basename(path)
        require(name in ("stm32h723_730_733_lqfp144.ibs", "lan8742i.ibs"), "Unknown model file")
        if path in found:
            continue
        with open(path, "rb") as stream:
            data = stream.read()
        if name.startswith("stm32"):
            require(
                # IronPython2 rb.read() is str while b literals are bytes; use
                # ASCII-encoded buffers for both runtimes without changing data.
                hashlib.sha256(
                    data.replace("\r\n".encode("ascii"), "\n".encode("ascii"))
                ).hexdigest() == ST_LF_SHA256,
                "ST model data differs from reviewed vendor file",
            )
        else:
            require(
                hashlib.sha256(data).hexdigest() == LAN_SHA256,
                "PHY model differs from reviewed vendor file",
            )
        found[path] = hashlib.sha256(data).hexdigest()
    require(len(found) == 2, "Expected exactly two private vendor model files")
    return found


def transform(original, resistance):
    """Surgical active-record changes; original files and S18P remain immutable."""
    require(resistance in (0, 47, 68), "Unreviewed optional source resistance")
    lines, changed = [], {"model": 0, "tran": 0, "eyes": 0, "series": 0}
    optional = {3: ("TXD0", PORTS[9]), 4: ("TXD1", PORTS[11]), 5: ("TX_EN", PORTS[13])}
    for line in original.splitlines(True):
        value = line.strip()
        if value.lower().startswith(".model modelts "):
            line, count = re.compile(r"\benforce_passivity=0\b", re.I).subn(
                "enforce_passivity=1", line, 1
            )
            changed["model"] += count
        elif value.upper().startswith(".TRAN "):
            require(
                value.upper().split() == [".TRAN", "5E-11", "2.5E-08"],
                "Original transient differs",
            )
            line = ".option maxstep=5E-11\n.TRAN 1E-11 4E-07\n"
            changed["tran"] += 1
        elif value.upper().startswith("AEYESOURCEEYESRC"):
            index = int(value.split()[0][len("AEYESOURCEEYESRC") :])
            require(0 <= index < 9, "Unexpected logical source index")
            line, count = re.compile(r"\bUI=5ns(?=\s|$)", re.I).subn(
                "UI=" + str(UI_NS[index]) + "ns", line, 1
            )
            require(count == 1, "Original active source UI differs")
            line, count = re.compile(r"\bREPEAT_COUNT=5(?=\s|$)", re.I).subn(
                "REPEAT_COUNT=100", line, 1
            )
            require(count == 1, "Original source repetition differs")
            changed["eyes"] += 1
        elif resistance:
            match = re.match(r"^Vcnct([345])\s", value)
            if match:
                index = int(match.group(1))
                name, node = optional[index]
                require(
                    value == "Vcnct%d n%d %s DC 0" % (index, index, node),
                    "Optional-source branch differs",
                )
                line = "R_SER_%s n%d %s %g\n" % (name, index, node, resistance)
                changed["series"] += 1
        lines.append(line)
    require(
        changed == {"model": 1, "tran": 1, "eyes": 9, "series": 3 if resistance else 0},
        "Ambiguous source transformation",
    )
    return "".join(lines)


def verify_netlist(text, config):
    rows = records(text)
    buffers = [r for r in rows if r.lower().startswith("b_io8_")]
    require(len(buffers) == 18, "Exactly18 buffers required")
    for index, (record, binding) in enumerate(zip(buffers, BINDINGS), 1):
        ref, pin, output, pad = binding
        value = fields(record)
        require(record.split()[0] == "b_io8_" + str(index), "IBIS instance order differs")
        require(
            value["model"] == ("io8_ft_fs_3v3" if ref == "U1" else "diosh8_pupd_3vo_3p3i")
            and value["comp_name"] == ("stm32h723_730_733_lqfp144" if ref == "U1" else "lan8742i")
            and value["pin_name"] == pin
            and value["typ"] == "typ"
            and value["buffer_mode"] == ("__output__" if output else "__input__")
            and value["buffer"] == "input_output"
            and value["use_buffer_mode"] == "true"
            and value["pkg_selector"] == "2",
            "Wrong pin/model/mode/package binding",
        )
        require(
            os.path.basename(value["file"])
            == ("stm32h723_730_733_lqfp144.ibs" if ref == "U1" else "lan8742i.ibs"),
            "IBIS component is bound to the wrong vendor file",
        )
        branch = [r for r in rows if r.startswith("Vcnct%d " % index)]
        optional = index in (3, 4, 5) and config["driver_resistance_ohm"] > 0
        if optional:
            require(not branch, "Zero-volt parallel branch remains beside candidate resistor")
        else:
            require(
                branch == ["Vcnct%d n%d %s DC 0" % (index, index, pad)],
                "External-pad connection differs",
            )
    resistors = [r for r in rows if r.startswith("R_SER_")]
    resistance = config["driver_resistance_ohm"]
    expected_resistors = (
        [
            "R_SER_%s n%d %s %g" % (label, index, PORTS[port], resistance)
            for label, index, port in (("TXD0", 3, 9), ("TXD1", 4, 11), ("TX_EN", 5, 13))
        ]
        if resistance
        else []
    )
    require(resistors == expected_resistors, "Wrong candidate-resistor count/value/attachment")
    networks = [r for r in rows if r.startswith("S1 ")]
    require(
        len(networks) == 1 and networks[0].split()[1:19] == PORTS,
        "Full18-port coupled node order changed",
    )
    network_models = [r for r in rows if r.lower().startswith(".model modelts ")]
    require(len(network_models) == 1, "One coupled network model required")
    network = fields(network_models[0])
    require(
        network["enforce_passivity"] == "1"
        and canonical(network["tstonefile"]) == canonical(config["network_path"]),
        "Wrong network or passive fit disabled",
    )
    sources = [r for r in rows if r.upper().startswith("AEYESOURCEEYESRC")]
    require(len(sources) == 9, "Nine logical controls required")
    for i, source in enumerate(sources):
        value = fields(source)
        require(
            source.split()[:2] == ["AEYESOURCEEYESRC" + str(i), "eyesrc_driver" + str(i)]
            and value["ui"] == str(UI_NS[i]) + "ns"
            and value["repeat_count"] == "100"
            and value["datalist"] == "#10101010"
            and float(value["resistance"]) == 50
            and float(value["vlow"]) == 0
            and float(value["vhigh"]) == 1,
            "Wrong logical-control stimulus",
        )
    require(
        [r.upper() for r in rows if r.upper().startswith(".TRAN ")] == [".TRAN 1E-11 4E-07"],
        "Wrong transient duration",
    )
    require(
        [r.lower() for r in rows if r.lower().startswith(".option maxstep=")]
        == [".option maxstep=5e-11"],
        "Wrong maximum step",
    )
    return {
        "driver_resistance_ohm": config["driver_resistance_ohm"],
        "requested_maxstep_s": 5e-11,
        "driver_model": "io8_ft_fs_3v3",
        "corner": "typ",
        "clock_ui_ns": 10,
        "rmii_data_ui_ns": 20,
        "management_ui_ns": 200,
        "duration_s": 4e-7,
        "coherent_protocol_or_internal_tco_model": False,
    }


def prepare_refinement(config):
    root = canonical(config["fresh_source_directory"])
    case = config["case_stem"]
    require(case in ALLOWED_CASES, "Only reviewed full18-port cases allowed")
    preserve_sources(root)
    original = os.path.join(root, "p.siwaveresults", "Designer", "r9.sp")
    network = os.path.join(root, "p.siwaveresults", "Designer", "r9.s18p")
    inspect_fresh_s2p(network, NETWORK_SHA256, root)
    with open(original, "rb") as stream:
        text = stream.read().decode("utf-8-sig")
    ibs = model_files(text)
    folder = os.path.join(root, case + "-input")
    output = os.path.join(root, case + "-output")
    require(not os.path.exists(folder) and not os.path.exists(output), "Refuse reused case paths")
    derived = transform(text, ALLOWED_CASES[case])
    result = dict(config)
    result.update(
        original_netlist_path=original,
        original_netlist_sha256=SP_SHA256,
        network_path=network,
        network_sha256=NETWORK_SHA256,
        netlist_path=os.path.join(folder, case + ".sp"),
        output_dir=output,
        driver_resistance_ohm=ALLOWED_CASES[case],
        expected_maxstep_s=5e-11,
        stimulus_derivation={
            "original_ui_ns": 5,
            "new_ui_ns_by_source": list(UI_NS),
            "repeat_count": 100,
            "functional_tco_implemented": False,
        },
        vendor_model_file_hashes=ibs,
    )
    verify_netlist(derived, result)
    os.mkdir(folder)
    descriptor = os.open(
        result["netlist_path"], os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
    )
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(derived.encode("utf-8"))
    result["netlist_sha256"] = sha256(result["netlist_path"])
    require(
        result["netlist_sha256"] == hashlib.sha256(derived.encode("utf-8")).hexdigest(),
        "Native serialization changed netlist bytes",
    )
    preserve_sources(root)
    write_new_json(result["netlist_path"] + ".preparation.json", result)
    return result


def require(value, message):
    if not value:
        raise ValueError(message)


def sha256(path):
    with open(path, "rb") as stream:
        return hashlib.sha256(stream.read()).hexdigest()


def canonical(path):
    return os.path.normcase(os.path.realpath(os.path.abspath(path)))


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
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0))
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
        ["X Component:=", "Time", "Y Component:=", ["V(" + value + ")" for value in node]],
        [],
    )


def run_case(desktop, config):
    """Run only the caller's already-open new full18-port diagnostic netlist."""
    case = config["case_stem"]
    require(case in ALLOWED_CASES, "Only reviewed r9b/r9s/r9t cases allowed")
    require(config["driver_resistance_ohm"] == ALLOWED_CASES[case], "Wrong case resistor")
    step = float(config["expected_maxstep_s"])
    require(not math.isnan(step) and not math.isinf(step), "Nonfinite maxstep")
    netlist = canonical(config["netlist_path"])
    s2p = canonical(config["network_path"])
    require_fresh_path(netlist, config["fresh_source_directory"])
    inspect_fresh_s2p(s2p, config["network_sha256"], config["fresh_source_directory"])
    original = canonical(config["original_netlist_path"])
    require_fresh_path(original, config["fresh_source_directory"])
    require(sha256(original) == config["original_netlist_sha256"], "Fresh original hash differs")
    require(config["original_netlist_sha256"] == SP_SHA256, "Wrong original full RMII netlist")
    preserve_sources(config["fresh_source_directory"])
    require(os.path.basename(netlist) == case + ".sp", "Netlist filename differs")
    require(sha256(netlist) == config["netlist_sha256"], "Netlist hash mismatch")
    require(sha256(s2p) == config["network_sha256"], "Touchstone hash mismatch")
    with open(netlist, "rb") as stream:
        actual_text = stream.read().decode("utf-8-sig")
        facts = verify_netlist(actual_text, config)
    with open(original, "rb") as stream:
        original_text = stream.read().decode("utf-8-sig")
    require(
        actual_text == transform(original_text, ALLOWED_CASES[case]),
        "Derived circuit differs beyond reviewed stimulus/passivity/optional-R changes",
    )
    require(
        model_files(actual_text) == config["vendor_model_file_hashes"],
        "Vendor model files changed",
    )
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
        "network_sha256": sha256(s2p),
        "fresh_original_netlist_sha256": sha256(original),
        "logical_signals": 9,
        "network_ports": 18,
        "old_pin128_route_reused": False,
        "old_two_port_channel_reused": False,
        "scope": "Coupled nine-signal diagnostic; not coherent RMII/SMI traffic",
        "stimulus_derivation": config.get("stimulus_derivation"),
        "requested": facts,
        "driver_model": facts["driver_model"],
        "all_coupled_ports_preserved": True,
        "existing_series_resistors_already_embedded_in_channel": True,
        "internal_mac_tco_implemented": False,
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
        require(
            all(
                not math.isnan(v) and not math.isinf(v)
                for v in summary["native_log"]["fit_error_records"]
            ),
            "Nonfinite native fit error",
        )
        # Keep result metadata private/ignored; do not publish host/path-bearing native warnings.
        module = design.GetModule("ReportSetup")
        existing = set(str(x) for x in module.GetAllReportNames())
        exports = []
        for role, node in [
            ("all_pads", PORTS + ["n3", "n4", "n5"]),
            ("logic_controls", ["eyesrc_driver" + str(i) for i in range(9)]),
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
        summary["source_network_preserved"] = sha256(s2p) == config["network_sha256"]
        summary["fresh_original_preserved"] = sha256(original) == config["original_netlist_sha256"]
        preserve_sources(config["fresh_source_directory"])
        summary["all_six_extraction_sources_preserved"] = True
        require(
            model_files(actual_text) == config["vendor_model_file_hashes"],
            "Vendor model changed during run",
        )
        summary["vendor_model_files_preserved"] = True
        write_new_json(os.path.join(output, case + "-run-summary.json"), summary)
    require(
        summary["source_netlist_preserved"]
        and summary["source_network_preserved"]
        and summary["fresh_original_preserved"],
        "Source file changed during native run",
    )
    return summary
