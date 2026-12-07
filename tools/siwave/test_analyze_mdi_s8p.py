"""Asymmetric synthetic8port tests catch wrong ordering and false acceptance."""

import copy
import json
import math
import tempfile
import unittest
from pathlib import Path

import analyze_mdi_s8p as audit


def prepared():
    ports = copy.deepcopy(audit.expected_ports())
    for port in ports:
        for polarity in ("positive", "negative"):
            port[polarity]["part"] = "actual-part-" + port[polarity]["component"]
        port["terminal_net_readback"] = {
            "positive": port["positive"]["net"],
            "negative": port["negative"]["net"],
        }
    return {
        "source_sha256": audit.preparation.SOURCE_SHA256,
        "input_raw_sha256": audit.preparation.INPUT_RAW_SHA256,
        "import_compat_sha256": audit.preparation.INPUT_COMPAT_SHA256,
        "source_preserved": True,
        "reference_impedance_ohm": 100,
        "normalization_is_measured_trace_impedance": False,
        "ports": ports,
    }


def touchstone(*, comments=True, magnitude_override=None, frequency_override=None):
    rows = ["! Synthetic asymmetric matrix; never a native solver result", "# MHz S MA R 100"]
    if comments:
        rows += ["! Port[%d] = %s" % (p["port"], p["name"]) for p in audit.expected_ports()]
    matrix = [[(0.0, 0.0) for _ in range(8)] for _ in range(8)]
    for a in range(0, 8, 2):
        b = a + 1
        matrix[a][a] = (0.1, 0)
        matrix[b][b] = (0.2, 0)
        matrix[b][a] = (0.8, 0)
        matrix[a][b] = (0.7, 0)
    matrix[2][0] = (0.02, 90)  # S31 and S13 deliberately differ.
    matrix[0][2] = (0.003, -45)
    if magnitude_override is not None:
        matrix[0][0] = (magnitude_override, 0)
    for frequency in range(1, 201):
        f = frequency_override if frequency == 2 and frequency_override is not None else frequency
        for i, row in enumerate(matrix):
            for half in (0, 4):
                pairs = [str(value) for pair in row[half : half + 4] for value in pair]
                prefix = [str(f)] if i == half == 0 else []
                rows.append(" ".join(prefix + pairs))
    return "\n".join(rows) + "\n"


class MdiS8pTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / "native.s8p"
        self.path.write_text(touchstone(), encoding="ascii")
        self.preparation = prepared()

    def load(self, **kwargs):
        return audit.read_network(self.path, self.preparation, **kwargs)

    def test_all_eight_balanced_endpoints_match_independent_physical_pin_map(self):
        expected = [
            ("U9", "21", "20"),
            ("U10", "1", "3"),
            ("U9", "23", "22"),
            ("U10", "6", "8"),
            ("U10", "16", "14"),
            ("RJ1", "1", "2"),
            ("U10", "11", "9"),
            ("RJ1", "3", "6"),
        ]
        actual = [
            (p["positive"]["component"], p["positive"]["pin"], p["negative"]["pin"])
            for p in audit.expected_ports()
        ]
        self.assertEqual(actual, expected)

    def test_eight_port_row_major_not_two_port_transpose(self):
        network = self.load()
        self.assertAlmostEqual(network["matrices"][0][1][0].real, 0.8)
        self.assertAlmostEqual(network["matrices"][0][0][1].real, 0.7)
        result = audit.analyze(network)
        channel = result["channels"][0]
        self.assertEqual(channel["forward_end1_to_end2"]["s_parameter"], "S21")
        self.assertAlmostEqual(
            channel["forward_end1_to_end2"]["finite_loss_db_min"], -20 * math.log10(0.8)
        )
        self.assertAlmostEqual(
            channel["reverse_end2_to_end1"]["finite_loss_db_min"], -20 * math.log10(0.7)
        )
        self.assertAlmostEqual(channel["end1_reflection"]["finite_loss_db_min"], 20)

    def test_complex_phase_and48_directed_cross_channel_entries(self):
        network = self.load()
        self.assertAlmostEqual(network["matrices"][0][2][0].imag, 0.02)
        self.assertAlmostEqual(network["matrices"][0][2][0].real, 0)
        result = audit.analyze(network)
        self.assertEqual(len(result["channels"]), 4)
        self.assertEqual(len(result["cross_channel_transfers"]), 48)
        by_name = {x["s_parameter"]: x for x in result["cross_channel_transfers"]}
        self.assertAlmostEqual(by_name["S31"]["finite_gain_db_max"], 20 * math.log10(0.02))
        self.assertAlmostEqual(by_name["S13"]["finite_gain_db_max"], 20 * math.log10(0.003))
        self.assertNotIn("S21", by_name)
        self.assertNotIn("S11", by_name)

    def test_exact_zero_remains_explicit_without_invented_floor_or_nan_json(self):
        result = audit.analyze(self.load())
        zero = next(x for x in result["cross_channel_transfers"] if x["s_parameter"] == "S41")
        self.assertEqual(zero["zero_magnitude_samples"], 200)
        self.assertIsNone(zero["finite_gain_db_max"])
        json.dumps(result, allow_nan=False)
        self.assertFalse(result["board_pass"])
        self.assertFalse(result["thresholds_applied"])
        self.assertFalse(result["reference_is_trace_impedance"])
        self.assertIsNone(result["differential_trace_impedance_ohm"])

    def test_bad_source_hash_or_endpoint_order_or_terminal_readback_rejected(self):
        for variant in ("hash", "order", "pin", "terminal"):
            with self.subTest(variant=variant):
                record = prepared()
                if variant == "hash":
                    record["input_raw_sha256"] = "bad"
                elif variant == "order":
                    record["ports"][0], record["ports"][1] = record["ports"][1], record["ports"][0]
                elif variant == "pin":
                    record["ports"][0]["positive"]["pin"] = "20"
                else:
                    record["ports"][0]["terminal_net_readback"]["positive"] = "WRONG"
                with self.assertRaises(audit.AuditError):
                    audit.read_network(self.path, record)

    def test_missing_names_requires_independent_native_order_sidecar(self):
        self.path.write_text(touchstone(comments=False), encoding="ascii")
        with self.assertRaisesRegex(audit.AuditError, "port order is unverified"):
            self.load()
        order = [p["name"] for p in audit.expected_ports()]
        self.assertEqual(
            self.load(verified_export_order=order)["port_order_evidence"],
            "CALLER_SUPPLIED_NATIVE_EXPORT_ORDER_READBACK",
        )

    def test_conflicting_exported_names_or_duplicate_comments_reject(self):
        first, second = [p["name"] for p in audit.expected_ports()][:2]
        for content in (
            touchstone().replace("Port[1] = " + first, "Port[1] = " + second),
            touchstone() + "! Port[1] = " + first + "\n",
        ):
            with self.subTest(content=content[:80]):
                self.path.write_text(content, encoding="ascii")
                with self.assertRaises(audit.AuditError):
                    self.load()

    def test_nonfinite_negative_missing_or_duplicate_frequency_data_rejected(self):
        for content in (
            touchstone(magnitude_override="nan"),
            touchstone(magnitude_override=-0.1),
            touchstone(frequency_override=1),
            touchstone().rsplit("\n", 4)[0] + "\n",
        ):
            with self.subTest(content=content[:80]):
                self.path.write_text(content, encoding="ascii")
                with self.assertRaises((audit.AuditError, RuntimeError)):
                    self.load()

    def test_reference_encoding_or_version_mismatch_rejected(self):
        for content in (
            touchstone().replace("R 100", "R 50"),
            touchstone().replace("S MA", "S DB"),
            touchstone() + "[End]\n",
        ):
            with self.subTest(content=content[:80]):
                self.path.write_text(content, encoding="ascii")
                with self.assertRaises((audit.AuditError, RuntimeError)):
                    self.load()

    def test_csv_preserves_direction_and_raw_complex_values(self):
        network = self.load()
        output = Path(self.temporary.name) / "data.csv"
        audit.write_csv(output, network)
        import csv

        with output.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 12800)
        first = next(
            x
            for x in rows
            if x["frequency_hz"] == "1000000.0"
            and x["destination_port"] == "3"
            and x["source_port"] == "1"
        )
        self.assertAlmostEqual(float(first["imag"]), 0.02)
        with self.assertRaises(FileExistsError):
            audit.write_csv(output, network)


if __name__ == "__main__":
    unittest.main()
