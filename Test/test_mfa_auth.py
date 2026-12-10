"""Tests de la cadena de autenticación MFA de get_database_token (stdlib unittest)."""
import os
import sys
import unittest
from collections import namedtuple
from unittest.mock import patch

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(__file__), '..', 'src')))

import GenertateCSVv1_PRD as executor

FakeToken = namedtuple('AccessToken', ['token', 'expires_on'])


class GetDatabaseTokenTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {}, clear=False)
        self.env.start()
        os.environ.pop('PLANEXECUTOR_AUTH', None)
        os.environ.pop('PLANEXECUTOR_TENANT_ID', None)

    def tearDown(self):
        self.env.stop()

    def test_cli_mode_uses_only_az_cli(self):
        with patch.object(executor, '_token_from_az_cli',
                          return_value=FakeToken('cli-token', 0)) as cli, \
             patch.object(executor, '_token_from_browser') as browser, \
             patch.object(executor, '_token_from_device_code') as device:
            token = executor.get_database_token(auth_mode='cli')
        self.assertEqual(token[0], 'cli-token')
        cli.assert_called_once_with()
        browser.assert_not_called()
        device.assert_not_called()

    def test_auto_falls_back_from_cli_to_browser_mfa(self):
        with patch.object(executor, '_token_from_az_cli',
                          side_effect=Exception('sin sesion az')) as cli, \
             patch.object(executor, '_token_from_browser',
                          return_value=FakeToken('mfa-token', 0)) as browser, \
             patch.object(executor, '_token_from_device_code') as device:
            token = executor.get_database_token()
        self.assertEqual(token.token, 'mfa-token')
        cli.assert_called_once_with()
        browser.assert_called_once_with(None)
        device.assert_not_called()

    def test_auto_falls_back_to_device_code_when_browser_fails(self):
        with patch.object(executor, '_token_from_az_cli',
                          side_effect=Exception('sin az')), \
             patch.object(executor, '_token_from_browser',
                          side_effect=Exception('sin navegador')), \
             patch.object(executor, '_token_from_device_code',
                          return_value=FakeToken('device-token', 0)) as device:
            token = executor.get_database_token()
        self.assertEqual(token[0], 'device-token')
        device.assert_called_once_with(None)

    def test_all_methods_failing_raises_with_detail(self):
        with patch.object(executor, '_token_from_az_cli',
                          side_effect=Exception('fallo cli')), \
             patch.object(executor, '_token_from_browser',
                          side_effect=Exception('fallo browser')), \
             patch.object(executor, '_token_from_device_code',
                          side_effect=Exception('fallo device')):
            with self.assertRaises(Exception) as ctx:
                executor.get_database_token()
        message = str(ctx.exception)
        self.assertIn('fallo cli', message)
        self.assertIn('fallo browser', message)
        self.assertIn('fallo device', message)

    def test_invalid_mode_raises_value_error(self):
        with self.assertRaises(ValueError):
            executor.get_database_token(auth_mode='huella-digital')

    def test_env_var_pins_browser_only(self):
        os.environ['PLANEXECUTOR_AUTH'] = 'browser'
        with patch.object(executor, '_token_from_az_cli') as cli, \
             patch.object(executor, '_token_from_browser',
                          return_value=FakeToken('mfa-token', 0)) as browser, \
             patch.object(executor, '_token_from_device_code') as device:
            token = executor.get_database_token()
        self.assertEqual(token[0], 'mfa-token')
        cli.assert_not_called()
        device.assert_not_called()
        browser.assert_called_once_with(None)

    def test_tenant_id_reaches_interactive_methods(self):
        os.environ['PLANEXECUTOR_TENANT_ID'] = 'tenant-123'
        with patch.object(executor, '_token_from_az_cli',
                          side_effect=Exception('sin az')), \
             patch.object(executor, '_token_from_browser',
                          return_value=FakeToken('mfa-token', 0)) as browser:
            executor.get_database_token()
        browser.assert_called_once_with('tenant-123')


class PersistentCacheTests(unittest.TestCase):
    def test_browser_uses_persistent_cache_and_tenant(self):
        with patch.object(executor, 'InteractiveBrowserCredential') as cred_cls:
            cred_cls.return_value.get_token.return_value = FakeToken('tok', 0)
            token = executor._token_from_browser('tenant-123')
        self.assertEqual(token[0], 'tok')
        _, kwargs = cred_cls.call_args
        self.assertEqual(kwargs.get('tenant_id'), 'tenant-123')
        self.assertIn('cache_persistence_options', kwargs)

    def test_device_uses_persistent_cache_and_tenant(self):
        with patch.object(executor, 'DeviceCodeCredential') as cred_cls:
            cred_cls.return_value.get_token.return_value = FakeToken('tok', 0)
            token = executor._token_from_device_code('tenant-123')
        self.assertEqual(token[0], 'tok')
        _, kwargs = cred_cls.call_args
        self.assertEqual(kwargs.get('tenant_id'), 'tenant-123')
        self.assertIn('cache_persistence_options', kwargs)

    def test_cache_falls_back_without_msal_extensions(self):
        import sys
        with patch.dict(sys.modules, {'msal_extensions': None}):
            self.assertIsNone(executor._token_cache_options())
            kwargs = executor._interactive_credential_kwargs('tenant-123')
        self.assertEqual(kwargs, {'tenant_id': 'tenant-123'})


if __name__ == '__main__':
    unittest.main()
