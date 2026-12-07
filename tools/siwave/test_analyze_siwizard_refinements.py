"""Small offline tests of comparison guards and explicit diagnostic semantics."""

import unittest

import analyze_siwizard_refinements as analysis


class ComparisonTests(unittest.TestCase):
    def test_nonuniform_interpolation_on_common_grid(self):
        result = analysis.compare_waveforms(
            [0, 0.3, 1], [0, 0.3, 1], [0, 0.1, 0.9, 1], [1, 1.1, 1.9, 2], 0.1
        )
        self.assertAlmostEqual(result["max_abs_difference_v"], 1)
        self.assertAlmostEqual(result["time_uniform_grid_rms_difference_v"], 1)
        self.assertEqual(result["samples"], 11)
        self.assertFalse(result["tolerance_or_acceptance_applied"])

    def test_nonoverlapping_waveforms_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "No common"):
            analysis.compare_waveforms([0, 1], [0, 1], [2, 3], [0, 1])

    def test_only_reviewed_changes_can_compare_as_same_circuit(self):
        q = ".option maxstep=5E-11\n.TRAN 1E-11 4E-07\nVcnct1 n1 "
        q += analysis.native.DRIVER_NODE + " DC 0\n+ model=reviewed pin_name=17"
        p = q.replace(".option maxstep=5E-11", ".option maxstep=1E-10 relref=alllocal")
        p = p.replace(".TRAN 1E-11", ".TRAN 2E-11")
        r = q.replace("Vcnct1", "R_DAMP").replace(" DC 0", " 33")
        values = {"t04p": p, "t04q": q, "t04r": r}
        self.assertTrue(
            analysis.verify_netlist_differences(values)["identical_remaining_netlist_records"]
        )
        for field, altered in [
            ("t04r", r.replace("pin_name=17", "pin_name=18")),
            ("t04p", p + "\nR_EXTRA a b 33"),
        ]:
            changed = dict(values)
            changed[field] = altered
            with self.assertRaises(ValueError):
                analysis.verify_netlist_differences(changed)

    def test_first_edge_thresholds_are_explicit_not_receiver_limits(self):
        time = [41e-9, 42e-9, 43e-9, 44e-9]
        result = analysis.diagnostic_edge(time, [0, 0, 3.3, 3.3], True)
        self.assertAlmostEqual(result["duration_10_90_s"], 0.8e-9)
        self.assertFalse(result["thresholds_are_receiver_specification"])
        with self.assertRaisesRegex(ValueError, "Missing"):
            analysis.diagnostic_edge(time, [0, 0, 0, 0], True)


if __name__ == "__main__":
    unittest.main()
