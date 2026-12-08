"""Model-binding/source-preservation guards; no native solver physics is tested."""

import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import aedt_prepare_rmii_model_sensitivity as sweep
from test_aedt_run_refinement_case import FakeDesktop, FakeProject, netlist


class ModelSensitivityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def fixture(self, signal):
        facts = copy.deepcopy(sweep.FACTS[signal])
        runner = Path(__file__).with_name(
            "aedt_run_pb12_case.py" if signal == "TXD0" else "aedt_run_pb13_case.py"
        )
        helper = sweep.load_runner(str(runner), signal)
        source = self.root / signal / "runs" / facts["folder"]
        designer = source / "p.siwaveresults" / "Designer"
        designer.mkdir(parents=True)
        channel = designer / (facts["stem"] + "a.s2p")
        channel.write_text(
            "# HZ S RI R 50\n! Port[1] = "
            + helper["RECEIVER_NODE"]
            + "\n! Port[2] = "
            + helper["DRIVER_NODE"]
            + "\n"
            + "\n".join(str(f) + " " + " ".join(["0"] * 8) for f in [0, 1, 5e9])
        )
        for case, resistance in helper["ALLOWED_CASES"].items():
            text = netlist(channel, candidate=resistance != 0)
            text = text.replace("ETH_TXD0_128_", "ETH_" + signal + "_" + facts["pin"] + "_")
            text = text.replace("ETH_TXD0_17_", "ETH_" + signal + "_" + facts["phy_pin"] + "_")
            text = text.replace("pin_name=128", "pin_name=" + facts["pin"])
            text = text.replace("pin_name=17", "pin_name=" + facts["phy_pin"])
            if resistance:
                text = text.replace(
                    "R_DAMP n1 " + helper["DRIVER_NODE"] + " 33",
                    "R_DAMP n1 " + helper["DRIVER_NODE"] + " " + str(resistance),
                )
            path = designer / (case + ".sp")
            path.write_text(text)
            facts["refined"][case] = sweep.sha256(path)
        original = designer / (facts["stem"] + "a.sp")
        original.write_text(text)
        facts["original_sha256"] = sweep.sha256(original)
        facts["s2p_sha256"] = sweep.sha256(channel)
        return helper, source, facts

    def prepare(self, signal, helper, source, facts):
        with patch.dict(sweep.FACTS, {signal: facts}):
            return sweep.prepare_all(helper, signal, str(source), "20261207T220000Z")

    def test_known_hashes_match_actual_published_hs_case_records(self):
        sim = Path(__file__).resolve().parents[2] / "hardware/motherboard/simulation"
        for signal, file in (
            ("TXD0", "siwizard-pb12-damping-sweep-2026-12-07.json"),
            ("TXD1", "siwizard-pb13-damping-sweep-2026-12-07.json"),
        ):
            records = json.loads((sim / file).read_text())["cases"]
            for case, value in records.items():
                sources = {row["file"]: row["sha256"] for row in value["sources"]}
                self.assertEqual(sweep.FACTS[signal]["refined"][case], sources[case + ".sp"])
                stem = sweep.FACTS[signal]["stem"] + "a"
                self.assertEqual(sweep.FACTS[signal]["original_sha256"], sources[stem + ".sp"])
                self.assertEqual(sweep.FACTS[signal]["s2p_sha256"], sources[stem + ".s2p"])

    def test_both_routes_prepare_eight_isolated_typical_cases_and_preserve_sources(self):
        for signal in ("TXD0", "TXD1"):
            with self.subTest(signal=signal):
                helper, source, facts = self.fixture(signal)
                before = {p: sweep.sha256(p) for p in source.rglob("*") if p.is_file()}
                configs = self.prepare(signal, helper, source, facts)
                self.assertEqual(len(configs), 8)
                self.assertEqual({c["driver_model"] for c in configs}, set(sweep.DRIVER_MODELS))
                for cfg in configs:
                    text = Path(cfg["netlist_path"]).read_text()
                    verified = helper["verify_netlist"](text, cfg)
                    self.assertEqual(verified["corner"], "typ")
                    self.assertEqual(verified["driver_model"], cfg["driver_model"])
                    self.assertEqual(cfg["expected_maxstep_s"], 5e-11)
                    self.assertFalse(Path(cfg["output_dir"]).exists())
                    self.assertFalse(cfg["model_sensitivity"]["firmware_slew_verified"])
                for path, digest in before.items():
                    self.assertEqual(sweep.sha256(path), digest)
                with self.assertRaisesRegex(ValueError, "existing model-sensitivity"):
                    self.prepare(signal, helper, source, facts)

    def test_fs_changes_only_one_driver_model_and_old_default_hs_guard_still_rejects_it(self):
        helper, source, facts = self.fixture("TXD0")
        configs = self.prepare("TXD0", helper, source, facts)
        for cfg in configs:
            target = Path(cfg["netlist_path"]).read_bytes()
            base = (source / "p.siwaveresults/Designer" / (cfg["case_stem"] + ".sp")).read_bytes()
            if cfg["driver_model"] == sweep.DRIVER_MODELS[0]:
                self.assertEqual(target, base)
            else:
                self.assertEqual(target.count(b"model=io8_ft_fs_3v3"), 1)
                self.assertEqual(
                    target.replace(b"model=io8_ft_fs_3v3", b'model="io8_ft_hs_3v3"'), base
                )
                old_cfg = {k: v for k, v in cfg.items() if k != "driver_model"}
                with self.assertRaisesRegex(ValueError, "IBIS binding mismatch"):
                    helper["verify_netlist"](target.decode(), old_cfg)

    def test_changed_receiver_package_or_corner_fails_before_any_new_folder(self):
        helper, source, facts = self.fixture("TXD1")
        path = source / "p.siwaveresults/Designer/p74b.sp"
        original = path.read_text()
        for before, after in (
            ("pin_name=18", "pin_name=17"),
            ("pkg_selector=2", "pkg_selector=0"),
            ("typ=typ", "typ=min"),
        ):
            with self.subTest(change=after):
                path.write_text(original.replace(before, after))
                facts["refined"]["p74b"] = sweep.sha256(path)
                with self.assertRaisesRegex(ValueError, "IBIS binding mismatch"):
                    self.prepare("TXD1", helper, source, facts)
                self.assertFalse(list(source.glob("ms*")))

    def test_unreviewed_runner_and_altered_original_are_rejected(self):
        helper, source, facts = self.fixture("TXD0")
        copied = self.root / "unreviewed.py"
        copied.write_text("raise AssertionError('must not execute')")
        with self.assertRaisesRegex(ValueError, "reviewed version"):
            sweep.load_runner(str(copied), "TXD0")
        (source / "p.siwaveresults/Designer/p73a.sp").write_text("altered")
        with self.assertRaisesRegex(ValueError, "preserved source/channel changed"):
            self.prepare("TXD0", helper, source, facts)
        self.assertFalse(list(source.glob("ms*")))

    def test_explicit_fs_run_keeps_package_receiver_and_originals_guarded(self):
        helper, source, facts = self.fixture("TXD1")
        cfg = next(
            c
            for c in self.prepare("TXD1", helper, source, facts)
            if c["driver_model"] == "io8_ft_fs_3v3"
        )
        project = FakeProject(Path(cfg["netlist_path"]).parent, cfg["case_stem"])
        summary = sweep.run_case(FakeDesktop(project), helper, cfg)
        self.assertEqual(summary["driver_model"], "io8_ft_fs_3v3")
        self.assertFalse(summary["firmware_slew_verified"])
        self.assertFalse(summary["timing_pass"])
        self.assertTrue(summary["all_original_hs_cases_and_channel_preserved"])
        bad = dict(cfg, driver_model="io8_ft_ms_3v3")
        with self.assertRaisesRegex(ValueError, "Wrong sensitivity"):
            sweep.run_case(FakeDesktop(project), helper, bad)

    def test_actual_native_ironpython27_compiles_all_three_files(self):
        interpreter = Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/"
            "common/commonfiles/IronPython/ipy64.exe"
        )
        if not interpreter.exists():
            self.skipTest("Native IronPython2.7 unavailable")
        paths = [
            str(Path(__file__).with_name(name))
            for name in (
                "aedt_prepare_rmii_model_sensitivity.py",
                "aedt_run_pb12_case.py",
                "aedt_run_pb13_case.py",
            )
        ]
        code = "import sys;assert sys.version_info[:2]==(2,7);" + (
            "[compile(open(p,'rb').read(),p,'exec') for p in %r];print('COMPILED')" % paths
        )
        result = subprocess.run(
            [str(interpreter), "-c", code], capture_output=True, text=True, timeout=30, check=False
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("COMPILED", result.stdout)


if __name__ == "__main__":
    unittest.main()
