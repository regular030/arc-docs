"""Prepare one isolated 3.3 V or 5 V copper DCIR case; NEVER launch a solver.

Self-contained IronPython 2.7: run in SIwave 2026 R1 Tools > Run Script, or call
native_main(oApp, case_id) from a loader. Default case is an artificial 3 A
uniform external-connector stress allocation, not actual or guaranteed worst
system demand. Every case starts from reviewed i0824a/p.siw with no active
ports/RLC/sources. This file embeds the reviewed JSON facts so the remote GUI
needs only this single file. Offline tests compare them to the source JSON.

Before any solve, review uniform conductor temperature, conductivity, source
properties, included copper and DC adaptive/plot settings in the native GUI.
No rail, regulator, temperature, emission or whole-board pass is implied.
"""

import json
import math
import re

RUNS = "C:/Users/kunshpreetbaweja/arc/arc-docs/hardware/motherboard/simulation/runs"
SOURCE_DIRECTORY = RUNS + "/i0824a"
SOURCE_FILE = SOURCE_DIRECTORY + "/p.siw"
SOURCE_REF = "ARC_RAIL_VRM"
DEFAULT_CASE_ID = "3v3_external_equal_3a"
CURRENT_SOURCE_PARALLEL_OHM = 50000000.0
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
            "ARC_RAIL_CHARACTERIZATION",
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


EMBEDDED_FACTS = {
    "schema_version": 1,
    "status": "CHARACTERIZATION_CONFIGURATIONS_NOT_RUN",
    "solver_ran": False,
    "board_pass": False,
    "source_inventory_sha256": "6be9e09282548baa4233a9890a1f6c4e2917ec2f08ea4f5b3c6fabdae14c209b",
    "reviewed_native_source": "runs/i0824a/p.siw",
    "reviewed_native_source_condition": "Corrected reviewed stack, all "
    "ports/voltage/current/RLC excitations inactive; "
    "verify again before Save As",
    "source_preservation": "Each case needs a NEW derivative from the reviewed source; "
    "never reuse a solved case as another case source",
    "sources": {
        "3v3_output": {
            "positive": {
                "component": "C53",
                "pin": "2",
                "net": "LOGIC_3V3",
                "part_name_hint": "MCAST32MSB7226KPNA01",
                "native_identity_requires_readback": True,
            },
            "negative": {
                "component": "C53",
                "pin": "1",
                "net": "GND",
                "part_name_hint": "MCAST32MSB7226KPNA01",
                "native_identity_requires_readback": True,
            },
        },
        "5v_output": {
            "positive": {
                "component": "C21",
                "pin": "2",
                "net": "LOGIC_5V",
                "part_name_hint": "GCJ32ER71C226KE01L",
                "native_identity_requires_readback": True,
            },
            "negative": {
                "component": "C21",
                "pin": "1",
                "net": "GND",
                "part_name_hint": "GCJ32ER71C226KE01L",
                "native_identity_requires_readback": True,
            },
        },
    },
    "targets": {
        "angle_1": {
            "positive": {
                "component": "U17",
                "pin": "6",
                "net": "LOGIC_3V3",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
            "negative": {
                "component": "U17",
                "pin": "1",
                "net": "GND",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
        },
        "angle_2": {
            "positive": {
                "component": "U18",
                "pin": "6",
                "net": "LOGIC_3V3",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
            "negative": {
                "component": "U18",
                "pin": "1",
                "net": "GND",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
        },
        "angle_3": {
            "positive": {
                "component": "U19",
                "pin": "6",
                "net": "LOGIC_3V3",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
            "negative": {
                "component": "U19",
                "pin": "1",
                "net": "GND",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
        },
        "angle_4": {
            "positive": {
                "component": "U20",
                "pin": "6",
                "net": "LOGIC_3V3",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
            "negative": {
                "component": "U20",
                "pin": "1",
                "net": "GND",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
        },
        "angle_5": {
            "positive": {
                "component": "U21",
                "pin": "6",
                "net": "LOGIC_3V3",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
            "negative": {
                "component": "U21",
                "pin": "1",
                "net": "GND",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
        },
        "angle_6": {
            "positive": {
                "component": "U22",
                "pin": "6",
                "net": "LOGIC_3V3",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
            "negative": {
                "component": "U22",
                "pin": "1",
                "net": "GND",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
        },
        "angle_7": {
            "positive": {
                "component": "U23",
                "pin": "6",
                "net": "LOGIC_3V3",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
            "negative": {
                "component": "U23",
                "pin": "1",
                "net": "GND",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
        },
        "angle_8": {
            "positive": {
                "component": "U24",
                "pin": "6",
                "net": "LOGIC_3V3",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
            "negative": {
                "component": "U24",
                "pin": "1",
                "net": "GND",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
        },
        "tof_1": {
            "positive": {
                "component": "U25",
                "pin": "2",
                "net": "LOGIC_3V3",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
            "negative": {
                "component": "U25",
                "pin": "1",
                "net": "GND",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
        },
        "tof_2": {
            "positive": {
                "component": "U26",
                "pin": "2",
                "net": "LOGIC_3V3",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
            "negative": {
                "component": "U26",
                "pin": "1",
                "net": "GND",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
        },
        "tof_3": {
            "positive": {
                "component": "U27",
                "pin": "2",
                "net": "LOGIC_3V3",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
            "negative": {
                "component": "U27",
                "pin": "1",
                "net": "GND",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
        },
        "tof_4": {
            "positive": {
                "component": "U28",
                "pin": "2",
                "net": "LOGIC_3V3",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
            "negative": {
                "component": "U28",
                "pin": "1",
                "net": "GND",
                "part_name_hint": "B6B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
        },
        "imu_cg": {
            "positive": {
                "component": "CN1",
                "pin": "2",
                "net": "LOGIC_3V3",
                "part_name_hint": "B8B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
            "negative": {
                "component": "CN1",
                "pin": "1",
                "net": "GND",
                "part_name_hint": "B8B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
        },
        "imu_front": {
            "positive": {
                "component": "CN2",
                "pin": "2",
                "net": "LOGIC_3V3",
                "part_name_hint": "B8B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
            "negative": {
                "component": "CN2",
                "pin": "1",
                "net": "GND",
                "part_name_hint": "B8B-XH-A(LF)(SN)",
                "native_identity_requires_readback": True,
            },
        },
        "five_volt_led_branch": {
            "positive": {
                "component": "R74",
                "pin": "2",
                "net": "LOGIC_5V",
                "part_name_hint": "0603WAF2201T5E_C4190",
                "native_identity_requires_readback": True,
            },
            "negative": {
                "component": "5V0",
                "pin": "2",
                "net": "GND",
                "part_name_hint": "KT-0603R",
                "native_identity_requires_readback": True,
            },
        },
        "five_volt_feedback_branch": {
            "positive": {
                "component": "R46",
                "pin": "1",
                "net": "LOGIC_5V",
                "part_name_hint": "RC0603FR-0710K5L",
                "native_identity_requires_readback": True,
            },
            "negative": {
                "component": "R47",
                "pin": "1",
                "net": "GND",
                "part_name_hint": "0603WAF2001T5E",
                "native_identity_requires_readback": True,
            },
        },
        "mcu_supply_pin_17": {
            "positive": {
                "component": "U1",
                "pin": "17",
                "net": "LOGIC_3V3",
                "part_name_hint": "STM32H723ZGT6",
                "native_identity_requires_readback": True,
            },
            "negative": {
                "component": "U1",
                "pin": "16",
                "net": "GND",
                "part_name_hint": "STM32H723ZGT6",
                "native_identity_requires_readback": True,
            },
        },
        "phy_digital_input": {
            "positive": {
                "component": "U9",
                "pin": "9",
                "net": "LOGIC_3V3",
                "part_name_hint": "LAN8742AI-CZ-TR",
                "native_identity_requires_readback": True,
            },
            "negative": {
                "component": "U9",
                "pin": "25",
                "net": "GND",
                "part_name_hint": "LAN8742AI-CZ-TR",
                "native_identity_requires_readback": True,
            },
        },
        "phy_analog_after_bead": {
            "positive": {
                "component": "L3",
                "pin": "2",
                "net": "ETH_3V3A",
                "part_name_hint": "BLM21PG221SN1D",
                "native_identity_requires_readback": True,
            },
            "negative": {
                "component": "U9",
                "pin": "25",
                "net": "GND",
                "part_name_hint": "LAN8742AI-CZ-TR",
                "native_identity_requires_readback": True,
            },
        },
    },
    "cases": [
        {
            "id": "3v3_cn2_1a",
            "rail": "LOGIC_3V3",
            "source_id": "3v3_output",
            "voltage_v": 3.3,
            "total_current_a": 1,
            "loads": [{"target_id": "imu_front", "current_a": 1}],
            "stimulus_kind": "CONCENTRATED_COPPER_STRESS",
            "scope": "Converter-output-to-CN2 copper only; CN2 is not proven to be the "
            "worst location",
            "actual_load_claim": False,
        },
        {
            "id": "3v3_external_equal_1a",
            "rail": "LOGIC_3V3",
            "source_id": "3v3_output",
            "voltage_v": 3.3,
            "total_current_a": 1,
            "loads": [
                {"target_id": "angle_1", "current_a": 0.07142857142857142},
                {"target_id": "angle_2", "current_a": 0.07142857142857142},
                {"target_id": "angle_3", "current_a": 0.07142857142857142},
                {"target_id": "angle_4", "current_a": 0.07142857142857142},
                {"target_id": "angle_5", "current_a": 0.07142857142857142},
                {"target_id": "angle_6", "current_a": 0.07142857142857142},
                {"target_id": "angle_7", "current_a": 0.07142857142857142},
                {"target_id": "angle_8", "current_a": 0.07142857142857142},
                {"target_id": "tof_1", "current_a": 0.07142857142857142},
                {"target_id": "tof_2", "current_a": 0.07142857142857142},
                {"target_id": "tof_3", "current_a": 0.07142857142857142},
                {"target_id": "tof_4", "current_a": 0.07142857142857142},
                {"target_id": "imu_cg", "current_a": 0.07142857142857142},
                {"target_id": "imu_front", "current_a": 0.07142857142857142},
            ],
            "stimulus_kind": "EQUAL_EXTERNAL_CONNECTOR_COPPER_STRESS",
            "scope": "Uniform stress allocation over eight angle, four ToF and two IMU "
            "connectors; excludes MCU/PHY demand",
            "actual_load_claim": False,
        },
        {
            "id": "3v3_cn2_3a",
            "rail": "LOGIC_3V3",
            "source_id": "3v3_output",
            "voltage_v": 3.3,
            "total_current_a": 3,
            "loads": [{"target_id": "imu_front", "current_a": 3}],
            "stimulus_kind": "CONCENTRATED_COPPER_STRESS",
            "scope": "Converter-output-to-CN2 copper only; CN2 is not proven to be the "
            "worst location",
            "actual_load_claim": False,
        },
        {
            "id": "3v3_external_equal_3a",
            "rail": "LOGIC_3V3",
            "source_id": "3v3_output",
            "voltage_v": 3.3,
            "total_current_a": 3,
            "loads": [
                {"target_id": "angle_1", "current_a": 0.21428571428571427},
                {"target_id": "angle_2", "current_a": 0.21428571428571427},
                {"target_id": "angle_3", "current_a": 0.21428571428571427},
                {"target_id": "angle_4", "current_a": 0.21428571428571427},
                {"target_id": "angle_5", "current_a": 0.21428571428571427},
                {"target_id": "angle_6", "current_a": 0.21428571428571427},
                {"target_id": "angle_7", "current_a": 0.21428571428571427},
                {"target_id": "angle_8", "current_a": 0.21428571428571427},
                {"target_id": "tof_1", "current_a": 0.21428571428571427},
                {"target_id": "tof_2", "current_a": 0.21428571428571427},
                {"target_id": "tof_3", "current_a": 0.21428571428571427},
                {"target_id": "tof_4", "current_a": 0.21428571428571427},
                {"target_id": "imu_cg", "current_a": 0.21428571428571427},
                {"target_id": "imu_front", "current_a": 0.21428571428571427},
            ],
            "stimulus_kind": "EQUAL_EXTERNAL_CONNECTOR_COPPER_STRESS",
            "scope": "Uniform stress allocation over eight angle, four ToF and two IMU "
            "connectors; excludes MCU/PHY demand",
            "actual_load_claim": False,
        },
        {
            "id": "5v_captured_healthy_branch_bound",
            "rail": "LOGIC_5V",
            "source_id": "5v_output",
            "voltage_v": 5.0,
            "total_current_a": 0.002699724517906336,
            "loads": [
                {
                    "target_id": "five_volt_led_branch",
                    "current_a": 0.002295684113865932,
                    "bound_reference": "5 V / (2.2 kohm * 0.99), LED forward voltage "
                    "conservatively >=0 V",
                },
                {
                    "target_id": "five_volt_feedback_branch",
                    "current_a": 0.00040404040404040404,
                    "bound_reference": "5 V / ((10.5 kohm + 2 kohm) * 0.99)",
                },
            ],
            "stimulus_kind": "CAPTURED_STEADY_BRANCH_UPPER_BOUND",
            "scope": "Constant-current equivalents of captured LED and feedback "
            "branches, at ideal 5 V; excludes feedback bias, capacitor leakage, "
            "startup and any future external loads",
            "actual_load_claim": False,
            "collapsed_branch_models": True,
            "must_deactivate_imported_RLC": True,
        },
    ],
    "native_setup_contract": {
        "place_voltage_source_type": 5,
        "place_current_source_type": 4,
        "voltage_source_type_name": "vsource",
        "current_source_type_name": "csource",
        "positive_to_negative_load_current": True,
        "current_source_parallel_resistance_ohm": 50000000.0,
        "voltage_source_series_resistance_ohm": 0.0,
        "ideal_ground": "Negative voltage-source terminal, node type1",
        "select_power_ground_and_analysis_nets": ["selected rail", "GND"],
        "required_native_endpoint_queries": "Two ScrGetPinsOnNet "
        "filters; then "
        "StringBuilder "
        "terminal-net readback; "
        "do not assume "
        "part_name_hint matches "
        "translated part name",
        "temperature_c": None,
        "temperature_status": "REQUIRES_GUI_SET_AND_RECORD; 75/100 C "
        "would be explicit stress scenarios, "
        "not measured vehicle temperatures",
        "metal_conductivity_status": "REQUIRES_GUI_VERIFY",
        "dc_adaptive_options": "REQUIRES_GUI_SET_AND_RECORD",
        "required_outputs": [
            "Load positive-minus-negative voltage",
            "Ground rise at every load",
            "Voltage-drop map",
            "Current density and via current",
            "Copper loss",
            "Source/load current consistency",
            "Solver convergence history",
        ],
        "radio_frequency_field_status": "NO_RF_FIELD_CLAIM_FROM_DC_CURRENT",
        "total_current_definition": "total_current_a sums ideal sink "
        "magnitudes only; source current "
        "also includes each50 Mohm "
        "parallel parasitic branch "
        "(Vlocal/50e6)",
    },
    "unassigned_loads": {
        "stm32": "Current depends on VOS, clock, active peripherals and IO "
        "activity; no total maximum selected",
        "phy_digital": "U9.9 LOGIC_3V3 / U9.25 GND; current TBD",
        "phy_analog": "ETH_3V3A behind L3; load TBD, explicit bead DCR model required",
        "five_volt_additions": "No captured external connector/active IC "
        "demand found; future demand TBD",
        "stm32_physical_3v3_pins": [
            "108",
            "121",
            "131",
            "143",
            "144",
            "17",
            "30",
            "32",
            "33",
            "39",
            "52",
            "6",
            "62",
            "72",
            "84",
            "95",
        ],
        "stm32_physical_ground_pins": [
            "107",
            "120",
            "130",
            "16",
            "31",
            "38",
            "51",
            "61",
            "83",
            "94",
        ],
        "stm32_pin_list_limit": "Physical net membership only; not a "
        "proposal to lump all internal supply "
        "current onto one pin",
    },
    "phy_bead_note": "L3 220 ohm at100MHz is NOT DC resistance; current power audit "
    "reports45 milliohm initial maximum DCR (90 milliohm after testing). "
    "Any modeled DCR must cite selected condition.",
    "limitations": [
        "1 A and3 A are selected copper stress levels, not verified actual "
        "system demand or a guaranteed worst-case budget",
        "The 3 A module rating does not establish thermal/regulation margin at 3 A",
        "Equal external connector current allocation is artificial; no MCU/PHY "
        "current is included",
        "Concentrated CN2 load does not bound every other source-to-load or ground-return path",
        "Ideal output voltage omits regulator tolerance, load regulation, "
        "current limit, ripple and stability",
        "External cable/contact resistance and upstream2 A XH path are excluded",
        "DC copper current is not high-frequency ripple current; AC rail and "
        "operating E/H models remain missing",
        "5 V collapsed loads replace physical resistor branches; do not also "
        "activate those resistors and double-count current",
        "Collapsed5Vload equivalents omit resistor/LED dissipation and "
        "intermediate branch-trace voltage; they characterize the5V/GND copper "
        "at the branch feed/return only",
    ],
}


def select_case(case_id):
    matches = [case for case in EMBEDDED_FACTS["cases"] if case["id"] == case_id]
    require(len(matches) == 1, "Unknown or ambiguous case ID: " + str(case_id))
    case = json.loads(json.dumps(matches[0]))
    require(case["rail"] in ("LOGIC_3V3", "LOGIC_5V"), "Unreviewed rail")
    require(not case["actual_load_claim"], "Characterization cannot claim actual load")
    currents = [float(load["current_a"]) for load in case["loads"]]
    require(
        currents
        and all(
            not math.isnan(value) and not math.isinf(value) and value > 0 for value in currents
        ),
        "Invalid current stimulus",
    )
    require(
        abs(sum(currents) - float(case["total_current_a"])) < 1e-10,
        "Load allocation total differs",
    )
    target_ids = [load["target_id"] for load in case["loads"]]
    require(len(target_ids) == len(set(target_ids)), "Duplicate load target")
    return case


def inspect(doc, case):
    require(str(doc.ScrGetLayoutLengthUnit()).strip().lower() == "mm", "Expected mm layout")
    names = [str(value) for value in doc.ScrGetLayerNameList()]
    require(
        len(names) == len(STACK) and set(names) == set(row[0] for row in STACK),
        "Reviewed stack layer set differs",
    )
    for name, expected in STACK:
        thickness = float(doc.ScrGetLayerThickness(name))
        require(
            not math.isnan(thickness)
            and not math.isinf(thickness)
            and abs(thickness - expected) <= 0.000005,
            "Layer thickness differs: " + name,
        )
    for net in (case["rail"], "GND"):
        require(not as_bool(doc.ScrNetIsDisjoint(net)), "DC path net is disjoint: " + net)
    require(not as_bool(doc.ScrNetIsSelected("DUMMY")), "Unassigned net selected")
    for category in ("Ports", "RLC", "Voltage Sources", "Current Sources"):
        require(not active_refs(doc, category), "Unexpected active " + category)

    def checked_pair(record):
        require(
            record["positive"]["net"] == case["rail"] and record["negative"]["net"] == "GND",
            "Case terminal net differs",
        )
        return [
            endpoint(doc, record[key]["net"], record[key]["component"], record[key]["pin"])
            for key in ("positive", "negative")
        ]

    source = checked_pair(EMBEDDED_FACTS["sources"][case["source_id"]])
    loads = [checked_pair(EMBEDDED_FACTS["targets"][load["target_id"]]) for load in case["loads"]]
    return source, loads


def prepare(app, fs, make_text, stamp, case_id=DEFAULT_CASE_ID):
    case = select_case(case_id)
    require(re.match(r"^\d{8}T\d{13}Z$", stamp) is not None, "Invalid unique timestamp")
    doc = app.GetActiveProject()
    require(
        doc is not None
        and str(doc.GetName()) in ("p", "p.siw")
        and normalized(doc.GetFileDir()) == normalized(SOURCE_DIRECTORY),
        "Open reviewed i0824a/p.siw with all excitations inactive before preparing a case",
    )
    require(fs.exists(SOURCE_FILE), "Reviewed source absent")
    source_hash = fs.digest(SOURCE_FILE)
    key = fs.digest_text(stamp + ":" + case_id)
    require(re.match(r"^[0-9a-f]{64}$", key) is not None, "Invalid run hash")
    folder = RUNS + "/m" + key[:12]
    project = folder + "/p"
    require(
        len(native_path(project + ".siwaveresults/r/")) + 128 <= 259,
        "Conservative native legacy-path budget exceeded",
    )
    require(not fs.exists(folder), "Refusing existing rail-case output directory")
    fs.mkdir(folder)
    report = folder + "/rail-case-summary.json"
    summary = {
        "status": "NOT_RUN",
        "solve_started": False,
        "board_pass": False,
        "source": SOURCE_FILE,
        "source_sha256": source_hash,
        "run_utc": stamp,
        "case_id": case_id,
        "case": case,
        "source_voltage_v": case["voltage_v"],
        "load_current_a": case["total_current_a"],
        "load_status": "Characterization or branch equivalent; not verified worst-case demand",
        "temperature_c": None,
        "temperature_status": "REQUIRES_GUI_SET_AND_RECORD",
        "conductivity_status": "REQUIRES_GUI_VERIFY_MATERIAL_AND_TEMPERATURE",
        "dc_adaptive_settings": "REQUIRES_GUI_SET_RECORD_AND_CONVERGENCE_REVIEW",
        "current_source_parallel_resistance_ohm": CURRENT_SOURCE_PARALLEL_OHM,
        "source_inventory_sha256": EMBEDDED_FACTS["source_inventory_sha256"],
        "limitations": EMBEDDED_FACTS["limitations"],
        "missing_models": EMBEDDED_FACTS["unassigned_loads"],
        "radio_frequency_field_status": "DC current is not a high-frequency ripple spectrum",
        "total_current_definition": EMBEDDED_FACTS["native_setup_contract"][
            "total_current_definition"
        ],
    }

    def checkpoint(stage):
        summary["stage"] = stage
        fs.write(report, json.dumps(summary, indent=2, sort_keys=True))
        print("Rail characterization " + case_id + ": " + stage)

    checkpoint("SOURCE_IDENTIFIED")
    try:
        source, loads = inspect(doc, case)
        checkpoint("SOURCE_STACK_AND_ALL_ENDPOINTS_VERIFIED")
        ok_bool(doc.ScrSaveProjectAs(native_path(project)))
        require(
            str(doc.GetName()) in ("p", "p.siw")
            and normalized(doc.GetFileDir()) == normalized(folder),
            "Save As did not switch",
        )
        summary["project"] = project + ".siw"
        nets = [case["rail"], "GND"]
        ok_bool(doc.ScrSetPowerGroundNets(nets, False))
        power_ground = [str(value) for value in doc.ScrGetPwrGndNetNameList()]
        require(
            len(power_ground) == 2 and set(power_ground) == set(nets),
            "Power/ground classification readback differs",
        )
        summary["power_ground_nets"] = power_ground
        for name in doc.ScrGetNetNameList():
            doc.ScrNetSetSelected(str(name), str(name) in nets)
        selected = [
            str(name)
            for name in doc.ScrGetNetNameList()
            if as_bool(doc.ScrNetIsSelected(str(name)))
        ]
        require(set(selected) == set(nets), "Selected-net readback differs")
        summary["selected_nets"] = selected
        summary["voltage_source"] = place_source(
            doc,
            SOURCE_REF,
            5,
            "vsource",
            source[0],
            source[1],
            0.0,
            float(case["voltage_v"]),
            make_text,
        )
        created = []
        for number, (load, ends) in enumerate(zip(case["loads"], loads), 1):
            name = "ARC_RAIL_L%02d" % number
            record = place_source(
                doc,
                name,
                4,
                "csource",
                ends[0],
                ends[1],
                CURRENT_SOURCE_PARALLEL_OHM,
                float(load["current_a"]),
                make_text,
            )
            record["target_id"] = load["target_id"]
            created.append(record)
        summary["current_loads"] = created
        require(active_refs(doc, "Voltage Sources") == [SOURCE_REF], "Unexpected voltage sources")
        current_refs = active_refs(doc, "Current Sources")
        require(
            len(current_refs) == len(created)
            and set(current_refs) == set(row["reference"] for row in created),
            "Unexpected current-source inventory",
        )
        require(
            not active_refs(doc, "Ports") and not active_refs(doc, "RLC"),
            "Ports or imported RLC models became active",
        )
        ok_bool(doc.ScrSetIdealGroundNodeInDcSimulation(SOURCE_REF, 1))
        ok_bool(doc.ScrSetSimulationName("dc", "r"))
        summary["gui_steps_required"] = [
            "Inspect the saved case currents, physical source/load pins and active source list",
            "Simulation > Compute DC IR: project-defined sources; negative VRM terminal=0 V",
            "Set and record uniform conductor temperature and verify actual metal conductivity",
            "Record adaptive mesh options; enable voltage/current-density and loss outputs",
            "Review included nets and participation; all imported RLC models must remain inactive",
            "After solve, verify native completion, convergence, load differential voltages, "
            "ground rise, source/load currents including parasitic branches, "
            "current density and loss",
            "Do not interpret this copper case as converter, whole-board or RF-emissions approval",
        ]
        doc.Save()
        summary["status"] = "PREPARED_REQUIRES_GUI_REVIEW"
        checkpoint("STOPPED_BEFORE_DCIR_SOLVE")
    except Exception as error:
        summary.update(status="FAILED", error=str(error))
        raise
    finally:
        if fs.digest(SOURCE_FILE) != source_hash:
            summary.update(status="FAILED", error="Reviewed source file changed")
        fs.write(report, json.dumps(summary, indent=2, sort_keys=True))
        print("Rail case status: " + summary["status"] + "; report: " + report)
    require(summary["status"] == "PREPARED_REQUIRES_GUI_REVIEW", "Preparation did not complete")
    return summary


def native_main(app, case_id=DEFAULT_CASE_ID):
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
                return (
                    str(BitConverter.ToString(algorithm.ComputeHash(Encoding.UTF8.GetBytes(text))))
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
    native_main(globals()["oApp"], globals().get("CASE_ID", DEFAULT_CASE_ID))
