"""Tests de la sonda de conexión test_connection (stdlib unittest, con mocks).

Ejecutar desde la raíz del repo:  python Test/test_connection_probe.py -v
No requiere credenciales ni servidor real: token, cadena y pyodbc van con mocks.
"""
import os
import sys
import unittest
from collections import namedtuple
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(__file__), '..', 'src')))

import GenertateCSVv1_PRD as executor

FakeToken = namedtuple('AccessToken', ['token', 'expires_on'])


def _fake_cursor(version='Microsoft SQL Server 2022', prueba='ok'):
    cur = MagicMock()
    cur.fetchone.side_effect = [(version,), (prueba,)]
    return cur


def _fake_conn(cursor):
    conn = MagicMock()
    conn.cursor.return_value = cursor
    return conn


class TestConnectionTests(unittest.TestCase):
    def test_exito_retorna_version_y_ok(self):
        with patch.object(executor, 'get_database_token',
                          return_value=FakeToken('tok', 0)) as tok, \
             patch.object(executor, 'build_connection_string',
                          return_value=('CONN', {1256: b'x'})) as bcs, \
             patch.object(executor, 'pyodbc') as mock_odbc:
            mock_odbc.connect.return_value = _fake_conn(_fake_cursor())
            res = executor.test_connection('srv.database.windows.net', 'mydb')
        self.assertEqual(res['server'], 'srv.database.windows.net')
        self.assertEqual(res['database'], 'mydb')
        self.assertIn('SQL Server', res['version'])
        self.assertEqual(res['prueba'], 'ok')
        tok.assert_called_once_with(auth_mode=None, tenant_id=None)
        bcs.assert_called_once()
        mock_odbc.connect.assert_called_once_with('CONN', attrs_before={1256: b'x'}, timeout=15)

    def test_error_del_driver_se_propaga_con_detalle(self):
        with patch.object(executor, 'get_database_token',
                          return_value=FakeToken('tok', 0)), \
             patch.object(executor, 'build_connection_string',
                          return_value=('CONN', {})), \
             patch.object(executor, 'pyodbc') as mock_odbc:
            mock_odbc.connect.side_effect = Exception(
                "(40532) Cannot open server 'srv' requested by the login")
            with self.assertRaises(Exception) as ctx:
                executor.test_connection('srv', 'db')
        self.assertIn('40532', str(ctx.exception))

    def test_error_de_token_se_propaga(self):
        with patch.object(executor, 'get_database_token',
                          side_effect=Exception('sin sesion az')):
            with self.assertRaises(Exception) as ctx:
                executor.test_connection('srv', 'db')
        self.assertIn('sin sesion az', str(ctx.exception))

    def test_az_cli_colgado_da_mensaje_claro(self):
        import subprocess as _sp
        with patch('shutil.which', return_value='/usr/bin/az'), \
             patch('subprocess.run',
                   side_effect=_sp.TimeoutExpired('az', 60)):
            with self.assertRaises(Exception) as ctx:
                executor._token_from_az_cli()
        self.assertIn('60', str(ctx.exception))

    def test_cierra_la_conexion_tras_error_en_query(self):
        conn = _fake_conn(_fake_cursor())
        conn.cursor.return_value.execute.side_effect = Exception('query rota')
        with patch.object(executor, 'get_database_token',
                          return_value=FakeToken('tok', 0)), \
             patch.object(executor, 'build_connection_string',
                          return_value=('CONN', {})), \
             patch.object(executor, 'pyodbc') as mock_odbc:
            mock_odbc.connect.return_value = conn
            with self.assertRaises(Exception):
                executor.test_connection('srv', 'db')
        conn.close.assert_called_once_with()


if __name__ == '__main__':
    unittest.main()
