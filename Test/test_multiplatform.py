"""Tests multiplataforma (stdlib unittest, sin dependencias del proyecto).

Ejecutar desde la raíz del repo:  python Test/test_multiplatform.py -v
(Los demás archivos de Test/ son sondas manuales heredadas: requieren
dependencias instaladas y no forman una suite discoverable.)
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "src")))

import platform_compat as pc


class TestPythonCommand(unittest.TestCase):
    def test_usa_interprete_actual(self):
        cmd = pc.build_python_command("job.py", "")
        self.assertEqual(cmd[:2], [sys.executable, "job.py"])

    def test_argumentos_string_posix(self):
        cmd = pc.build_python_command("job.py", "--a 1 --b 'x y'", windows=False)
        self.assertEqual(cmd[2:], ["--a", "1", "--b", "x y"])

    def test_argumentos_string_windows(self):
        cmd = pc.build_python_command("job.py", '--a 1 --b "x y"', windows=True)
        self.assertEqual(cmd[2:], ["--a", "1", "--b", "x y"])

    def test_argumentos_lista_passthrough(self):
        cmd = pc.build_python_command("job.py", ["--a", "1"], windows=True)
        self.assertEqual(cmd[2:], ["--a", "1"])


class TestShellCommand(unittest.TestCase):
    def test_bash_posix(self):
        self.assertEqual(
            pc.build_shell_command("bash", "/w/run.sh", "--x 1", windows=False),
            ["bash", "/w/run.sh", "--x", "1"],
        )

    def test_powershell_flags(self):
        self.assertEqual(
            pc.build_shell_command("powershell", r"C:\w\run.ps1", "", windows=True),
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-File", r"C:\w\run.ps1"],
        )

    def test_pwsh_alias(self):
        cmd = pc.build_shell_command("pwsh", "/w/run.ps1", "", windows=True)
        self.assertEqual(cmd[0], "pwsh")
        self.assertIn("-File", cmd)

    def test_cmd_para_bat(self):
        cmd = pc.build_shell_command("bash", r"C:\w\run.bat", "", windows=True)
        self.assertEqual(cmd[:3], ["cmd", "/d", "/c"])

    def test_ps1_con_shell_bash_en_windows(self):
        cmd = pc.build_shell_command("bash", r"C:\w\run.ps1", "", windows=True)
        self.assertEqual(cmd[0], "powershell")
        self.assertIn("-File", cmd)

    def test_ps1_en_posix_sigue_bash(self):
        cmd = pc.build_shell_command("bash", "/w/run.ps1", "", windows=False)
        self.assertEqual(cmd[0], "bash")

    def test_shell_desconocido_posix_fallback_bash(self):
        cmd = pc.build_shell_command("fish", "/w/run.sh", "", windows=False)
        self.assertEqual(cmd[0], "bash")

    def test_shell_desconocido_windows_fallback_cmd(self):
        cmd = pc.build_shell_command("fish", r"C:\w\run.bat", "", windows=True)
        self.assertEqual(cmd[0], "cmd")


class TestOtherPids(unittest.TestCase):
    def test_filtra_propio_y_vacios(self):
        self.assertEqual(pc.other_pids(["10", "20", "", "  ", 20], 20), ["10"])


class TestEnsureUtf8Stdio(unittest.TestCase):
    def test_no_falla_y_devuelve_true(self):
        self.assertTrue(pc.ensure_utf8_stdio())

    def test_consola_cp1252_strict_reporta_unicode_error(self):
        """Reproduce el fallo del usuario: consola cp1252/strict (Windows)
        + log con emoji => el handler reporta UnicodeEncodeError
        (emit() lo traga y lo vuelca a stderr; ver su traceback)."""
        import io
        import logging
        from contextlib import redirect_stderr
        stream = io.TextIOWrapper(io.BytesIO(), encoding='cp1252', errors='strict')
        handler = logging.StreamHandler(stream)
        logger = logging.getLogger('test.cp1252.%s' % id(self))
        logger.setLevel(logging.INFO)
        logger.propagate = False
        logger.addHandler(handler)
        try:
            err = io.StringIO()
            with redirect_stderr(err):
                logger.info('✅ Conexión creada')
            self.assertIn('UnicodeEncodeError', err.getvalue())
        finally:
            logger.removeHandler(handler)
            stream.detach()

    def test_fix_deja_stderr_utf8_y_emoji_pasa(self):
        """Postcondición del fix en subproceso real: tras ensure_utf8_stdio(),
        stderr es UTF-8 y el log con emoji sale sin excepciones."""
        import subprocess
        env = dict(os.environ)
        env.pop('PYTHONUTF8', None)
        env['PYTHONIOENCODING'] = 'cp1252'
        src = os.path.normpath(os.path.join(os.path.dirname(__file__), '..', 'src'))
        code = (
            "import sys; sys.path.insert(0, %r); "
            "import platform_compat; platform_compat.ensure_utf8_stdio(); "
            "assert sys.stderr.encoding.lower().replace('-', '') == 'utf8', sys.stderr.encoding; "
            "import logging; "
            "logging.basicConfig(stream=sys.stderr, force=True, level=logging.INFO); "
            "logging.getLogger().info('✅ Conexión creada'); "
            "print('LISTO')"
        ) % src
        proc = subprocess.run(
            [sys.executable, '-c', code],
            capture_output=True, env=env, timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr.decode('utf-8', 'replace'))
        self.assertIn('✅ Conexión creada'.encode('utf-8'), proc.stderr)
        self.assertIn(b'LISTO', proc.stdout)


if __name__ == "__main__":
    unittest.main()
