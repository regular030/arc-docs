"""New reports/PNG exports from completed d8f; never open, solve or edit a circuit.

create(oDesktop, task_dir, source_dir, actual_analysis_json, its_SHA256, NEW_dir).
The existing completed d8f-run project must already be active. No project Save.
"""
import hashlib
import json
import os
import re

ADAPTER = ("aedt_run_rmii_dec8_d019c1d0.py", "d019c1d0fa63185748cd763e8ffb8e5083e51f2f43fb69142b524e9c1c28d6a6")
BASE = ("aedt_run_rmii18_case_dd1acbe0.py", "dd1acbe06b63e123712aabbc4c89dca275a8ff6cab5ef90c7458a75980f1d2fc")
MANIFEST_SHA = "11c8c958be9511078a1b992938d695a98041ca397c8a3365c9cf69556fec425f"
NETWORK_SHA = "e4550e10d0a5652433a1cb046a20dcf726e8950e641956f9d2c057f824c26606"
CSV_HASHES = {"all_pads": "be1ac36d3ebae3282810360a32ae3da235d7daef8a21b2356cdbc4594de65355", "logic_controls": "b92c6fb6d0ecc93d3bc6a1e4592deac41e249517c1c5dc23c3c06938bd2db52a"}
SIGNALS = ("TXD0", "TXD1", "TX_EN", "REF_CLK", "RXD0", "RXD1", "CRS_DV", "MDC", "MDIO_MAC_TO_PHY_ONLY")


def require(value, message):
    if not value:
        raise ValueError(message)


def read(path):
    with open(path, "rb") as stream:
        return stream.read()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def execute(source, path, namespace):
    exec(compile(source, path, "exec"), namespace)


def plot_specs(result, ports):
    require(result["status"] == "ACTUAL_NATIVE_DEC8_NINE_PATH_800NS_CHARACTERIZATION_NO_ACCEPTANCE" and result["case"] == "d8f", "Wrong completed waveform analysis")
    require(result["qualification_manifest_sha256"] == MANIFEST_SHA and result["network_sha256"] == NETWORK_SHA and result["observed_duration_s"] == 8e-7 and result["actual_maximum_step_s"] == 5e-11 and result["extra_aedt_resistance_ohm"] == 0, "Wrong actual channel/stimulus scope")
    require(result["native_solver"]["simulation_succeeded"] is True and result["native_solver"]["fit_passive"] is True, "Actual native completion/passivity missing")
    require(result["board_pass"] is False and result["timing_pass"] is False, "Wrong diagnostic acceptance scope")
    for role, sha in CSV_HASHES.items():
        require(result["exports"][role]["sha256"] == sha, "Wrong actual CSV identity")
    specs = []
    for signal in SIGNALS:
        path = result["paths"][signal]
        nodes = [path["driver_board_side_node"], path["receiver_pcb_pad_node"]]
        require(len(set(nodes)) == 2 and all(n in ports for n in nodes), "Wrong physical plot nodes")
        management = signal in ("MDC", "MDIO_MAC_TO_PHY_ONLY")
        if management:
            specs.append({"signal": signal, "view": "overview", "nodes": nodes, "display_window_s": [0., 8e-7]})
        directions = ("rising", "falling") if management or signal in ("TXD0", "TXD1") else ("rising",)
        for direction in directions:
            events = [e for e in path["events"] if e["direction"] == direction and e["receiver"]["unique_midpoint"]]
            require(bool(events), "No observed edge for plot:" + signal + " " + direction)
            t = min(e["control_midpoint_s"] for e in events)
            after = 18e-9 if management else (58e-9 if signal == "REF_CLK" else 8e-9)
            lo, hi = max(0., t - 2e-9), min(8e-7, t + after)
            require(0 <= lo < hi <= 8e-7, "Invalid observed-edge plot window")
            specs.append({"signal": signal, "view": direction, "nodes": nodes, "display_window_s": [lo, hi]})
    return specs


def create(desktop, task_directory, source_directory, analysis_file, expected_analysis_sha, new_directory):
    require(re.match(r"^[0-9a-f]{64}$", expected_analysis_sha), "Independent actual analysis SHA required")
    analysis = read(analysis_file)
    require(digest(analysis) == expected_analysis_sha, "Analysis bytes changed")
    source = os.path.abspath(source_directory)
    require(os.path.basename(source) == "r89bede8489ceb", "Wrong source run")
    adapter_path, base_path = os.path.join(task_directory, ADAPTER[0]), os.path.join(task_directory, BASE[0])
    require(digest(read(adapter_path)) == ADAPTER[1] and digest(read(base_path)) == BASE[1], "Frozen report dependency differs")
    a = {"__name__": "arc_d8f_reports_only"}
    execute(read(adapter_path), adapter_path, a)
    b = a["load_runner"](base_path, os.path.join(source, "dec8-channel-qualification.json"), MANIFEST_SHA)
    b["preserve_sources"](source)
    result = json.loads(analysis.decode("utf-8-sig"))
    specs = plot_specs(result, b["PORTS"])
    output_root = os.path.join(source, "d8f-output")
    for role, sha in CSV_HASHES.items():
        require(digest(read(os.path.join(output_root, "d8f-" + role + ".csv"))) == sha, "Actual plot CSV changed")
    project = desktop.GetActiveProject()
    require(project is not None and str(project.GetName()) == "d8f-run", "Only already-open completed d8f-run project allowed")
    require(b["canonical"](str(project.GetPath())) == b["canonical"](output_root), "Wrong active results directory")
    design = project.GetActiveDesign()
    require(design is not None and str(design.GetDesignType()) == "Circuit Netlist", "Wrong active design type")
    module = design.GetModule("ReportSetup")
    folder = os.path.abspath(new_directory)
    require(os.path.dirname(folder) == source and not os.path.exists(folder), "New output directory must be a direct source-run child")
    token = hashlib.sha256(folder.encode("utf-8")).hexdigest()[:6]
    for spec in specs:
        spec["report"] = "ARC D8F " + spec["signal"] + " " + spec["view"] + " " + token
    existing = set(str(v) for v in module.GetAllReportNames())
    require(not any(spec["report"] in existing for spec in specs), "New report name already exists")
    os.mkdir(folder)
    exports = []
    for spec in specs:
        name, nodes = spec["report"], spec["nodes"]
        a["create_report"](module, name, nodes)
        # Supported ReportSetup Scaling/AxisX properties, as used by official
        # PyAEDT CommonReport.edit_x_axis_scaling. This changes display only.
        lo, hi = spec["display_window_s"]
        module.ChangeProperty(["NAME:AllTabs", ["NAME:Scaling", ["NAME:PropServers", name + ":AxisX"], ["NAME:ChangedProps", ["NAME:Axis Scaling", "Value:=", "Linear"], ["NAME:Min", "Value:=", "%.12gns" % (lo * 1e9)], ["NAME:Max", "Value:=", "%.12gns" % (hi * 1e9)], ["NAME:Auto Units", "Value:=", False], ["NAME:Units", "Value:=", "ns"]]]])
        path = os.path.join(folder, spec["signal"].lower() + "-" + spec["view"] + "-native.png")
        require(not os.path.exists(path), "Refuse existing image")
        module.ExportImageToFile(name, path, 1600, 900)
        image = read(path)
        require(image.startswith("\x89PNG\r\n\x1a\n".encode("latin-1")) and len(image) > 1000, "Native PNG image missing or invalid")
        item = dict(spec)
        item.update(file=os.path.basename(path), bytes=len(image), sha256=digest(image), visual_review_completed=False)
        exports.append(item)
        print("NATIVE_PLOT " + name + " " + path)
    b["preserve_sources"](source)
    require(read(analysis_file) == analysis, "Analysis source changed")
    proof = {"status": "NATIVE_D8F_REPORTS_EXPORTED_REQUIRES_VISUAL_REVIEW", "analysis_sha256": expected_analysis_sha, "network_sha256": NETWORK_SHA, "exports": exports, "solver_called": False, "netlist_changed": False, "project_saved_by_helper": False, "display": "Driver and receiver voltage versus time; actual first-edge zooms, clock cycles and 800ns management overviews", "board_pass": False, "references": ["https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v261/en/Subsystems/Circuit/Subsystems/Circuit%20Scripting/Content/ExportImageToFileReporter.htm", "https://github.com/ansys/pyaedt/blob/main/src/ansys/aedt/core/visualization/report/common.py"]}
    proof_path = os.path.join(folder, "native-plot-manifest.json")
    fd = os.open(proof_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0))
    with os.fdopen(fd, "wb") as stream:
        stream.write((json.dumps(proof, sort_keys=True, indent=2) + "\n").encode("utf-8"))
    print("NATIVE_PLOT_MANIFEST_SHA256 " + digest(read(proof_path)))
    return proof
