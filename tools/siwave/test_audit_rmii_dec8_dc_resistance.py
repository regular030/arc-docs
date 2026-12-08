import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import audit_rmii_dec8_dc_resistance as audit


def series_pair(resistance):
    diagonal = resistance / (resistance + 100.0)
    off_diagonal = 100.0 / (resistance + 100.0)
    return [[complex(diagonal), complex(off_diagonal)], [complex(off_diagonal), complex(diagonal)]]


def fixture():
    names = [node for pair in audit.PAIRS for node in audit.nodes(pair)]
    matrix = [[0j] * 18 for _ in range(18)]
    for i, pair in enumerate(audit.PAIRS):
        block = series_pair(pair[6])
        for r in range(2):
            for c in range(2):
                matrix[2 * i + r][2 * i + c] = block[r][c]
    text = "\n".join("! Port[%d] = %s" % (i + 1, n) for i, n in enumerate(names))
    text += "\n# Hz S RI R 50\n0 "
    text += " ".join("%.17g %.17g" % (v.real, v.imag) for row in matrix for v in row) + "\n"
    return names, matrix, text.encode()


class Tests(unittest.TestCase):
    def test_nine_floating_channels_do_not_require_invertible_z(self):
        names, matrix, data = fixture()
        self.assertEqual(audit.first_dc(data), (names, matrix))
        for i, pair in enumerate(audit.PAIRS):
            value, rank, residual, ambiguity = audit.resistance(matrix, 2 * i, 2 * i + 1)
            self.assertAlmostEqual(value, pair[6], places=10)
            self.assertEqual(rank, 9)
            self.assertLess(residual, 1e-12)
            self.assertLess(ambiguity, 1e-12)

    def test_reports_copper_or_parallel_path_value_without_forcing_nominal(self):
        self.assertAlmostEqual(audit.resistance(series_pair(68.0123), 0, 1)[0], 68.0123)
        common_y, differential_y = 0.01, 0.01 + 2 / 68
        common_s = (1 - 50 * common_y) / (1 + 50 * common_y)
        differential_s = (1 - 50 * differential_y) / (1 + 50 * differential_y)
        matrix = [
            [(common_s + differential_s) / 2, (common_s - differential_s) / 2],
            [(common_s - differential_s) / 2, (common_s + differential_s) / 2],
        ]
        self.assertAlmostEqual(audit.resistance(matrix, 0, 1)[0], 1 / (1 / 68 + 1 / 200))
        self.assertAlmostEqual(audit.resistance(series_pair(0), 0, 1)[0], 0)

    def test_disconnected_or_nonphysical_dc_case_rejected(self):
        with self.assertRaisesRegex(ValueError, "no DC solution"):
            audit.resistance([[1, 0], [0, 1]], 0, 1)
        with self.assertRaisesRegex(ValueError, "Negative"):
            audit.resistance(series_pair(-5), 0, 1)

    def test_no_nonzero_frequency_or_port_schema_substitution(self):
        _, _, data = fixture()
        for changed in [
            data.replace(b"\n0 ", b"\n1 "),
            data.replace(b"S RI", b"S MA"),
            data.replace(b"ETH_TXD0_73", b"ETH_TXD0_128"),
        ]:
            with self.assertRaises(ValueError):
                audit.first_dc(changed)

    def test_manifest_and_network_hash_custody_and_exclusive_output(self):
        names, _, data = fixture()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            network = root / "test.s18p"
            network.write_bytes(data)
            manifest = root / "manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "status": "FRESH_CHANNEL_ASSETS_QUALIFIED_NO_TRANSIENT",
                        "source_run": "r89bede8489ceb",
                        "four_connector_artifacts_inactive": True,
                        "active_rlc_count": 193,
                        "physical_resistors_already_in_network": True,
                        "role_files": {"s18p": network.name},
                        "source_files": {network.name: hashlib.sha256(data).hexdigest()},
                        "network": {"ports": names},
                    }
                )
            )
            sha = hashlib.sha256(manifest.read_bytes()).hexdigest()
            output = root / "audit.json"
            with self.assertRaisesRegex(ValueError, "Manifest hash"):
                audit.audit(str(manifest), "0" * 64, str(output))
            result = audit.audit(str(manifest), sha, str(output))
            self.assertEqual(len(result["paths"]), 9)
            self.assertFalse(result["board_pass"])
            with self.assertRaises(OSError):
                audit.audit(str(manifest), sha, str(output))
            network.write_bytes(data + b"!changed\n")
            with self.assertRaisesRegex(ValueError, "channel hash"):
                audit.audit(str(manifest), sha, str(root / "other.json"))

    def test_actual_ironpython_math_and_compile(self):
        ipy = Path(
            "C:/Program Files/ANSYS Inc/ANSYS Student/v252/AnsysEM/"
            "common/commonfiles/IronPython/ipy64.exe"
        )
        if not ipy.exists():
            self.skipTest("Ansys IronPython unavailable")
        path = str(Path(audit.__file__).resolve()).replace("\\", "/")
        code = (
            "n={};p="
            + repr(path)
            + ";exec(compile(open(p).read(),p,'exec'),n);r=68.;"
            "s=[[r/(r+100),100/(r+100)],[100/(r+100),r/(r+100)]];"
            "v=n['resistance'](s,0,1);assert abs(v[0]-68)<1e-9;print('IP27_DC_MATH_PASS')"
        )
        run = subprocess.run([str(ipy), "-c", code], check=True, capture_output=True, text=True)
        self.assertIn("IP27_DC_MATH_PASS", run.stdout)


if __name__ == "__main__":
    unittest.main()
