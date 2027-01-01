import unittest,tempfile,hashlib
from pathlib import Path
from dataclasses import asdict
from unittest.mock import Mock
from bridge_persistent import PersistentBridge,Grant
class Tests(unittest.TestCase):
    def test_rollback(self):
        with tempfile.TemporaryDirectory() as d:
            op=Mock(); g=Grant('/a','/b'); admin=PersistentBridge(op,d)
            admin.initialize([g]); p=Path(d,'grants.json'); old=p.read_bytes()
            anchor=[hashlib.sha256(old).digest()]
            b=PersistentBridge(op,d,trusted_digest=lambda:anchor[0]); b.dispatch(asdict(g))
            admin.revoke(g); anchor[0]=hashlib.sha256(p.read_bytes()).digest()
            p.write_bytes(old)
            with self.assertRaises(PermissionError): b.dispatch(asdict(g))
            op.assert_called_once()
    def test_missing_anchor(self):
        with tempfile.TemporaryDirectory() as d:
            op=Mock(); g=Grant('/a','/b'); PersistentBridge(op,d).initialize([g])
            b=PersistentBridge(op,d,trusted_digest=lambda:None)
            with self.assertRaises(PermissionError): b.dispatch(asdict(g))
            op.assert_not_called()
    def test_readonly(self):
        with tempfile.TemporaryDirectory() as d:
            b=PersistentBridge(Mock(),d,trusted_digest=lambda:None)
            with self.assertRaises(PermissionError): b.revoke_all()
