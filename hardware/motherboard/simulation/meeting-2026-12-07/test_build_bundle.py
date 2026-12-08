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
        self.assertEqual(len(completed), 15)
        self.assertEqual(by_name["+12V"]["current_case_applied_total_load_current_a"], 5)
        self.assertEqual(by_name["ETH_TXD0"]["current_case_applied_total_load_current_a"], "TBD")
        self.assertTrue(
            by_name["ETH_TXD1"]["current_revision_simulation_status"].startswith(
                "COMPLETED_FRESH_PIN74"
            )
        )
        field_nets = {
            row["net_name"]
            for row in rows
            if row["current_10mm_near_field_status"].startswith("COMPLETED_")
        }
        self.assertEqual(field_nets, bundle.FIELD_POWER_NETS)
        for name in ("LV_OR_RAW", "LV_RUN_RAW", "ETH_TX_EN", "ETH_MDIO", "ETH_REF_CLK"):
            self.assertTrue(
                by_name[name]["current_revision_simulation_status"].startswith("NOT_RUN")
            )
            self.assertFalse(
                by_name[name]["current_10mm_near_field_status"].startswith("COMPLETED_")
            )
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

    def test_uncompleted_or_wrong_stimulus_txd1_cannot_count_as_solved(self):
        audit = bundle.read_json(bundle.SIM / "updated-ethernet-route-audit-2026-12-07-1557.json")
        record = bundle.read_json(bundle.SIM / "siwizard-pb13-damping-sweep-2026-12-07.json")
        for mutation in ("unfinished", "wrong_ui", "wrong_channel"):
            changed = copy.deepcopy(record)
            if mutation == "unfinished":
                changed["status"] = "NOT_RUN"
            elif mutation == "wrong_ui":
                changed["cases"]["p74b"]["stimulus_derivation"]["derived_ui"] = "5ns"
            else:
                changed["cases"]["p74b"]["s2p_sha256"] = "old-txd0-network"
            with self.subTest(mutation=mutation), self.assertRaisesRegex(ValueError, "PB13"):
                bundle.net_rows(
                    bundle.SIM / "input/odb++_pcb_2026-12-07.tgz",
                    bundle.SIM / "net-labels/all-net-simulation-coverage.csv",
                    audit,
                    self.result,
                    pb13=changed,
                )

    def test_current_fields_are_not_promoted_to_sigma_convergence_or_emc_pass(self):
        fields = bundle.read_json(bundle.SIM / bundle.CURRENT_FIELD_RECORD)
        source = fields["source_raw_sha256"]
        checked = bundle.validated_current_fields(fields, source)
        self.assertFalse(checked["full_numerical_validation"])
        self.assertEqual(checked["actual_sigma"]["status"], "NOT_VERIFIED")
        self.assertEqual(checked["actual_adaptive_convergence"]["status"], "NOT_VERIFIED")
        for key, value in (("status", "NOT_RUN"), ("board_pass", True), ("emissions_pass", True)):
            changed = copy.deepcopy(fields)
            changed[key] = value
            with self.assertRaisesRegex(ValueError, "Current10mm"):
                bundle.validated_current_fields(changed, source)

    def test_explicit_allowlist_cannot_recurse_or_include_private_native_models(self):
        self.assertEqual(
            bundle.checked_public_allowlist(["safe.json", "notes.txt"]), ["safe.json", "notes.txt"]
        )
        for names in (
            ["../secret.json"],
            ["folder/private.json"],
            ["folder\\private.json"],
            ["model.ibs"],
            ["native.siw"],
            ["native.zip"],
            ["x.json", "x.json"],
        ):
            with self.subTest(names=names), self.assertRaisesRegex(ValueError, "allowlist"):
                bundle.checked_public_allowlist(names)


if __name__ == "__main__":
    unittest.main()
