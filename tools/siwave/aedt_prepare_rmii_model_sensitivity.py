"""Prepare isolated typical-only FS/HS comparisons from reviewed refined HS cases.

IronPython2.7. No desktop creation, project open or automatic solver launch.
Load only the SHA-pinned updated D0/D1 runner, prepare eight NEW configurations,
then open one returned SP in AEDT and explicitly call run_case(desktop,helper,cfg).
Original raw/refined netlists, channels, packages and completed results are preserved.
"""

import hashlib
import os
import re

RUNS = "C:/Users/kunshpreetbaweja/arc/arc-docs/hardware/motherboard/simulation/runs"
DRIVER_MODELS = ("io8_ft_hs_3v3", "io8_ft_fs_3v3")
RUNNER_SHA256 = {
    "TXD0": "ccb55861e93b2b65fc5fef69a4d28c9e12beab88ca20c93632299949c7804ef3",
    "TXD1": "19a41fe858f84734afccf5afe55be6b5ab9d72fa958c5b3552afdf266263f823",
}
FACTS = {
    "TXD0": {
        "folder": "s73e1e0c0f4b069",
        "pin": "73",
        "phy_pin": "17",
        "stem": "p73",
        "original_sha256": "2881a419fd55fc197d0b940d2d018fd4a94fc0ebdcd23bc77be961336c8d2f26",
        "s2p_sha256": "2bf642ceddfb940963134c9077156c3eef9f83d47cd00cc7807756084ed4eeab",
        "refined": {
            "p73b": "bcb24aaeea0881813e88ecc4fd1e4bd1ba19f66e0ad9b15ab33a79c2581918bb",
            "p73r": "ee1becb1e68da389637fdd47f82b6655e42015e1db9d70d2956e768a8f36e99d",
            "p73s": "bd8aa096c347bd404c3412240f2578e44d8f55cdfc1e1f7eb6f424f473555422",
            "p73t": "c392a1ab34a3cd60c3bb1a50f30adada00f9bb07895737673791c5a47570ecca",
        },
    },
    "TXD1": {
        "folder": "d1798068c5bb79",
        "pin": "74",
        "phy_pin": "18",
        "stem": "p74",
        "original_sha256": "73dcdee3be6b696f7ff8493f7a2c4b81cf742b826890c9aa7abec0e0ae0dcaa8",
        "s2p_sha256": "df820817643d4d50c93705c5ad74fb667620f5370f0f43bc85a58d199f27b2f8",
        "refined": {
            "p74b": "cf41553dab07065eaa77eed3259b0d15607783edbcb5122158a3e79125b1bd03",
            "p74r": "31f1fe4e43230dbccba26e87998fb271a4b329b05da4788ae79161b416098808",
            "p74s": "ec84375f0c491977cc5fb61796fc5c03f8023dd5da3e9dc91e96315b4bea0fbb",
            "p74t": "699444784cc5cb043c5549047155ea40adf3eaf0c2c02d7ce3614fe11f58cbde",
        },
    },
}


def require(value, message):
    if not value:
        raise ValueError(message)


def sha256(path):
    with open(path, "rb") as stream:
        return hashlib.sha256(stream.read()).hexdigest()


def execute_source(source, filename, namespace):
    # Keep exec in a closure-free function for native IronPython2.7.
    exec(compile(source, filename, "exec"), namespace)


def load_runner(path, signal):
    require(signal in FACTS, "Only current TXD0/TXD1 are supported")
    with open(path, "rb") as stream:
        source = stream.read()
    require(
        hashlib.sha256(source).hexdigest() == RUNNER_SHA256[signal],
        "Updated runner file differs from reviewed version",
    )
    namespace = {"__name__": "arc_rmii_model_sensitivity_runner"}
    execute_source(source, path, namespace)
    namespace["model_sensitivity_runner_sha256"] = RUNNER_SHA256[signal]
    return namespace


def validate_runner(helper, signal):
    facts = FACTS[signal]
    require(
        helper.get("model_sensitivity_runner_sha256") == RUNNER_SHA256[signal],
        "Use load_runner with the reviewed updated file",
    )
    require(
        helper["DRIVER_NODE"] == "ETH_" + signal + "_" + facts["pin"] + "_STM32H723ZGT6_U1"
        and helper["RECEIVER_NODE"]
        == "ETH_" + signal + "_" + facts["phy_pin"] + "_LAN8742AI-CZ-TR_U9",
        "Wrong D0/D1 runner endpoints",
    )
    expected = {
        facts["stem"] + suffix: r for suffix, r in (("b", 0), ("r", 33), ("s", 47), ("t", 68))
    }
    require(helper["ALLOWED_CASES"] == expected, "Unreviewed resistance cases")


def replace_driver_model(text, model, helper):
    require(model in DRIVER_MODELS, "Only explicit FS/HS 3.3 V models are supported")
    ibis = [r for r in helper["records"](text) if r.lower().startswith("b_io8_")]
    require(
        len(ibis) == 2 and helper["fields"](ibis[0])["model"] == DRIVER_MODELS[0],
        "Baseline driver is not the reviewed HS source",
    )
    if model == DRIVER_MODELS[0]:
        return text
    source_name = ibis[0].split()[0]
    pattern = re.compile(
        r"\bmodel\s*=\s*(?:\"io8_ft_hs_3v3\"|'io8_ft_hs_3v3'|io8_ft_hs_3v3)(?=\s|$)",
        re.I,
    )
    output, changed, in_driver = [], 0, False
    for line in text.splitlines(True):
        value = line.strip()
        if not value or value.startswith("*"):
            output.append(line)
            continue
        if not value.startswith("+"):
            in_driver = value.split()[0] == source_name
        if in_driver:
            line, count = pattern.subn("model=" + model, line, 1)
            changed += count
        output.append(line)
    require(changed == 1, "Expected exactly one active driver-model token change")
    return "".join(output)


def preserve(inputs):
    require(
        all(
            os.path.isfile(row["path"]) and sha256(row["path"]) == row["sha256"] for row in inputs
        ),
        "A preserved source/channel changed",
    )


def prepare_all(helper, signal, source_directory, stamp):
    """Only new FS/HS netlists and metadata are written; no Ansys API calls."""
    require(signal in FACTS, "Only current TXD0/TXD1 are supported")
    validate_runner(helper, signal)
    facts = FACTS[signal]
    canonical = helper["canonical"]
    source = canonical(source_directory)
    require(
        source.replace(chr(92), "/").lower().endswith("/runs/" + facts["folder"]),
        "Wrong preserved source project",
    )
    require(re.match(r"^\d{8}T\d{6,13}Z$", stamp) is not None, "Use an explicit UTC timestamp")
    designer = os.path.join(source, "p.siwaveresults", "Designer")
    original = os.path.join(designer, facts["stem"] + "a.sp")
    s2p = os.path.join(designer, facts["stem"] + "a.s2p")
    if signal == "TXD0":
        helper["inspect_fresh_s2p"](s2p, facts["s2p_sha256"])
    else:
        helper["inspect_fresh_s2p"](s2p, facts["s2p_sha256"], source)
    originals = [
        {"path": original, "sha256": facts["original_sha256"]},
        {"path": s2p, "sha256": facts["s2p_sha256"]},
    ]
    originals += [
        {"path": os.path.join(designer, case + ".sp"), "sha256": digest}
        for case, digest in sorted(facts["refined"].items())
    ]
    preserve(originals)
    key = hashlib.sha256((signal + ":" + stamp).encode("ascii")).hexdigest()[:12]
    folder = os.path.join(source, "ms" + key)
    require(not os.path.exists(folder), "Refuse an existing model-sensitivity folder")
    plans = []
    for case, resistance in sorted(helper["ALLOWED_CASES"].items()):
        base_path = os.path.join(designer, case + ".sp")
        with open(base_path, "rb") as stream:
            text = stream.read().decode("utf-8-sig")
        baseline = {
            "netlist_path": base_path,
            "s2p_path": s2p,
            "expected_maxstep_s": 5e-11,
            "driver_resistance_ohm": resistance,
        }
        helper["verify_netlist"](text, baseline)
        network = next(
            r for r in helper["records"](text) if r.lower().startswith(".model modelts ")
        )
        require(
            os.path.isabs(helper["fields"](network)["tstonefile"]),
            "Sensitivity clone requires the preserved absolute S2P reference",
        )
        for model in DRIVER_MODELS:
            tag = "hs" if model == DRIVER_MODELS[0] else "fs"
            case_dir = os.path.join(folder, tag + case)
            target = os.path.join(case_dir, case + ".sp")
            cfg = dict(baseline)
            cfg.update(
                case_stem=case,
                netlist_path=target,
                driver_model=model,
                fresh_source_directory=source,
                original_netlist_path=original,
                original_netlist_sha256=facts["original_sha256"],
                s2p_sha256=facts["s2p_sha256"],
                output_dir=os.path.join(case_dir, "results"),
                preserved_inputs=originals,
                model_sensitivity={
                    "signal": signal,
                    "driver_model": model,
                    "corner": "typ",
                    "baseline_hs_netlist_sha256": facts["refined"][case],
                    "only_active_driver_model_changed": tag == "fs",
                    "firmware_slew_verified": False,
                    "hardware_resistor_selected": False,
                    "timing_pass": False,
                },
            )
            derived = replace_driver_model(text, model, helper)
            helper["verify_netlist"](derived, cfg)
            plans.append((cfg, derived))
    # All eight bindings, known inputs and new target names are validated before first write.
    preserve(originals)
    os.mkdir(folder)
    configurations = []
    for cfg, text in plans:
        os.mkdir(os.path.dirname(cfg["netlist_path"]))
        fd = os.open(cfg["netlist_path"], os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        with os.fdopen(fd, "wb") as stream:
            stream.write(text.encode("utf-8"))
        cfg["netlist_sha256"] = sha256(cfg["netlist_path"])
        helper["write_new_json"](cfg["netlist_path"] + ".preparation.json", cfg)
        configurations.append(cfg)
    preserve(originals)
    helper["write_new_json"](
        os.path.join(folder, "model-sensitivity-configs.json"),
        {
            "status": "PREPARED_NOT_RUN",
            "signal": signal,
            "solver_ran": False,
            "source_preserved": True,
            "typical_only": True,
            "firmware_slew_verified": False,
            "hardware_resistor_selected": False,
            "configurations": configurations,
        },
    )
    return configurations


def run_case(desktop, helper, config):
    """Explicit solve of the caller's already-open NEW model-sensitivity SP."""
    signal = config["model_sensitivity"]["signal"]
    validate_runner(helper, signal)
    require(
        config["driver_model"] in DRIVER_MODELS
        and config["model_sensitivity"]["driver_model"] == config["driver_model"]
        and config["model_sensitivity"]["corner"] == "typ",
        "Wrong sensitivity configuration",
    )
    preserve(config["preserved_inputs"])
    try:
        result = helper["run_case"](desktop, config)
    finally:
        preserve(config["preserved_inputs"])
    result.update(
        all_original_hs_cases_and_channel_preserved=True,
        firmware_slew_verified=False,
        hardware_resistor_selected=False,
        timing_pass=False,
    )
    helper["write_new_json"](
        os.path.join(config["output_dir"], "model-sensitivity-run.json"), result
    )
    return result
