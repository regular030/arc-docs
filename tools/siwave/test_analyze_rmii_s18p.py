"""Guard the 18-port parser without requiring NumPy or a native installation."""

import unittest

import analyze_rmii_s18p as audit


def fixture(ports=3, frequencies=(0, 10)):
    lines = ["# HZ S RI R 50"]
    lines += ["! Port[%d] = P%d" % (index, index) for index in range(1, ports + 1)]
    for frequency in frequencies:
        pairs = " ".join("%s 0" % value for value in range(ports * ports))
        lines.append("%s %s" % (frequency, pairs))
    return "\r\n".join(lines)


class ParserTests(unittest.TestCase):
    def test_row_major_and_crlf_port_map(self):
        names, records = audit.parse_touchstone(fixture(), 3)
        self.assertEqual(names, ["P1", "P2", "P3"])
        # S12 precedes S21 for three-plus ports; s2p's special order is not used.
        self.assertEqual(records[0][1 + 2 * (0 * 3 + 1)], 1)
        self.assertEqual(records[0][1 + 2 * (1 * 3 + 0)], 3)

    def test_reject_wrong_dialect(self):
        for changed in ("# MHZ S RI R 50", "# HZ S MA R 50", "# HZ S RI R 100"):
            with self.subTest(changed=changed), self.assertRaises(audit.AuditError):
                audit.parse_touchstone(fixture().replace("# HZ S RI R 50", changed), 3)

    def test_reject_incomplete_or_nonfinite_matrix(self):
        for changed in (fixture().rsplit(" ", 1)[0], fixture().replace("0 0", "nan 0", 1)):
            with self.subTest(changed=changed[:30]), self.assertRaises(audit.AuditError):
                audit.parse_touchstone(changed, 3)

    def test_reject_duplicate_missing_ports(self):
        for changed in (
            fixture().replace("! Port[2] = P2", "! Port[1] = P2"),
            fixture().replace("! Port[2] = P2", "! missing"),
        ):
            with self.assertRaises(audit.AuditError):
                audit.parse_touchstone(changed, 3)

    def test_reject_nonmonotonic_frequency(self):
        for frequencies in ((0, 0), (10, 0), (-1, 0)):
            with self.assertRaises(audit.AuditError):
                audit.parse_touchstone(fixture(frequencies=frequencies), 3)

    def test_native_spice_order(self):
        self.assertEqual(audit.spice_port_order('S1 A B C FQMODEL="ModelTS"'), ["A", "B", "C"])
        with self.assertRaises(audit.AuditError):
            audit.spice_port_order('S1 A B FQMODEL="Other"')

    def test_cfg_count_and_values(self):
        text = "Num_Frequency_Points 3\nCustom_Frequency\n0\n10\n100\nEND"
        self.assertEqual(audit.cfg_frequencies(text), [0, 10, 100])
        with self.assertRaises(audit.AuditError):
            audit.cfg_frequencies(text.replace("Points 3", "Points 4"))


if __name__ == "__main__":
    unittest.main()
