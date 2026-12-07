"""Prepare U29-output-source sensitivity from solved 3 A copper case; never solve.

IronPython 2.7. Only the pinned, hash-checked reviewed helper is executed.
Old result r remains stored as baseline data; it is not a result for new source u.
No copper, materials, temperature, mesh or current-load setter is changed.
"""

import json
import math
import re

RUNS = "C:/Users/kunshpreetbaweja/arc/arc-docs/hardware/motherboard/simulation/runs"
SOURCE_DIR = RUNS + "/m611a4ad5bc6d"
SOURCE_FILE = SOURCE_DIR + "/p.siw"
PRIOR_REPORT = SOURCE_DIR + "/rail-case-summary.json"
DC_LOG = SOURCE_DIR + "/p.siwaveresults/0002_r/0002_r.simlog"
LOAD_TABLE = SOURCE_DIR + "/loads.dc"
SOURCE_TABLE = SOURCE_DIR + "/sources.dc"
HELPER_FILE = (
    "C:/Users/kunshpreetbaweja/arc/arc-docs/tools/siwave/siwave_gui_rail_cases_76ac53f.py"
)
HELPER_SHA256 = "31a98d25e2c2e03f704a464c70c6a9965e5ac23a6e57428661c0a34c9d1abfe7"
CASE_ID = "3v3_external_equal_3a"
OLD_SOURCE = "ARC_RAIL_VRM"
NEW_SOURCE = "ARC_U29_VRM"
EXPECTED_PART = "TPSM863253RDXR"
NETS = {"LOGIC_3V3", "GND"}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def load_helper(fs):
    code = fs.read_verified(HELPER_FILE, HELPER_SHA256)
    namespace = {"__name__": "arc_pinned_rail_helpers"}
    exec(compile(code, HELPER_FILE, "exec"), namespace)
    require("oApp" not in namespace, "Helper unexpectedly contains active application")
    return namespace


def snapshot(doc, h, allow_empty_selection=False):
    names = [str(value) for value in doc.ScrGetNetNameList()]
    selected = sorted(name for name in names if h["as_bool"](doc.ScrNetIsSelected(name)))
    require(
        set(selected) == NETS or (allow_empty_selection and not selected), "Selected nets differ"
    )
    pg = sorted(str(value) for value in doc.ScrGetPwrGndNetNameList())
    require(len(pg) == 2 and set(pg) == NETS, "Power/ground classification differs")
    layers = []
    for name, expected in h["STACK"]:
        thickness = float(doc.ScrGetLayerThickness(name))
        require(abs(thickness - expected) <= 0.000005, "Corrected layer thickness differs")
        layers.append((name, thickness, str(doc.ScrGetLayerMaterial(name))))
    return {"selected": selected, "power_ground": pg, "layers": layers, "nets": names}


def check_loads(doc, h, make_text, case):
    expected = ["ARC_RAIL_L%02d" % index for index in range(1, 15)]
    require(
        sorted(h["active_refs"](doc, "Current Sources")) == expected,
        "Expected exactly fourteen unchanged current loads",
    )
    require(
        len(case["loads"]) == 14 and abs(case["total_current_a"] - 3.0) < 1e-12,
        "Reviewed stimulus differs",
    )
    for name in expected:
        require(
            h["terminal_nets"](doc, name, "csource", make_text) == ("LOGIC_3V3", "GND"),
            "Current-load terminal nets differ",
        )
    require(
        not h["active_refs"](doc, "Ports") and not h["active_refs"](doc, "RLC"),
        "Unexpected ports or passive models",
    )
    return expected


def check_completed_dc(fs, prior):
    # IsSolutionDataAvailable is documented for SYZ only, not DC IR.
    require(
        prior.get("status") == "DCIR_COMPLETED_NUMERIC_EXPORTS_REVIEWED"
        and prior.get("completed") is True,
        "Reviewed completed DC status missing",
    )
    require(
        prior.get("adaptive_passes") == 6 and prior.get("temperature_c") == 100,
        "Reviewed DC conditions differ",
    )
    error = float(prior["final_error_percent"])
    require(
        not math.isnan(error) and not math.isinf(error) and 0 <= error <= 0.5,
        "Reviewed DC convergence error invalid",
    )
    require(
        abs(float(prior["load_current_a"]) - 3.0) < 1e-12, "Completed DC total current differs"
    )
    volts = prior["load_voltages_v"]
    expected = ["ARC_RAIL_L%02d" % index for index in range(1, 15)]
    require(set(volts) == set(expected), "Reviewed DC voltage inventory differs")
    for value in volts.values():
        value = float(value)
        require(
            not math.isnan(value) and not math.isinf(value) and 0 < value <= 3.3,
            "Reviewed DC load voltage invalid",
        )
    for path in (DC_LOG, LOAD_TABLE, SOURCE_TABLE):
        require(fs.exists(path) and fs.read(path).strip(), "DC evidence missing: " + path)
    log = fs.read(DC_LOG).lower()
    completed = [
        line
        for line in log.splitlines()
        if "completed" in line and "dc" in line and ("'r'" in line or '"r"' in line)
    ]
    require(
        completed and re.search(r"solution converged after\s+6\s+passes", log),
        "DC log does not prove completed and converged r",
    )
    observed = {}
    for line in fs.read(LOAD_TABLE).splitlines():
        refs = [ref for ref in expected if re.search(r"\b" + ref + r"\b", line)]
        if not refs:
            continue
        require(len(refs) == 1 and refs[0] not in observed, "DC table load identity ambiguous")
        fields = line.strip().split("\t")
        require(len(fields) >= 3, "DC table voltage column missing")
        value = float(fields[2])
        require(
            not math.isnan(value)
            and not math.isinf(value)
            and abs(value - float(volts[refs[0]])) < 0.0001,
            "DC table and reviewed voltage differ",
        )
        observed[refs[0]] = value
    require(set(observed) == set(expected), "DC table lacks fourteen load voltages")
    return {
        "log": DC_LOG,
        "loads": LOAD_TABLE,
        "sources": SOURCE_TABLE,
        "adaptive_passes": 6,
        "load_voltages_v": observed,
        "final_error_percent": error,
    }


def prepare(app, fs, make_text, stamp, h):
    require(re.match(r"^\d{8}T\d{13}Z$", stamp) is not None, "Invalid timestamp")
    doc = app.GetActiveProject()
    require(
        doc is not None
        and str(doc.GetName()) in ("p", "p.siw")
        and h["normalized"](doc.GetFileDir()) == h["normalized"](SOURCE_DIR),
        "Open solved m611a4ad5bc6d/p.siw before sensitivity preparation",
    )
    require(fs.exists(SOURCE_FILE) and fs.exists(PRIOR_REPORT), "Baseline files missing")
    original_hash = fs.digest(SOURCE_FILE)
    prior = json.loads(fs.read(PRIOR_REPORT))
    require(prior["case_id"] == CASE_ID, "Baseline case provenance differs")
    dc_evidence = check_completed_dc(fs, prior)
    record = prior["voltage_source"]
    require(
        record["reference"] == OLD_SOURCE
        and record["magnitude"] == 3.3
        and record["parasitic_resistance_ohm"] == 0.0,
        "Old source record differs",
    )
    require(
        (record["positive"]["reference"], record["positive"]["pin"]) == ("C53", "2")
        and (record["negative"]["reference"], record["negative"]["pin"]) == ("C53", "1"),
        "Old source physical endpoint creation record differs",
    )
    case = h["select_case"](CASE_ID)
    for number, (row, stimulus) in enumerate(zip(prior["current_loads"], case["loads"]), 1):
        require(
            row["reference"] == "ARC_RAIL_L%02d" % number
            and row["target_id"] == stimulus["target_id"],
            "Recorded load identity differs",
        )
        target = h["EMBEDDED_FACTS"]["targets"][stimulus["target_id"]]
        for side in ("positive", "negative"):
            require(
                (row[side]["reference"], row[side]["pin"], row[side]["net"])
                == (target[side]["component"], target[side]["pin"], target[side]["net"]),
                "Recorded load physical endpoint differs",
            )
        require(
            abs(float(row["magnitude"]) - stimulus["current_a"]) < 1e-12,
            "Recorded baseline current magnitude differs",
        )
    require(len(prior["current_loads"]) == 14, "Recorded baseline load count differs")
    key = fs.digest_text(stamp)
    require(re.match(r"^[0-9a-f]{64}$", key) is not None, "Invalid output identifier")
    folder = RUNS + "/u" + key[:12]
    destination = folder + "/p"
    require(
        len(h["native_path"](destination + ".siwaveresults/u/")) + 128 <= 259,
        "Legacy native path budget exceeded",
    )
    require(not fs.exists(folder), "Refusing existing output folder")
    fs.mkdir(folder)
    report = folder + "/source-sensitivity-summary.json"
    summary = {
        "status": "NOT_RUN",
        "solve_started": False,
        "board_pass": False,
        "baseline_project": SOURCE_FILE,
        "baseline_sha256": original_hash,
        "helper_sha256": HELPER_SHA256,
        "baseline_completed_dc_evidence": dc_evidence,
        "run_utc": stamp,
        "case_id": CASE_ID,
        "total_ideal_current_a": 3.0,
        "load_count": 14,
        "old_source_creation_record": record,
        "new_simulation": "u",
        "old_solution_r_valid_for_new_source": False,
        "scope": "Ideal-source-location sensitivity; equal 3 A stimulus is not real demand",
        "temperature_status": "Inherited; verify unchanged 100 C stress in native GUI",
        "current_magnitude_evidence": "Prior preparation record; existing current objects "
        "are never edited. Reconfirm solved current table.",
        "old_pad_evidence": "Creation record plus endpoint existence; native terminal text "
        "API independently confirms only net names",
    }

    def checkpoint(stage):
        summary["stage"] = stage
        fs.write(report, json.dumps(summary, indent=2, sort_keys=True))
        print("Source sensitivity: " + stage)

    checkpoint("BASELINE_PROVENANCE_VERIFIED")
    try:
        before = snapshot(doc, h, allow_empty_selection=True)
        require(h["active_refs"](doc, "Voltage Sources") == [OLD_SOURCE], "Old VRM differs")
        require(
            h["terminal_nets"](doc, OLD_SOURCE, "vsource", make_text) == ("LOGIC_3V3", "GND"),
            "Old VRM net terminals differ",
        )
        currents = check_loads(doc, h, make_text, case)
        for ref, pin, net in (("C53", "2", "LOGIC_3V3"), ("C53", "1", "GND")):
            h["endpoint"](doc, net, ref, pin)
        positive = h["endpoint"](doc, "LOGIC_3V3", "U29", "3")
        negative = h["endpoint"](doc, "GND", "U29", "4")
        require(
            positive["part"] == EXPECTED_PART and negative["part"] == EXPECTED_PART,
            "Native U29 part identity differs",
        )
        checkpoint("BASELINE_AND_U29_ENDPOINTS_VERIFIED")
        h["ok_bool"](doc.ScrSaveProjectAs(h["native_path"](destination)))
        require(h["normalized"](doc.GetFileDir()) == h["normalized"](folder), "Save As failed")
        summary["project"] = destination + ".siw"
        checkpoint("DERIVATIVE_SAVED")
        # Native postprocessing may clear selection. Repair participation only
        # after Save As; the completed source and its file remain untouched.
        for net in sorted(NETS):
            if not h["as_bool"](doc.ScrNetIsSelected(net)):
                doc.ScrNetSetSelected(net, True)
        restored = snapshot(doc, h)
        require(
            all(restored[key] == before[key] for key in ("power_ground", "layers", "nets")),
            "Net inventory, power/ground or materials changed after Save As",
        )
        summary["analysis_selection_restoration"] = {
            "baseline_selected": before["selected"],
            "derivative_selected": restored["selected"],
            "basis": "Declared completed 3 A case; selection restored only in new derivative",
        }
        checkpoint("DERIVATIVE_SELECTION_VERIFIED")
        # Native ground-reference lookup requires the source to remain active.
        h["ok_bool"](doc.ScrSetIdealGroundNodeInDcSimulation(OLD_SOURCE, 0))
        h["ok_zero"](doc.ScrActivateCktElem(OLD_SOURCE, "vsource", False))
        summary["new_voltage_source"] = h["place_source"](
            doc, NEW_SOURCE, 5, "vsource", positive, negative, 0.0, 3.3, make_text
        )
        h["ok_bool"](doc.ScrSetIdealGroundNodeInDcSimulation(NEW_SOURCE, 1))
        h["ok_bool"](doc.ScrSetSimulationName("dc", "u"))
        checkpoint("VRM_RELOCATED_ONLY")
        require(h["active_refs"](doc, "Voltage Sources") == [NEW_SOURCE], "VRM inventory differs")
        require(check_loads(doc, h, make_text, case) == currents, "Current inventory changed")
        require(snapshot(doc, h) == restored, "Selected nets, layers or materials changed")
        summary["unchanged_model_readback"] = restored
        summary["gui_review_required"] = [
            "Confirm only new VRM negative node is ideal ground",
            "Verify U29.3 VOUT / U29.4 PGND source and unchanged14 current magnitudes",
            "Verify inherited100 C, conductivity and adaptive/mesh settings unchanged",
            "Run only new simulation u; stored r is baseline data for different excitation",
            "Compare U29-local vs C53 source loops, load voltage, ground rise and copper loss",
        ]
        doc.Save()
        summary["status"] = "PREPARED_REQUIRES_GUI_REVIEW"
        checkpoint("STOPPED_BEFORE_SOLVE")
    except Exception as error:
        summary.update(status="FAILED", error=str(error))
        raise
    finally:
        if fs.digest(SOURCE_FILE) != original_hash:
            summary.update(status="FAILED", error="Baseline source file changed")
        fs.write(report, json.dumps(summary, indent=2, sort_keys=True))
    require(summary["status"] == "PREPARED_REQUIRES_GUI_REVIEW", "Preparation did not complete")
    return summary


def native_main(app):
    from System import BitConverter, DateTime
    from System.IO import Directory, File
    from System.Security.Cryptography import SHA256
    from System.Text import Encoding, StringBuilder

    class Files(object):
        def exists(self, name):
            return File.Exists(name) or Directory.Exists(name)

        def mkdir(self, name):
            Directory.CreateDirectory(name)

        def read(self, name):
            return str(File.ReadAllText(name))

        def write(self, name, text):
            File.WriteAllText(name, text)

        def hash_bytes(self, data):
            algorithm = SHA256.Create()
            try:
                return (
                    str(BitConverter.ToString(algorithm.ComputeHash(data)))
                    .replace("-", "")
                    .lower()
                )
            finally:
                algorithm.Dispose()

        def digest(self, name):
            return self.hash_bytes(File.ReadAllBytes(name))

        def digest_text(self, text):
            return self.hash_bytes(Encoding.UTF8.GetBytes(text))

        def read_verified(self, name, expected):
            require(name == HELPER_FILE, "Unapproved helper path")
            data = File.ReadAllBytes(name)
            require(self.hash_bytes(data) == expected, "Pinned helper SHA256 mismatch")
            return str(Encoding.UTF8.GetString(data))

    fs = Files()
    h = load_helper(fs)
    return prepare(
        app, fs, StringBuilder, str(DateTime.UtcNow.ToString("yyyyMMddTHHmmssfffffffZ")), h
    )


if "oApp" in globals():
    native_main(globals()["oApp"])
