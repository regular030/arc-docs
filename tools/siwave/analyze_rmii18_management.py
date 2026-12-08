"""Explicit800ns/23-pad forward or active-reverse management result reader.

No solver calls. Fixed r9m/r9q profiles load only hash-pinned reviewed preparation
definitions; base r9b/s/t reader remains400ns/21-pad. No MDIO bus acceptance.
"""

import argparse
import json
from pathlib import Path
from types import SimpleNamespace

import aedt_prepare_rmii18_management as management
import aedt_prepare_rmii18_mdio_reverse as reverse
import analyze_rmii18_case as base

MANAGEMENT_SHA256 = "7e13f4246ba25b245e1173bf2be33082b36529823ef0dbe4e8170629b117e1b1"
REVERSE_SHA256 = "f69821bd9aff22f8ddcc28bc2b73183e95642a028790f8e5fe7ad21f5cf8456b"


def profile(case):
    base.metrics.require(case in ("r9m", "r9q"), "Only fixed final management cases supported")
    mpath, rpath = Path(management.__file__), Path(reverse.__file__)
    base.metrics.require(
        base.assets.identify(mpath)["sha256"] == MANAGEMENT_SHA256,
        "800ns management profile differs from reviewed file",
    )
    if case == "r9m":
        namespace = management.load_runner(str(Path(base.native.__file__)))
    else:
        base.metrics.require(
            base.assets.identify(rpath)["sha256"] == REVERSE_SHA256,
            "Active reverse profile differs from reviewed file",
        )
        namespace = reverse.load_runner(str(mpath), str(Path(base.native.__file__)))
    paths = []
    for signal, index, driver, receiver, ui in base.PATHS:
        if signal == "MDC":
            driver = "n1"
        elif signal.startswith("MDIO"):
            if case == "r9m":
                driver = "n2"
            else:
                signal, driver, receiver = "MDIO_PHY_TO_MAC_ACTIVE_PP", base.native.PORTS[3], "n2"
        paths.append((signal, index, driver, receiver, ui))
    return SimpleNamespace(**namespace), base.PAD_NODES + ["n1", "n2"], tuple(paths)


def inspect_case(root, config_path, summary_path):
    config = base.shared.load_json(config_path)
    case = config["case_stem"]
    native, nodes, paths = profile(case)
    base.metrics.require(
        config.get("management_observation_duration_s") == 8e-7,
        "Management observation must explicitly be800ns",
    )
    result, waves = base._inspect_case(root, config_path, summary_path, native, nodes, paths, 8e-7)
    requested = base.shared.load_json(summary_path)["requested"]
    base.metrics.require(
        requested.get("duration_s") == 8e-7
        and requested.get("added_mac_source_resistors") == 5
        and requested.get("mdio_supply_bias_verified") is False,
        "Wrong final management duration/source/bias scope",
    )
    active_reverse = case == "r9q"
    if active_reverse:
        base.metrics.require(
            requested.get("management_direction") == "PHY_TO_MAC_ACTIVE_PUSH_PULL_ONLY"
            and requested.get("mdio_reverse_active_output_modelled") is True
            and requested.get("mdio_turnaround_modelled") is False
            and requested.get("additional_pullup_or_supply_added") is False
            and requested.get("mdio_idle_high_bias_qualified") is False,
            "Reverse active output must not claim qualified bias/turnaround",
        )
        result["limitations"] = [
            s for s in result["limitations"] if not s.startswith("MDIO is MAC-driven only;")
        ]
    else:
        base.metrics.require(
            requested.get("management_direction") == "MAC_TO_PHY_ONLY"
            and requested.get("reverse_mdio_or_turnaround_modelled") is False,
            "Forward management profile must remain MAC-driven only",
        )
    result.update(
        status="ACTUAL_NATIVE_800NS_MANAGEMENT_CHARACTERIZATION_NO_ACCEPTANCE",
        management_direction=requested["management_direction"],
        mdio_active_reverse_modelled=active_reverse,
        mdio_turnaround_modelled=False,
        mdio_supply_or_idle_bias_qualified=False,
        additional_pullup_or_supply_added=False,
        mdio_68ohm_location_in_this_direction=(
            "MAC receiver side; same physical resistor position"
            if active_reverse
            else "MAC source side"
        ),
        profile_helper_sha256=REVERSE_SHA256 if active_reverse else MANAGEMENT_SHA256,
    )
    result["limitations"].append(
        "800 ns includes both management polarities; active push-pull diagnostics "
        "do not establish MDIO high-impedance idle, turnaround, hidden supply bias "
        "or protocol operation."
    )
    return result, waves


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets", type=Path)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--summary", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--plot", required=True, type=Path)
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    base.metrics.require(
        not any(p.exists() for p in (args.output, args.plot, args.plot.with_suffix(".svg"))),
        "Choose new outputs",
    )
    result, waves = inspect_case(args.assets, args.config, args.summary)
    if args.archive:
        result["raw_download_archive"] = base.assets.identify(args.archive)
    base.plot(result, waves, args.plot)
    result["plot"] = "plots/" + args.plot.name
    result["metric_helper"] = "../../../tools/siwave/analyze_rmii18_management.py"
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print(result["status"])


if __name__ == "__main__":
    main()
