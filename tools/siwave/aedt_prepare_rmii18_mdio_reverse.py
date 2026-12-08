"""One active PHY-to-MAC MDIO shape diagnostic, without turnaround claims.

Hash-load frozen800ns/five68ohm management wrapper and its frozen native base.
New r9q changes only exact MDIO pin36/pin12 roles, control and receive probe.
Same18-port channel, five R positions, per-pin packages and other eight paths.
No added pullup or supply: hidden R28 bias/tri-state remains unverified.
"""

import hashlib
import re

MANAGEMENT_SHA256 = "7e13f4246ba25b245e1173bf2be33082b36529823ef0dbe4e8170629b117e1b1"
_MANAGEMENT = None
_CORE = None


def require(value, message):
    if not value:
        raise ValueError(message)


def execute_source(source, filename, namespace):
    exec(compile(source, filename, "exec"), namespace)


def load_runner(management_path, base_path):
    global _MANAGEMENT, _CORE
    with open(management_path, "rb") as stream:
        source = stream.read()
    require(hashlib.sha256(source).hexdigest() == MANAGEMENT_SHA256,
            "Only the frozen800ns management wrapper is supported")
    namespace = {"__name__": "reviewed_rmii18_mdio_reverse_management"}
    execute_source(source, management_path, namespace)
    core = namespace["load_runner"](base_path)
    core["ALLOWED_CASES"] = {"r9q": 68}
    core["transform"] = transform
    core["verify_netlist"] = verify_netlist
    _MANAGEMENT, _CORE = namespace, core
    return core


def require_loaded():
    require(_CORE is not None, "Load both hash-pinned native helpers first")


def switch_mdio(text, restore=False):
    """Surgically swap two buffer modes/controls and one receive-probe node."""
    require_loaded()
    seen = []
    pattern = re.compile(r"(?m)^b_io8_(2|11)(?=\s)[^\r\n]*(?:\r?\n\+[^\r\n]*)*")

    def replace(match):
        index = int(match.group(1))
        seen.append(index)
        if index == 2:
            old_control, new_control = "eyesrc_driver1", "unc2_3"
            old_mode, new_mode = "__output__", "__input__"
        else:
            old_control, new_control = "unc11_3", "eyesrc_driver1"
            old_mode, new_mode = "__input__", "__output__"
        if restore:
            old_control, new_control = new_control, old_control
            old_mode, new_mode = new_mode, old_mode
        record = match.group(0)
        require(record.count(old_control) == 1, "Ambiguous MDIO buffer control")
        record = record.replace(old_control, new_control, 1)
        old = "buffer_mode=" + old_mode
        require(record.count(old) == 1, "Unexpected MDIO buffer mode")
        return record.replace(old, "buffer_mode=" + new_mode, 1)

    result = pattern.sub(replace, text)
    require(seen == [2, 11], "Exactly the two original MDIO buffer instances are required")
    old_probe = "AEYEPROBE11 n11 COMPONENT=EYE_PROBE SOURCE_NAME=AEYESOURCEEYESRC1"
    new_probe = "AEYEPROBE11 n2 COMPONENT=EYE_PROBE SOURCE_NAME=AEYESOURCEEYESRC1"
    if restore:
        old_probe, new_probe = new_probe, old_probe
    require(_CORE["records"](result).count(old_probe) == 1, "Original MDIO probe differs")
    return result.replace(old_probe, new_probe, 1)


def transform(original, resistance):
    require_loaded()
    require(resistance == 68, "Only the fixed reverse diagnostic is allowed")
    return switch_mdio(_MANAGEMENT["transform"](original, resistance))


def verify_netlist(text, config):
    require_loaded()
    require(config.get("case_stem") == "r9q" and config["driver_resistance_ohm"] == 68,
            "Wrong reverse diagnostic case")
    inverse = switch_mdio(text, restore=True)
    forward = dict(config)
    forward["case_stem"] = "r9m"
    facts = _MANAGEMENT["verify_netlist"](inverse, forward)
    facts.update(
        management_direction="PHY_TO_MAC_ACTIVE_PUSH_PULL_ONLY",
        mdio_driver_board_side_node=_CORE["PORTS"][3],
        mdio_receiver_external_node="n2",
        reverse_mdio_or_turnaround_modelled=True,
        mdio_reverse_active_output_modelled=True,
        mdio_turnaround_modelled=False,
        mdio_idle_high_bias_qualified=False,
        mdio_supply_bias_verified=False,
        additional_pullup_or_supply_added=False,
    )
    return facts


def prepare_refinement(config):
    require_loaded()
    reviewed = dict(config)
    reviewed["mdio_scope"] = "Active PHY push-pull only; no turnaround/idle-bias qualification"
    return _MANAGEMENT["prepare_refinement"](reviewed)


def run_case(desktop, config):
    require_loaded()
    return _MANAGEMENT["run_case"](desktop, config)
