import unittest,tempfile,os
from pathlib import Path
from unittest.mock import Mock,patch
from recovery_tpm_store import provision,StoredTPMProvider,recover,NAME
class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name); self.p=Mock(); self.p.seal.return_value=b'blob'; self.p.unseal.return_value=b'k'*32
    def test_roundtrip(self):
        provision(self.path,b'k'*32,self.p)
        self.assertEqual(StoredTPMProvider(self.path,self.p).load(),b'k'*32)
    def test_no_overwrite(self):
        provision(self.path,b'k'*32,self.p)
        with self.assertRaises(FileExistsError): provision(self.path,b'k'*32,self.p)
    def test_bad_verification(self):
        self.p.unseal.return_value=b'x'*32
        with self.assertRaises(ValueError): provision(self.path,b'k'*32,self.p)
        self.assertFalse((self.path/NAME).exists())
    def test_permissions(self):
        provision(self.path,b'k'*32,self.p); os.chmod(self.path/NAME,0o644)
        with self.assertRaises(PermissionError): StoredTPMProvider(self.path,self.p).load()
    def test_symlink(self):
        (self.path/NAME).symlink_to('/dev/null')
        with self.assertRaises(OSError): StoredTPMProvider(self.path,self.p).load()
    def test_no_cleanup_on_failure(self):
        provision(self.path,b'k'*32,self.p); parent=self.path/'parent'; parent.mkdir(mode=0o700)
        self.p.unseal.side_effect=RuntimeError('TPM unavailable')
        with patch('recovery_provider.cleanup') as clean:
            with self.assertRaises(RuntimeError): recover(self.path,parent,self.p)
            clean.assert_not_called()
    def test_failed_sync_no_publication(self):
        with patch('recovery_tpm_store.os.fsync',side_effect=OSError('disk failure')):
            with self.assertRaises(OSError): provision(self.path,b'k'*32,self.p)
        self.assertEqual(list(self.path.iterdir()),[])
    def test_failed_link_cleanup(self):
        with patch('recovery_tpm_store.os.link',side_effect=OSError('link failure')):
            with self.assertRaises(OSError): provision(self.path,b'k'*32,self.p)
        self.assertEqual(list(self.path.iterdir()),[])
