import unittest, tempfile, os
from pathlib import Path
from unittest.mock import Mock
from recovery_tpm_store import provision, repair_publication, StoredTPMProvider, NAME
class RepairTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.d=Path(t.name); self.p=Mock(); self.p.seal.return_value=b'blob'; self.p.unseal.return_value=b'k'*32
        provision(self.d,b'k'*32,self.p)
        self.alias=self.d/('.recovery-tpm-'+'a'*32)
    def test_repair(self):
        os.link(self.d/NAME,self.alias)
        self.assertTrue(repair_publication(self.d,self.p)); self.assertFalse(self.alias.exists())
        self.assertEqual(StoredTPMProvider(self.d,self.p).load(),b'k'*32)
    def test_noop(self):
        self.assertFalse(repair_publication(self.d,self.p))
    def test_unknown_link(self):
        os.link(self.d/NAME,self.d/'unrelated')
        with self.assertRaises(PermissionError): repair_publication(self.d,self.p)
        self.assertTrue((self.d/'unrelated').exists())
    def test_failed_unseal(self):
        os.link(self.d/NAME,self.alias); self.p.unseal.side_effect=RuntimeError('unavailable')
        with self.assertRaises(RuntimeError): repair_publication(self.d,self.p)
        self.assertTrue(self.alias.exists())
    def test_orphan_preserved(self):
        self.alias.write_bytes(b'orphan'); self.assertFalse(repair_publication(self.d,self.p)); self.assertTrue(self.alias.exists())
