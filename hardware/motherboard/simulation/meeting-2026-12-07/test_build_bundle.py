"""Evidence guards for the meeting data builder; no native solver required."""

import copy
import unittest

import build_bundle as bundle


class MeetingEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = bundle.read_json(bundle.SIM / "native-inspection-2026-12-07.json")[
            "power_integrity_priority"
        ]["combined_output_shared_ground_dcir"]
        cls.config = bundle.read_json(bundle.SIM / "combined-output-dcir-case.json")

    def test_exact_native_voltages_and_all_eighteen_loads(self):
        rows = bundle.load_rows(self.result, self.config)
        self.assertEqual(len(rows), 18)
        self.assertEqual(
            {row["native_load_name"]: row["load_terminal_voltage_v"] for row in rows},
            self.result["load_voltage_v"],
        )
        self.assertTrue(all(not row["actual_load_claim"] for row in rows))

    def test_uncompleted_nonfinite_or_signoff_claim_rejected(self):
        for field, value in (("status", "NOT_RUN"), ("board_pass", True)):
            changed = copy.deepcopy(self.result)
            changed[field] = value
            with self.assertRaises(ValueError):
                bundle.validated_results(changed, self.config)
        changed = copy.deepcopy(self.result)
        changed["load_voltage_v"]["ARC_C_JETSON"] = float("nan")
        with self.assertRaises(ValueError):
            bundle.validated_results(changed, self.config)

    def test_artificial_loads_cannot_be_relabelled_actual(self):
        changed = copy.deepcopy(self.config)
        changed["current_loads"][0]["actual_load_claim"] = True
        with self.assertRaises(ValueError):
            bundle.validated_results(self.result, changed)

    def test_current_census_has_no_invented_signal_stimuli(self):
        rows = bundle.net_rows(
            bundle.SIM / "input/odb++_pcb_2026-12-07.tgz",
            bundle.SIM / "net-labels/all-net-simulation-coverage.csv",
            bundle.read_json(bundle.SIM / "updated-ethernet-route-audit-2026-12-07-1557.json"),
            self.result,
        )
        self.assertEqual(len(rows), 209)
        by_name = {row["net_name"]: row for row in rows}
        self.assertEqual(by_name["ETH_TXD0"]["historical_applied_total_load_current_a"], "TBD")
        self.assertEqual(by_name["$NONE$"]["native_name"], "DUMMY")
        self.assertEqual(
            by_name["$NONE$"]["current_revision_simulation_status"],
            "UNCONNECTED_SENTINEL_DO_NOT_EXCITE",
        )
        completed = [
            row
            for row in rows
            if row["current_revision_simulation_status"].startswith("COMPLETED_")
        ]
        self.assertEqual(len(completed), 11)
        self.assertEqual(by_name["+12V"]["current_case_applied_total_load_current_a"], 5)
        self.assertEqual(by_name["ETH_TXD0"]["current_case_applied_total_load_current_a"], "TBD")
        self.assertTrue(
            by_name["ETH_TX_EN"]["current_revision_simulation_status"].startswith("NOT_RUN")
        )

    def test_uncompleted_mdi_cannot_be_reported_as_current_signal_coverage(self):
        audit = bundle.read_json(bundle.SIM / "updated-ethernet-route-audit-2026-12-07-1557.json")
        with self.assertRaisesRegex(ValueError, "MDI completion/source"):
            bundle.net_rows(
                bundle.SIM / "input/odb++_pcb_2026-12-07.tgz",
                bundle.SIM / "net-labels/all-net-simulation-coverage.csv",
                audit,
                self.result,
                mdi={"status": "NOT_RUN"},
            )


if __name__ == "__main__":
    unittest.main()
