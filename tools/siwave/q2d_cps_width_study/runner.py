# -*- coding: utf-8 -*-
"""PRIVATE native isolated-loop trial runner and read-only completed-result getter.

The real C/L quantities have NO imaginary array in actual native2026.1 output.
Only the observed complex Z0 quantity requests imaginary values. Existing
baseline can be read with read_completed_loop WITHOUT calling Analyze again.
"""
from __future__ import print_function
import json
import math
import os

SETUP = "Setup100MHz"
EXPRESSIONS = ["Z0(sigP,sigP)", "C(sigP,sigP)", "L(sigP,sigP)"]


def require_loop(design):
    if not str(design.GetName()).startswith("ARC_Open_CPS_"):
        raise RuntimeError("Expected new isolated case")
    if str(design.GetDesignType()) != "2D Extractor" or str(design.GetSolutionType()) != "Open":
        raise RuntimeError("Expected Open 2D Extractor")
    boundary = design.GetModule("BoundarySetup")
    raw = [str(x) for x in boundary.GetExcitations()]
    if len(raw) != 4 or dict(zip(raw[0::2], raw[1::2])) != {
            "sigP": "SignalLine", "returnN": "ReferenceGround"}:
        raise RuntimeError("Expected one signal and actual physical N return")
    editor = design.SetActiveEditor("3D Modeler")
    for boundary_name, object_name in [("sigP", "TraceP"), ("returnN", "TraceN")]:
        if [str(x) for x in boundary.GetExcitationAssignment(boundary_name)] != [
                str(editor.GetObjectIDByName(object_name))]:
            raise RuntimeError("Wrong physical assignment for " + boundary_name)
    matrix = design.GetModule("ReduceMatrix")
    if [str(x) for x in matrix.ListReduceMatrixes()] != ["Original"]:
        raise RuntimeError("Expected Original loop matrix only")
    if [str(x) for x in matrix.ListReduceMatrixReducedSources("Original")] != ["sigP"]:
        raise RuntimeError("Expected sole sigP matrix source")
    if [str(x) for x in design.GetModule("AnalysisSetup").GetSetups()] != [SETUP]:
        raise RuntimeError("Expected the reviewed100MHz setup")


def read_completed_loop(design, output_directory):
    """Read existing solved data only. NO Analyze, geometry change, or SaveAs."""
    require_loop(design)
    if not os.path.isabs(output_directory) or not os.path.isdir(output_directory):
        raise RuntimeError("Expected actual existing result directory")
    json_path = os.path.join(output_directory, "native-loop-values-readonly.json")
    if os.path.exists(json_path):
        raise RuntimeError("Preserve existing read-only result JSON")
    report = design.GetModule("ReportSetup")
    returned = list(report.GetSolutionDataPerVariation("Matrix",
        SETUP + " : LastAdaptive", ["Context:=", "Original"],
        ["Freq:=", ["All"]], EXPRESSIONS))
    if len(returned) != 1:
        raise RuntimeError("Expected one solved nominal variation")
    data = returned[0]
    freq = [float(x) for x in data.GetSweepValues("Freq", True)]
    if len(freq) != 1 or abs(freq[0] - 100000000.0) > 1.0:
        raise RuntimeError("Expected exactly one actual100MHz sample")
    result = {"status": "solved_values_read_not_automatic_acceptance",
        "design": str(design.GetName()), "frequency_hz": freq,
        "matrix": "Original", "loop_impedance_factor": 1,
        "reference": "existing physical TraceN strip; no plane added",
        "expressions": {}, "convergence_review": "inspect native CG and RL exports"}
    for expression in EXPRESSIONS:
        actual = [float(x) for x in data.GetRealDataValues(expression, True)]
        if len(actual) != 1 or math.isnan(actual[0]) or math.isinf(actual[0]):
            raise RuntimeError("Invalid native real data for " + expression)
        result["expressions"][expression] = {"real_SI": actual,
            "unit_as_reported": str(data.GetDataUnits(expression))}
    # Actual baseline Z0 is complex. C and L are real; deliberately make no
    # imaginary-array request for those quantities (previous native read failed).
    z_imag = [float(x) for x in data.GetImagDataValues(EXPRESSIONS[0], True)]
    if len(z_imag) != 1 or math.isnan(z_imag[0]) or math.isinf(z_imag[0]):
        raise RuntimeError("Invalid native complex Z0 data")
    result["expressions"][EXPRESSIONS[0]]["imag_SI"] = z_imag
    c_value = result["expressions"][EXPRESSIONS[1]]["real_SI"][0]
    l_value = result["expressions"][EXPRESSIONS[2]]["real_SI"][0]
    if c_value <= 0 or l_value <= 0:
        raise RuntimeError("Nonpositive native loop C/L")
    result["sqrt_loop_L_over_C_ohm_crosscheck_only"] = math.sqrt(l_value / c_value)
    data.ReleaseData()
    with open(json_path, "w") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
    print("NATIVE_LOOP_VALUES_NO_RESOLVE", json.dumps(result, sort_keys=True))
    return result


def solve_built_loop(project, design, output_directory):
    """Save/solve/export a NEW already-built isolated physical-loop trial."""
    require_loop(design)
    if not os.path.isabs(output_directory) or os.path.exists(output_directory):
        raise RuntimeError("Use a NEW absolute output directory")
    os.makedirs(output_directory)
    project.SaveAs(os.path.join(output_directory, "physical-loop-trial.aedt"), False)
    print("PHYSICAL_LOOP_TRIAL_SOLVE_STARTED", design.GetName())
    code = design.Analyze(SETUP)
    if code != 0:
        raise RuntimeError("Native Analyze failed: %r" % code)
    report = design.GetModule("ReportSetup")
    report.CreateReport("Physical_Loop_Matrix", "Matrix", "Data Table",
        SETUP + " : LastAdaptive", ["Context:=", "Original"],
        ["Freq:=", ["All"]], ["X Component:=", "Freq", "Y Component:=", EXPRESSIONS])
    report.ExportToFile("Physical_Loop_Matrix",
        os.path.join(output_directory, "physical-loop-matrix.csv"))
    for kind in ["CG", "RL"]:
        design.ExportConvergence(SETUP, "", kind,
            os.path.join(output_directory, "convergence-" + kind + ".conv"), True)
    project.Save()
    return read_completed_loop(design, output_directory)


if __name__ == "__main__":
    raise RuntimeError("Import only; pass an actual isolated loop case explicitly")
