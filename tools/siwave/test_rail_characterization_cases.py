"""Validate proposed DCIR stimuli against actual saved pad identities and budgets."""

import csv
import json
import math
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SIMULATION = ROOT / "hardware/motherboard/simulation"


class RailCaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads((SIMULATION / "rail-characterization-cases.json").read_text())
        cls.inventory = json.loads((SIMULATION / "native-layout-inventory.json").read_text())
        with (SIMULATION / "net-labels/pins.csv").open(newline="") as stream:
            cls.pins = {
                (row["component"], row["pin"], row["net"]) for row in csv.DictReader(stream)
            }

    def test_every_source_and_load_terminal_matches_actual_saved_pad(self):
        for record in list(self.config["sources"].values()) + list(
            self.config["targets"].values()
        ):
            for polarity in ("positive", "negative"):
                endpoint = record[polarity]
                self.assertIn((endpoint["component"], endpoint["pin"], endpoint["net"]), self.pins)
                self.assertTrue(endpoint["native_identity_requires_readback"])

    def test_part_name_hints_remain_traceable_to_unique_saved_component(self):
        parts = self.inventory["boards"][0]["components"]
        for record in list(self.config["sources"].values()) + list(
            self.config["targets"].values()
        ):
            for endpoint in record.values():
                candidates = [
                    component
                    for component in parts
                    if component["reference"] == endpoint["component"]
                    and any(
                        pin["number"] == endpoint["pin"] and pin["net"] == endpoint["net"]
                        for pin in component["pins"]
                    )
                ]
                self.assertEqual(len(candidates), 1)
                self.assertEqual(endpoint["part_name_hint"], candidates[0]["value"])

    def test_source_inventory_provenance_matches(self):
        self.assertEqual(
            self.config["source_inventory_sha256"], self.inventory["source"]["sha256"]
        )

    def test_all_current_allocations_are_positive_finite_and_sum_to_declared_total(self):
        self.assertEqual(
            len({case["id"] for case in self.config["cases"]}), len(self.config["cases"])
        )
        for case in self.config["cases"]:
            currents = [load["current_a"] for load in case["loads"]]
            self.assertTrue(all(math.isfinite(current) and current > 0 for current in currents))
            self.assertAlmostEqual(sum(currents), case["total_current_a"], places=12)
            source = self.config["sources"][case["source_id"]]
            self.assertEqual(source["positive"]["net"], case["rail"])
            for load in case["loads"]:
                target = self.config["targets"][load["target_id"]]
                self.assertEqual(target["positive"]["net"], case["rail"])
                self.assertEqual(target["negative"]["net"], "GND")

    def test_equal_external_cases_cover_exactly_eight_angle_four_tof_two_imu_ports(self):
        expected = {"angle_" + str(number) for number in range(1, 9)}
        expected |= {"tof_" + str(number) for number in range(1, 5)}
        expected |= {"imu_cg", "imu_front"}
        cases = [
            case
            for case in self.config["cases"]
            if case["stimulus_kind"] == "EQUAL_EXTERNAL_CONNECTOR_COPPER_STRESS"
        ]
        self.assertEqual(len(cases), 2)
        for case in cases:
            self.assertEqual({load["target_id"] for load in case["loads"]}, expected)
            self.assertTrue(
                all(
                    abs(load["current_a"] - case["total_current_a"] / 14) < 1e-12
                    for load in case["loads"]
                )
            )

    def test_five_volt_bound_uses_resistor_tolerance_and_does_not_double_count_branches(self):
        case = next(
            case
            for case in self.config["cases"]
            if case["id"] == "5v_captured_healthy_branch_bound"
        )
        loads = {load["target_id"]: load["current_a"] for load in case["loads"]}
        self.assertAlmostEqual(loads["five_volt_led_branch"], 5 / (2200 * 0.99))
        self.assertAlmostEqual(loads["five_volt_feedback_branch"], 5 / (12500 * 0.99))
        self.assertAlmostEqual(case["total_current_a"], 0.002699724517906336)
        self.assertTrue(case["collapsed_branch_models"])
        self.assertTrue(case["must_deactivate_imported_RLC"])

    def test_unrun_characterization_never_claims_real_load_or_temperature(self):
        self.assertFalse(self.config["solver_ran"])
        self.assertFalse(self.config["board_pass"])
        self.assertIsNone(self.config["native_setup_contract"]["temperature_c"])
        self.assertTrue(all(not case["actual_load_claim"] for case in self.config["cases"]))
        self.assertEqual(
            self.config["native_setup_contract"]["radio_frequency_field_status"],
            "NO_RF_FIELD_CLAIM_FROM_DC_CURRENT",
        )
        self.assertEqual(self.config["native_setup_contract"]["place_current_source_type"], 4)
        self.assertEqual(
            self.config["native_setup_contract"]["current_source_type_name"], "csource"
        )
        self.assertGreater(
            self.config["native_setup_contract"]["current_source_parallel_resistance_ohm"], 0
        )


if __name__ == "__main__":
    unittest.main()
