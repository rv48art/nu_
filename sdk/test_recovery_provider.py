import unittest
from unittest.mock import patch
from recovery_provider import TPMProvider, startup
class ProviderTests(unittest.TestCase):
    def test_unavailable(self):
        p=TPMProvider()
        with patch.object(p,'available',return_value=False),patch('recovery_provider.subprocess.run') as run:
            with self.assertRaises(RuntimeError): p.seal(b'x'*32)
            run.assert_not_called()
    def test_explicit_tpm(self):
        p=TPMProvider()
        with patch.object(p,'available',return_value=True),patch('recovery_provider.subprocess.run') as run:
            run.return_value.stdout=b'blob'
            self.assertEqual(p.seal(b'x'*32),b'blob')
            self.assertIn('--with-key=tpm2',run.call_args.args[0])
            self.assertEqual(run.call_args.kwargs['input'],b'x'*32)
    def test_bad_unseal(self):
        p=TPMProvider()
        with patch.object(p,'_run',return_value=b'bad'):
            with self.assertRaises(ValueError): p.unseal(b'blob')
    def test_invalid_key(self):
        with self.assertRaises(ValueError): TPMProvider().seal(b'x')
    def test_no_cleanup_on_failure(self):
        class Provider:
            def load(self): raise RuntimeError('unavailable')
        with patch('recovery_provider.cleanup') as clean:
            with self.assertRaises(RuntimeError): startup(Provider(),'/unused')
            clean.assert_not_called()
