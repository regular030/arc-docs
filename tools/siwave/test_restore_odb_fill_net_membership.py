import unittest
from decimal import Decimal
from unittest.mock import patch

import restore_odb_fill_net_membership as restore


class RestoreTests(unittest.TestCase):
    def test_quantization_does_not_snap_or_accept_larger_changes(self):
        source = [(Decimal('1'), Decimal('2'))]
        accepted = [(Decimal('1.000000118'), Decimal('2'))]
        self.assertEqual(restore.compare_points(source, accepted)
                         ['maximum_coordinate_difference_mm'], '1.18E-7')
        self.assertEqual(accepted[0][0], Decimal('1.000000118'))
        with self.assertRaisesRegex(ValueError, 'quantization'):
            restore.compare_points(source, [(Decimal('1.00000128'), Decimal('2'))])

    def test_point_count_and_holes_are_not_silently_dropped(self):
        with self.assertRaisesRegex(ValueError, 'count'):
            restore.compare_points([(Decimal(1), Decimal(2))], [])
        with self.assertRaisesRegex(ValueError, 'rings'):
            restore.surface_points(['S P 0', 'OB 0 0 I', 'OB 1 1 H', 'OE', 'SE'])

    def test_net_rewrite_is_scoped_before_the_next_net(self):
        original = b'LYR top_layer\nNET LV_RUN_RAW\nSNT TRC\nNET GND\nSNT TRC\n'
        result = restore.rewrite_eda(original, 3)
        inserted = b'SNT PLN S C 0\nFID C 3 0\nFID C 3 1\nFID C 3 2\n'
        self.assertEqual(result.replace(inserted, b''), original)
        self.assertIn(inserted+b'NET GND\n', result)
        with self.assertRaisesRegex(ValueError, 'missing or ambiguous'):
            restore.rewrite_eda(b'NET OTHER\n', 3)

    def test_changed_source_is_rejected_before_creating_outputs(self):
        with patch.object(restore, 'digest', return_value='wrong'):
            with self.assertRaisesRegex(ValueError, 'hash'):
                restore.main()

    def test_already_owned_feature_is_rejected_before_cad_read(self):
        data = {restore.EDA: ('LYR '+' '.join(restore.CU)+
                             '\nNET GND\nSNT PLN S C 0\nFID C 0 0\n').encode()}
        for layer in restore.CU:
            data['job/steps/pcb/layers/'+layer+'/features'] = b''
        data['job/steps/pcb/layers/top_layer/features'] = b'S P 0\nS P 1\nS P 2\n'
        with patch.object(restore.inventory, '_sqlite_streams') as reader:
            with self.assertRaisesRegex(ValueError, 'orphan'):
                restore.qualify(data, restore.CAD)
            reader.assert_not_called()


if __name__ == '__main__':
    unittest.main()
