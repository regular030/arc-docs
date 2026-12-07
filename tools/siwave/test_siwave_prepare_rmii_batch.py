"""Guard the actual thirteen physical nets, including resistor-side stubs."""

import unittest

import siwave_prepare_rmii_batch as batch
from test_siwave_prepare_pb12_siwizard import FakeDoc


class BatchDoc(FakeDoc):
    def __init__(self):
        super().__init__()
        self.endpoints = {
            net: [(ref, pin, "Actual Part") for ref, pin in sorted(pins)]
            for net, pins in batch.EXPECTED_NET_PINS.items()
        }
        self.flagged = set()

    def ScrNetIsDisjoint(self, net):
        return net in self.flagged


class RmiiBatchTests(unittest.TestCase):
    def test_all_series_resistor_sides_and_bias_pins_are_included(self):
        result = batch.inspect(BatchDoc())
        self.assertEqual(len(result["signal_endpoints"]), 13)
        self.assertEqual(batch.EXPECTED_NET_PINS["ETH_REF_CLK"], {("R21", "2"), ("U1", "35")})
        self.assertEqual(batch.EXPECTED_NET_PINS["$9N2035"], {("R21", "1"), ("U9", "14")})
        self.assertIn(("R28", "1"), batch.EXPECTED_NET_PINS["ETH_MDIO"])

    def test_each_disjoint_physical_stub_is_a_blocker(self):
        doc = BatchDoc()
        for net in batch.EXPECTED_NET_PINS:
            doc.flagged = {net}
            with self.assertRaisesRegex(RuntimeError, "physical net is disjoint"):
                batch.inspect(doc)

    def test_missing_series_side_cannot_be_substituted_with_phy_direct_connection(self):
        doc = BatchDoc()
        doc.endpoints["ETH_RXD0"] = [("U1", "44", "MCU"), ("U9", "8", "PHY")]
        with self.assertRaisesRegex(RuntimeError, "endpoint map"):
            batch.inspect(doc)

    def test_pin128_is_not_valid_for_this_fresh_batch(self):
        doc = BatchDoc()
        doc.endpoints["ETH_TXD0"] = [("U1", "128", "MCU"), ("U9", "17", "PHY")]
        with self.assertRaisesRegex(RuntimeError, "endpoint map"):
            batch.inspect(doc)


if __name__ == "__main__":
    unittest.main()
