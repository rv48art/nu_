import os
import sys
import unittest
from unittest.mock import patch

import nu_os
import credential_guard
import foldervault
import binding


class SDKTests(unittest.TestCase):
    def test_demo(self):
        data = nu_os.read_source(nu_os.DEMO)
        for legacy in (False, True):
            self.assertEqual(nu_os.run(data, legacy=legacy), [16, 3, 4, 0, 1])
        self.assertEqual(len(nu_os.assemble(data, legacy=True)) - len(nu_os.assemble(data)), 5)

    def test_short_form_does_not_ignore_dictionary(self):
        with self.assertRaises(ValueError):
            nu_os.assemble(dict(code=[[0]], constants=[], dictionary='unknown'))

    def test_bound_demo(self):
        raw = nu_os.assemble(nu_os.read_source(nu_os.DEMO))
        self.assertEqual(binding.unpack(binding.pack(raw)), raw)

    def test_denied_vault_access(self):
        with patch.object(sys, 'platform', 'win32'):
            with self.assertRaisesRegex(NotImplementedError, 'Linux'):
                with nu_os.protected_vault('unused', '', '', b'', '', expected_uuid='',
                                           recovery_provider=None, recovery_parent=''):
                    self.fail('unexpected vault access')

    @unittest.skipIf(os.name == 'posix', 'non-POSIX host checks')
    def test_no_lock_fallback(self):
        with self.assertRaises(NotImplementedError):
            with credential_guard.locked('unused'):
                self.fail('unexpected lock fallback')
        for action in (foldervault.seal, foldervault.unlock):
            with self.assertRaises(NotImplementedError):
                action('unused', 'unused', b'')
