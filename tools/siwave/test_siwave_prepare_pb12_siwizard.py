"""Read-only preflight fixtures; no SIwave or solver is launched."""

import unittest

import siwave_prepare_pb12_siwizard as helper


class FakeDoc:
    def __init__(self):
        self.endpoints = {
            "ETH_TXD0": [("U1", "73", "STM32H723ZGT6"), ("U9", "17", "LAN8742AI-CZ-TR")],
            "ETH_TXD1": [("U1", "74", "STM32H723ZGT6"), ("U9", "18", "LAN8742AI-CZ-TR")],
        }
        self.active = []
        self.disjoint = False

    def ScrGetNetNameList(self):
        base = ["DUMMY", "LOGIC_3V3", "ETH_3V3A", "GND"] + list(self.endpoints) + helper.MDI_NETS
        return base + ["OTHER_" + str(i) for i in range(209 - len(base))]

    def ScrGetLayerNameList(self):
        return [x[0] for x in helper.STACKUP]

    def ScrGetLayerThickness(self, name):
        return next(x[1] for x in helper.STACKUP if x[0] == name)

    def ScrGetLayerMaterial(self, name):
        return "Original Material"

    def ScrGetMetalLayerFillerMaterial(self, name):
        return "Original Fill"

    def ScrGetLayoutLengthUnit(self):
        return "mm"

    def ScrGetPinsOnNet(self, net, part, reference, pins, parts, refs):
        for ref, pin, name in self.endpoints[net]:
            refs.append(ref)
            pins.append(pin)
            parts.append(name)
        return True

    def ScrNetIsDisjoint(self, net):
        return self.disjoint if net == "ETH_TXD0" else False

    def ScrGetActiveComponentList(self, kind):
        if kind == "RLC":
            return ["Imported R" + str(i) for i in range(192)]
        return self.active if kind == "Current Sources" else []

    def ScrGetPwrGndNetNameList(self):
        return ["LOGIC_3V3", "ETH_3V3A", "GND"]


class Pb12Tests(unittest.TestCase):
    def test_exact_new_endpoints_and_mdi_readiness_are_recorded(self):
        record = helper.inspect(FakeDoc())
        self.assertEqual(record["tx_endpoints"]["ETH_TXD0"][0]["pin"], "73")
        self.assertEqual(len(record["mdi_native_disjoint_flags"]), 8)
        self.assertEqual(len(record["active_circuit_elements"]["RLC"]), 192)

    def test_old_pin128_or_extra_endpoint_is_rejected(self):
        for rows in [
            [("U1", "128", "STM32"), ("U9", "17", "LAN")],
            [("U1", "73", "STM32"), ("U9", "17", "LAN"), ("J1", "1", "Header")],
        ]:
            doc = FakeDoc()
            doc.endpoints["ETH_TXD0"] = rows
            with self.assertRaisesRegex(RuntimeError, "endpoint map"):
                helper.inspect(doc)

    def test_disjoint_or_pi_model_source_is_rejected(self):
        doc = FakeDoc()
        doc.disjoint = True
        with self.assertRaisesRegex(RuntimeError, "disjoint"):
            helper.inspect(doc)
        doc.disjoint = False
        doc.active = ["OLD_PI_LOAD"]
        with self.assertRaisesRegex(RuntimeError, "active circuit"):
            helper.inspect(doc)

    def test_native_boolean_contract_rejects_other_codes(self):
        self.assertTrue(helper.boolean(1))
        self.assertFalse(helper.boolean(0))
        for value in [2, "True", None]:
            with self.assertRaises(RuntimeError):
                helper.boolean(value)

    def test_changed_passive_count_or_layer_thickness_is_rejected(self):
        class MissingPassive(FakeDoc):
            def ScrGetActiveComponentList(self, kind):
                rows = super().ScrGetActiveComponentList(kind)
                return rows[:-1] if kind == "RLC" else rows

        class WrongLayer(FakeDoc):
            def ScrGetLayerThickness(self, name):
                return 35.0012 if name == "top_layer" else super().ScrGetLayerThickness(name)

        with self.assertRaisesRegex(RuntimeError, "192"):
            helper.inspect(MissingPassive())
        with self.assertRaisesRegex(RuntimeError, "thickness"):
            helper.inspect(WrongLayer())


if __name__ == "__main__":
    unittest.main()
