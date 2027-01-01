import tempfile, unittest, os, hashlib
from pathlib import Path
from unittest.mock import Mock
from bridge_persistent import PersistentBridge, Grant
from bridge_trust import TrustReference
from bridge_recovery import RecoveryJournal
from bridge_journal_store import JournalStore
class Tests(unittest.TestCase):
    def setUp(self):
        self.dirs=[tempfile.TemporaryDirectory() for _ in range(3)]
        for d in self.dirs: self.addCleanup(d.cleanup)
        d,a,j=[x.name for x in self.dirs]
        self.b=PersistentBridge(Mock(),d); self.b.initialize([Grant('/a','/b')]); self.old=hashlib.sha256(Path(d,'grants.json').read_bytes()).digest(); self.new=hashlib.sha256(b'[]').digest()
        self.r=TrustReference(a); self.r.publish(self.old); self.j=RecoveryJournal(self.b,self.r,b'k'*32); self.s=JournalStore(j,self.j); self.p=Path(j,'pending')
    def test_restart(self):
        self.s.stage(self.old,self.new); self.b.revoke_all(); self.assertTrue(JournalStore(self.s.directory,self.j).startup()); self.assertEqual(self.r(),self.new); self.assertFalse(self.p.exists()); self.assertIsNone(self.s.startup())
    def test_no_overwrite(self):
        self.s.stage(self.old,self.new)
        with self.assertRaises(FileExistsError): self.s.stage(self.new,self.old)
    def test_unpublished(self):
        self.s.stage(self.old,self.new)
        with self.assertRaises(PermissionError): self.s.startup()
        self.assertTrue(self.p.exists())
    def test_tamper(self):
        self.s.stage(self.old,self.new); self.b.revoke_all(); self.p.write_bytes(b'x'*96)
        with self.assertRaises(PermissionError): self.s.startup()
        self.assertEqual(self.r(),self.old)
    def test_symlink(self):
        self.p.symlink_to('/dev/null')
        with self.assertRaises(OSError): self.s.startup()
    def test_mode(self):
        self.s.stage(self.old,self.new); self.p.chmod(0o644)
        with self.assertRaises(PermissionError): self.s.startup()
