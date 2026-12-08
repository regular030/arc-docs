"""Fresh coupled-channel bindings and native transform/serialization guards."""

import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import aedt_run_rmii18_case as runner


def original(network="C:/Fixture/r9.s18p"):
    lines = [
        '.model ModelTS S TSTONEFILE="' + network + '" enforce_passivity=0',
        "S1 " + " ".join(runner.PORTS) + ' FQMODEL="ModelTS"',
    ]
    for index, (ref, pin, output, pad) in enumerate(runner.BINDINGS, 1):
        model = "io8_ft_fs_3v3" if ref == "U1" else "diosh8_pupd_3vo_3p3i"
        component = "stm32h723_730_733_lqfp144" if ref == "U1" else "lan8742i"
        filename = component + ".ibs"
        mode = "__output__" if output else "__input__"
        lines.append(
            'b_io8_%d a b n%d x c d e f file="C:/Fixture/%s" model=%s '
            "typ=typ buffer=input_output buffer_mode=%s use_buffer_mode=true "
            "pkg_selector=2 comp_name=%s pin_name=%s"
            % (index, index, filename, model, mode, component, pin)
        )
        lines.append("Vcnct%d n%d %s DC 0" % (index, index, pad))
        if output:
            i = index - 1
            lines.append(
                "AEYESOURCEEYESRC%d eyesrc_driver%d COMPONENT=EYE_SOURCE "
                "RESISTANCE=50 TRISE=1E-12 TFALL=1E-12 VLOW=0 VHIGH=1 "
                "PHASE_DELAY=1E-09 UI=5ns REPEAT_COUNT=5 datalist=#10101010" % (i, i)
            )
    lines += [
        ".option num_threads=4",
        ".TRAN 5E-11 2.5E-08",
        ".print TRAN V(*)",
        "* .EYE ui=1e-9 historical footer comment",
    ]
    return "\n".join(lines) + "\n"


def config(resistance=0, network="C:/Fixture/r9.s18p"):
    return {"driver_resistance_ohm": resistance, "network_path": network}


class FullRmiiRunnerTests(unittest.TestCase):
    def test_baseline_preserves18coupled_ports_and_has_no_added_zeroR_loop(self):
        result = runner.transform(original(), 0)
        facts = runner.verify_netlist(result, config())
        self.assertEqual(len([r for r in runner.records(result) if r.startswith("Vcnct")]), 18)
        self.assertNotIn("R_SER_", result)
        self.assertEqual(facts["clock_ui_ns"], 10)
        self.assertEqual(facts["rmii_data_ui_ns"], 20)
        self.assertEqual(facts["management_ui_ns"], 200)
        self.assertFalse(facts["coherent_protocol_or_internal_tco_model"])
        self.assertIn("* .EYE ui=1e-9 historical footer comment", result)

    def test_47_68_candidates_replace_only3branches_preserving18network(self):
        for resistance in (47, 68):
            result = runner.transform(original(), resistance)
            runner.verify_netlist(result, config(resistance))
            rows = runner.records(result)
            self.assertEqual(len([r for r in rows if r.startswith("R_SER_")]), 3)
            self.assertEqual(len([r for r in rows if r.startswith("Vcnct")]), 15)
            self.assertEqual(
                next(r for r in rows if r.startswith("S1 ")),
                next(r for r in runner.records(original()) if r.startswith("S1 ")),
            )
            self.assertNotIn("ARC_RMII_", result)

    def test_wrong_pin_mode_model_pkg_portorder_or_clock_is_rejected(self):
        good = runner.transform(original(), 0)
        for bad in (
            good.replace("pin_name=73", "pin_name=128"),
            good.replace("buffer_mode=__output__", "buffer_mode=__input__", 1),
            good.replace("pkg_selector=2", "pkg_selector=0", 1),
            good.replace("model=io8_ft_fs_3v3", "model=io8_ft_hs_3v3", 1),
            good.replace("S1 " + runner.PORTS[0], "S1 WRONG"),
            good.replace("UI=10ns", "UI=5ns"),
        ):
            with self.assertRaises(ValueError):
                runner.verify_netlist(bad, config())

    def test_missing_wrong_candidate_or_parallel_zeroV_branch_rejected(self):
        result = runner.transform(original(), 47)
        branch = "R_SER_TXD0 n3 " + runner.PORTS[9] + " 47"
        for bad in (
            result.replace(branch, ""),
            result.replace(branch, branch[:-2] + "68"),
            result + "Vcnct3 n3 " + runner.PORTS[9] + " DC 0\n",
        ):
            with self.assertRaises(ValueError):
                runner.verify_netlist(bad, config(47))

    def test_ambiguous_source_changes_stop_before_any_write(self):
        for bad in (
            original().replace("UI=5ns", "UI=10ns", 1),
            original() + ".TRAN 5E-11 2.5E-08\n",
            original().replace("enforce_passivity=0", "enforce_passivity=1"),
        ):
            with self.assertRaises(ValueError):
                runner.transform(bad, 0)

    def test_prepare_writes_only_new_case_and_preserves_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "runs" / runner.SOURCE_RUN
            designer = source / "p.siwaveresults/Designer"
            designer.mkdir(parents=True)
            network = designer / "r9.s18p"
            network.write_bytes(b"fixed coupled network")
            sp = designer / "r9.sp"
            sp.write_text(original(str(network)))
            known = {
                str(p.relative_to(source)).replace("\\", "/"): runner.sha256(str(p))
                for p in (sp, network)
            }
            with (
                patch.dict(runner.SOURCE_FILES, known, clear=True),
                patch.object(runner, "inspect_fresh_s2p", return_value={}),
                patch.object(runner, "model_files", return_value={"model": "fixed"}),
            ):
                before = sp.read_bytes()
                prepared = runner.prepare_refinement(
                    {"fresh_source_directory": str(source), "case_stem": "r9b"}
                )
                self.assertEqual(sp.read_bytes(), before)
                self.assertEqual(
                    runner.sha256(prepared["netlist_path"]), prepared["netlist_sha256"]
                )
                with self.assertRaisesRegex(ValueError, "reused"):
                    runner.prepare_refinement(
                        {"fresh_source_directory": str(source), "case_stem": "r9b"}
                    )

    def test_actual_ironpython_executes_all3_transforms_and_binary_writer(self):
        ipy = Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.is_file():
            self.skipTest("Actual Ansys IronPython2.7 not installed")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src = tmp / "fixture.sp"
            src.write_bytes(original().replace("\n", "\r\n").encode("utf-8"))
            test = tmp / "native.py"
            test.write_text(
                "ns={'__name__':'review'}\nexec(compile(open(%r,'rb').read(),%r,'exec'),ns)\n"
                "text=open(%r,'rb').read().decode('utf-8')\n"
                "for r in (0,47,68):\n"
                " out=ns['transform'](text,r)\n"
                " ns['verify_netlist'](out,{'network_path':'C:/Fixture/r9.s18p',"
                "'driver_resistance_ohm':r})\n"
                "ns['write_new_json'](%r,{'native_binary':True})\n"
                % (
                    str(Path(runner.__file__).resolve()),
                    str(Path(runner.__file__).resolve()),
                    str(src),
                    str(tmp / "binary.json"),
                )
            )
            result = subprocess.run(
                [str(ipy), str(test)], capture_output=True, text=True, timeout=30
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            data = (tmp / "binary.json").read_bytes()
            self.assertNotIn(b"\r\r\n", data)
            self.assertEqual(json.loads(data), {"native_binary": True})
            self.assertEqual(hashlib.sha256(src.read_bytes()).hexdigest(), runner.sha256(str(src)))

    def test_actual_ironpython_hashes_both_real_vendor_models(self):
        ipy = Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/common/"
            "commonfiles/IronPython/ipy64.exe"
        )
        root = Path(__file__).resolve().parents[2]
        st = root / (
            "hardware/motherboard/simulation/models/stm32h723-lqfp144/"
            "stm32h723_730_733_lqfp144.ibs"
        )
        lan = root / "hardware/motherboard/simulation/runs/lan8742-model-cache/lan8742i.ibs"
        if not ipy.is_file() or not st.is_file() or not lan.is_file():
            self.skipTest("Actual native interpreter and private vendor models required")
        text = original().replace(
            "C:/Fixture/stm32h723_730_733_lqfp144.ibs", str(st).replace("\\", "/")
        ).replace("C:/Fixture/lan8742i.ibs", str(lan).replace("\\", "/"))
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            fixture = tmp / "models.sp"
            fixture.write_text(text, encoding="utf-8")
            test = tmp / "native-models.py"
            test.write_text(
                "ns={'__name__':'review'}\nexec(compile(open(%r,'rb').read(),%r,'exec'),ns)\n"
                "text=open(%r,'rb').read().decode('utf-8')\n"
                "found=ns['model_files'](text)\nassert len(found)==2\n"
                "assert sorted(found.values())==%r\nprint('REAL_VENDOR_MODELS_VERIFIED')\n"
                % (
                    str(Path(runner.__file__).resolve()),
                    str(Path(runner.__file__).resolve()),
                    str(fixture),
                    sorted([runner.sha256(str(st)), runner.sha256(str(lan))]),
                )
            )
            result = subprocess.run(
                [str(ipy), str(test)], capture_output=True, text=True, timeout=30
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("REAL_VENDOR_MODELS_VERIFIED", result.stdout)


if __name__ == "__main__":
    unittest.main()
