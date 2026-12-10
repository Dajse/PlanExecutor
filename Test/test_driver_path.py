"""Tests de driver por ruta directa (stdlib unittest)."""
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(__file__), '..', 'src')))
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(__file__), '..', 'tools')))

import GenertateCSVv1_PRD as executor
import check_odbc


class DriverPathTests(unittest.TestCase):
    def test_connection_string_accepts_dll_path(self):
        from collections import namedtuple
        token = namedtuple('AccessToken', ['token', 'expires_on'])('tok', 0)
        path = r'C:\Tools\PlanExecutor\portable\drivers\msodbcsql18\Windows\System32\msodbcsql18.dll'
        with patch.dict(os.environ, {'SQL_ODBC_DRIVER': path}):
            conn_str, attrs = executor.build_connection_string('srv', 'db', token)
        self.assertIn('Driver={' + path + '};', conn_str)
        self.assertIn(1256, attrs)

    def test_connection_string_default_unchanged(self):
        from collections import namedtuple
        token = namedtuple('AccessToken', ['token', 'expires_on'])('tok', 0)
        env = {k: v for k, v in os.environ.items() if k != 'SQL_ODBC_DRIVER'}
        with patch.dict(os.environ, env, clear=True):
            conn_str, _ = executor.build_connection_string('srv', 'db', token)
        self.assertIn('Driver={ODBC Driver 18 for SQL Server};', conn_str)

    def test_check_odbc_accepts_existing_dll_path(self):
        with patch.dict(os.environ, {'SQL_ODBC_DRIVER': os.path.abspath(__file__)}):
            self.assertEqual(check_odbc.main(), 0)

    def test_check_odbc_rejects_unknown_driver_name(self):
        with patch.dict(os.environ, {'SQL_ODBC_DRIVER': 'Driver Inexistente XYZ'}), \
             patch.object(check_odbc, 'FALLBACKS', ()):
            self.assertEqual(check_odbc.main(), 1)


if __name__ == '__main__':
    unittest.main()
