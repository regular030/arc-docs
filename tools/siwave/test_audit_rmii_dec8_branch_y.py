"""Public analytic fixtures for the read-only branch-admittance diagnostic."""

import unittest

import audit_rmii_dec8_branch_y as branch
import audit_rmii_dec8_dc_resistance as dc


class BranchAdmittanceTests(unittest.TestCase):
    def test_nine_floating_series_branches_recover_resistances_without_ground(self):
        names = [node for pair in dc.PAIRS for node in dc.nodes(pair)]
        scattering = [[0j] * 18 for _ in range(18)]
        for index, pair in enumerate(dc.PAIRS):
            resistance = pair[6]
            diagonal = resistance / (resistance + 100)
            transmission = 100 / (resistance + 100)
            first, second = 2 * index, 2 * index + 1
            scattering[first][first] = scattering[second][second] = diagonal
            scattering[first][second] = scattering[second][first] = transmission

        admittance, checks = branch.branch_matrix(scattering, dc.solve_with_nullspace)
        rows = branch.path_rows(dc.__dict__, names, admittance)

        self.assertEqual(checks["rank_i_plus_s"], 18)
        self.assertLess(checks["inverse_left_max_residual"], 1e-12)
        self.assertLess(checks["inverse_right_max_residual"], 1e-12)
        self.assertEqual(len(rows), 9)
        for row in rows:
            self.assertTrue(row["negative_real_resistive_coupling"])
            self.assertAlmostEqual(
                row["coupling_resistance_ohm"], row["nominal_component_ohm"], delta=1e-10
            )
            self.assertEqual(row["mac_other_offdiagonal_abs_sum_siemens"], 0)

    def test_parallel_ground_shunts_do_not_turn_branch_r_into_effective_r(self):
        # A 68-ohm link with a 100-ohm shunt at each end has an alternative
        # 200-ohm path through ground. Its branch stays 68; terminal R is 68||200.
        common_y = 1 / 100
        differential_y = common_y + 2 / 68
        common_s = (1 - 50 * common_y) / (1 + 50 * common_y)
        differential_s = (1 - 50 * differential_y) / (1 + 50 * differential_y)
        diagonal = (common_s + differential_s) / 2
        transmission = (common_s - differential_s) / 2
        scattering = [[diagonal, transmission], [transmission, diagonal]]

        admittance, _ = branch.branch_matrix(scattering, dc.solve_with_nullspace)
        self.assertAlmostEqual(-1 / admittance[0][1], 68, delta=1e-10)
        effective_r = dc.resistance(scattering, 0, 1)[0]
        self.assertAlmostEqual(effective_r, 1 / (1 / 68 + 1 / 200), delta=1e-10)
        self.assertGreater(abs(effective_r - 68), 10)

    def test_singular_i_plus_s_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "I\\+S|DC solution"):
            branch.branch_matrix([[-1.0, 0], [0, -1.0]], dc.solve_with_nullspace)


if __name__ == "__main__":
    unittest.main()
