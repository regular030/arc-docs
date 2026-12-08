"""Fresh physical-R endpoint/custody guards and native FS/HS-preserving transform."""

import copy
import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import aedt_run_rmii18_case as old
import aedt_run_rmii_dec8 as runner
import qualify_rmii_dec8_channel as qualifier
from test_aedt_run_rmii18_case import original as old_original
from test_verify_rmii_resistor_dec8 import fixture as ce_fixture
from test_verify_rmii_resistor_readback import ce_text


def fixture(model="io8_ft_fs_3v3"):
    mapping = {}
    expected = {}
    for ref, pin, output, pad in old.BINDINGS:
        net, mode, ui = runner.ENDPOINTS[ref, pin]
        part = "STM32H723ZGT6" if ref == "U1" else "LAN8742AI-CZ-TR"
        node = net.replace("$", "_") + "_" + pin + "_" + part + "_" + ref
        mapping[pad] = node
        expected[node] = {"reference": ref, "pin": pin, "net": net, "output": mode, "ui_ns": ui}
    ports = [mapping[p] for p in old.PORTS]
    bindings = [[r, p, o, mapping[n]] for r, p, o, n in old.BINDINGS]
    text = old_original().replace(".TRAN 5E-11 2.5E-08", ".TRAN 1E-10 2.5E-08")
    for i, (_, _, output, _) in enumerate(old.BINDINGS, 1):
        control = "eyesrc_driver" + str(i - 1) if output else "unc%d_3" % i
        text = text.replace(
            "b_io8_%d a b n%d x c d e f " % (i, i),
            "b_io8_%d unc%d_1 unc%d_2 n%d %s unc%d_4 unc%d_5 unc%d_6 unc%d_7 "
            % (i, i, i, i, control, i, i, i, i),
        )
    for before, after in mapping.items():
        text = text.replace(before, after)
    if model == "io8_ft_hs_3v3":
        text = text.replace("io8_ft_fs_3v3", model)
    mf = {
        "status": "FRESH_CHANNEL_ASSETS_QUALIFIED_NO_TRANSIENT",
        "source_native_sha256": runner.NATIVE_SHA256,
        "source_raw_odb_sha256": runner.RAW_SHA256,
        "source_compat_sha256": runner.COMPAT_SHA256,
        "source_run": "r8" + "a" * 12,
        "cleanup_derivative_run": "r8" + "a" * 12,
        "cleanup_saved_project_sha256": "b" * 64,
        "all193_original_nonconnector_rows_numeric_and_pad_values_preserved": True,
        "four_connector_artifacts_inactive": True,
        "active_rlc_count": 193,
        "defined_rlc_count": 206,
        "physical_resistors_already_in_network": True,
        "extra_aedt_resistors_permitted": False,
        "target_duration_s": 8e-7,
        "target_maxstep_s": 5e-11,
        "solver_started": False,
        "board_pass": False,
        "timing_pass": False,
        "role_files": {
            r: r + ".fixture"
            for r in ("sp", "s18p", "cfg", "prep", "ce", "original_ce", "precleanup_ce", "cleanup")
        },
        "network": {
            "ports": ports,
            "endpoints": expected,
            "frequency_start_hz": 0,
            "frequency_stop_hz": 5e9,
            "frequency_points": 2,
            "normalization_ohm": 50,
            "normalization_is_measured_impedance": False,
        },
        "netlist": {
            "bindings": bindings,
            "driver_model": model,
            "corner": "typ",
            "original_ui_ns": 5,
            "original_duration_s": 2.5e-8,
            "original_print_step_s": 1e-10,
            "coherent_protocol_or_internal_tco_model": False,
            "control_to_buffer_wiring_verified": True,
            "new_ui_ns_by_source": [200, 200, 20, 20, 20, 20, 20, 20, 10],
        },
        "nine_physical_resistors": [
            {
                "reference": r,
                "resistance_ohm": v,
                "original_inactive": True,
                "replacement_active": True,
                "explicit_l_h": 0,
                "explicit_c_f": 0,
            }
            for r, v in [
                ("R21", 33),
                ("R30", 10),
                ("R31", 10),
                ("R32", 10),
                ("R82", 68),
                ("R91", 68),
                ("R92", 68),
                ("R93", 68),
                ("R94", 47),
            ]
        ],
    }
    mf["source_files"] = {n: "a" * 64 for n in mf["role_files"].values()}
    return mf, text


def touchstone(mf):
    lines = ["! Port[%d] = %s" % (i + 1, n) for i, n in enumerate(mf["network"]["ports"])]
    lines.append("# Hz S RI R 50")
    for f in (0, 5e9):
        lines.append(str(f) + " " + " ".join(["0", "0"] * 324))
    return "\n".join(lines) + "\n"


class Dec8RunnerTests(unittest.TestCase):
    def load(self, mf, root):
        p = Path(root) / "qualified.json"
        p.write_text(json.dumps(mf))
        return runner.load_runner(old.__file__, str(p), hashlib.sha256(p.read_bytes()).hexdigest())

    def test_current_physical_ports_not_old_direct_endpoints(self):
        mf, text = fixture()
        facts = qualifier.network_facts(touchstone(mf))
        result = qualifier.netlist_facts(text, facts)
        self.assertEqual(result["bindings"], mf["netlist"]["bindings"])
        self.assertEqual(result["new_ui_ns_by_source"], [200, 200, 20, 20, 20, 20, 20, 20, 10])
        bad = touchstone(mf).replace("_9N3127_17_", "ETH_TXD0_17_")
        with self.assertRaisesRegex(ValueError, "external endpoints"):
            qualifier.network_facts(bad)

    def test_no_added_r_and_fs_hs_model_remains_exact(self):
        for model in ("io8_ft_fs_3v3", "io8_ft_hs_3v3"):
            mf, text = fixture(model)
            with tempfile.TemporaryDirectory() as root:
                self.load(mf, root)
                result = runner.transform(text, 0)
                config = {
                    "case_stem": "d8f",
                    "driver_resistance_ohm": 0,
                    "network_path": "C:/Fixture/r9.s18p",
                }
                facts = runner.verify_netlist(result, config)
                self.assertEqual(facts["driver_model"], model)
                self.assertEqual(facts["duration_s"], 8e-7)
                self.assertNotIn("R_SER_", result)
                self.assertEqual(result.count(model), 9)
                self.assertIn("* .EYE ui=1e-9 historical footer comment", result)
                self.assertFalse(facts["coherent_protocol_or_internal_tco_model"])
                with self.assertRaises(ValueError):
                    runner.transform(text, 68)

    def test_observed_point_one_ns_seed_is_qualified_without_source_rewrite(self):
        mf, text = fixture()
        before = hashlib.sha256(text.encode()).hexdigest()
        network = qualifier.network_facts(touchstone(mf))
        facts = qualifier.netlist_facts(text, network)
        self.assertEqual(facts["original_print_step_s"], 1e-10)
        with tempfile.TemporaryDirectory() as root:
            self.load(mf, root)
            transformed = runner.transform(text, 0)
            self.assertIn(".option maxstep=5E-11\n.TRAN 1E-11 8E-07", transformed)
            self.assertEqual(hashlib.sha256(text.encode()).hexdigest(), before)
            for seed in (".TRAN 5E-11 2.5E-08", ".TRAN 1E-10 4E-07"):
                changed = text.replace(".TRAN 1E-10 2.5E-08", seed)
                with self.assertRaisesRegex(ValueError, "original transient"):
                    qualifier.netlist_facts(changed, network)
                with self.assertRaisesRegex(ValueError, "original transient"):
                    runner.transform(changed, 0)

    def test_wrong_source_port_binding_and_duplicate_resistor_scope_rejected(self):
        base, _ = fixture()
        for mutate in (
            lambda m: m.update(source_native_sha256="0" * 64),
            lambda m: m["network"]["ports"].__setitem__(0, "OLD_PIN128"),
            lambda m: m["netlist"]["bindings"][0].__setitem__(1, "128"),
            lambda m: m["nine_physical_resistors"][0].update(resistance_ohm=68),
            lambda m: m.update(extra_aedt_resistors_permitted=True),
            lambda m: m.update(four_connector_artifacts_inactive=False),
        ):
            mf = copy.deepcopy(base)
            mutate(mf)
            with self.assertRaises(ValueError):
                runner.validate_manifest(mf)

    def test_manifest_hash_and_unsafe_asset_paths_rejected(self):
        mf, _ = fixture()
        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / "m.json"
            p.write_text(json.dumps(mf))
            with self.assertRaisesRegex(ValueError, "manifest hash"):
                runner.load_runner(old.__file__, str(p), "0" * 64)
        with self.assertRaises(ValueError):
            runner.relative_path("../r9.s18p")

    def test_eight_asset_custody_requires_the_193_active_model_proof(self):
        mf, text = fixture()
        record, rows = ce_fixture()
        baseline = {r: dict(x, active=True) for r, x in rows.items() if not r.startswith("ARC_")}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "runs" / mf["source_run"]
            designer = root / "p.siwaveresults/Designer"
            designer.mkdir(parents=True)
            files = {
                "sp": designer / "current.sp",
                "s18p": designer / "current.s18p",
                "cfg": root / "current.cfg",
                "prep": root / "prep.json",
                "ce": root / "corrected.ce",
                "original_ce": root / "original.ce",
                "precleanup_ce": root / "precleanup.ce",
                "cleanup": root / "cleanup.json",
            }
            native_network = (
                "C:/Fixture/runs/" + root.name + "/p.siwaveresults/Designer/current.s18p"
            )
            files["sp"].write_bytes(text.replace("C:/Fixture/r9.s18p", native_network).encode())
            files["s18p"].write_text(touchstone(mf))
            files["cfg"].write_text("Synthetic format fixture; not native simulation evidence")
            files["prep"].write_text(json.dumps(record))
            files["ce"].write_text(ce_text(rows))
            files["original_ce"].write_text(ce_text(baseline))
            files["precleanup_ce"].write_text(ce_text(rows))
            cleanup_record = {
                "derivative_project": "C:/Fixture/runs/" + root.name + "/p.siw",
                "derivative_sha256": "b" * 64,
            }
            files["cleanup"].write_text(json.dumps(cleanup_record))
            hashes = {r: hashlib.sha256(p.read_bytes()).hexdigest() for r, p in files.items()}
            with mock.patch.object(
                qualifier,
                "verify_model_custody",
                return_value=(
                    {"verified_replacements": mf["nine_physical_resistors"]},
                    {
                        "active_rlcs": 193,
                        "other202_defined_rows_exactly_preserved": True,
                        "all_numeric_values_and_terminal_bindings_preserved": True,
                    },
                ),
            ):
                result = qualifier.qualify(root, files, hashes)
            self.assertTrue(
                result["all193_original_nonconnector_rows_numeric_and_pad_values_preserved"]
            )
            self.assertFalse(result["solver_started"])
            self.assertEqual(len(result["nine_physical_resistors"]), 9)
            wrong = dict(
                cleanup_record, derivative_project="C:/Fixture/runs/r8" + "c" * 12 + "/p.siw"
            )
            files["cleanup"].write_text(json.dumps(wrong))
            altered = dict(
                hashes, cleanup=hashlib.sha256(files["cleanup"].read_bytes()).hexdigest()
            )
            with self.assertRaisesRegex(ValueError, "Cleanup derivative"):
                qualifier.qualify(root, files, altered)
            files["cleanup"].write_text(json.dumps(cleanup_record))
            files["sp"].write_bytes(files["sp"].read_bytes() + b"*changed")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                qualifier.qualify(root, files, hashes)

    def test_control_wiring_and_mixed_model_are_not_just_labels(self):
        mf, text = fixture()
        network = qualifier.network_facts(touchstone(mf))
        with self.assertRaisesRegex(ValueError, "Control-to-buffer"):
            qualifier.netlist_facts(
                text.replace("n1 eyesrc_driver0", "n1 eyesrc_driver1"), network
            )
        with self.assertRaisesRegex(ValueError, "Mixed"):
            qualifier.netlist_facts(text.replace("io8_ft_fs_3v3", "io8_ft_hs_3v3", 1), network)

    def test_real_ironpython_loads_json_and_executes_guarded_transform(self):
        ipy = Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.exists():
            self.skipTest("Ansys IronPython unavailable")
        mf, text = fixture()
        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / "m.json"
            p.write_text(json.dumps(mf))
            sp = Path(root) / "source.sp"
            sp.write_bytes(text.encode())
            paths = [
                str(Path(runner.__file__).resolve()),
                str(Path(old.__file__).resolve()),
                str(p),
                str(sp),
            ]
            paths = [x.replace("\\", "/") for x in paths]
            code = (
                "n={};p=" + repr(paths[0]) + ";exec(compile(open(p).read(),p,'exec'),n);"
                "n['load_runner']("
                + repr(paths[1])
                + ","
                + repr(paths[2])
                + ","
                + repr(hashlib.sha256(p.read_bytes()).hexdigest())
                + ");s=open("
                + repr(paths[3])
                + ").read();d=n['transform'](s,0);"
                "assert 'R_SER_' not in d;assert '.TRAN 1E-11 8E-07' in d;print('IP27_PASS')"
            )
            result = subprocess.run(
                [str(ipy), "-c", code], check=True, capture_output=True, text=True
            )
            self.assertIn("IP27_PASS", result.stdout)


if __name__ == "__main__":
    unittest.main()
