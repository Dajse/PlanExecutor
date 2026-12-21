"""Bateria de deteccion de tipo de consulta (stdlib unittest).

Cubre auto_detect_query_type(), select_query(), _is_select_into() y el
division de read_sql_file(): select, multiselect, mix, non_select,
definition y comandos del sistema con resultados.

Regresion original: 01_Script_Configuracion.sql (SELECT sin punto y coma
seguido de INSERT INTO) se detectaba como non_select porque el chequeo
SELECT...INTO cruzaba el limite entre sentencias.
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(__file__), '..', 'src')))

import GenertateCSVv1_PRD as executor
from GenertateCSVv1_PRD import (
    _is_select_into,
    auto_detect_query_type,
    read_sql_file,
    select_query,
)


def temp_sql(content):
    fd, path = tempfile.mkstemp(suffix='.sql')
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(content)
    return path


class SelectDetectionTests(unittest.TestCase):
    def test_select_simple(self):
        self.assertEqual(auto_detect_query_type('SELECT * FROM t'), 'select')

    def test_select_constante(self):
        self.assertEqual(auto_detect_query_type('SELECT 1'), 'select')

    def test_select_with_nolock(self):
        self.assertEqual(
            auto_detect_query_type('SELECT * FROM Configuracion.Parametro WITH(NOLOCK)'),
            'select')

    def test_select_minusculas(self):
        self.assertEqual(auto_detect_query_type('select * from dbo.t'), 'select')

    def test_select_con_punto_y_coma(self):
        self.assertEqual(auto_detect_query_type('SELECT * FROM t;'), 'select')

    def test_select_con_comentario_linea(self):
        self.assertEqual(
            auto_detect_query_type('-- comentario\nSELECT * FROM t'), 'select')

    def test_select_con_comentario_bloque(self):
        self.assertEqual(
            auto_detect_query_type('/* bloque */ SELECT * FROM t'), 'select')

    def test_select_join_where_order(self):
        self.assertEqual(
            auto_detect_query_type(
                'SELECT a, b FROM x JOIN y ON x.id = y.id WHERE a > 1 ORDER BY b'),
            'select')

    def test_select_top(self):
        self.assertEqual(auto_detect_query_type('SELECT TOP 10 * FROM t'), 'select')

    def test_select_count(self):
        self.assertEqual(auto_detect_query_type('SELECT COUNT(*) FROM t'), 'select')

    def test_cte_una_linea(self):
        # El agrupador por lineas ignoraba las que empiezan con WITH.
        self.assertEqual(
            auto_detect_query_type('WITH cte AS (SELECT a FROM x) SELECT * FROM cte'),
            'select')


class MultiselectDetectionTests(unittest.TestCase):
    def test_dos_select_por_punto_y_coma(self):
        self.assertEqual(
            auto_detect_query_type('SELECT * FROM a; SELECT * FROM b'), 'multiselect')

    def test_dos_select_por_go(self):
        self.assertEqual(
            auto_detect_query_type('SELECT * FROM a\nGO\nSELECT * FROM b'),
            'multiselect')

    def test_dos_select_por_linea_en_blanco(self):
        self.assertEqual(
            auto_detect_query_type('SELECT * FROM a\n\nSELECT * FROM b'),
            'multiselect')

    def test_tres_select(self):
        self.assertEqual(
            auto_detect_query_type('SELECT 1; SELECT 2; SELECT 3'), 'multiselect')

    def test_cte_multilinea_se_exporta_como_multiselect(self):
        # Clasificacion imprecisa pero con salida correcta: el manejador
        # multiselect ejecuta el batch y exporta el result set del CTE.
        self.assertEqual(
            auto_detect_query_type('WITH cte AS (\nSELECT a FROM x\n)\nSELECT * FROM cte'),
            'multiselect')


class MixDetectionTests(unittest.TestCase):
    def test_select_seguido_de_insert_sin_punto_y_coma(self):
        # Caso original del reporte: el SELECT no cierra con ';' y el
        # chequeo SELECT...INTO veia el INTO del INSERT posterior.
        self.assertEqual(
            auto_detect_query_type(
                'SELECT * FROM Configuracion.Parametro WITH(NOLOCK)\n\n'
                'INSERT INTO Configuracion.Parametro (IdParametro) VALUES (6, 5);'),
            'mix')

    def test_archivo_completo_configuracion_es_mix(self):
        path = os.path.join(os.path.dirname(__file__), 'fixtures',
                            'script_configuracion.sql')
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
        self.assertEqual(auto_detect_query_type(content), 'mix')

    def test_insert_antes_de_select(self):
        self.assertEqual(
            auto_detect_query_type(
                'INSERT INTO b (x) VALUES (1); SELECT * FROM a'), 'mix')

    def test_select_mas_update(self):
        self.assertEqual(
            auto_detect_query_type(
                'SELECT * FROM a; UPDATE b SET x = 1 WHERE id = 2'), 'mix')

    def test_select_mas_delete(self):
        self.assertEqual(
            auto_detect_query_type(
                'SELECT * FROM a; DELETE FROM b WHERE id = 1'), 'mix')

    def test_select_mas_exec(self):
        self.assertEqual(
            auto_detect_query_type(
                'SELECT * FROM a; EXEC dbo.P @x = 1'), 'mix')

    def test_varios_select_mas_insert(self):
        self.assertEqual(
            auto_detect_query_type(
                'SELECT * FROM a; SELECT * FROM b; INSERT INTO c VALUES (1)'),
            'mix')

    def test_begin_con_select_se_procesa_como_mix(self):
        # El manejador mix ejecuta el bloque y exporta el result set.
        self.assertEqual(
            auto_detect_query_type('BEGIN\nSELECT * FROM t\nEND'), 'mix')


class NonSelectDetectionTests(unittest.TestCase):
    def test_insert(self):
        self.assertEqual(
            auto_detect_query_type('INSERT INTO t (a) VALUES (1)'), 'non_select')

    def test_update(self):
        self.assertEqual(
            auto_detect_query_type('UPDATE t SET a = 1 WHERE id = 2'), 'non_select')

    def test_delete(self):
        self.assertEqual(
            auto_detect_query_type('DELETE FROM t WHERE id = 1'), 'non_select')

    def test_create(self):
        self.assertEqual(
            auto_detect_query_type('CREATE TABLE t (a INT)'), 'non_select')

    def test_drop(self):
        self.assertEqual(auto_detect_query_type('DROP TABLE t'), 'non_select')

    def test_alter(self):
        self.assertEqual(
            auto_detect_query_type('ALTER TABLE t ADD c INT'), 'non_select')

    def test_truncate(self):
        self.assertEqual(auto_detect_query_type('TRUNCATE TABLE t'), 'non_select')

    def test_exec(self):
        self.assertEqual(
            auto_detect_query_type('EXEC dbo.MiProc @a = 1'), 'non_select')

    def test_merge(self):
        self.assertEqual(
            auto_detect_query_type(
                'MERGE t USING s ON t.id = s.id '
                'WHEN MATCHED THEN UPDATE SET a = 1;'),
            'non_select')

    def test_declare_y_set(self):
        self.assertEqual(
            auto_detect_query_type('DECLARE @x INT; SET @x = 1'), 'non_select')

    def test_set(self):
        self.assertEqual(auto_detect_query_type('SET NOCOUNT ON'), 'non_select')

    def test_use(self):
        self.assertEqual(auto_detect_query_type('USE MiBase'), 'non_select')

    def test_begin_solo_dml(self):
        self.assertEqual(
            auto_detect_query_type('BEGIN\nINSERT INTO t VALUES (1)\nEND'),
            'non_select')

    def test_if_exists_predicado(self):
        self.assertEqual(
            auto_detect_query_type('IF EXISTS (SELECT 1 FROM t) PRINT 1'),
            'non_select')

    def test_print(self):
        self.assertEqual(auto_detect_query_type('PRINT 1'), 'non_select')

    def test_select_asignacion_variable(self):
        self.assertEqual(
            auto_detect_query_type('SELECT @var = MAX(a) FROM t'), 'non_select')

    def test_insert_select(self):
        self.assertEqual(
            auto_detect_query_type('INSERT INTO t (a) SELECT a FROM s'),
            'non_select')


class SelectIntoDetectionTests(unittest.TestCase):
    def test_select_into_temp(self):
        self.assertEqual(
            auto_detect_query_type('SELECT * INTO #tmp FROM dbo.T1'), 'non_select')

    def test_select_into_tabla(self):
        self.assertEqual(
            auto_detect_query_type(
                'SELECT a, b INTO dbo.Nueva FROM dbo.Vieja WHERE a > 1'),
            'non_select')

    def test_select_into_multilinea_misma_sentencia(self):
        self.assertEqual(
            auto_detect_query_type(
                'SELECT a,\n b INTO #t\nFROM x JOIN y ON x.id = y.id'),
            'non_select')

    def test_select_into_real_da_true_en_helper(self):
        self.assertTrue(_is_select_into('SELECT * INTO #tmp FROM dbo.T1'))

    def test_select_seguido_de_insert_da_false_en_helper(self):
        self.assertFalse(
            _is_select_into(
                'SELECT * FROM t WITH(NOLOCK)\n\nINSERT INTO u (a) VALUES (1)'))

    def test_into_variable_tabla_da_false_en_helper(self):
        # La guarda (?!@) excluye INTO @var.
        self.assertFalse(_is_select_into('SELECT * INTO @var FROM t'))

    def test_insert_no_es_select_into(self):
        self.assertFalse(_is_select_into('INSERT INTO t (a) VALUES (1)'))


class DefinitionDetectionTests(unittest.TestCase):
    def test_sys_sql_modules(self):
        self.assertEqual(
            auto_detect_query_type(
                "SELECT definition FROM sys.sql_modules "
                "WHERE object_id = OBJECT_ID('dbo.P')"),
            'definition')

    def test_information_schema_routines(self):
        self.assertEqual(
            auto_detect_query_type('SELECT * FROM INFORMATION_SCHEMA.ROUTINES'),
            'definition')

    def test_sys_procedures(self):
        self.assertEqual(
            auto_detect_query_type('SELECT * FROM sys.procedures'), 'definition')

    def test_object_id_con_select(self):
        self.assertEqual(
            auto_detect_query_type(
                "IF OBJECT_ID('dbo.P', 'P') IS NOT NULL "
                "SELECT definition FROM sys.sql_modules "
                "WHERE object_id = OBJECT_ID('dbo.P')"),
            'definition')


class SystemCommandsDetectionTests(unittest.TestCase):
    def test_sp_help_solo_exporta(self):
        # Un SP_HELP solo se perdia igual que el caso reportado: el
        # agrupador por lineas descartaba las que empiezan con SP_.
        self.assertEqual(
            auto_detect_query_type("SP_HELP 'dbo.MiTabla'"), 'select')

    def test_sp_tables(self):
        self.assertEqual(auto_detect_query_type('SP_TABLES'), 'select')

    def test_sp_columns(self):
        self.assertEqual(
            auto_detect_query_type("SP_COLUMNS 'dbo.T'"), 'select')

    def test_dbcc(self):
        self.assertEqual(auto_detect_query_type('DBCC CHECKDB'), 'select')


class SelectQueryMappingTests(unittest.TestCase):
    def test_true_fuerza_select(self):
        self.assertEqual(select_query('true', 'INSERT INTO t VALUES (1)'), 'select')

    def test_false_se_mantiene(self):
        self.assertEqual(select_query('false', 'SELECT * FROM t'), 'false')

    def test_definition_se_mantiene(self):
        self.assertEqual(
            select_query('definition', 'SELECT * FROM t'), 'definition')

    def test_multiselect_se_mantiene(self):
        self.assertEqual(
            select_query('multiselect', 'SELECT * FROM t'), 'multiselect')

    def test_mix_se_mantiene(self):
        self.assertEqual(select_query('mix', 'SELECT * FROM t'), 'mix')

    def test_auto_detecta_select(self):
        self.assertEqual(select_query('auto', 'SELECT * FROM t'), 'select')

    def test_auto_detecta_non_select(self):
        self.assertEqual(
            select_query('auto', 'INSERT INTO t VALUES (1)'), 'non_select')

    def test_none_detecta_select(self):
        self.assertEqual(select_query(None, 'SELECT * FROM t'), 'select')


class ReadSqlFileTests(unittest.TestCase):
    def test_go_divide_en_batches(self):
        path = temp_sql('SELECT 1\nGO\nSELECT 2\nGO\nSELECT 3')
        try:
            batches = read_sql_file(path, True)
        finally:
            os.remove(path)
        self.assertEqual(len(batches), 3)
        self.assertTrue(batches[0][0].startswith('SELECT 1'))

    def test_punto_y_coma_divide(self):
        path = temp_sql('SELECT 1; SELECT 2;')
        try:
            queries = read_sql_file(path, True)
        finally:
            os.remove(path)
        self.assertEqual(len(queries), 2)

    def test_sin_split_retorna_todo_como_uno(self):
        path = temp_sql('SELECT * FROM a; SELECT * FROM b;')
        try:
            queries = read_sql_file(path, False)
        finally:
            os.remove(path)
        self.assertEqual(len(queries), 1)
        self.assertIn('SELECT * FROM a', queries[0][0])
        self.assertIn('SELECT * FROM b', queries[0][0])


if __name__ == '__main__':
    unittest.main()
