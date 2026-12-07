"""Prepare fixed-state input-delivery DCIR references; NEVER launch a solver.

Self-contained IronPython2.7 for SIwave2026R1. Explicit cold/static components,
nominal fixed-current equivalents and100C copper stress are mixed references,
not guaranteed hot bounds, actual load demand, hardware choices or a whole-board
pass. Only a new derivative is changed. Review native properties before solving.
"""

import json
import math
import re

RUNS = "C:/Users/kunshpreetbaweja/arc/arc-docs/hardware/motherboard/simulation/runs"
SOURCE_DIRECTORY = RUNS + "/i0824a"
SOURCE_FILE = SOURCE_DIRECTORY + "/p.siw"
SOURCE_REF = "ARC_IN_SOURCE"
STACK = (
    ("top_solder_mask_layer", 0.0),
    ("top_layer", 0.0350012),
    ("dielectric_1", 0.0993902),
    ("inner_layer1", 0.0151892),
    ("dielectric_2", 0.5500116),
    ("inner_layer2", 0.0151892),
    ("dielectric_3", 0.1087882),
    ("inner_layer3", 0.0151892),
    ("dielectric_4", 0.5500116),
    ("inner_layer4", 0.0151892),
    ("dielectric_5", 0.0993902),
    ("bottom_layer", 0.0350012),
    ("bottom_solder_mask_layer", 0.0),
)
INTEGERS = ("int", "long", "Int16", "Int32", "Int64", "UInt16", "UInt32")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def ok_zero(value):
    require(type(value).__name__ in INTEGERS, "Expected native integer return code")
    require(int(value) == 0, "Native API reported nonzero failure")


def as_bool(value):
    require(type(value).__name__ in INTEGERS + ("bool", "Boolean"), "Expected boolean")
    require(int(value) in (0, 1), "Invalid native boolean result")
    return int(value) == 1


def ok_bool(value):
    require(as_bool(value), "Native API reported failure")


def native_path(value):
    return str(value).replace("/", chr(92))


def normalized(value):
    return str(value).replace(chr(92), "/").rstrip("/").lower()


def active_refs(doc, category):
    entries = [str(value) for value in doc.ScrGetActiveComponentList(category)]
    refs = [entry.rsplit(None, 1)[-1] if entry.strip() else "" for entry in entries]
    require(all(refs) and len(refs) == len(set(refs)), "Ambiguous active " + category)
    return refs


def terminal_nets(doc, name, kind, make_text):
    positive, negative = make_text(), make_text()
    ok_zero(doc.ScrGetCktElemTerminalNetNames(name, kind, positive, negative))
    return str(positive), str(negative)


def endpoint(doc, net, ref, pin):
    pins, parts, refs = [], [], []
    ok_bool(doc.ScrGetPinsOnNet(net, "ANY", ref, pins, parts, refs))
    require(len(pins) == len(parts) == len(refs), "Misaligned native endpoint arrays")
    matches = [
        (str(part), str(actual_ref), str(number))
        for number, part, actual_ref in zip(pins, parts, refs)
        if str(actual_ref) == ref and str(number) == pin
    ]
    require(len(matches) == 1, "Missing or ambiguous endpoint " + ref + "." + pin)
    part, actual_ref, number = matches[0]
    require(part and actual_ref and number, "Empty endpoint identity")
    vp, vc, vr = [], [], []
    ok_bool(doc.ScrGetPinsOnNet(net, part, actual_ref, vp, vc, vr))
    require(len(vp) == len(vc) == len(vr), "Misaligned filtered endpoint arrays")
    require(
        [
            (str(c), str(r), str(p))
            for p, c, r in zip(vp, vc, vr)
            if str(r) == ref and str(p) == pin
        ]
        == matches,
        "Filtered native endpoint identity differs",
    )
    return {"part": part, "reference": actual_ref, "pin": number, "net": net}


def place_source(
    doc, name, type_id, type_name, positive, negative, resistance, magnitude, make_text
):
    # Last six arguments: capacitance, inductance, resistance, ref Z, magnitude, phase.
    ok_bool(
        doc.ScrPlaceCircuitElement(
            name,
            "ARC_INPUT_CHARACTERIZATION",
            type_id,
            0,
            positive["part"],
            positive["reference"],
            positive["pin"],
            0,
            negative["part"],
            negative["reference"],
            negative["pin"],
            0.0,
            0.0,
            resistance,
            0.0,
            magnitude,
            0.0,
        )
    )
    require(
        terminal_nets(doc, name, type_name, make_text) == (positive["net"], negative["net"]),
        "Created source terminal readback differs",
    )
    return {
        "reference": name,
        "type": type_name,
        "positive": positive,
        "negative": negative,
        "magnitude": magnitude,
        "parasitic_resistance_ohm": resistance,
    }


FACTS = json.loads(
    "".join(
        [
            '{"schema_version":1,"status":"CHARACTERIZATION_CONFI',
            'GURATIONS_NOT_RUN","solver_ran":false,"board_pass":f',
            'alse,"created_on":"2026-12-07","scope":"Board input ',
            "delivery copper and explicit static component equiva",
            "lents only: battery or wall connector pads through s",
            "elected fuse/ideal-diode/load switch/shunt to conver",
            "ter main-input pads. Outputs are replaced by declare",
            "d nominal input-current sinks. Not simultaneous acti",
            "ve switching converters or a complete whole-board wo",
            'rst-case qualification.","default_case_id":"battery_',
            '12v_cold_reference","source_provenance":{"reviewed_n',
            'ative_source":"runs/i0824a/p.siw","condition":"Corre',
            "cted reviewed import with all ports/voltage/current/",
            "imported RLC elements inactive. Reject other source ",
            'projects or any active excitation/model.","underlyin',
            'g_source_inventory":"native-layout-inventory.json","',
            'source_inventory_design_sha256":"6be9e09282548baa423',
            '3a9890a1f6c4e2917ec2f08ea4f5b3c6fabdae14c209b","endp',
            'oint_csv":"net-labels/pins.csv","source_odb":"input/',
            'odb++_pcb_2026-12-06.tgz","source_odb_sha256":"bd2c3',
            "9a058211d593118552b62e7ee7adea7e3c22aa106b147def4b59",
            '1d585dd","source_preservation":"Save As to a new sho',
            "rt-path derivative before creating or activating mod",
            "els; check original source file hash after preparati",
            'on; never overwrite a source or solved derivative."}',
            ',"nominal_load_reference":{"kind":"ARTIFICIAL_COUPLE',
            'D_STRESS_REFERENCE_NOT_MEASURED_DEMAND","jetson_outp',
            'ut_v":12.0,"jetson_current_a":5.0,"jetson_output_w":',
            '60.0,"external_sensor_output_v":3.3,"external_sensor',
            '_current_a":3.0,"external_sensor_output_w":9.9,"capt',
            'ured_5v_current_a":0.002699724517906336,"captured_5v',
            '_output_w":0.01349862258953168,"efficiency_3v3_refer',
            'ence":0.9,"efficiency_12v_reference":0.9,"efficiency',
            '_5v_reference":0.9,"efficiency_status":"TBC_CHARACTE',
            "RIZATION_ASSUMPTIONS_NOT_MEASURED_CURVES_OR_GUARANTE",
            'ED_BOUNDS","u29_nominal_input_reference_w":11.0,"twe',
            'lve_v_total_output_reference_w":71.0,"twelve_v_stage',
            '_nominal_input_reference_w":78.88888888888889,"five_',
            'v_stage_nominal_input_reference_w":0.014998469543924',
            '088,"total_nominal_raw_input_reference_w":78.9038873',
            '5843281,"current_equivalent":"For each case, fixed c',
            "urrent=nominal input power/reference input connector",
            " voltage. Actual loaded local converter input voltag",
            "e will be lower; recalculate and iterate if constant",
            ' power is required.","quiescent_and_gate_drive_limit',
            '":"The efficiencies are unqualified reference values',
            ". Either include real controller/quiescent/gate-driv",
            "e losses in a verified efficiency curve or add them ",
            "separately; do not count them twice. The very lightl",
            "y loaded 5V stage is not represented by a qualified9",
            '0percent efficiency.","unallocated_loads":["MCU actu',
            'al consumption","PHY analog/digital/magnetics demand',
            '","Miscellaneous logic, monitoring, bias and status ',
            'loads","Input controller quiescent/gate currents unl',
            'ess included in future verified efficiency models"]}',
            ',"component_reference_conditions":{"temperature_qual',
            'ification":"COLD_OR_25C_REFERENCE_VALUES_NOT_GUARANT',
            'EED_HOT_COMPONENTS","fet_rds_max_ohm_at_vgs10v_25c":',
            '0.0022,"fet_rds_max_ohm_at_vgs4v5_25c":0.0033,"fet_s',
            'ource":"https://www.ti.com/lit/ds/symlink/csd18540q5',
            'b.pdf","fuse_and_shunt_data":[{"component":"F1","ter',
            'minals":{"positive":{"component":"F1","pin":"1","net',
            '":"VBAT","part_name_hint":"0997015.WXN","native_iden',
            'tity_requires_readback":true},"negative":{"component',
            '":"F1","pin":"2","net":"$2N4183","part_name_hint":"0',
            '997015.WXN","native_identity_requires_readback":true',
            '}},"resistance_reference_ohm":0.00458,"reference_qua',
            'lity":"TYPICAL_COLD_NOT_MAXIMUM_OR_HOT","primary_doc',
            'ument":"https://www.littelfuse.com/assetdocs/littelf',
            "use-datasheet-997-mini58v?assetguid=f4bf5724-5a40-4a",
            '44-8f08-c52ae959a5ef","applied_in_combined_output_ca',
            'se":false,"hot_resistance_bound_selected":false},{"c',
            'omponent":"U5","terminals":{"positive":{"component":',
            '"U5","pin":"1","net":"VWALL","part_name_hint":"AF2-1',
            '0.0V125TM","native_identity_requires_readback":true}',
            ',"negative":{"component":"U5","pin":"2","net":"$2N41',
            '80","part_name_hint":"AF2-10.0V125TM","native_identi',
            'ty_requires_readback":true}},"resistance_reference_o',
            'hm":0.0066,"reference_quality":"NOMINAL_COLD_25C_MEA',
            'SURED_AT_LE_10_PERCENT_RATED_CURRENT","primary_docum',
            'ent":"https://datasheet.lcsc.com/datasheet/pdf/249e8',
            '8233bffec0d545af44a6a4332f0.pdf?productCode=C242473"',
            ',"applied_in_combined_output_case":false,"hot_resist',
            'ance_bound_selected":false},{"component":"Q1","termi',
            'nals":{"positive":{"component":"Q1","pin":"1","net":',
            '"$2N4183","part_name_hint":"CSD18540Q5B","native_ide',
            'ntity_requires_readback":true},"negative":{"componen',
            't":"Q1","pin":"5","net":"LV_OR_RAW","part_name_hint"',
            ':"CSD18540Q5B","native_identity_requires_readback":t',
            'rue}},"resistance_reference_ohm":0.0022,"reference_q',
            'uality":"MAX_FULL_ENHANCEMENT_VGS_10V_25C_ONLY_CONTR',
            'OLLER_REGULATION_NOT_INCLUDED","primary_document":"h',
            'ttps://www.ti.com/lit/ds/symlink/csd18540q5b.pdf","a',
            'pplied_in_combined_output_case":false,"hot_resistanc',
            'e_bound_selected":false},{"component":"Q2","terminal',
            's":{"positive":{"component":"Q2","pin":"1","net":"$2',
            'N4180","part_name_hint":"CSD18540Q5B","native_identi',
            'ty_requires_readback":true},"negative":{"component":',
            '"Q2","pin":"5","net":"LV_OR_RAW","part_name_hint":"C',
            'SD18540Q5B","native_identity_requires_readback":true',
            '}},"resistance_reference_ohm":0.0022,"reference_qual',
            'ity":"MAX_FULL_ENHANCEMENT_VGS_10V_25C_ONLY_CONTROLL',
            'ER_REGULATION_NOT_INCLUDED","primary_document":"http',
            's://www.ti.com/lit/ds/symlink/csd18540q5b.pdf","appl',
            'ied_in_combined_output_case":false,"hot_resistance_b',
            'ound_selected":false},{"component":"Q3","terminals":',
            '{"positive":{"component":"Q3","pin":"5","net":"LV_OR',
            '_RAW","part_name_hint":"CSD18540Q5B","native_identit',
            'y_requires_readback":true},"negative":{"component":"',
            'Q3","pin":"1","net":"BOARD_PWR_RAW","part_name_hint"',
            ':"CSD18540Q5B","native_identity_requires_readback":t',
            'rue}},"resistance_reference_ohm":0.0022,"reference_q',
            'uality":"MAX_FULL_ENHANCEMENT_VGS_10V_25C_ONLY_VERIF',
            'Y_HGATE_STATE","primary_document":"https://www.ti.co',
            'm/lit/ds/symlink/csd18540q5b.pdf","applied_in_combin',
            'ed_output_case":false,"hot_resistance_bound_selected',
            '":false},{"component":"R68","terminals":{"positive":',
            '{"component":"R68","pin":"2","net":"BOARD_PWR_RAW","',
            'part_name_hint":"WSL2512R0100FEA","native_identity_r',
            'equires_readback":true},"negative":{"component":"R68',
            '","pin":"1","net":"LV_RUN_RAW","part_name_hint":"WSL',
            '2512R0100FEA","native_identity_requires_readback":tr',
            'ue}},"resistance_reference_ohm":0.01,"reference_qual',
            'ity":"NOMINAL_1_PERCENT_TOLERANCE_HOT_VALUE_NOT_SELE',
            'CTED","primary_document":"https://www.vishay.com/doc',
            's/30100/wsl.pdf","applied_in_combined_output_case":f',
            'alse,"hot_resistance_bound_selected":false}],"ideal_',
            'diode_regulation":{"Q1_U2_LM74700":{"min_v":0.013,"t',
            'yp_v":0.02,"max_v":0.029,"source":"https://www.ti.co',
            'm/lit/ds/symlink/lm74700-q1.pdf?ts=1786351313368"},"',
            'Q2_U4_LM74800":{"min_v":0.0068,"typ_v":0.0105,"max_v',
            '":0.0134,"source":"https://www.ti.com/lit/ds/symlink',
            '/lm7480-q1.pdf"},"limitation":"These are regulated f',
            "orward-threshold specifications, not fixed drops at ",
            "every current. The controller can enter full conduct",
            "ion. The case definitions use a declared virtual R_e",
            "ff operating-point equivalent; no hardware resistor ",
            'or guaranteed hot bound is chosen."},"r68":{"toleran',
            'ce_fraction":0.01,"component_tcr_ppm_per_c_max_abs":',
            '75,"tcr_range":"WSL2512 7 milliohm to 500 milliohm; ',
            'stated measurement range -55 C to 155 C","power_rati',
            'ng_w_at_70c":1.0,"derating_required_above_70c":true,',
            '"hot_value_selected":false},"hot_bound_status":"NOT_',
            'SELECTED_NOT_AVAILABLE_FOR_ALL_COMPONENTS","pin_grou',
            'p_limit":{"source_pins":["1","2","3"],"drain_pins":[',
            '"5","6","7","8"],"gate_pin":"4","duplicate_pad_note"',
            ':"The saved Q1/Q2/Q3 and bridge-FET records have two',
            " pads numbered 8. Resolve native pad identities befo",
            "re using a drain pin group; never silently merge a g",
            'ate or unrelated net.","modeling_limit":"A resistor ',
            "connected to one source/drain pad is a contact-place",
            "ment approximation. A reviewed group can represent t",
            'he full device power-terminal interface.","alternati',
            've_rds_on_ohm":0.0033,"alternative_rds_conditions":"',
            "Maximum at VGS 4.5 V, 25 C, not a selected hot bound",
            '."}},"cases":[{"id":"battery_12v_cold_reference","so',
            'urce_kind":"battery_4s","source_voltage_v":12.0,"sou',
            'rce_terminals":{"positive":{"component":"CN3","pin":',
            '"4","net":"VBAT","part_name_hint":"ZX-XH2.54-4PZZ","',
            'native_identity_requires_readback":true},"negative":',
            '{"component":"CN3","pin":"1","net":"GND","part_name_',
            'hint":"ZX-XH2.54-4PZZ","native_identity_requires_rea',
            'dback":true}},"source_series_resistance_ohm":0.0,"no',
            'minal_total_ideal_input_current_a":6.575323946536067',
            ',"selected_nets":["$2N4183","BOARD_PWR_RAW","GND","L',
            'V_OR_RAW","LV_RUN_RAW","VBAT"],"power_ground_nets":[',
            '"$2N4183","BOARD_PWR_RAW","GND","LV_OR_RAW","LV_RUN_',
            'RAW","VBAT"],"resistors":[{"component":"F1","termina',
            'ls":{"positive":{"component":"F1","pin":"1","net":"V',
            'BAT","part_name_hint":"0997015.WXN","native_identity',
            '_requires_readback":true},"negative":{"component":"F',
            '1","pin":"2","net":"$2N4183","part_name_hint":"09970',
            '15.WXN","native_identity_requires_readback":true}},"',
            'resistance_reference_ohm":0.00458,"reference_quality',
            '":"TYPICAL_COLD_NOT_MAXIMUM_OR_HOT","primary_documen',
            't":"https://www.littelfuse.com/assetdocs/littelfuse-',
            "datasheet-997-mini58v?assetguid=f4bf5724-5a40-4a44-8",
            'f08-c52ae959a5ef","applied_in_combined_output_case":',
            'false,"hot_resistance_bound_selected":false,"id":"AR',
            'C_IN_R01","native_type":2,"native_type_name":"res","',
            'applied_in_this_input_case":true,"resistance_ohm":0.',
            '00458},{"component":"Q1","terminals":{"positive":{"c',
            'omponent":"Q1","pin":"1","net":"$2N4183","part_name_',
            'hint":"CSD18540Q5B","native_identity_requires_readba',
            'ck":true},"negative":{"component":"Q1","pin":"5","ne',
            't":"LV_OR_RAW","part_name_hint":"CSD18540Q5B","nativ',
            'e_identity_requires_readback":true}},"resistance_ref',
            'erence_ohm":0.0022,"reference_quality":"MAX_FULL_ENH',
            "ANCEMENT_VGS_10V_25C_ONLY_CONTROLLER_REGULATION_NOT_",
            'INCLUDED","primary_document":"https://www.ti.com/lit',
            '/ds/symlink/csd18540q5b.pdf","applied_in_combined_ou',
            'tput_case":false,"hot_resistance_bound_selected":fal',
            'se,"id":"ARC_IN_R02","native_type":2,"native_type_na',
            'me":"res","applied_in_this_input_case":true,"resista',
            'nce_ohm":0.0030416752334363932,"linearization":{"met',
            'hod":"R_eff=max(Rds_on_25C_reference,Vforward_typ/I_',
            'nominal_total)","nominal_total_input_a":6.5753239465',
            '36067,"regulated_threshold_v":0.02,"regulated_thresh',
            'old_quality":"TYPICAL_NOT_MAXIMUM","full_enhancement',
            '_reference_ohm":0.0022,"limitation":"Fixed positive-',
            "current operating-point equivalent only; not active ",
            "gate control, reverse blocking, startup or a hot-res",
            'istance bound."}},{"component":"Q3","terminals":{"po',
            'sitive":{"component":"Q3","pin":"5","net":"LV_OR_RAW',
            '","part_name_hint":"CSD18540Q5B","native_identity_re',
            'quires_readback":true},"negative":{"component":"Q3",',
            '"pin":"1","net":"BOARD_PWR_RAW","part_name_hint":"CS',
            'D18540Q5B","native_identity_requires_readback":true}',
            '},"resistance_reference_ohm":0.0022,"reference_quali',
            'ty":"MAX_FULL_ENHANCEMENT_VGS_10V_25C_ONLY_VERIFY_HG',
            'ATE_STATE","primary_document":"https://www.ti.com/li',
            't/ds/symlink/csd18540q5b.pdf","applied_in_combined_o',
            'utput_case":false,"hot_resistance_bound_selected":fa',
            'lse,"id":"ARC_IN_R03","native_type":2,"native_type_n',
            'ame":"res","applied_in_this_input_case":true,"resist',
            'ance_ohm":0.0022},{"component":"R68","terminals":{"p',
            'ositive":{"component":"R68","pin":"2","net":"BOARD_P',
            'WR_RAW","part_name_hint":"WSL2512R0100FEA","native_i',
            'dentity_requires_readback":true},"negative":{"compon',
            'ent":"R68","pin":"1","net":"LV_RUN_RAW","part_name_h',
            'int":"WSL2512R0100FEA","native_identity_requires_rea',
            'dback":true}},"resistance_reference_ohm":0.01,"refer',
            'ence_quality":"NOMINAL_1_PERCENT_TOLERANCE_HOT_VALUE',
            '_NOT_SELECTED","primary_document":"https://www.visha',
            'y.com/docs/30100/wsl.pdf","applied_in_combined_outpu',
            't_case":false,"hot_resistance_bound_selected":false,',
            '"id":"ARC_IN_R04","native_type":2,"native_type_name"',
            ':"res","applied_in_this_input_case":true,"resistance',
            '_ohm":0.01}],"loads":[{"id":"ARC_IN_12V_INPUT","curr',
            'ent_a":6.5740740740740735,"nominal_input_power_refer',
            'ence_w":78.88888888888889,"terminals":{"positive":{"',
            'component":"QH1","pin":"5","net":"LV_RUN_RAW","part_',
            'name_hint":"CSD18540Q5B","native_identity_requires_r',
            'eadback":true},"negative":{"component":"U7","pin":"1',
            '","net":"GND","part_name_hint":"HoLLR2512-3W-8mR-1%"',
            ',"native_identity_requires_readback":true}}},{"id":"',
            'ARC_IN_5V_INPUT","current_a":0.001249872461993674,"n',
            'ominal_input_power_reference_w":0.014998469543924088',
            ',"terminals":{"positive":{"component":"Q4","pin":"5"',
            ',"net":"LV_RUN_RAW","part_name_hint":"CSD18540Q5B","',
            'native_identity_requires_readback":true},"negative":',
            '{"component":"R41","pin":"2","net":"GND","part_name_',
            'hint":"PCSR2512BR020M6","native_identity_requires_re',
            'adback":true}}}],"states":{"Q1":"ON_REVIEW_CONTROLLE',
            'R_STATE","Q2":"OPEN_REVERSE_BLOCKING","Q3":"ON_REVIE',
            'W_HGATE","path":["CN3.4","F1.1","F1.2","Q1 source gr',
            'oup","Q1 drain group","Q3 drain group","Q3 source gr',
            'oup","R68.2","R68.1"]},"actual_worst_case_claim":fal',
            'se,"physical_bench_test_authorization":false,"connec',
            'tor_note":"Virtual characterization only; modeled ba',
            "ttery current exceeds the recorded2A XH rating. No p",
            'hysical overload test is authorized."},{"id":"batter',
            'y_16v8_cold_reference","source_kind":"battery_4s","s',
            'ource_voltage_v":16.8,"source_terminals":{"positive"',
            ':{"component":"CN3","pin":"4","net":"VBAT","part_nam',
            'e_hint":"ZX-XH2.54-4PZZ","native_identity_requires_r',
            'eadback":true},"negative":{"component":"CN3","pin":"',
            '1","net":"GND","part_name_hint":"ZX-XH2.54-4PZZ","na',
            'tive_identity_requires_readback":true}},"source_seri',
            'es_resistance_ohm":0.0,"nominal_total_ideal_input_cu',
            'rrent_a":4.696659961811476,"selected_nets":["$2N4183',
            '","BOARD_PWR_RAW","GND","LV_OR_RAW","LV_RUN_RAW","VB',
            'AT"],"power_ground_nets":["$2N4183","BOARD_PWR_RAW",',
            '"GND","LV_OR_RAW","LV_RUN_RAW","VBAT"],"resistors":[',
            '{"component":"F1","terminals":{"positive":{"componen',
            't":"F1","pin":"1","net":"VBAT","part_name_hint":"099',
            '7015.WXN","native_identity_requires_readback":true},',
            '"negative":{"component":"F1","pin":"2","net":"$2N418',
            '3","part_name_hint":"0997015.WXN","native_identity_r',
            'equires_readback":true}},"resistance_reference_ohm":',
            '0.00458,"reference_quality":"TYPICAL_COLD_NOT_MAXIMU',
            'M_OR_HOT","primary_document":"https://www.littelfuse',
            ".com/assetdocs/littelfuse-datasheet-997-mini58v?asse",
            'tguid=f4bf5724-5a40-4a44-8f08-c52ae959a5ef","applied',
            '_in_combined_output_case":false,"hot_resistance_boun',
            'd_selected":false,"id":"ARC_IN_R01","native_type":2,',
            '"native_type_name":"res","applied_in_this_input_case',
            '":true,"resistance_ohm":0.00458},{"component":"Q1","',
            'terminals":{"positive":{"component":"Q1","pin":"1","',
            'net":"$2N4183","part_name_hint":"CSD18540Q5B","nativ',
            'e_identity_requires_readback":true},"negative":{"com',
            'ponent":"Q1","pin":"5","net":"LV_OR_RAW","part_name_',
            'hint":"CSD18540Q5B","native_identity_requires_readba',
            'ck":true}},"resistance_reference_ohm":0.0022,"refere',
            'nce_quality":"MAX_FULL_ENHANCEMENT_VGS_10V_25C_ONLY_',
            'CONTROLLER_REGULATION_NOT_INCLUDED","primary_documen',
            't":"https://www.ti.com/lit/ds/symlink/csd18540q5b.pd',
            'f","applied_in_combined_output_case":false,"hot_resi',
            'stance_bound_selected":false,"id":"ARC_IN_R02","nati',
            've_type":2,"native_type_name":"res","applied_in_this',
            '_input_case":true,"resistance_ohm":0.004258345326810',
            '951,"linearization":{"method":"R_eff=max(Rds_on_25C_',
            'reference,Vforward_typ/I_nominal_total)","nominal_to',
            'tal_input_a":4.696659961811476,"regulated_threshold_',
            'v":0.02,"regulated_threshold_quality":"TYPICAL_NOT_M',
            'AXIMUM","full_enhancement_reference_ohm":0.0022,"lim',
            'itation":"Fixed positive-current operating-point equ',
            "ivalent only; not active gate control, reverse block",
            'ing, startup or a hot-resistance bound."}},{"compone',
            'nt":"Q3","terminals":{"positive":{"component":"Q3","',
            'pin":"5","net":"LV_OR_RAW","part_name_hint":"CSD1854',
            '0Q5B","native_identity_requires_readback":true},"neg',
            'ative":{"component":"Q3","pin":"1","net":"BOARD_PWR_',
            'RAW","part_name_hint":"CSD18540Q5B","native_identity',
            '_requires_readback":true}},"resistance_reference_ohm',
            '":0.0022,"reference_quality":"MAX_FULL_ENHANCEMENT_V',
            'GS_10V_25C_ONLY_VERIFY_HGATE_STATE","primary_documen',
            't":"https://www.ti.com/lit/ds/symlink/csd18540q5b.pd',
            'f","applied_in_combined_output_case":false,"hot_resi',
            'stance_bound_selected":false,"id":"ARC_IN_R03","nati',
            've_type":2,"native_type_name":"res","applied_in_this',
            '_input_case":true,"resistance_ohm":0.0022},{"compone',
            'nt":"R68","terminals":{"positive":{"component":"R68"',
            ',"pin":"2","net":"BOARD_PWR_RAW","part_name_hint":"W',
            'SL2512R0100FEA","native_identity_requires_readback":',
            'true},"negative":{"component":"R68","pin":"1","net":',
            '"LV_RUN_RAW","part_name_hint":"WSL2512R0100FEA","nat',
            'ive_identity_requires_readback":true}},"resistance_r',
            'eference_ohm":0.01,"reference_quality":"NOMINAL_1_PE',
            'RCENT_TOLERANCE_HOT_VALUE_NOT_SELECTED","primary_doc',
            'ument":"https://www.vishay.com/docs/30100/wsl.pdf","',
            'applied_in_combined_output_case":false,"hot_resistan',
            'ce_bound_selected":false,"id":"ARC_IN_R04","native_t',
            'ype":2,"native_type_name":"res","applied_in_this_inp',
            'ut_case":true,"resistance_ohm":0.01}],"loads":[{"id"',
            ':"ARC_IN_12V_INPUT","current_a":4.695767195767195,"n',
            'ominal_input_power_reference_w":78.88888888888889,"t',
            'erminals":{"positive":{"component":"QH1","pin":"5","',
            'net":"LV_RUN_RAW","part_name_hint":"CSD18540Q5B","na',
            'tive_identity_requires_readback":true},"negative":{"',
            'component":"U7","pin":"1","net":"GND","part_name_hin',
            't":"HoLLR2512-3W-8mR-1%","native_identity_requires_r',
            'eadback":true}}},{"id":"ARC_IN_5V_INPUT","current_a"',
            ':0.0008927660442811957,"nominal_input_power_referenc',
            'e_w":0.014998469543924088,"terminals":{"positive":{"',
            'component":"Q4","pin":"5","net":"LV_RUN_RAW","part_n',
            'ame_hint":"CSD18540Q5B","native_identity_requires_re',
            'adback":true},"negative":{"component":"R41","pin":"2',
            '","net":"GND","part_name_hint":"PCSR2512BR020M6","na',
            'tive_identity_requires_readback":true}}}],"states":{',
            '"Q1":"ON_REVIEW_CONTROLLER_STATE","Q2":"OPEN_REVERSE',
            '_BLOCKING","Q3":"ON_REVIEW_HGATE","path":["CN3.4","F',
            '1.1","F1.2","Q1 source group","Q1 drain group","Q3 d',
            'rain group","Q3 source group","R68.2","R68.1"]},"act',
            'ual_worst_case_claim":false,"physical_bench_test_aut',
            'horization":false,"connector_note":"Virtual characte',
            "rization only; modeled battery current exceeds the r",
            "ecorded2A XH rating. No physical overload test is au",
            'thorized."},{"id":"wall_19v_cold_reference","source_',
            'kind":"wall_19v","source_voltage_v":19.0,"source_ter',
            'minals":{"positive":{"component":"P1","pin":"2","net',
            '":"VWALL","part_name_hint":"WJ500V-5.08-2P","native_',
            'identity_requires_readback":true},"negative":{"compo',
            'nent":"P1","pin":"1","net":"GND","part_name_hint":"W',
            'J500V-5.08-2P","native_identity_requires_readback":t',
            'rue}},"source_series_resistance_ohm":0.0,"nominal_to',
            'tal_ideal_input_current_a":4.152836176759622,"select',
            'ed_nets":["$2N4180","BOARD_PWR_RAW","GND","LV_OR_RAW',
            '","LV_RUN_RAW","VWALL"],"power_ground_nets":["$2N418',
            '0","BOARD_PWR_RAW","GND","LV_OR_RAW","LV_RUN_RAW","V',
            'WALL"],"resistors":[{"component":"U5","terminals":{"',
            'positive":{"component":"U5","pin":"1","net":"VWALL",',
            '"part_name_hint":"AF2-10.0V125TM","native_identity_r',
            'equires_readback":true},"negative":{"component":"U5"',
            ',"pin":"2","net":"$2N4180","part_name_hint":"AF2-10.',
            '0V125TM","native_identity_requires_readback":true}},',
            '"resistance_reference_ohm":0.0066,"reference_quality',
            '":"NOMINAL_COLD_25C_MEASURED_AT_LE_10_PERCENT_RATED_',
            'CURRENT","primary_document":"https://datasheet.lcsc.',
            "com/datasheet/pdf/249e88233bffec0d545af44a6a4332f0.p",
            'df?productCode=C242473","applied_in_combined_output_',
            'case":false,"hot_resistance_bound_selected":false,"i',
            'd":"ARC_IN_R01","native_type":2,"native_type_name":"',
            'res","applied_in_this_input_case":true,"resistance_o',
            'hm":0.0066},{"component":"Q2","terminals":{"positive',
            '":{"component":"Q2","pin":"1","net":"$2N4180","part_',
            'name_hint":"CSD18540Q5B","native_identity_requires_r',
            'eadback":true},"negative":{"component":"Q2","pin":"5',
            '","net":"LV_OR_RAW","part_name_hint":"CSD18540Q5B","',
            'native_identity_requires_readback":true}},"resistanc',
            'e_reference_ohm":0.0022,"reference_quality":"MAX_FUL',
            "L_ENHANCEMENT_VGS_10V_25C_ONLY_CONTROLLER_REGULATION",
            '_NOT_INCLUDED","primary_document":"https://www.ti.co',
            'm/lit/ds/symlink/csd18540q5b.pdf","applied_in_combin',
            'ed_output_case":false,"hot_resistance_bound_selected',
            '":false,"id":"ARC_IN_R02","native_type":2,"native_ty',
            'pe_name":"res","applied_in_this_input_case":true,"re',
            'sistance_ohm":0.002528392537794002,"linearization":{',
            '"method":"R_eff=max(Rds_on_25C_reference,Vforward_ty',
            'p/I_nominal_total)","nominal_total_input_a":4.152836',
            '176759622,"regulated_threshold_v":0.0105,"regulated_',
            'threshold_quality":"TYPICAL_NOT_MAXIMUM","full_enhan',
            'cement_reference_ohm":0.0022,"limitation":"Fixed pos',
            "itive-current operating-point equivalent only; not a",
            "ctive gate control, reverse blocking, startup or a h",
            'ot-resistance bound."}},{"component":"Q3","terminals',
            '":{"positive":{"component":"Q3","pin":"5","net":"LV_',
            'OR_RAW","part_name_hint":"CSD18540Q5B","native_ident',
            'ity_requires_readback":true},"negative":{"component"',
            ':"Q3","pin":"1","net":"BOARD_PWR_RAW","part_name_hin',
            't":"CSD18540Q5B","native_identity_requires_readback"',
            ':true}},"resistance_reference_ohm":0.0022,"reference',
            '_quality":"MAX_FULL_ENHANCEMENT_VGS_10V_25C_ONLY_VER',
            'IFY_HGATE_STATE","primary_document":"https://www.ti.',
            'com/lit/ds/symlink/csd18540q5b.pdf","applied_in_comb',
            'ined_output_case":false,"hot_resistance_bound_select',
            'ed":false,"id":"ARC_IN_R03","native_type":2,"native_',
            'type_name":"res","applied_in_this_input_case":true,"',
            'resistance_ohm":0.0022},{"component":"R68","terminal',
            's":{"positive":{"component":"R68","pin":"2","net":"B',
            'OARD_PWR_RAW","part_name_hint":"WSL2512R0100FEA","na',
            'tive_identity_requires_readback":true},"negative":{"',
            'component":"R68","pin":"1","net":"LV_RUN_RAW","part_',
            'name_hint":"WSL2512R0100FEA","native_identity_requir',
            'es_readback":true}},"resistance_reference_ohm":0.01,',
            '"reference_quality":"NOMINAL_1_PERCENT_TOLERANCE_HOT',
            '_VALUE_NOT_SELECTED","primary_document":"https://www',
            '.vishay.com/docs/30100/wsl.pdf","applied_in_combined',
            '_output_case":false,"hot_resistance_bound_selected":',
            'false,"id":"ARC_IN_R04","native_type":2,"native_type',
            '_name":"res","applied_in_this_input_case":true,"resi',
            'stance_ohm":0.01}],"loads":[{"id":"ARC_IN_12V_INPUT"',
            ',"current_a":4.152046783625731,"nominal_input_power_',
            'reference_w":78.88888888888889,"terminals":{"positiv',
            'e":{"component":"QH1","pin":"5","net":"LV_RUN_RAW","',
            'part_name_hint":"CSD18540Q5B","native_identity_requi',
            'res_readback":true},"negative":{"component":"U7","pi',
            'n":"1","net":"GND","part_name_hint":"HoLLR2512-3W-8m',
            'R-1%","native_identity_requires_readback":true}}},{"',
            'id":"ARC_IN_5V_INPUT","current_a":0.0007893931338907',
            '415,"nominal_input_power_reference_w":0.014998469543',
            '924088,"terminals":{"positive":{"component":"Q4","pi',
            'n":"5","net":"LV_RUN_RAW","part_name_hint":"CSD18540',
            'Q5B","native_identity_requires_readback":true},"nega',
            'tive":{"component":"R41","pin":"2","net":"GND","part',
            '_name_hint":"PCSR2512BR020M6","native_identity_requi',
            'res_readback":true}}}],"states":{"Q1":"OPEN_REVERSE_',
            'BLOCKING","Q2":"ON_REVIEW_CONTROLLER_STATE","Q3":"ON',
            '_REVIEW_HGATE","path":["P1.2","U5.1","U5.2","Q2 sour',
            'ce group","Q2 drain group","Q3 drain group","Q3 sour',
            'ce group","R68.2","R68.1"]},"actual_worst_case_claim',
            '":false,"physical_bench_test_authorization":false,"c',
            'onnector_note":"Wall supply current rating/harness r',
            'emain unqualified."}],"native_setup_contract":{"prep',
            'are_only":true,"source_ref":"ARC_IN_SOURCE","source_',
            'type":5,"source_type_name":"vsource","current_source',
            '_type":4,"current_source_type_name":"csource","resis',
            'tor_type":2,"resistor_type_name":"res","current_sour',
            'ce_positive_to_negative":true,"current_source_parall',
            'el_resistance_ohm":50000000.0,"ideal_ground":"Only A',
            "RC_IN_SOURCE negative terminal is ideal0V; both load",
            '-source terminals must be Neither. No GND bridges.",',
            '"ideal_ground_node_type":1,"other_element_ground_nod',
            'e_type":0,"imported_rlc_must_remain_inactive":true,"',
            'expected_added_resistor_count":4,"expected_voltage_s',
            'ource_count":1,"expected_current_source_count":2,"ex',
            'pected_port_count":0,"planned_uniform_copper_tempera',
            'ture_c":100.0,"temperature_status":"REQUIRES_GUI_SET',
            "_AND_NATIVE_LOG_CONFIRMATION;100C_IS_AN_EXPLICIT_STR",
            'ESS_ASSUMPTION_NOT_A_THERMAL_SOLUTION","component_te',
            'mperature_correction":"Not applied: reference fuse/F',
            "ET/shunt parameters remain under their stated cold/2",
            "5C/nominal conditions. Do not call this all-componen",
            'ts-at100C worst case.","conductivity_status":"REQUIR',
            'ES_NATIVE_GUI_AND_LOG_VERIFICATION","dc_adaptive_set',
            'tings":"REQUIRES_GUI_REVIEW_AND_RECORD; no solver is',
            ' started by this script.","required_outputs":["Local',
            " positive-minus-negative voltage at both converter i",
            'nput sink terminals","Source current and voltage plu',
            's modeled component currents/drops","GND rise at eac',
            'h sink relative to the single source reference","Sel',
            "ected-copper current density and via currents with c",
            'omplete export scope","Source/load power consistency',
            " with parallel50MOhm and solver residuals acknowledg",
            'ed","Actual convergence history, conductor temperatu',
            're and conductivity","Before/after hash of the origi',
            'nal source"],"next_constant_power_iteration":"Use me',
            "asured local converter-input voltage to update each ",
            "fixed current Pin/Vlocal in a NEW reviewed derivativ",
            "e until the stated operating-point criterion is met.",
            " No such convergence criterion or automatic iteratio",
            'n is selected here.","switch_nodes":"SW1,SW2,SW_5V a',
            "nd MOSFET gates remain unselected/inactive; no hard ",
            'shorts through a switching bridge."},"not_qualified_',
            'rails":{"+12V":"NOT_QUALIFIED_BY_THIS_INPUT_ONLY_CAS',
            'E","LOGIC_5V":"NOT_QUALIFIED_BY_THIS_INPUT_ONLY_CASE',
            '","LOGIC_3V3":"NOT_QUALIFIED_BY_THIS_INPUT_ONLY_CASE',
            '","ETH_3V3A":"NOT_QUALIFIED_BY_THIS_INPUT_ONLY_CASE"',
            ',"VBUS_USBC":"NOT_QUALIFIED_BY_THIS_INPUT_ONLY_CASE"',
            ',"VCC":"NOT_QUALIFIED_BY_THIS_INPUT_ONLY_CASE"},"mis',
            'sing_inputs_for_full_qualification":["Battery and wa',
            'll source impedance and voltage tolerance","Positive',
            ' and return cable gauge, length and temperature","Ex',
            "act mating contact and fuse-holder resistance versus",
            ' temperature","Guaranteed hot fuse resistance","Guar',
            "anteed hot FET resistance and actual gate/control op",
            'erating state","12 V and 5 V converter efficiency/lo',
            'ad-mode maps and quiescent/gate-drive consumption","',
            "Actual MCU, PHY, sensor and miscellaneous load envel",
            'opes and rail acceptance limits"],"battery_connector',
            '_hold":{"status":"HOLD_FULL_FUTURE_NX_BATTERY_OPERAT',
            'ION","existing_connector":"ZX-XH2.54-4PZZ","rated_cu',
            'rrent_a":2.0,"pinout":{"1":"GND","2":"NC","3":"NC","',
            '4":"VBAT"},"limitation":"The combined characterizati',
            "on is not authorization for this real 2 A cable/cont",
            "act path to carry its modeled demand. No connector, ",
            "fuse, harness or load-reduction redesign is selected",
            '."},"limitations":["These are virtual fixed-state in',
            "put-path characterizations, not operating, startup, ",
            'handover or fault simulations.","No selected fuse, c',
            "onnector, wire gauge, protection threshold or new ha",
            "rdware value is introduced. Existing part identities",
            ' are modeled as saved.","Source at board connector p',
            "ads with seriesR0 excludes pack/wall source impedanc",
            "e, cable/contact/holder resistance and source voltag",
            'e tolerance.","Non-selected supply path is open; fix',
            "ed states do not model active ideal-diode decisions ",
            'or body-diode transients.","Diode-FET effective resi',
            "stance is a declared typical-threshold linearization",
            " at nominal current. It is not a nonlinear controlle",
            'r or a guaranteed hot upper bound.","Both 12V and5V ',
            "stage inputs are fixed nominal current equivalents. ",
            "Constant-power feedback as local voltage drops requi",
            'res a separately reviewed iteration.","100C copper s',
            "tress with cold/25C static component references is a",
            " mixed-reference scenario, not a fully hot worst cas",
            'e or electrothermal solution.","Single unique FET pi',
            "ns1/5 are contact-placement approximations; local cu",
            "rrent-density maxima need pin-group/source-area sens",
            'itivity before a layout recommendation.","MCU/PHY/mi',
            "scellaneous loads are not qualified; rated regulator",
            ' current is not actual demand.","The known2A XH inpu',
            "t hold is unchanged; no physical overload test is au",
            'thorized.","No all-rail pass, all-net SI pass, braki',
            "ng/safety pass, EMI or manufacturing approval follow",
            's."]}',
        ]
    )
)


def select_case(case_id):
    rows = [x for x in FACTS["cases"] if x["id"] == case_id]
    require(len(rows) == 1, "Unknown or ambiguous input case")
    case = json.loads(json.dumps(rows[0]))
    require(
        not case["actual_worst_case_claim"] and not case["physical_bench_test_authorization"],
        "Reference must not claim worst case or authorize overload",
    )
    values = [float(case["source_voltage_v"])]
    values += [float(x["current_a"]) for x in case["loads"]]
    values += [float(x["resistance_ohm"]) for x in case["resistors"]]
    require(
        all(not math.isnan(x) and not math.isinf(x) and x > 0 for x in values),
        "Invalid source, load or resistance",
    )
    require(
        len(case["loads"]) == 2 and len(case["resistors"]) == 4, "Reviewed element count differs"
    )
    require(
        abs(
            sum(x["current_a"] for x in case["loads"])
            - case["nominal_total_ideal_input_current_a"]
        )
        < 1e-10,
        "Input load allocation total differs",
    )
    require(set(case["selected_nets"]) == set(case["power_ground_nets"]), "PG scope differs")
    require(
        set(case["selected_nets"])
        in (
            {"VBAT", "$2N4183", "LV_OR_RAW", "BOARD_PWR_RAW", "LV_RUN_RAW", "GND"},
            {"VWALL", "$2N4180", "LV_OR_RAW", "BOARD_PWR_RAW", "LV_RUN_RAW", "GND"},
        ),
        "Unreviewed input net set",
    )
    return case


def inspect(doc, case):
    require(str(doc.ScrGetLayoutLengthUnit()).strip().lower() == "mm", "Expected mm layout")
    names = [str(n) for n in doc.ScrGetLayerNameList()]
    require(
        len(names) == len(STACK) and set(names) == set(x[0] for x in STACK),
        "Reviewed stack differs",
    )
    for name, expected in STACK:
        value = float(doc.ScrGetLayerThickness(name))
        require(
            not math.isnan(value) and not math.isinf(value) and abs(value - expected) <= 0.000005,
            "Layer thickness differs: " + name,
        )
    names = [str(n) for n in doc.ScrGetNetNameList()]
    for net in case["selected_nets"]:
        require(net in names, "Missing input path net: " + net)
        require(not as_bool(doc.ScrNetIsDisjoint(net)), "Input path disjoint: " + net)
    selected_before = [n for n in names if as_bool(doc.ScrNetIsSelected(n))]
    require(
        "DUMMY" in names and "DUMMY" not in selected_before, "Unassigned net absent or selected"
    )
    for kind in ("Ports", "RLC", "Voltage Sources", "Current Sources"):
        require(not active_refs(doc, kind), "Unexpected active " + kind)
    cache = {}

    def pair(record):
        ends = []
        for polarity in ("positive", "negative"):
            e = record[polarity]
            require(e["net"] in case["selected_nets"], "Endpoint outside scope")
            key = e["net"], e["component"], e["pin"]
            if key not in cache:
                cache[key] = endpoint(doc, key[0], key[1], key[2])
                cache[key]["expected_part_name_hint"] = e["part_name_hint"]
            ends.append(cache[key])
        return ends

    source = pair(case["source_terminals"])
    require(source[1]["net"] == "GND", "Source return differs")
    loads = [pair(x["terminals"]) for x in case["loads"]]
    require(
        all(p[0]["net"] == "LV_RUN_RAW" and p[1]["net"] == "GND" for p in loads),
        "Converter input terminals differ",
    )
    resistors = [pair(x["terminals"]) for x in case["resistors"]]
    require(all(p[0]["net"] != p[1]["net"] for p in resistors), "Series endpoints identical")
    return source, loads, resistors, selected_before


def prepare(app, fs, make_text, stamp, case_id=None):
    case = select_case(case_id or FACTS["default_case_id"])
    require(re.match(r"^\d{8}T\d{13}Z$", stamp) is not None, "Invalid timestamp")
    doc = app.GetActiveProject()
    require(
        doc is not None
        and str(doc.GetName()) in ("p", "p.siw")
        and normalized(doc.GetFileDir()) == normalized(SOURCE_DIRECTORY),
        "Open reviewed empty-excitation i0824a/p.siw before preparing input case",
    )
    require(fs.exists(SOURCE_FILE), "Reviewed source absent")
    original_hash = fs.digest(SOURCE_FILE)
    key = fs.digest_text(stamp + ":" + case["id"])
    require(re.match(r"^[0-9a-f]{64}$", key) is not None, "Invalid run key")
    folder = RUNS + "/b" + key[:12]
    project = folder + "/p"
    require(
        len(native_path(project + ".siwaveresults/i/")) + 128 <= 259,
        "Conservative legacy path budget exceeded",
    )
    require(not fs.exists(folder), "Refusing existing input case folder")
    fs.mkdir(folder)
    report = folder + "/input-case-summary.json"
    summary = {
        "status": "NOT_RUN",
        "solve_started": False,
        "board_pass": False,
        "source": SOURCE_FILE,
        "source_sha256": original_hash,
        "run_utc": stamp,
        "case_id": case["id"],
        "case": case,
        "scope": FACTS["scope"],
        "nominal_load_reference": FACTS["nominal_load_reference"],
        "component_reference_conditions": FACTS["component_reference_conditions"],
        "actual_worst_case_claim": False,
        "physical_bench_test_authorization": False,
        "conductor_temperature_c": None,
        "planned_uniform_copper_temperature_c": 100.0,
        "temperature_status": "REQUIRES_GUI_AND_NATIVE_LOG_CONFIRMATION",
        "component_temperature_status": "COLD_STATIC_REFERENCE_NOT_HOT_CORRECTED",
        "dc_adaptive_settings": "REQUIRES_GUI_REVIEW_RECORD_AND_CONVERGENCE_CHECK",
        "limitations": FACTS["limitations"],
        "missing_inputs": FACTS["missing_inputs_for_full_qualification"],
        "battery_connector_hold": FACTS["battery_connector_hold"],
        "not_qualified_rails": FACTS["not_qualified_rails"],
    }

    def checkpoint(stage):
        summary["stage"] = stage
        fs.write(report, json.dumps(summary, indent=2, sort_keys=True))
        print("Input reference " + case["id"] + ": " + stage)

    checkpoint("SOURCE_IDENTIFIED")
    try:
        source, loads, resistors, selected_before = inspect(doc, case)
        checkpoint("SOURCE_STACK_NETS_ENDPOINTS_VERIFIED")
        ok_bool(doc.ScrSaveProjectAs(native_path(project)))
        require(
            str(doc.GetName()) in ("p", "p.siw")
            and normalized(doc.GetFileDir()) == normalized(folder),
            "Save As did not switch",
        )
        summary["project"] = project + ".siw"
        nets = case["selected_nets"]
        ok_bool(doc.ScrSetPowerGroundNets(nets, False))
        pg = [str(n) for n in doc.ScrGetPwrGndNetNameList()]
        require(len(pg) == len(nets) and set(pg) == set(nets), "PG readback differs")
        # Preserve exact participation with one preflight snapshot, only changed
        # net selections, then one complete post-mutation readback.
        for net in sorted(set(selected_before).symmetric_difference(set(nets))):
            doc.ScrNetSetSelected(net, net in nets)
        selected = [
            str(n) for n in doc.ScrGetNetNameList() if as_bool(doc.ScrNetIsSelected(str(n)))
        ]
        require(
            len(selected) == len(nets) and set(selected) == set(nets),
            "Selected-net readback differs after bulk deselection",
        )
        summary["selected_nets"], summary["power_ground_nets"] = selected, pg
        added = []
        for record, ends in zip(case["resistors"], resistors):
            placed = place_source(
                doc,
                record["id"],
                2,
                "res",
                ends[0],
                ends[1],
                float(record["resistance_ohm"]),
                0.0,
                make_text,
            )
            placed["component"] = record["component"]
            added.append(placed)
        summary["added_reference_resistors"] = added
        summary["voltage_source"] = place_source(
            doc,
            SOURCE_REF,
            5,
            "vsource",
            source[0],
            source[1],
            0.0,
            float(case["source_voltage_v"]),
            make_text,
        )
        currents = []
        for record, ends in zip(case["loads"], loads):
            currents.append(
                place_source(
                    doc,
                    record["id"],
                    4,
                    "csource",
                    ends[0],
                    ends[1],
                    50000000.0,
                    float(record["current_a"]),
                    make_text,
                )
            )
            ok_bool(doc.ScrSetIdealGroundNodeInDcSimulation(record["id"], 0))
        summary["current_loads"] = currents
        require(active_refs(doc, "Voltage Sources") == [SOURCE_REF], "Unexpected VRMs")
        actual = active_refs(doc, "Current Sources")
        require(
            len(actual) == 2 and set(actual) == set(x["reference"] for x in currents),
            "Unexpected input current sources",
        )
        actual = active_refs(doc, "RLC")
        require(
            len(actual) == 4 and set(actual) == set(x["reference"] for x in added),
            "Imported or unexpected RLC models active",
        )
        require(not active_refs(doc, "Ports"), "Unexpected active ports")
        ok_bool(doc.ScrSetIdealGroundNodeInDcSimulation(SOURCE_REF, 1))
        ok_bool(doc.ScrSetSimulationName("dc", "i"))
        summary["gui_steps_required"] = [
            "Inspect source/load magnitudes, four static reference resistors and exact pins",
            "Compare recorded actual native part identities with expected MPN hints; "
            "native naming can differ, so equality is not silently assumed",
            "Confirm only input-source negative is ideal0V; preserve physical GND returns",
            "Set100C copper stress and verify actual conductivity in the native solver log",
            "Do not mistake cold/static component references for guaranteed hot values",
            "Review adaptive mesh/refinement and voltage/current-density/loss outputs",
            "After manual solve export local converter-input differential voltages, "
            "GND rise and source/load balance",
            "For constant power iterate fixed input currents against local voltage "
            "in NEW reviewed cases",
            "This virtual reference does not authorize physical2A cable overload "
            "or qualify the whole board",
        ]
        doc.Save()
        summary["status"] = "PREPARED_REQUIRES_GUI_REVIEW"
        checkpoint("STOPPED_BEFORE_DCIR_SOLVE")
    except Exception as error:
        summary.update(status="FAILED", error=str(error))
        raise
    finally:
        summary["source_preserved"] = fs.digest(SOURCE_FILE) == original_hash
        if not summary["source_preserved"]:
            summary.update(status="FAILED", error="Reviewed source file changed")
        fs.write(report, json.dumps(summary, indent=2, sort_keys=True))
        print("Input case status: " + summary["status"] + "; report: " + report)
    require(summary["status"] == "PREPARED_REQUIRES_GUI_REVIEW", "Input preparation failed")
    return summary


def native_main(app, case_id=None):
    from System import BitConverter, DateTime
    from System.IO import Directory, File
    from System.Security.Cryptography import SHA256
    from System.Text import Encoding, StringBuilder

    class NativeFiles(object):
        def exists(self, name):
            return File.Exists(name) or Directory.Exists(name)

        def mkdir(self, name):
            Directory.CreateDirectory(name)

        def write(self, name, text):
            File.WriteAllText(name, text)

        def digest(self, name):
            stream, algorithm = File.OpenRead(name), SHA256.Create()
            try:
                return (
                    str(BitConverter.ToString(algorithm.ComputeHash(stream)))
                    .replace("-", "")
                    .lower()
                )
            finally:
                stream.Dispose()
                algorithm.Dispose()

        def digest_text(self, text):
            algorithm = SHA256.Create()
            try:
                data = Encoding.UTF8.GetBytes(text)
                return (
                    str(BitConverter.ToString(algorithm.ComputeHash(data)))
                    .replace("-", "")
                    .lower()
                )
            finally:
                algorithm.Dispose()

    return prepare(
        app,
        NativeFiles(),
        StringBuilder,
        str(DateTime.UtcNow.ToString("yyyyMMddTHHmmssfffffffZ")),
        case_id,
    )


if "oApp" in globals():
    native_main(globals()["oApp"], globals().get("CASE_ID"))
