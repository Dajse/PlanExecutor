"""Tests de derivación del nombre de archivo de export (stdlib unittest)."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(__file__), '..', 'src')))

import GenertateCSVv1_PRD as executor


class ExportNamingTests(unittest.TestCase):
    def _export(self, query, file_out_name=''):
        tmp = tempfile.mkdtemp()
        try:
            name = executor._process_select_export(
                [('a',)], ['c'], 'select1.sql', query, file_out_name, tmp)
            files = os.listdir(tmp)
            return name, files
        finally:
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)

    def test_minusculas_con_from_deriva_tabla(self):
        name, files = self._export('select * from analisis.account')
        self.assertEqual(name, 'select1-ANALISIS.ACCOUNT')
        self.assertTrue(any(f.startswith('select1-ANALISIS.ACCOUNT') for f in files))

    def test_mayusculas_con_from_deriva_tabla(self):
        name, _ = self._export('SELECT * FROM analisis.account')
        self.assertEqual(name, 'select1-ANALISIS.ACCOUNT')

    def test_mixto_con_from_deriva_tabla(self):
        name, _ = self._export('Select * From dbo.T1')
        self.assertEqual(name, 'select1-DBO.T1')

    def test_exec_deriva_nombre(self):
        name, _ = self._export("EXEC sp_helpindex 'mitabla'")
        self.assertEqual(name, 'select1-sp_helpindex-mitabla')

    def test_sin_from_ni_exec_usa_default_en_vez_de_fallar(self):
        # Antes: ValueError FATAL que forzaba el loop de reintentos del menú.
        name, files = self._export('SELECT 1')
        self.assertEqual(name, 'select1-query')
        self.assertTrue(any(f.startswith('select1-query') for f in files))

    def test_nombre_explicito_se_respeta(self):
        name, _ = self._export('select * from t', file_out_name='MiNombre')
        self.assertEqual(name, 'MiNombre')


if __name__ == '__main__':
    unittest.main()
