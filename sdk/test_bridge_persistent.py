import unittest,tempfile,os
from pathlib import Path
from dataclasses import asdict
from unittest.mock import Mock
from bridge_persistent import PersistentBridge,Grant
class Tests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup)
        self.op=Mock(); self.b=PersistentBridge(self.op,self.t.name); self.g=Grant('/a','/b')
    def test_missing(self):
        with self.assertRaises(FileNotFoundError): self.b.dispatch(asdict(self.g))
        self.op.assert_not_called()
    def test_restart(self):
        self.b.initialize([self.g]); self.b.dispatch(asdict(self.g)); self.b.revoke(self.g)
        with self.assertRaises(PermissionError): PersistentBridge(self.op,self.t.name).dispatch(asdict(self.g))
        self.op.assert_called_once()
    def test_no_overwrite(self):
        self.b.initialize([])
        with self.assertRaises(FileExistsError): self.b.initialize([self.g])
    def test_revoke_all(self):
        self.b.initialize([self.g]); self.b.revoke_all()
        with self.assertRaises(PermissionError): self.b.dispatch(asdict(self.g))
    def test_symlink(self):
        Path(self.t.name,'grants.json').symlink_to('/dev/null')
        with self.assertRaises(OSError): self.b.dispatch(asdict(self.g))
    def test_mode(self):
        self.b.initialize([self.g]); os.chmod(Path(self.t.name,'grants.json'),0o644)
        with self.assertRaises(PermissionError): self.b.dispatch(asdict(self.g))
