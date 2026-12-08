"""Narrow native management damping diagnostic atop the frozen coupled runner.

load_runner(SHA-pinned runner path), prepare_refinement(config case_stem=r9m),
manually open NEW returned SP, then run_case(oDesktop, prepared). No auto solve.
Five ideal68ohm candidates replace MAC output links; no PCB/source edits.
The explicit800ns duration retains200ns managementUI and observes both edges.
The imported passive MDIO supply bias remains unqualified. No reverse case here.
"""

import hashlib

BASE_SHA256 = "dd1acbe06b63e123712aabbc4c89dca275a8ff6cab5ef90c7458a75980f1d2fc"
_BASE = None
_ORIGINAL_TRANSFORM = None
_ORIGINAL_VERIFY = None
_ORIGINAL_REPORT = None


def execute_source(source, filename, namespace):
    # Keep native exec in a closure-free function for IronPython2.7.
    exec(compile(source, filename, "exec"), namespace)


def load_runner(path):
    global _BASE, _ORIGINAL_TRANSFORM, _ORIGINAL_VERIFY, _ORIGINAL_REPORT
    with open(path, "rb") as stream:
        source = stream.read()
    if hashlib.sha256(source).hexdigest() != BASE_SHA256:
        raise ValueError("Only frozen reviewed full18-port runner is supported")
    namespace = {"__name__": "reviewed_rmii18_management_base"}
    execute_source(source, path, namespace)
    _ORIGINAL_TRANSFORM = namespace["transform"]
    _ORIGINAL_VERIFY = namespace["verify_netlist"]
    _ORIGINAL_REPORT = namespace["create_report"]
    namespace["ALLOWED_CASES"] = {"r9m": 68}
    namespace["transform"] = transform
    namespace["verify_netlist"] = verify_netlist
    namespace["create_report"] = create_report
    _BASE = namespace
    return namespace


def require_loaded():
    if _BASE is None:
        raise ValueError("Load the hash-pinned native runner first")


def transform(original, resistance):
    require_loaded()
    _BASE["require"](resistance == 68, "Only the five-source68ohm diagnostic is reviewed")
    result = _ORIGINAL_TRANSFORM(original, resistance)
    old_tran = ".TRAN 1E-11 4E-07"
    _BASE["require"](result.count(old_tran) == 1, "Original400ns transient differs")
    result = result.replace(old_tran, ".TRAN 1E-11 8E-07", 1)
    for index, label, port in ((1, "MDC", 2), (2, "MDIO", 4)):
        old = "Vcnct%d n%d %s DC 0" % (index, index, _BASE["PORTS"][port])
        new = "R_SER_%s n%d %s 68" % (label, index, _BASE["PORTS"][port])
        _BASE["require"](result.count(old) == 1, "Management source branch differs")
        result = result.replace(old, new, 1)
    return result


def verify_netlist(text, config):
    require_loaded()
    _BASE["require"](
        config["driver_resistance_ohm"] == 68
        and config.get("case_stem", "r9m") == "r9m",
        "Wrong management case",
    )
    inverse = text
    _BASE["require"](
        _BASE["records"](inverse).count(".TRAN 1E-11 8E-07") == 1,
        "Management case requires explicit800ns duration",
    )
    inverse = inverse.replace(".TRAN 1E-11 8E-07", ".TRAN 1E-11 4E-07", 1)
    for index, label, port in ((1, "MDC", 2), (2, "MDIO", 4)):
        branch = "R_SER_%s n%d %s 68" % (label, index, _BASE["PORTS"][port])
        old = "Vcnct%d n%d %s DC 0" % (index, index, _BASE["PORTS"][port])
        _BASE["require"](
            _BASE["records"](inverse).count(branch) == 1,
            "Missing/duplicate/wrong management candidate",
        )
        inverse = inverse.replace(branch, old, 1)
    facts = _ORIGINAL_VERIFY(inverse, config)
    facts.update(
        added_mac_source_resistors=5,
        management_direction="MAC_TO_PHY_ONLY",
        management_driver_external_probes=["n1", "n2"],
        mdio_supply_bias_verified=False,
        reverse_mdio_or_turnaround_modelled=False,
        duration_s=8e-7,
    )
    return facts


class ExtendedReportModule:
    """Adjust only proven WE/WM context values before calling the native API."""

    def __init__(self, module):
        self.module = module

    def CreateReport(self, *args):
        arguments = list(args)
        context = list(arguments[4])
        values = list(context[2])
        changed = 0
        for key in ("WE", "WM"):
            _BASE["require"](values.count(key) == 1, "Ambiguous report context key")
            index = values.index(key)
            _BASE["require"](
                values[index + 1:index + 3] == [False, "4E-07"],
                "Unexpected original report duration",
            )
            values[index + 2] = "8E-07"
            changed += 1
        _BASE["require"](changed == 2, "Both report duration contexts are required")
        context[2] = values
        arguments[4] = context
        return self.module.CreateReport(*arguments)


def create_report(module, name, nodes):
    require_loaded()
    if nodes == _BASE["PORTS"] + ["n3", "n4", "n5"]:
        nodes = nodes + ["n1", "n2"]
    else:
        _BASE["require"](
            nodes == ["eyesrc_driver" + str(i) for i in range(9)],
            "Unexpected management waveform export",
        )
    return _ORIGINAL_REPORT(ExtendedReportModule(module), name, nodes)


def prepare_refinement(config):
    require_loaded()
    reviewed = dict(config)
    reviewed["management_observation_duration_s"] = 8e-7
    reviewed["management_edge_scope"] = "Both polarities; independent2.5MHz controls"
    return _BASE["prepare_refinement"](reviewed)


def run_case(desktop, config):
    require_loaded()
    return _BASE["run_case"](desktop, config)
