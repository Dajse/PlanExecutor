import csv
import os
import struct
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(__file__), '..', 'src')))

import GenertateCSVv1_PRD as executor


class DatetimeoffsetTests(unittest.TestCase):
    def test_converter_preserves_offset_and_seven_fractional_digits(self):
        cases = [
            (0, 0, 0, '0000000 +00:00'),
            (5, 30, 123456700, '1234567 +05:30'),
            (-5, -30, 999999900, '9999999 -05:30'),
            (0, -30, 100, '0000001 -00:30'),
            (0, 45, 100000000, '1000000 +00:45'),
            (14, 0, 0, '0000000 +14:00'),
            (-14, 0, 0, '0000000 -14:00'),
        ]
        for hours, minutes, fraction, expected in cases:
            with self.subTest(offset=(hours, minutes), fraction=fraction):
                raw = struct.pack(
                    '=h5HI2h', 2026, 11, 5, 11, 39, 59,
                    fraction, hours, minutes,
                )
                self.assertEqual(
                    executor.convert_datetimeoffset(raw),
                    f'2026-11-05 11:39:59.{expected}',
                )

    def test_invalid_binary_data_is_not_silently_accepted(self):
        with self.assertRaises(struct.error):
            executor.convert_datetimeoffset(b'invalid')

    def test_converter_registered_for_every_connection_strategy(self):
        for strategy in ('utf-8', 'latin-1', 'permissive'):
            with self.subTest(strategy=strategy):
                conn = Mock()
                with patch.object(executor, 'build_connection_string', return_value=('dsn', {})), \
                        patch.object(executor.pyodbc, 'connect', return_value=conn):
                    result, encoding = executor.create_connection_with_encoding(
                        'server', 'database', 'token', strategy,
                    )
                self.assertIs(result, conn)
                self.assertEqual(encoding, strategy)
                conn.add_output_converter.assert_any_call(
                    -155, executor.convert_datetimeoffset,
                )
                conn.setencoding.assert_not_called()
                self.assertTrue(conn.autocommit)

    def test_converter_registration_failure_is_propagated(self):
        conn = Mock()
        conn.add_output_converter.side_effect = RuntimeError('registration failed')
        with patch.object(executor, 'build_connection_string', return_value=('dsn', {})), \
                patch.object(executor.pyodbc, 'connect', return_value=conn):
            with self.assertRaisesRegex(RuntimeError, 'registration failed'):
                executor.create_connection_with_encoding('server', 'database', 'token')

    def test_select_export_preserves_datetimeoffset_null_and_other_columns(self):
        raw = struct.pack(
            '=h5HI2h', 2026, 11, 5, 11, 39, 59, 123456700, -5, 0,
        )
        value = executor.convert_datetimeoffset(raw)
        cursor = Mock()
        cursor.description = [('policy_id',), ('creation_date',), ('label',)]
        cursor.fetchall.return_value = [
            (1, value, 'original'),
            (2, None, 'unchanged'),
        ]
        with tempfile.TemporaryDirectory() as result_dir:
            executor.handle_select_query_with_retry(
                cursor, 'verify.sql', 'SELECT * FROM esquema_ejemplo.policy',
                'policies', result_dir,
            )
            files = os.listdir(result_dir)
            self.assertEqual(len(files), 1)
            with open(os.path.join(result_dir, files[0]), encoding='utf-8', newline='') as output:
                rows = list(csv.reader(output))
        self.assertEqual(rows, [
            ['policy_id', 'creation_date', 'label'],
            ['1', '2026-11-05 11:39:59.1234567 -05:00', 'original'],
            ['2', '', 'unchanged'],
        ])
        cursor.execute.assert_not_called()


if __name__ == '__main__':
    unittest.main()
