# -*- coding: utf-8 -*-
"""PRIVATE, UNRUN native AEDT/IronPython direct physical-return CPS builder.

BUILD + SETUP ONLY: no Analyze, solve, export, Save, or source-CAD mutation.
Keep disabled until the native API and geometry are reviewed on the university PC.
This is an isolated uniform cross-section, not the complete routed PCB.
It does not validate soldermask, lateral nearby copper, transitions, or loss.
"""
from __future__ import print_function

BUILD_REVIEWED_DRAFT = False
# Source1734 profile is x=[0,49.99999906], y=[-199.99999878,0] mm.
# Horizontal propagation is along board x, so the finite transverse board width
# is 199.99999878 mm, not its 49.99999906 mm longitudinal dimension.
BOARD_Y_MIN = -199.99999878
BOARD_Y_MAX = 0.0
TRACE_T = 0.0350012
# Actual imported substrate between outer copper layers. In this intentionally
# groundless baseline, absent inner-copper slots use their qualified layer Dk;
# no inner conducting planes are inserted. Masks have zero imported thickness.
SUBSTRATE = [
    ("d1", 0.0993902, "ARC_CPS_3313"),
    ("void_l2", 0.0151892, "ARC_CPS_3313"),
    ("d2", 0.5500116, "ARC_CPS_CORE"),
    ("void_l3", 0.0151892, "ARC_CPS_2116"),
    ("d3", 0.1087882, "ARC_CPS_2116"),
    ("void_l4", 0.0151892, "ARC_CPS_2116"),
    ("d4", 0.5500116, "ARC_CPS_CORE"),
    ("void_l5", 0.0151892, "ARC_CPS_3313"),
    ("d5", 0.0993902, "ARC_CPS_3313"),
]


def mm(value):
    return "%.12gmm" % value


def rectangle(editor, name, x, y, width, height, material, conductor=False):
    # Official PyAEDT primitives_2d.py delegates this exact native signature.
    return editor.CreateRectangle(
        ["NAME:RectangleParameters", "IsCovered:=", True,
         "XStart:=", mm(x), "YStart:=", mm(y), "ZStart:=", "0mm",
         "Width:=", mm(width), "Height:=", mm(height), "WhichAxis:=", "Z"],
        ["NAME:Attributes", "Name:=", name, "Flags:=", "",
         "Color:=", "(132 132 193)", "Transparency:=", 0.2,
         "PartCoordinateSystem:=", "Global", "SolveInside:=", not conductor,
         "MaterialValue:=", '"%s"' % material])


def build(desktop, width, gap, center_y, case_name):
    if not BUILD_REVIEWED_DRAFT:
        raise RuntimeError("UNRUN DRAFT: review model and native calls before enabling")
    CASE = str(case_name)
    if not CASE or any(not (x.isalnum() or x == "_") for x in CASE):
        raise RuntimeError("Use a simple unique case identifier")
    width, gap, center_y = float(width), float(gap), float(center_y)
    assert 0 < width < 2 and 0 < gap < 2
    assert BOARD_Y_MIN < center_y < BOARD_Y_MAX
    assert gap / 2.0 + width < min(center_y - BOARD_Y_MIN, BOARD_Y_MAX - center_y)
    assert abs(sum(row[1] for row in SUBSTRATE) - 1.4683486) < 1e-10
    # New project only. Never activate/import the motherboard project.
    project = desktop.NewProject()
    project.InsertDesign("2D Extractor", "ARC_Open_CPS_" + CASE, "", "")
    design = project.SetActiveDesign("ARC_Open_CPS_" + CASE)
    design.SetSolutionType("Open")  # Internal balloon; no fabricated ground plane.
    editor = design.SetActiveEditor("3D Modeler")
    definition = project.GetDefinitionManager()
    for material, dk in [("ARC_CPS_3313", "4.1"),
                         ("ARC_CPS_2116", "4.16"),
                         ("ARC_CPS_CORE", "4.41")]:
        definition.AddMaterial(["NAME:" + material,
            "CoordinateSystemType:=", "Cartesian", "BulkOrSurfaceType:=", 1,
            ["NAME:PhysicsTypes", "set:=", ["Electromagnetic"]],
            "permittivity:=", dk, "permeability:=", "1",
            "conductivity:=", "0", "dielectric_loss_tangent:=", "0"])
    left = BOARD_Y_MIN - center_y
    board_width = BOARD_Y_MAX - BOARD_Y_MIN
    depth = 0.0
    for name, thickness, material in SUBSTRATE:
        depth += thickness
        rectangle(editor, name, left, -depth, board_width, thickness, material)
    rectangle(editor, "TraceP", -gap / 2.0 - width, 0.0,
              width, TRACE_T, "copper", True)
    rectangle(editor, "TraceN", gap / 2.0, 0.0,
              width, TRACE_T, "copper", True)
    boundary = design.GetModule("BoundarySetup")
    boundary.AssignSingleSignalLine(["NAME:sigP", "Objects:=", ["TraceP"],
        "SolveOption:=", "SolveOnBoundary", "Thickness:=", mm(TRACE_T)])
    boundary.AssignSingleReferenceGround(["NAME:returnN", "Objects:=", ["TraceN"],
        "SolveOption:=", "SolveOnBoundary", "Thickness:=", mm(TRACE_T)])
    # This is the existing physical N strip as the loop return, not an added
    # ground plane. Original Z0(sigP,sigP) is already V(P-N)/Iloop; factor1.
    raw_excitations = [str(x) for x in boundary.GetExcitations()]
    if len(raw_excitations) != 4 or dict(zip(raw_excitations[0::2], raw_excitations[1::2])) != {
            "sigP": "SignalLine", "returnN": "ReferenceGround"}:
        raise RuntimeError("Actual physical-return conductor basis did not read back")
    for name, obj in [("sigP", "TraceP"), ("returnN", "TraceN")]:
        assignment = [str(x) for x in boundary.GetExcitationAssignment(name)]
        if assignment != [str(editor.GetObjectIDByName(obj))]:
            raise RuntimeError("Wrong actual geometry for " + name)
    matrix = design.GetModule("ReduceMatrix")
    if [str(x) for x in matrix.ListReduceMatrixes()] != ["Original"]:
        raise RuntimeError("New physical-loop case must have Original matrix only")
    actual_sources = [str(x) for x in matrix.ListReduceMatrixReducedSources("Original")]
    if actual_sources != ["sigP"]:
        raise RuntimeError("Expected sigP with actual physical returnN")
    blocks = []
    for kind in ["CG", "RL"]:
        blocks.append(["NAME:" + kind + "DataBlock", "MaxPass:=", 20,
            "MinPass:=", 2, "MinConvPass:=", 2, "PerError:=", 1,
            "PerRefine:=", 30, "DataType:=", kind, "Included:=", True,
            "UseParamConv:=", True, "UseLossyParamConv:=", kind == "RL",
            "PerErrorParamConv:=", 1, "UseLossConv:=", True])
    design.GetModule("AnalysisSetup").InsertSetup("2DMatrix", ["NAME:Setup100MHz",
        "AdaptiveFreq:=", "100MHz", "SaveFields:=", True, "Enabled:=", True,
        ["NAME:MeshLink", "ImportMesh:=", False], blocks[0], blocks[1]])
    print("BUILD_SETUP_ONLY_NO_SOLVE_NO_SAVE", CASE, width, gap, center_y, actual_sources)
    print("ACTUAL_PHYSICAL_N_RETURN: Original Z0(sigP,sigP), loop factor1, no added plane")
    return project, design


if __name__ == "__main__":
    raise RuntimeError("Import only; explicitly enable after peer review and pass case dimensions")
