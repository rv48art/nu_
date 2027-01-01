import unittest,tempfile,os,hashlib
from pathlib import Path
from unittest.mock import Mock
from dataclasses import asdict
from bridge_trust import TrustReference
from bridge_persistent import PersistentBridge,Grant
class Tests(unittest.TestCase):
    def test_persistence(self):
        with tempfile.TemporaryDirectory() as d:
            r=TrustReference(d); r.publish(b'a'*32)
            self.assertEqual(TrustReference(d)(),b'a'*32)
            with self.assertRaises(FileExistsError): r.publish(b'b'*32)
            with self.assertRaises(PermissionError): r.publish(b'b'*32,previous=b'c'*32)
            r.publish(b'b'*32,previous=b'a'*32); self.assertEqual(r(),b'b'*32)
    def test_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            os.symlink('/dev/null',Path(d,'policy.sha256'))
            with self.assertRaises(OSError): TrustReference(d)()
    def test_interrupted_publication(self):
        with tempfile.TemporaryDirectory() as d,tempfile.TemporaryDirectory() as a:
            op=Mock(); g=Grant('/a','/b'); admin=PersistentBridge(op,d); admin.initialize([g]); p=Path(d,'grants.json'); old=p.read_bytes(); r=TrustReference(a); digest=hashlib.sha256(old).digest(); r.publish(digest)
            b=PersistentBridge(op,d,trusted_digest=r); b.dispatch(asdict(g)); admin.revoke(g)
            with self.assertRaises(PermissionError): b.dispatch(asdict(g))
            r.publish(hashlib.sha256(p.read_bytes()).digest(),previous=digest)
            p.write_bytes(old)
            with self.assertRaises(PermissionError): b.dispatch(asdict(g))
            op.assert_called_once()
