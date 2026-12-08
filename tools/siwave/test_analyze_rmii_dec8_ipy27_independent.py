"""Independent math regressions on verified old native exports, not Dec8 results.

Private ignored 400/800 ns fixtures may be absent in a public checkout. These
tests compare waveform arithmetic only and never bypass fresh-source custody.
"""

import hashlib
import json
import subprocess
import unittest
from pathlib import Path
from unittest import mock

import analyze_rmii18_case as reviewed
import analyze_rmii_dec8_ipy27 as portable

RAW = Path(__file__).resolve().parents[2] / (
    "hardware/motherboard/simulation/runs/rmii18-baseline-downloaded-20261207T2055/native"
)
FIXTURES = (
    (
        "rmc425c95f56b8e/r9b-output",
        "r9b",
        4e-7,
        "fea7b63ea16a3681bc6530456819d8300e6a448098f244de9448ffb00943de45",
        "d4f97573f08a671300b298f7d3a67a50095a7249d2580bb267b5f6b5197e5579",
    ),
    (
        "r9m/rmc425c95f56b8e/r9m-output",
        "r9m",
        8e-7,
        "bcbba9806c54559c2eabe26df8f478674c887397ad990f1bfe3db239d98ecc79",
        "c138f420b9a7be4083f7f6a076a75b262e9d6002d8eaffe080136fa7e5bc5e23",
    ),
)


def paths(case):
    result = []
    for signal, index, driver, receiver, ui in reviewed.PATHS:
        if case == "r9m" and signal == "MDC":
            driver = "n1"
        elif case == "r9m" and signal.startswith("MDIO"):
            driver = "n2"
        result.append((signal, index, driver, receiver, ui))
    return result


def verified_paths(test, fixture):
    relative, case, duration, ph, ch = fixture
    pad, control = (
        RAW / relative / (case + "-all_pads.csv"),
        RAW / relative / (case + "-logic_controls.csv"),
    )
    if not pad.exists() or not control.exists():
        test.skipTest("Private historical native waveform fixtures are not present")
    test.assertEqual(hashlib.sha256(pad.read_bytes()).hexdigest(), ph)
    test.assertEqual(hashlib.sha256(control.read_bytes()).hexdigest(), ch)
    nodes = reviewed.PAD_NODES + (["n1", "n2"] if case == "r9m" else [])
    return pad, control, nodes, duration


class IndependentNativeMathTests(unittest.TestCase):
    def test_actual_400_and_800ns_all_nine_paths_equal_reviewed_math(self):
        original_crossings = reviewed.metrics.crossings
        for fixture in FIXTURES:
            pad, control, nodes, duration = verified_paths(self, fixture)
            case = fixture[1]
            old_t, old_p, old_pf = reviewed.read_table(pad, nodes, duration)
            old_ct, old_c, old_cf = reviewed.read_table(control, reviewed.CONTROL_NODES, duration)
            t, p, pf = portable.read_table(str(pad), nodes, duration)
            ct, c, cf = portable.read_table(str(control), reviewed.CONTROL_NODES, duration)
            self.assertEqual((t, p, ct, c), (old_t, old_p, old_ct, old_c))
            self.assertEqual(
                pf["native_voltage_units_by_node"], old_pf["native_voltage_units_by_node"]
            )
            self.assertEqual(
                cf["native_voltage_units_by_node"], old_cf["native_voltage_units_by_node"]
            )
            portable._CROSSING_CACHE.clear()
            cache = {}

            def old_cached(time, voltage, threshold):
                key = (id(time), id(voltage), threshold)
                if key not in cache:
                    cache[key] = original_crossings(time, voltage, threshold)
                return cache[key]

            with mock.patch.object(reviewed.metrics, "crossings", old_cached):
                for signal, index, driver, receiver, ui in paths(case):
                    with self.subTest(case=case, path=signal):
                        self.assertEqual(
                            portable.pad_statistics(t, p[receiver]),
                            reviewed.pad_statistics(t, p[receiver]),
                        )
                        new = portable.path_diagnostics(
                            t, c[reviewed.CONTROL_NODES[index]], p[driver], p[receiver], ui
                        )
                        old = reviewed.path_diagnostics(
                            t, c[reviewed.CONTROL_NODES[index]], p[driver], p[receiver], ui
                        )
                        self.assertEqual(new, old)
                        self.assertFalse(new["timing_pass"])
                clock = paths(case)[-1]
                for node in (clock[2], clock[3]):
                    self.assertEqual(
                        portable.clock_statistics(t, p[node]),
                        reviewed.clock_statistics(t, p[node]),
                    )
                control_voltage = c[reviewed.CONTROL_NODES[8]]
                self.assertEqual(
                    portable.clock_statistics(t, control_voltage, 0.5),
                    reviewed.clock_statistics(t, control_voltage, 0.5),
                )
            portable._CROSSING_CACHE.clear()

    def test_real_ip2_parses_actual_mv_control_csv_and_matches_reviewed_clock(self):
        fixture = FIXTURES[0]
        pad, control, nodes, duration = verified_paths(self, fixture)
        time, waves, facts = reviewed.read_table(control, reviewed.CONTROL_NODES, duration)
        expected = reviewed.clock_statistics(time, waves[reviewed.CONTROL_NODES[8]], 0.5)
        ipy = Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.exists():
            self.skipTest("Ansys IronPython not available")
        module = str(Path(portable.__file__).resolve()).replace("\\", "/")
        code = (
            "n={};p=" + repr(module) + ";exec(compile(open(p).read(),p,'exec'),n);"
            "t,w,f=n['read_table']("
            + repr(str(control))
            + ","
            + repr(reviewed.CONTROL_NODES)
            + ",4e-7);"
            "r=n['clock_statistics'](t,w['eyesrc_driver8'],.5);"
            "print('NATIVE_CLOCK_JSON '+n['json'].dumps(r,sort_keys=True));"
            "print('NATIVE_UNITS_JSON '+n['json'].dumps(f['native_voltage_units_by_node']))"
        )
        result = subprocess.run(
            [str(ipy), "-c", code], capture_output=True, text=True, check=True, timeout=60
        )
        values = {}
        for line in result.stdout.splitlines():
            if line.startswith("NATIVE_CLOCK_JSON "):
                values["clock"] = json.loads(line[len("NATIVE_CLOCK_JSON ") :])
            if line.startswith("NATIVE_UNITS_JSON "):
                values["units"] = json.loads(line[len("NATIVE_UNITS_JSON ") :])
        self.assertEqual(values["clock"], expected)
        self.assertEqual(values["units"], facts["native_voltage_units_by_node"])
        self.assertEqual(set(values["units"].values()), {"mV"})


if __name__ == "__main__":
    unittest.main()
