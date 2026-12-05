"""Tests del auto-entorno del diagnostico (stdlib unittest).

Ejecutar desde la raíz del repo:  python Test/test_diagnose_env.py -v
"""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "tools")))

import diagnose_connect as dc


class TestEnsureDriverLibPath(unittest.TestCase):
    def test_no_relanza_si_ya_esta(self):
        with mock.patch.object(sys, "platform", "darwin"), \
             mock.patch.dict(os.environ, {"DYLD_LIBRARY_PATH": "/opt/homebrew/opt/openssl@3/lib"}), \
             mock.patch.object(os, "execve") as execve:
            self.assertIsNone(dc._ensure_driver_lib_path())
            execve.assert_not_called()

    def test_relanza_con_brew_ssl_si_falta(self):
        with mock.patch.object(sys, "platform", "darwin"), \
             mock.patch.dict(os.environ, {}, clear=False), \
             mock.patch.object(os.path, "isdir", return_value=True), \
             mock.patch.object(os, "execve") as execve:
            os.environ.pop("DYLD_LIBRARY_PATH", None)
            with mock.patch("builtins.print"):
                dc._ensure_driver_lib_path()
            execve.assert_called_once()
            argv = execve.call_args[0][1]
            env = execve.call_args[0][2]
            self.assertEqual(argv[0], sys.executable)
            self.assertIn("/opt/homebrew/opt/openssl@3/lib",
                          env["DYLD_LIBRARY_PATH"].split(":"))

    def test_noop_fuera_de_macos(self):
        with mock.patch.object(sys, "platform", "win32"), \
             mock.patch.object(os, "execve") as execve:
            self.assertIsNone(dc._ensure_driver_lib_path())
            execve.assert_not_called()


if __name__ == "__main__":
    unittest.main()
