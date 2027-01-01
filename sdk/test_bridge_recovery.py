import unittest,tempfile,hashlib
from pathlib import Path
from unittest.mock import Mock
from bridge_persistent import PersistentBridge,Grant
from bridge_trust import TrustReference
from bridge_recovery import RecoveryJournal
class Tests(unittest.TestCase):
    def test_recovery(self):
        with tempfile.TemporaryDirectory() as d,tempfile.TemporaryDirectory() as a:
            b=PersistentBridge(Mock(),d); b.initialize([Grant('/a','/b')]); p=Path(d,'grants.json'); old=hashlib.sha256(p.read_bytes()).digest(); r=TrustReference(a); r.publish(old)
            j=RecoveryJournal(b,r,b'k'*32); new=hashlib.sha256(b'[]').digest(); record=j.authorize(old,new)
            with self.assertRaises(PermissionError): j.recover(record)
            b.revoke_all()
            with self.assertRaises(PermissionError): j.recover(record[:-1]+bytes([record[-1]^1]))
            self.assertTrue(j.recover(record)); self.assertEqual(r(),new); self.assertFalse(j.recover(record))
            with self.assertRaises(PermissionError): j.recover(j.authorize(b'x'*32,old))
    def test_invalid_key(self):
        with self.assertRaises(ValueError): RecoveryJournal(None,None,b'bad')
