"""Prepare four isolated D1 diagnostic netlists; never open or solve a project.

Call prepare_all(the_reviewed_runner_namespace, observed_SP_sha256,
observed_S2P_sha256) only after reviewing the newly extracted p74a files.
The native helper still verifies every pin, package, model, port and source hash.
"""

import os
import re

SOURCE_DIRECTORY = (
    "C:/Users/kunshpreetbaweja/arc/arc-docs/hardware/motherboard/simulation/runs/d1798068c5bb79"
)


def prepare_all(helper, original_sha256, s2p_sha256, source_directory=SOURCE_DIRECTORY):
    """Return configurations for b/r/s/t; all four native solves remain manual."""
    require = helper["require"]
    require(
        helper["DRIVER_NODE"] == "ETH_TXD1_74_STM32H723ZGT6_U1"
        and helper["RECEIVER_NODE"] == "ETH_TXD1_18_LAN8742AI-CZ-TR_U9"
        and helper["ALLOWED_CASES"] == {"p74b": 0, "p74r": 33, "p74s": 47, "p74t": 68},
        "Wrong reviewed D1 helper",
    )
    for digest in (original_sha256, s2p_sha256):
        require(re.match(r"^[0-9a-f]{64}$", digest) is not None, "Observed SHA256 required")
    source_directory = helper["canonical"](source_directory)
    helper["require_fresh_path"](source_directory + "/p.siw", source_directory)
    designer = os.path.join(source_directory, "p.siwaveresults", "Designer")
    original, s2p = [os.path.join(designer, "p74a." + ext) for ext in ("sp", "s2p")]
    require(os.path.isfile(original) and os.path.isfile(s2p), "Fresh D1 extraction missing")
    require(helper["sha256"](original) == original_sha256, "Observed original SP differs")
    helper["inspect_fresh_s2p"](s2p, s2p_sha256, source_directory)
    configs = []
    for case, resistance in (("p74b", 0), ("p74r", 33), ("p74s", 47), ("p74t", 68)):
        target = os.path.join(designer, case + ".sp")
        output = os.path.join(source_directory, case + "-results")
        require(
            not any(os.path.exists(p) for p in (target, target + ".preparation.json", output)),
            "A D1 diagnostic target already exists; nothing will be overwritten",
        )
        configs.append(
            {
                "fresh_source_directory": source_directory,
                "original_netlist_path": original,
                "original_netlist_sha256": original_sha256,
                "s2p_path": s2p,
                "s2p_sha256": s2p_sha256,
                "case_stem": case,
                "output_netlist_path": target,
                "output_dir": output,
                "driver_resistance_ohm": resistance,
            }
        )
    # All destinations and input hashes are checked before the first new file.
    # Each unchanged runner call performs its full independent validation too.
    return [helper["prepare_refinement"](config) for config in configs]
