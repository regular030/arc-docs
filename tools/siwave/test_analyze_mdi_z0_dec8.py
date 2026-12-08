"""Guard run identity, finite native records, and flagged-only statistics."""

import csv
import hashlib
import io
import unittest

import analyze_mdi_z0_dec8 as audit


def table(rows):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(audit.HEADER)
    writer.writerows(rows)
    data = stream.getvalue().encode("utf-8")
    return data, hashlib.sha256(data).hexdigest()


class Z0TableTests(unittest.TestCase):
    def test_native_absolute_deviation_and_flagged_only_per_leg_statistics(self):
        data, digest = table([
            ["Violation", "ETH_TX_P", "top_layer", 1, 2, 3, 4, 235.192, 135.192],
            ["Violation", "ETH_TX_P", "inner_layer2", 3, 4, 5, 6, 50.2667, 49.7333],
            ["Warning", "KETH_TX_N", "top_layer", 1, 2, 3, 4, 114.585, 14.585],
        ])
        parsed = audit.parse_flagged_csv(data, digest)
        result = audit.summarize(parsed)
        self.assertEqual(result["flagged_leg_records"], 3)
        self.assertEqual(result["types"], {"Violation": 2, "Warning": 1})
        self.assertEqual(result["per_leg"]["ETH_TX_P"]["minimum_flagged_ohm"], 50.2667)
        self.assertIsNone(result["per_leg"]["ETH_RX_P"]["minimum_flagged_ohm"])
        self.assertFalse(result["complete_processed_segment_statistics"])

    def test_rejects_stale_run_identity_or_unobserved_completion(self):
        data, digest = table([])
        evidence = {"source_native_sha256": audit.SOURCE_SHA256,
                    "input_odb_sha256": audit.INPUT_SHA256,
                    "project": audit.PROJECT, "simulation_name": audit.SIMULATION,
                    "completion_observed": True, "csv_sha256": digest}
        result = audit.analyze(data, digest, evidence)
        self.assertFalse(result["board_pass"])
        self.assertEqual(result["summary"]["flagged_leg_records"], 0)
        for key, value in (("project", "runs/z152236/p.siw"),
                           ("completion_observed", False), ("csv_sha256", "0" * 64)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit.analyze(data, digest, dict(evidence, **{key: value}))

    def test_rejects_wrong_hash_nonfinite_wrong_net_or_deviation(self):
        row = ["Violation", "ETH_RX_N", "top_layer", 1, 2, 3, 4, 50.2667, 49.7333]
        data, digest = table([row])
        with self.assertRaisesRegex(ValueError, "hash"):
            audit.parse_flagged_csv(data, "0" * 64)
        for index, value in ((7, "nan"), (7, -3), (1, "DUMMY"), (8, 0),
                             (0, "Normal")):
            modified = list(row)
            modified[index] = value
            data, digest = table([modified])
            with self.subTest(index=index, value=value), self.assertRaises(ValueError):
                audit.parse_flagged_csv(data, digest)


if __name__ == "__main__":
    unittest.main()
