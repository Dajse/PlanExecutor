"""Tests del preload OpenSSL (stdlib unittest, sin dependencias del proyecto).

Ejecutar desde la raíz del repo:  python Test/test_ssl_preload.py -v
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "src")))

import ssl_preload as sp


class TestEnsureDriverSsl(unittest.TestCase):
    def setUp(self):
        sp._RESULT = None  # evita que el cache por proceso contamine tests

    def tearDown(self):
        sp._RESULT = None

    def test_retorna_bool(self):
        self.assertIsInstance(sp.ensure_driver_ssl(), bool)

    def test_cache_consistente(self):
        primero = sp.ensure_driver_ssl()
        self.assertEqual(sp.ensure_driver_ssl(), primero)
        self.assertIsNotNone(sp._RESULT)

    def test_sin_candidatos_falla(self):
        self.assertFalse(sp.ensure_driver_ssl(candidates=[]))

    def test_candidatos_inexistentes_fallan(self):
        self.assertFalse(sp.ensure_driver_ssl(
            candidates=["/no/existe/libcrypto.3.dylib", "/no/existe/libssl.3.dylib"]))


if __name__ == "__main__":
    unittest.main()
