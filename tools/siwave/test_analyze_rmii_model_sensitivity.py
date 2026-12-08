"""Actual-input provenance/model guards and comparison math; no solver physics."""

import copy
import csv
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import analyze_rmii_model_sensitivity as analysis
import test_aedt_prepare_rmii_model_sensitivity as sensitivity_fixtures
from test_aedt_run_refinement_case import GOOD_LOG


class ModelAwareAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.fixture_owner = sensitivity_fixtures.ModelSensitivityTests()
        self.fixture_owner.setUp()
        self.addCleanup(self.fixture_owner.doCleanups)
        self.root = self.fixture_owner.root

    def fixture(self, signal="TXD0"):
        helper, source, facts = self.fixture_owner.fixture(signal)
        patcher = patch.dict(analysis.preparation.FACTS, {signal: facts})
        patcher.start()
        self.addCleanup(patcher.stop)
        configs = analysis.preparation.prepare_all(helper, signal, str(source), "20261207T234000Z")
        manifest = (
            Path(configs[0]["netlist_path"]).parent.parent / "model-sensitivity-configs.json"
        )
        return helper, source, configs, manifest

    def native_result(self, helper, config, *, fs=True, preserved_hs=False):
        case = config["case_stem"]
        directory = Path(config["output_dir"])
        if preserved_hs:
            directory = directory.parent / "preserved-hs-result"
        directory.mkdir(parents=True)
        log = directory / "native.cir.log"
        log.write_text(GOOD_LOG)
        native, older = analysis.ROUTES[config["model_sensitivity"]["signal"]]
        summary = {
            "case": case,
            "status": "NATIVE_TRANSIENT_AND_EXPORTS_COMPLETED_NO_ACCEPTANCE",
            "fresh_driver_pin": "73" if native is analysis.d0 else "74",
            "old_pin128_route_reused": False,
            "old_txd0_route_reused": False,
            "signal_net": "ETH_" + config["model_sensitivity"]["signal"],
            "source_netlist_preserved": True,
            "source_s2p_preserved": True,
            "fresh_original_preserved": True,
            "netlist_sha256": config["netlist_sha256"],
            "s2p_sha256": config["s2p_sha256"],
            "fresh_original_netlist_sha256": config["original_netlist_sha256"],
            "requested": helper["verify_netlist"](
                analysis.read_text(Path(config["netlist_path"])), config
            ),
            "driver_model": config["driver_model"],
            "model_sensitivity": copy.deepcopy(config["model_sensitivity"]),
            "all_original_hs_cases_and_channel_preserved": True,
            "firmware_slew_verified": False,
            "hardware_resistor_selected": False,
            "timing_pass": False,
            "board_pass": False,
            "native_log": native.parse_log(GOOD_LOG, 5e-11),
            "native_log_sha256": native.sha256(log),
            "exports": [],
        }
        if preserved_hs:
            summary["netlist_sha256"] = config["model_sensitivity"]["baseline_hs_netlist_sha256"]
        for role, node in older.ROLES.items():
            path = directory / (case + "-" + role + ".csv")
            high, low = (3.4, -0.1) if fs else (3.3, 0)
            with path.open("w", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(["Time [ns]", "V(" + node + ") [V]"])
                writer.writerows(
                    [(0, high), (20, high), (21, low), (40, low), (41, high), (400, high)]
                )
            summary["exports"].append(
                {"role": role, "file": path.name, **analysis.metrics.file_identity(path)}
            )
        path = directory / (
            "old-hs-summary.json" if preserved_hs else "model-sensitivity-run.json"
        )
        path.write_text(json.dumps(summary))
        return path

    def write_summary(self, path, mutate):
        value = json.loads(path.read_text())
        mutate(value)
        path.write_text(json.dumps(value))

    def test_both_routes_require_actual_model_aware_run_and_preserved_hs_reference(self):
        for signal in ("TXD0", "TXD1"):
            with self.subTest(signal=signal):
                helper, _, configs, manifest = self.fixture(signal)
                fs = next(
                    c
                    for c in configs
                    if c["driver_model"] == "io8_ft_fs_3v3" and c["driver_resistance_ohm"] == 0
                )
                hs = next(
                    c
                    for c in configs
                    if c["driver_model"] == "io8_ft_hs_3v3" and c["driver_resistance_ohm"] == 0
                )
                actual = self.native_result(helper, fs)
                old = self.native_result(helper, hs, fs=False, preserved_hs=True)
                result, waves = analysis.analyze(self.root, manifest, [actual], [old])
                self.assertEqual(len(waves), 2)
                self.assertAlmostEqual(
                    result["matched_resistance_comparisons"]["0ohm"]["max_abs_difference_v"], 0.1
                )
                self.assertFalse(result["timing_pass"])
                self.assertFalse(result["firmware_slew_verified"])
                self.assertNotIn("C:/", json.dumps(result))

    def test_mislabeled_fs_as_hs_or_wrong_corner_rejected(self):
        helper, _, configs, manifest = self.fixture()
        cfg = next(c for c in configs if c["driver_model"] == "io8_ft_fs_3v3")
        path = self.native_result(helper, cfg)
        original = path.read_text()
        for mutate in (
            lambda s: s.update(driver_model="io8_ft_hs_3v3"),
            lambda s: s["model_sensitivity"].update(corner="min"),
            lambda s: s["requested"].update(driver_model="io8_ft_hs_3v3"),
            lambda s: s.update(fresh_driver_pin="128"),
        ):
            path.write_text(original)
            self.write_summary(path, mutate)
            with self.assertRaises(ValueError):
                analysis.analyze(self.root, manifest, [path])

    def test_new_hs_and_fs_runs_compare_only_when_resistances_match(self):
        helper, _, configs, manifest = self.fixture()
        selected = [c for c in configs if c["driver_resistance_ohm"] in (33, 68)]
        paths = [
            self.native_result(helper, c, fs=c["driver_model"] == "io8_ft_fs_3v3")
            for c in selected
        ]
        result, waves = analysis.analyze(self.root, manifest, paths)
        self.assertEqual(len(waves), 4)
        self.assertEqual(set(result["matched_resistance_comparisons"]), {"33ohm", "68ohm"})
        self.assertTrue(
            all(
                row["source_kind"] == "NEW_MODEL_SENSITIVITY_NATIVE_RUN"
                for row in result["cases"].values()
            )
        )

    def test_nonfinite_native_fit_record_is_rejected(self):
        helper, _, configs, manifest = self.fixture()
        cfg = next(c for c in configs if c["driver_model"] == "io8_ft_fs_3v3")
        path = self.native_result(helper, cfg)
        log_path = path.parent / "native.cir.log"
        bad_log = GOOD_LOG.replace("0.0030592", "1e999")
        log_path.write_text(bad_log)
        self.write_summary(
            path,
            lambda s: s.update(
                native_log_sha256=analysis.d0.sha256(log_path),
                native_log=analysis.d0.parse_log(bad_log, 5e-11),
            ),
        )
        with self.assertRaisesRegex(ValueError, "Nonfinite fit error"):
            analysis.analyze(self.root, manifest, [path])

    def test_changed_circuit_beyond_model_rejected_even_if_local_hashes_are_relabelled(self):
        helper, _, configs, manifest = self.fixture()
        cfg = next(c for c in configs if c["driver_model"] == "io8_ft_fs_3v3")
        path = self.native_result(helper, cfg)
        sp = Path(cfg["netlist_path"])
        sp.write_text(analysis.read_text(sp).replace("pkg_selector=2", "pkg_selector=0"))
        digest = analysis.metrics.file_identity(sp)["sha256"]
        value = json.loads(manifest.read_text())
        for row in value["configurations"]:
            if (row["case_stem"], row["driver_model"]) == (cfg["case_stem"], cfg["driver_model"]):
                row["netlist_sha256"] = digest
        manifest.write_text(json.dumps(value))
        self.write_summary(path, lambda s: s.update(netlist_sha256=digest))
        with self.assertRaisesRegex(ValueError, "one declared driver model"):
            analysis.analyze(self.root, manifest, [path])

    def test_csv_log_and_original_input_tampering_fail(self):
        helper, _, configs, manifest = self.fixture()
        cfg = next(c for c in configs if c["driver_model"] == "io8_ft_fs_3v3")
        path = self.native_result(helper, cfg)
        value = json.loads(path.read_text())
        csv_path = path.parent / value["exports"][0]["file"]
        csv_bytes = csv_path.read_bytes()
        csv_path.write_text("tampered")
        with self.assertRaisesRegex(ValueError, "actual native export"):
            analysis.analyze(self.root, manifest, [path])
        csv_path.write_bytes(csv_bytes)
        log_path = path.parent / "native.cir.log"
        log_path.write_text(GOOD_LOG.replace("Fit is passive", "Fit is not passive"))
        self.write_summary(
            path, lambda s: s.update(native_log_sha256=analysis.d0.sha256(log_path))
        )
        with self.assertRaisesRegex(ValueError, "not confirmed passive"):
            analysis.analyze(self.root, manifest, [path])
        log_path.write_text(GOOD_LOG)
        path.write_text(json.dumps(value))
        Path(cfg["original_netlist_path"]).write_text("changed original")
        with self.assertRaisesRegex(ValueError, "hash-matched asset"):
            analysis.analyze(self.root, manifest, [path])

    def test_duplicate_manifest_runs_or_wrong_source_identity_rejected(self):
        helper, _, configs, manifest = self.fixture()
        cfg = next(c for c in configs if c["driver_model"] == "io8_ft_fs_3v3")
        path = self.native_result(helper, cfg)
        with self.assertRaisesRegex(ValueError, "Duplicate native"):
            analysis.analyze(self.root, manifest, [path, path])
        saved = manifest.read_text()
        value = json.loads(saved)
        value["configurations"][0]["s2p_sha256"] = "f" * 64
        manifest.write_text(json.dumps(value))
        with self.assertRaisesRegex(ValueError, "original/channel"):
            analysis.analyze(self.root, manifest, [path])
        manifest.write_text(saved)
        value = json.loads(saved)
        value["configurations"][-1] = value["configurations"][0]
        manifest.write_text(json.dumps(value))
        with self.assertRaisesRegex(ValueError, "Duplicate prepared"):
            analysis.analyze(self.root, manifest, [path])

    def test_existing_hs_only_inspector_still_rejects_fs_model(self):
        helper, _, configs, _ = self.fixture()
        cfg = next(c for c in configs if c["driver_model"] == "io8_ft_fs_3v3")
        path = self.native_result(helper, cfg)
        with self.assertRaisesRegex(ValueError, "IBIS binding mismatch"):
            analysis.old_d0.inspect_case(self.root, path, cfg["case_stem"])

    def test_empty_runs_and_duplicate_json_keys_rejected(self):
        _, _, _, manifest = self.fixture()
        with self.assertRaisesRegex(ValueError, "actual new native run"):
            analysis.analyze(self.root, manifest, [])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "duplicate.json"
            path.write_text('{"driver_model":"FS", "driver_model":"HS"}')
            with self.assertRaisesRegex(ValueError, "Duplicate JSON"):
                analysis.load_json(path)

    def test_native_crlf_expansion_is_exact_not_general_whitespace_tolerance(self):
        text = "model=io8_ft_fs_3v3\r\npkg_selector=2\r\n"
        actual = text.replace("\r\n", "\r\r\n").encode()
        result = analysis.qualify_serialization(text, actual)
        self.assertEqual(result["extra_carriage_returns"], 2)
        self.assertFalse(result["source_or_actual_netlist_rewritten"])
        for bad in (
            actual.replace(b"pkg_selector=2", b"pkg_selector=0"),
            actual.replace(b"pkg_selector=2", b"pkg_selector =2"),
            actual.replace(b"\r\r\n", b"\r\r\r\n"),
            actual.replace(b"\r\r\n", b"\r\n", 1),
        ):
            with self.assertRaisesRegex(ValueError, "reproduced native CRLF"):
                analysis.qualify_serialization(text, bad)

    def test_actual_ironpython_writer_reproduces_the_qualified_serialization(self):
        ipy = Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/"
            "common/commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.is_file():
            self.skipTest("Native IronPython2.7 unavailable")
        path = self.root / "native-binary-writer-proof.bin"
        text = "a\r\nb\r\n"
        code = (
            'import os;f=os.fdopen(os.open(%r,os.O_CREAT|os.O_EXCL|os.O_WRONLY),"wb");'
            'f.write(%r.encode("utf-8"));f.close()' % (str(path), text)
        )
        result = subprocess.run([str(ipy), "-c", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(path.read_bytes(), text.replace("\r\n", "\r\r\n").encode())
        self.assertEqual(
            analysis.qualify_serialization(text, path.read_bytes())["extra_carriage_returns"], 2
        )

    def test_settling_uses_last_violation_and_native_sample_without_claiming_timing_pass(self):
        time = [t * 1e-9 for t in (0, 1, 2, 3, 4, 5, 8, 12)]
        voltage = [0, 0, 3.3, 3.6, 3.3, 3.4, 3.3, 3.3]
        result = analysis.sampled_settling(time, voltage, True)
        self.assertTrue(result["available"])
        self.assertTrue(result["settled_by_end_of_window"])
        self.assertAlmostEqual(result["sampled_settling_time_s"], 4e-9)
        self.assertFalse(result["receiver_acceptance"])
        self.assertAlmostEqual(result["sampled_settling_after_midpoint_s"], 2.5e-9)

    def test_settling_does_not_invent_stability_without_data_or_a_stable_band(self):
        unavailable = analysis.sampled_settling([0, 1e-9, 2e-9], [0, 0, 3.3], True)
        self.assertFalse(unavailable["available"])
        unstable = analysis.sampled_settling(
            [0, 1e-9, 2e-9, 10e-9, 12e-9], [0, 0, 3.3, 4, 4], True
        )
        self.assertTrue(unstable["available"])
        self.assertFalse(unstable["settled_by_end_of_window"])
        self.assertNotIn("sampled_settling_after_midpoint_s", unstable)


if __name__ == "__main__":
    unittest.main()
