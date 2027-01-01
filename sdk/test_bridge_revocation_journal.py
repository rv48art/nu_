import unittest, tempfile
from pathlib import Path
from bridge_persistent import PersistentBridge, Grant
from bridge_trust import TrustReference
from bridge_revocation_journal import RevocationJournal
from bridge_recovery import RecoveryJournal
import hashlib
class Tests(unittest.TestCase):
    def setUp(self):
        self.d=tempfile.TemporaryDirectory(); self.addCleanup(self.d.cleanup)
        self.a=tempfile.TemporaryDirectory(); self.addCleanup(self.a.cleanup)
        self.b=PersistentBridge(lambda *a:None,self.d.name)
        self.g=Grant('/a','/b'); self.h=Grant('/c','/d'); self.b.initialize([self.g,self.h])
        self.r=TrustReference(self.a.name); self.r.publish(hashlib.sha256(Path(self.d.name,'grants.json').read_bytes()).digest())
        self.j=RevocationJournal(self.b,self.r,b'k'*32)
    def test_strict(self):
        for grants in ([self.g,self.h],[Grant('/x','/y')]):
            with self.assertRaises(PermissionError): self.j.authorize_revocation(grants)
    def test_replay(self):
        record=self.j.authorize_revocation([self.h]); self.b.revoke(self.g); self.assertTrue(self.j.recover(record)); self.assertFalse(self.j.recover(record))
        second=self.j.authorize_revocation([]); self.b.revoke_all(); self.assertTrue(self.j.recover(second))
        with self.assertRaises(PermissionError): self.j.recover(record)
    def test_domain(self):
        old=self.r(); record=RecoveryJournal(self.b,self.r,b'k'*32).authorize(old,old)
        with self.assertRaises(PermissionError): self.j.recover(record)
    def test_generic_denied(self):
        with self.assertRaises(PermissionError): self.j.authorize(self.r(),self.r())
